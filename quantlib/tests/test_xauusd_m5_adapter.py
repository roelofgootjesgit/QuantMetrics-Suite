"""Offline fixture tests for the QLAB-002 XAUUSD M5 adapter."""

from __future__ import annotations

import csv
import hashlib
import math
import struct
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

QUANTLIB = Path(__file__).resolve().parents[1]
if str(QUANTLIB) not in sys.path:
    sys.path.insert(0, str(QUANTLIB))

from xauusd_m5.aggregate import aggregate_m5, window_close
from xauusd_m5.errors import AdapterError
from xauusd_m5.qlib_dump import dump_qlib_dir, export_predictions
from xauusd_m5.quotes import load_quotes

FIXTURE = QUANTLIB / "experiments" / "QLAB-002" / "fixtures" / "xauusd_quotes_m5_minimal.csv"


def _write(path: Path, rows: list[str]) -> Path:
    path.write_text("timestamp_utc,bid,ask\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return path


class XauusdM5AdapterTests(unittest.TestCase):
    def test_minimal_fixture_builds_causal_m5_bars(self) -> None:
        batch = load_quotes(FIXTURE)
        result = aggregate_m5(batch.quotes)
        closes = [bar.close_utc for bar in result.bars]
        self.assertEqual(
            closes,
            [
                datetime(2024, 1, 2, 0, 5, tzinfo=timezone.utc),
                datetime(2024, 1, 2, 0, 10, tzinfo=timezone.utc),
                datetime(2024, 1, 2, 0, 15, tzinfo=timezone.utc),
            ],
        )
        first = result.bars[0]
        self.assertEqual(first.bid_open, Decimal("1900.10"))
        self.assertEqual(first.bid_close, Decimal("1900.00"))
        self.assertEqual(first.ask_open, Decimal("1900.30"))
        self.assertEqual(first.ask_close, Decimal("1900.25"))
        self.assertEqual(first.tick_count, 3)
        self.assertEqual(result.missing_closes_utc, ())
        self.assertTrue(result.incomplete_tail)

    def test_boundary_quote_belongs_to_next_candle(self) -> None:
        stamp = datetime(2024, 1, 2, 0, 5, tzinfo=timezone.utc)
        self.assertEqual(window_close(stamp), datetime(2024, 1, 2, 0, 10, tzinfo=timezone.utc))
        result = aggregate_m5(load_quotes(FIXTURE).quotes)
        second = result.bars[1]
        self.assertEqual(second.first_tick_utc, stamp)
        self.assertEqual(second.bid_open, Decimal("1900.50"))

    def test_missing_window_stays_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                Path(tmp) / "gap.csv",
                [
                    "2024-01-02T00:01:00Z,1900.10,1900.30",
                    "2024-01-02T00:04:00Z,1900.20,1900.40",
                    "2024-01-02T00:12:00Z,1900.30,1900.50",
                    "2024-01-02T00:15:00Z,1900.40,1900.60",
                ],
            )
            result = aggregate_m5(load_quotes(path).quotes)
            missing = datetime(2024, 1, 2, 0, 10, tzinfo=timezone.utc)
            self.assertIn(missing, result.missing_closes_utc)
            self.assertIn(missing, result.calendar_closes_utc)
            self.assertTrue(all(bar.close_utc != missing for bar in result.bars))

    def test_trailing_complete_empty_windows_stay_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = _write(
                root / "trailing_gap.csv",
                [
                    "2024-01-02T00:01:00Z,1900.10,1900.30",
                    "2024-01-02T00:04:00Z,1900.20,1900.40",
                    "2024-01-02T00:22:00Z,1900.30,1900.50",
                ],
            )
            result = aggregate_m5(load_quotes(path).quotes)
            expected_calendar = [
                datetime(2024, 1, 2, 0, 5, tzinfo=timezone.utc),
                datetime(2024, 1, 2, 0, 10, tzinfo=timezone.utc),
                datetime(2024, 1, 2, 0, 15, tzinfo=timezone.utc),
                datetime(2024, 1, 2, 0, 20, tzinfo=timezone.utc),
            ]
            missing = expected_calendar[1:]
            unfinished = datetime(2024, 1, 2, 0, 25, tzinfo=timezone.utc)
            self.assertEqual(list(result.calendar_closes_utc), expected_calendar)
            self.assertEqual(list(result.missing_closes_utc), missing)
            self.assertEqual([bar.close_utc for bar in result.bars], [expected_calendar[0]])
            self.assertNotIn(unfinished, result.calendar_closes_utc)
            self.assertTrue(result.incomplete_tail)
            dump_dir = dump_qlib_dir(result, root / "qlib")
            calendar = (dump_dir / "calendars" / "5min.txt").read_text(encoding="utf-8").splitlines()
            self.assertEqual(
                calendar,
                [
                    "2024-01-02 00:05:00",
                    "2024-01-02 00:10:00",
                    "2024-01-02 00:15:00",
                    "2024-01-02 00:20:00",
                ],
            )
            self.assertNotIn("2024-01-02 00:25:00", calendar)
            payload = (dump_dir / "features" / "xauusd" / "bid_close.5min.bin").read_bytes()
            for stamp in ("2024-01-02 00:10:00", "2024-01-02 00:15:00", "2024-01-02 00:20:00"):
                missing_index = calendar.index(stamp)
                start = 4 * (1 + missing_index)
                value = struct.unpack("<f", payload[start : start + 4])[0]
                self.assertTrue(math.isnan(value))

    def test_naive_timestamp_denied(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(Path(tmp) / "naive.csv", ["2024-01-02T00:01:00,1900.10,1900.30"])
            with self.assertRaises(AdapterError):
                load_quotes(path)

    def test_nonfinite_negative_and_crossed_denied(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(AdapterError):
                load_quotes(_write(root / "nan.csv", ["2024-01-02T00:01:00Z,nan,1900.30"]))
            with self.assertRaises(AdapterError):
                load_quotes(_write(root / "neg.csv", ["2024-01-02T00:01:00Z,-1,1900.30"]))
            with self.assertRaises(AdapterError):
                load_quotes(_write(root / "cross.csv", ["2024-01-02T00:01:00Z,1900.40,1900.30"]))

    def test_conflicting_duplicate_denied(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                Path(tmp) / "conflict.csv",
                [
                    "2024-01-02T00:01:00Z,1900.10,1900.30",
                    "2024-01-02T00:01:00Z,1900.11,1900.30",
                ],
            )
            with self.assertRaises(AdapterError):
                load_quotes(path)

    def test_exact_duplicate_collapsed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                Path(tmp) / "dup.csv",
                [
                    "2024-01-02T00:01:00Z,1900.10,1900.30",
                    "2024-01-02T00:01:00Z,1900.10,1900.30",
                    "2024-01-02T00:05:00Z,1900.20,1900.40",
                ],
            )
            batch = load_quotes(path)
            self.assertEqual(batch.exact_duplicate_count, 1)
            self.assertEqual(len(batch.quotes), 2)

    def test_out_of_order_quotes_are_sorted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                Path(tmp) / "ooo.csv",
                [
                    "2024-01-02T00:04:00Z,1900.20,1900.40",
                    "2024-01-02T00:01:00Z,1900.10,1900.30",
                    "2024-01-02T00:05:00Z,1900.30,1900.50",
                ],
            )
            result = aggregate_m5(load_quotes(path).quotes)
            self.assertEqual(result.bars[0].bid_open, Decimal("1900.10"))
            self.assertEqual(result.bars[0].bid_close, Decimal("1900.20"))

    def test_dst_offset_normalizes_to_utc(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                Path(tmp) / "dst.csv",
                [
                    "2024-03-31T03:01:00+02:00,1900.10,1900.30",
                    "2024-03-31T03:05:00+02:00,1900.20,1900.40",
                ],
            )
            batch = load_quotes(path)
            self.assertEqual(
                batch.quotes[0].timestamp_utc,
                datetime(2024, 3, 31, 1, 1, tzinfo=timezone.utc),
            )
            result = aggregate_m5(batch.quotes)
            self.assertEqual(
                result.bars[0].close_utc,
                datetime(2024, 3, 31, 1, 5, tzinfo=timezone.utc),
            )

    def test_truncation_causality(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prefix = _write(
                root / "prefix.csv",
                [
                    "2024-01-02T00:01:00Z,1900.10,1900.30",
                    "2024-01-02T00:04:00Z,1900.20,1900.40",
                    "2024-01-02T00:05:00Z,1900.30,1900.50",
                ],
            )
            extended = _write(
                root / "extended.csv",
                [
                    "2024-01-02T00:01:00Z,1900.10,1900.30",
                    "2024-01-02T00:04:00Z,1900.20,1900.40",
                    "2024-01-02T00:05:00Z,1900.30,1900.50",
                    "2024-01-02T00:06:00Z,1900.90,1901.10",
                    "2024-01-02T00:10:00Z,1901.00,1901.20",
                ],
            )
            first = aggregate_m5(load_quotes(prefix).quotes)
            second = aggregate_m5(load_quotes(extended).quotes)
            self.assertEqual(first.bars[0], second.bars[0])

    def test_bid_ask_source_identity_and_no_source_mutation(self) -> None:
        before = FIXTURE.read_bytes()
        digest = hashlib.sha256(before).hexdigest()
        batch = load_quotes(FIXTURE)
        result = aggregate_m5(batch.quotes)
        self.assertEqual(batch.sha256, digest)
        self.assertEqual(FIXTURE.read_bytes(), before)
        self.assertEqual(result.bars[0].bid_open, Decimal("1900.10"))
        self.assertEqual(result.bars[0].ask_open, Decimal("1900.30"))
        self.assertEqual(
            result.bars[0].mid_close,
            (result.bars[0].bid_close + result.bars[0].ask_close) / Decimal(2),
        )

    def test_rollup_is_deterministic(self) -> None:
        first = aggregate_m5(load_quotes(FIXTURE).quotes)
        second = aggregate_m5(load_quotes(FIXTURE).quotes)
        self.assertEqual(first, second)

    def test_unfinished_last_window_is_not_emitted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(
                Path(tmp) / "tail.csv",
                [
                    "2024-01-02T00:01:00Z,1900.10,1900.30",
                    "2024-01-02T00:05:00Z,1900.20,1900.40",
                    "2024-01-02T00:07:00Z,1900.30,1900.50",
                ],
            )
            result = aggregate_m5(load_quotes(path).quotes)
            self.assertEqual(
                [bar.close_utc for bar in result.bars],
                [datetime(2024, 1, 2, 0, 5, tzinfo=timezone.utc)],
            )
            self.assertTrue(result.incomplete_tail)

    def test_qlib_dump_keeps_missing_windows_and_exports_predictions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = _write(
                root / "gap.csv",
                [
                    "2024-01-02T00:01:00Z,1900.10,1900.30",
                    "2024-01-02T00:04:00Z,1900.20,1900.40",
                    "2024-01-02T00:12:00Z,1900.30,1900.50",
                    "2024-01-02T00:15:00Z,1900.40,1900.60",
                ],
            )
            result = aggregate_m5(load_quotes(path).quotes)
            dump_dir = dump_qlib_dir(result, root / "qlib")
            calendar = (dump_dir / "calendars" / "5min.txt").read_text(encoding="utf-8").splitlines()
            self.assertIn("2024-01-02 00:10:00", calendar)
            instruments = (dump_dir / "instruments" / "all.txt").read_text(encoding="utf-8")
            self.assertTrue(instruments.startswith("XAUUSD\t"))
            pred = export_predictions(result, root / "pred.csv")
            with pred.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["instrument"], "XAUUSD")
            self.assertEqual(rows[0]["feature_cutoff_utc"], rows[0]["prediction_available_at_utc"])
            payload = (dump_dir / "features" / "xauusd" / "bid_close.5min.bin").read_bytes()
            self.assertEqual(len(payload), 4 * (1 + len(calendar)))
            missing_index = calendar.index("2024-01-02 00:10:00")
            start = 4 * (1 + missing_index)
            value = struct.unpack("<f", payload[start : start + 4])[0]
            self.assertTrue(math.isnan(value))


if __name__ == "__main__":
    unittest.main()
