"""Offline QLAB-004 fixture tests that do not require Qlib."""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUANTLIB = Path(__file__).resolve().parents[1]
if str(QUANTLIB) not in sys.path:
    sys.path.insert(0, str(QUANTLIB))

from qlab004.bars import BarLoadError, load_bars
from qlab004.features import (
    HOLDOUT_START,
    build_development_samples,
    build_fold_samples,
    build_holdout_samples,
)
from qlab004.generate import MISSING_CLOSE, generate_bars, write_bars
from qlab004.metrics import block_bootstrap_mean_interval, paired_abs_error_diff, score_predictions

M5 = timedelta(minutes=5)


def _load_fixture(path: Path, timestamp_label: str = "close"):
    write_bars(path, timestamp_label=timestamp_label)
    return load_bars(path, price_basis="BID", timestamp_label=timestamp_label)


class Qlab004BaselineTests(unittest.TestCase):
    def test_generator_is_deterministic_and_marks_missing_window(self) -> None:
        self.assertEqual(generate_bars(), generate_bars())
        closes = {row[0] for row in generate_bars()}
        self.assertNotIn(MISSING_CLOSE, closes)
        with tempfile.TemporaryDirectory() as tmp:
            path_a = Path(tmp) / "a.csv"
            path_b = Path(tmp) / "b.csv"
            self.assertEqual(write_bars(path_a), write_bars(path_b))
            self.assertEqual(path_a.read_bytes(), path_b.read_bytes())

    def test_price_basis_and_timestamp_label_are_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bars.csv"
            write_bars(path)
            with self.assertRaises(BarLoadError):
                load_bars(path, price_basis="UNKNOWN", timestamp_label="close")
            with self.assertRaises(BarLoadError):
                load_bars(path, price_basis="BID", timestamp_label="mid")
            parquet = Path(tmp) / "bars.parquet"
            parquet.write_bytes(b"not-a-real-read")
            with self.assertRaises(BarLoadError):
                load_bars(parquet, price_basis="BID", timestamp_label="close")

    def test_open_label_shifts_to_close_time(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            close_series = _load_fixture(Path(tmp) / "close.csv", "close")
            open_series = _load_fixture(Path(tmp) / "open.csv", "open")
            self.assertEqual(
                [bar.close_utc for bar in close_series.bars],
                [bar.close_utc for bar in open_series.bars],
            )
            self.assertEqual(close_series.bars[0].close, open_series.bars[0].close)

    def test_duplicates_and_naive_timestamps_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bars.csv"
            write_bars(path)
            lines = path.read_text(encoding="utf-8").splitlines()
            dup = Path(tmp) / "dup.csv"
            dup.write_text("\n".join(lines + [lines[1]]) + "\n", encoding="utf-8")
            with self.assertRaises(BarLoadError):
                load_bars(dup, price_basis="BID", timestamp_label="close")
            naive = Path(tmp) / "naive.csv"
            naive.write_text(
                "timestamp_utc,open,high,low,close,volume\n"
                "2024-01-02T00:05:00,1900.00,1900.20,1899.90,1900.10,1.00\n",
                encoding="utf-8",
            )
            with self.assertRaises(BarLoadError):
                load_bars(naive, price_basis="BID", timestamp_label="close")

    def test_missing_gap_horizon_purge_and_holdout_boundaries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            series = _load_fixture(Path(tmp) / "bars.csv")
            self.assertIn(MISSING_CLOSE, series.missing_closes_utc)
            fold1 = build_fold_samples(series, 1)
            fold3 = build_fold_samples(series, 3)
            development = build_development_samples(series)
            holdout = build_holdout_samples(series)
            fold_closes = {sample.close_utc for sample in fold1.samples}
            self.assertNotIn(MISSING_CLOSE, fold_closes)
            self.assertNotIn(MISSING_CLOSE - timedelta(minutes=15), fold_closes)
            self.assertTrue(all(sample.close_utc < HOLDOUT_START for sample in development.samples))
            self.assertTrue(
                all(sample.close_utc + timedelta(minutes=15) < HOLDOUT_START for sample in development.samples)
            )
            self.assertTrue(all(sample.split == "train" for sample in development.samples))
            self.assertTrue(
                all(sample.close_utc + timedelta(minutes=15) < HOLDOUT_START for sample in fold3.samples)
            )
            self.assertTrue(all(sample.close_utc >= HOLDOUT_START for sample in holdout.samples))
            self.assertTrue(all(sample.split == "holdout" for sample in holdout.samples))
            self.assertGreater(development.dropped["purge"], 0)
            self.assertGreater(development.dropped["holdout_excluded"], 0)
            train_end = datetime(2024, 1, 2, 16, 5, tzinfo=timezone.utc)
            for sample in fold1.samples:
                if sample.split == "train":
                    self.assertLess(sample.close_utc + timedelta(minutes=15), train_end)
                else:
                    self.assertGreaterEqual(sample.close_utc, train_end)
                    self.assertLess(sample.close_utc, datetime(2024, 1, 2, 21, 25, tzinfo=timezone.utc))
                    self.assertLess(
                        sample.close_utc + timedelta(minutes=15),
                        datetime(2024, 1, 2, 21, 25, tzinfo=timezone.utc),
                    )
            self.assertGreaterEqual(fold1.kept["train"], 20)
            self.assertGreaterEqual(fold1.kept["valid"], 20)
            self.assertGreaterEqual(holdout.kept["holdout"], 20)

    def test_future_bar_perturbation_does_not_change_earlier_features(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base_path = root / "base.csv"
            series = _load_fixture(base_path)
            base_samples = {
                sample.close_utc: sample.features
                for sample in build_development_samples(series).samples
            }
            lines = base_path.read_text(encoding="utf-8").splitlines()
            perturbed = [lines[0]]
            cutoff = datetime(2024, 1, 2, 18, 0, tzinfo=timezone.utc)
            for line in lines[1:]:
                stamp_text, open_, high, low, close, volume = line.split(",")
                stamp = datetime.fromisoformat(stamp_text.replace("Z", "+00:00"))
                if stamp >= cutoff:
                    open_ = format(float(open_) + 1.0, ".2f")
                    high = format(float(high) + 1.0, ".2f")
                    low = format(float(low) + 1.0, ".2f")
                    close = format(float(close) + 1.0, ".2f")
                perturbed.append(f"{stamp_text},{open_},{high},{low},{close},{volume}")
            pert_path = root / "pert.csv"
            pert_path.write_text("\n".join(perturbed) + "\n", encoding="utf-8")
            pert_series = load_bars(pert_path, price_basis="BID", timestamp_label="close")
            pert_samples = {
                sample.close_utc: sample.features
                for sample in build_development_samples(pert_series).samples
            }
            for close, features in base_samples.items():
                if close < cutoff:
                    self.assertEqual(features, pert_samples[close])

    def test_holdout_bar_perturbation_leaves_development_and_folds_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base_path = root / "base.csv"
            series = _load_fixture(base_path)
            base_development = build_development_samples(series).samples
            base_folds = {fold_id: build_fold_samples(series, fold_id).samples for fold_id in (1, 2, 3)}
            lines = base_path.read_text(encoding="utf-8").splitlines()
            perturbed = [lines[0]]
            changed = 0
            for line in lines[1:]:
                stamp_text, open_, high, low, close, volume = line.split(",")
                stamp = datetime.fromisoformat(stamp_text.replace("Z", "+00:00"))
                if stamp >= HOLDOUT_START:
                    open_ = format(float(open_) + 1.0, ".2f")
                    high = format(float(high) + 1.0, ".2f")
                    low = format(float(low) + 1.0, ".2f")
                    close = format(float(close) + 1.0, ".2f")
                    changed += 1
                perturbed.append(f"{stamp_text},{open_},{high},{low},{close},{volume}")
            self.assertGreater(changed, 0)
            pert_path = root / "pert.csv"
            pert_path.write_text("\n".join(perturbed) + "\n", encoding="utf-8")
            pert_series = load_bars(pert_path, price_basis="BID", timestamp_label="close")
            self.assertEqual(build_development_samples(pert_series).samples, base_development)
            for fold_id in (1, 2, 3):
                self.assertEqual(build_fold_samples(pert_series, fold_id).samples, base_folds[fold_id])

    def test_null_and_momentum_use_aligned_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            holdout = build_holdout_samples(_load_fixture(Path(tmp) / "bars.csv"))
            actual = [sample.label for sample in holdout.samples]
            null_scores = score_predictions(actual, [0.0] * len(actual))
            mom_scores = score_predictions(actual, [sample.ret_3 for sample in holdout.samples])
            self.assertEqual(null_scores["n"], mom_scores["n"])
            self.assertEqual(null_scores["n"], float(len(holdout.samples)))
            paired = paired_abs_error_diff(actual, [0.0] * len(actual), [sample.ret_3 for sample in holdout.samples])
            self.assertIsInstance(paired, float)

    def test_block_bootstrap_requires_enough_rows(self) -> None:
        self.assertIsNone(block_bootstrap_mean_interval([0.1] * 32))
        interval = block_bootstrap_mean_interval([0.1] * 128)
        self.assertIsNotNone(interval)
        self.assertEqual(interval["n_blocks"], 8.0)

    def test_bar_file_hash_is_stable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bars.csv"
            digest = write_bars(path)
            self.assertEqual(digest, hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
