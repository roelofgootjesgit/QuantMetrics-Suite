"""Offline QLAB-003 fixture tests that do not require Qlib."""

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

from qlab003.features import build_samples
from qlab003.generate import MISSING_CLOSE, generate_quotes, write_quotes
from qlab003.metrics import score_predictions
from xauusd_m5.aggregate import aggregate_m5
from xauusd_m5.quotes import load_quotes

M5 = timedelta(minutes=5)


def _build_from_quotes(path: Path):
    write_quotes(path)
    result = aggregate_m5(load_quotes(path).quotes)
    return result, build_samples(result)


class Qlab003BaselineTests(unittest.TestCase):
    def test_generator_is_deterministic_and_marks_missing_window(self) -> None:
        first = generate_quotes()
        second = generate_quotes()
        self.assertEqual(first, second)
        missing_start = MISSING_CLOSE - M5
        self.assertFalse(any(missing_start <= stamp < MISSING_CLOSE for stamp, _, _ in first))
        with tempfile.TemporaryDirectory() as tmp:
            path_a = Path(tmp) / "a.csv"
            path_b = Path(tmp) / "b.csv"
            self.assertEqual(write_quotes(path_a), write_quotes(path_b))
            self.assertEqual(path_a.read_bytes(), path_b.read_bytes())

    def test_missing_window_and_label_purge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result, built = _build_from_quotes(Path(tmp) / "quotes.csv")
            self.assertIn(MISSING_CLOSE, result.missing_closes_utc)
            closes = {sample.close_utc for sample in built.samples}
            self.assertNotIn(MISSING_CLOSE, closes)
            self.assertNotIn(MISSING_CLOSE - timedelta(minutes=15), closes)
            train_end = datetime(2024, 1, 3, 0, 5, tzinfo=timezone.utc)
            valid_end = datetime(2024, 1, 3, 8, 5, tzinfo=timezone.utc)
            for sample in built.samples:
                self.assertLess(sample.close_utc + timedelta(minutes=15), valid_end if sample.split == "valid" else datetime(2024, 1, 4, tzinfo=timezone.utc))
                if sample.split == "train":
                    self.assertLess(sample.close_utc + timedelta(minutes=15), train_end)
                    self.assertLess(sample.close_utc, train_end)
                elif sample.split == "valid":
                    self.assertGreaterEqual(sample.close_utc, train_end)
                    self.assertLess(sample.close_utc, valid_end)
                    self.assertLess(sample.close_utc + timedelta(minutes=15), valid_end)
                else:
                    self.assertGreaterEqual(sample.close_utc, valid_end)
            self.assertEqual(built.kept["train"], 257)
            self.assertEqual(built.kept["valid"], 93)
            self.assertEqual(built.kept["test"], 93)

    def test_future_quote_perturbation_does_not_change_earlier_features(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base_path = root / "base.csv"
            write_quotes(base_path)
            base_samples = {
                sample.close_utc: sample.features
                for sample in build_samples(aggregate_m5(load_quotes(base_path).quotes)).samples
            }
            lines = base_path.read_text(encoding="utf-8").splitlines()
            perturbed = [lines[0]]
            cutoff = datetime(2024, 1, 2, 18, 0, tzinfo=timezone.utc)
            for line in lines[1:]:
                stamp_text, bid, ask = line.split(",")
                stamp = datetime.fromisoformat(stamp_text.replace("Z", "+00:00"))
                if stamp >= cutoff:
                    bid = format(float(bid) + 1.0, ".2f")
                    ask = format(float(ask) + 1.0, ".2f")
                perturbed.append(f"{stamp_text},{bid},{ask}")
            pert_path = root / "pert.csv"
            pert_path.write_text("\n".join(perturbed) + "\n", encoding="utf-8")
            pert_samples = {
                sample.close_utc: sample.features
                for sample in build_samples(aggregate_m5(load_quotes(pert_path).quotes)).samples
            }
            for close, features in base_samples.items():
                if close < cutoff:
                    self.assertEqual(features, pert_samples[close])

    def test_null_and_momentum_use_aligned_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, built = _build_from_quotes(Path(tmp) / "quotes.csv")
            test_samples = [sample for sample in built.samples if sample.split == "test"]
            actual = [sample.label for sample in test_samples]
            null_scores = score_predictions(actual, [0.0] * len(actual))
            mom_scores = score_predictions(actual, [sample.ret_3 for sample in test_samples])
            self.assertEqual(null_scores["n"], mom_scores["n"])
            self.assertEqual(null_scores["n"], float(len(test_samples)))

    def test_quote_file_hash_is_stable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "quotes.csv"
            digest = write_quotes(path)
            self.assertEqual(digest, hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
