"""Offline FTMO tick ingest fixtures. Does not open owner Downloads CSVs."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from quantdata.cli import main
from quantdata.errors import QuantdataError
from quantdata.ingest.contract import TICK_HEADER_LINE, TIMEZONE_CONTRACT
from quantdata.ingest.engine import ingest_ftmo
from quantdata.ingest.timezone import map_source_to_utc
from quantdata.ingest import reasons

HEADER = TICK_HEADER_LINE + "\r\n"


def _write_ticks(path: Path, rows: list[str]) -> Path:
    path.write_bytes((HEADER + "".join(row + "\r\n" for row in rows)).encode("utf-8"))
    return path


def _row(date: str, time: str, bid: str, ask: str, flags: str, last: str = "", volume: str = "") -> str:
    return "\t".join([date, time, bid, ask, last, volume, flags])


def test_timezone_fixture_clocks() -> None:
    assert map_source_to_utc(datetime(2026, 3, 8, 6, 59, 59, 999000)).isoformat() == "2026-03-08T04:59:59.999000+00:00"
    assert map_source_to_utc(datetime(2026, 3, 8, 11, 0, 0)).isoformat() == "2026-03-08T08:00:00+00:00"
    assert map_source_to_utc(datetime(2026, 11, 1, 7, 59, 59, 999000)).isoformat() == "2026-11-01T04:59:59.999000+00:00"
    assert map_source_to_utc(datetime(2026, 11, 1, 10, 0, 0)).isoformat() == "2026-11-01T08:00:00+00:00"
    for stamp in (
        datetime(2026, 3, 8, 7, 0, 0),
        datetime(2026, 11, 1, 8, 0, 0),
        datetime(2026, 11, 1, 9, 30, 0),
        datetime(2025, 12, 28, 23, 59, 59, 999000),
        datetime(2026, 12, 25, 0, 0, 0),
    ):
        with pytest.raises(QuantdataError):
            map_source_to_utc(stamp)


def test_sparse_flags_and_equal_timestamps(tmp_path: Path) -> None:
    ticks = _write_ticks(
        tmp_path / "ticks.csv",
        [
            _row("2026.01.05", "01:05:00.100", "2000.10", "2000.40", "6"),
            _row("2026.01.05", "01:05:00.100", "", "2000.41", "4"),
            _row("2026.01.05", "01:05:00.200", "2000.11", "", "2"),
        ],
    )
    out = tmp_path / "out"
    result = ingest_ftmo(ticks=str(ticks), output=str(out), source_timezone=TIMEZONE_CONTRACT)
    assert result["accepted"] == 3
    assert result["rejected"] == 0
    table = pq.read_table(out / "ticks" / "2026-01-04.parquet")
    assert table.column("source_row").to_pylist() == [1, 2, 3]
    assert table.column("ask_updated").to_pylist() == [True, True, False]
    assert table.column("bid_state").to_pylist()[1] == table.column("bid_state").to_pylist()[0]
    manifest = json.loads((out / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["research_eligible"] is False
    assert (out / "SHA256SUMS").exists()


def test_rejects_mismatch_malformed_and_crossed(tmp_path: Path) -> None:
    ticks = _write_ticks(
        tmp_path / "ticks.csv",
        [
            _row("2026.01.05", "01:05:00.000", "2000.10", "2000.40", "6"),
            _row("2026.01.05", "01:05:01.000", "2000.10", "2000.40", "2"),
            _row("2026.01.05", "01:05:02.000", "abc", "2000.40", "6"),
            "2026.01.05\t01:05:03.000\t2000.10",
            _row("2026.01.05", "01:05:04.000", "2000.50", "2000.40", "6"),
            _row("2026.01.05", "01:05:05.000", "2000.12", "2000.42", "6"),
        ],
    )
    out = tmp_path / "out"
    result = ingest_ftmo(ticks=str(ticks), output=str(out), source_timezone=TIMEZONE_CONTRACT)
    assert result["accepted"] == 2
    assert result["rejected"] == 4
    assert result["source_rows"] == 6
    table = pq.read_table(out / "ticks" / "2026-01-04.parquet")
    assert table.column("source_row").to_pylist() == [1, 6]
    assert table.column("bid_state").to_pylist()[-1].as_tuple()  # still readable


def test_disorder_and_transition_abort(tmp_path: Path) -> None:
    disordered = _write_ticks(
        tmp_path / "disorder.csv",
        [
            _row("2026.01.05", "01:05:01.000", "2000.10", "2000.40", "6"),
            _row("2026.01.05", "01:05:00.000", "2000.11", "2000.41", "6"),
        ],
    )
    with pytest.raises(QuantdataError) as disorder:
        ingest_ftmo(ticks=str(disordered), output=str(tmp_path / "out1"), source_timezone=TIMEZONE_CONTRACT)
    assert reasons.TIMESTAMP_DISORDER in disorder.value.reason_codes
    assert not (tmp_path / "out1").exists()

    transition = _write_ticks(
        tmp_path / "dst.csv",
        [_row("2026.03.08", "07:00:00.000", "2000.10", "2000.40", "6")],
    )
    with pytest.raises(QuantdataError) as dst:
        ingest_ftmo(ticks=str(transition), output=str(tmp_path / "out2"), source_timezone=TIMEZONE_CONTRACT)
    assert reasons.TIMESTAMP_TRANSITION_WINDOW in dst.value.reason_codes


def test_gap_reset_threshold(tmp_path: Path) -> None:
    ticks = _write_ticks(
        tmp_path / "gap.csv",
        [
            _row("2026.01.05", "01:05:00.000", "2000.10", "2000.40", "6"),
            _row("2026.01.05", "01:20:00.000", "", "2000.41", "4"),
            _row("2026.01.05", "01:35:01.000", "2000.12", "2000.42", "6"),
        ],
    )
    out = tmp_path / "out"
    result = ingest_ftmo(ticks=str(ticks), output=str(out), source_timezone=TIMEZONE_CONTRACT)
    table = pq.read_table(next((out / "ticks").glob("*.parquet")))
    resets = table.column("state_reset").to_pylist()
    valid = table.column("quote_state_valid").to_pylist()
    assert resets[1] is False
    assert resets[2] is True
    assert valid[1] is True
    assert valid[2] is True
    assert result["gap_resets"] == 1


def test_batch_invariance_and_utc_day_split(tmp_path: Path) -> None:
    rows = []
    start = datetime(2026, 1, 5, 1, 5, 0)
    for index in range(4000):
        stamp = start + timedelta(milliseconds=index * 400)
        rows.append(
            _row(
                stamp.strftime("%Y.%m.%d"),
                stamp.strftime("%H:%M:%S.%f")[:-3],
                "2000.10",
                "2000.40",
                "6",
            )
        )
    # Cross midnight UTC: 2026-01-05 23:00 GMT+2 = 21:00Z, plus enough rows to pass 00:00Z? 
    # Keep a second explicit next-day row.
    rows.append(_row("2026.01.06", "01:05:00.000", "2000.20", "2000.50", "6"))
    ticks = _write_ticks(tmp_path / "batch.csv", rows)
    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    a = ingest_ftmo(
        ticks=str(ticks),
        output=str(out_a),
        source_timezone=TIMEZONE_CONTRACT,
        block_size_bytes=65536,
    )
    b = ingest_ftmo(
        ticks=str(ticks),
        output=str(out_b),
        source_timezone=TIMEZONE_CONTRACT,
        block_size_bytes=8 * 1024 * 1024,
    )
    assert a["accepted"] == b["accepted"] == 4001
    assert a["dataset_id"] == b["dataset_id"]
    files_a = sorted(path.name for path in (out_a / "ticks").glob("*.parquet"))
    files_b = sorted(path.name for path in (out_b / "ticks").glob("*.parquet"))
    assert files_a == files_b
    for name in files_a:
        left = pq.read_table(out_a / "ticks" / name)
        right = pq.read_table(out_b / "ticks" / name)
        assert left.equals(right)
    quality = json.loads((out_a / "quality_report.json").read_text(encoding="utf-8"))
    assert quality["peak_rss_bytes"] is not None
    assert quality["peak_disk_bytes"] > 0
    manifest = json.loads((out_a / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_rows"] == 4001
    assert manifest["accepted"] + manifest["rejected"] == manifest["source_rows"]


def test_output_exists_bars_denied_and_zero_accepted(tmp_path: Path) -> None:
    ticks = _write_ticks(
        tmp_path / "ticks.csv",
        [_row("2026.01.05", "01:05:00.000", "2000.10", "2000.40", "6")],
    )
    existing = tmp_path / "exists"
    existing.mkdir()
    with pytest.raises(QuantdataError) as exists:
        ingest_ftmo(ticks=str(ticks), output=str(existing), source_timezone=TIMEZONE_CONTRACT)
    assert reasons.OUTPUT_EXISTS in exists.value.reason_codes
    with pytest.raises(QuantdataError) as bars:
        ingest_ftmo(
            ticks=str(ticks),
            output=str(tmp_path / "bars-out"),
            source_timezone=TIMEZONE_CONTRACT,
            bars=str(tmp_path / "m1.csv"),
        )
    assert reasons.BARS_NOT_IN_SLICE in bars.value.reason_codes
    emptyish = _write_ticks(
        tmp_path / "bad.csv",
        [_row("2026.01.05", "01:05:00.000", "abc", "2000.40", "6")],
    )
    with pytest.raises(QuantdataError) as none:
        ingest_ftmo(ticks=str(emptyish), output=str(tmp_path / "none"), source_timezone=TIMEZONE_CONTRACT)
    assert reasons.NO_ACCEPTED_ROWS in none.value.reason_codes
    assert not (tmp_path / "none").exists()


def test_cli_and_validate_without_touching_downloads(tmp_path: Path, monkeypatch) -> None:
    ticks = _write_ticks(
        tmp_path / "ticks.csv",
        [_row("2026.01.05", "01:05:00.000", "2000.10", "2000.40", "6")],
    )
    out = tmp_path / "cli-out"
    code = main(
        [
            "ingest-ftmo",
            "--ticks",
            str(ticks),
            "--output",
            str(out),
            "--source-timezone",
            TIMEZONE_CONTRACT,
        ]
    )
    assert code == 0
    assert (out / "dataset_manifest.json").exists()

    import builtins

    real_import = builtins.__import__

    def _guard(name, *args, **kwargs):
        if name == "pyarrow" or name.startswith("pyarrow."):
            raise ImportError("blocked")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _guard)
    from quantdata.validation.engine import validate_fixture
    from conftest import FIXTURES, make_request

    calendar = tmp_path / "calendar.json"
    calendar.write_text(
        json.dumps(
            {
                "calendar_id": "synthetic_utc_v1",
                "kind": "synthetic_expected_utc_grid",
                "vendor_sessions_claimed": False,
                "closures": [],
            }
        ),
        encoding="utf-8",
    )
    report = validate_fixture(
        make_request(
            input_path=FIXTURES / "xauusd_bid_5m_minimal.csv",
            calendar_path=calendar,
        )
    )
    assert report["structural_validation"] == "PASS"


def test_reject_classes_and_state_unchanged(tmp_path: Path) -> None:
    ticks = _write_ticks(
        tmp_path / "rejects.csv",
        [
            _row("2026.01.05", "01:05:00.000", "2000.10", "2000.40", "6"),
            _row("2026.01.05", "01:05:01.000", "", "", "6"),
            _row("2026.01.05", "01:05:02.000", "0", "2000.40", "6"),
            _row("2026.01.05", "01:05:03.000", "2000.10", "2000.40", "0"),
            _row("2026.01.05", "01:05:04.000", "2000.10", "2000.40", "128"),
            _row("2026.01.05", "01:05:05.000", "2000.10", "2000.40", "6") + "\textra",
            _row("2026.01.05", "01:05:06.000", "12345678.5", "2000.40", "6"),
            _row("2026.01.05", "01:05:07.000", "2000.123456", "2000.40", "6"),
            _row("2026.01.05", "01:05:08.000", "2000.11", "2000.41", "6"),
        ],
    )
    out = tmp_path / "out"
    result = ingest_ftmo(ticks=str(ticks), output=str(out), source_timezone=TIMEZONE_CONTRACT)
    assert result["accepted"] == 2
    assert result["rejected"] == 7
    table = pq.read_table(next((out / "ticks").glob("*.parquet")))
    assert table.column("source_row").to_pylist() == [1, 9]
    assert str(table.column("bid_state").to_pylist()[0]) == "2000.10000"
    assert str(table.column("bid_state").to_pylist()[1]) == "2000.11000"


def test_reject_does_not_mutate_carried_state(tmp_path: Path) -> None:
    ticks = _write_ticks(
        tmp_path / "carry.csv",
        [
            _row("2026.01.05", "01:05:00.000", "2000.10", "2000.40", "6"),
            _row("2026.01.05", "01:05:01.000", "2000.50", "2000.40", "6"),
            _row("2026.01.05", "01:05:02.000", "", "2000.41", "4"),
        ],
    )
    out = tmp_path / "out"
    result = ingest_ftmo(ticks=str(ticks), output=str(out), source_timezone=TIMEZONE_CONTRACT)
    assert result["accepted"] == 2
    assert result["rejected"] == 1
    table = pq.read_table(next((out / "ticks").glob("*.parquet")))
    assert table.column("source_row").to_pylist() == [1, 3]
    assert str(table.column("bid_state").to_pylist()[1]) == "2000.10000"
    assert str(table.column("ask_state").to_pylist()[1]) == "2000.41000"


def test_abort_after_open_writer_cleans_staging(tmp_path: Path) -> None:
    rows = []
    start = datetime(2026, 1, 5, 1, 5, 0)
    for index in range(10001):
        stamp = start + timedelta(milliseconds=index)
        rows.append(
            _row(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.%f")[:-3], "2000.10", "2000.40", "6")
        )
    rows.append(_row("2026.01.05", "01:04:00.000", "2000.10", "2000.40", "6"))
    ticks = _write_ticks(tmp_path / "abort.csv", rows)
    out = tmp_path / "out"
    with pytest.raises(QuantdataError) as abort:
        ingest_ftmo(ticks=str(ticks), output=str(out), source_timezone=TIMEZONE_CONTRACT)
    assert reasons.TIMESTAMP_DISORDER in abort.value.reason_codes
    assert not out.exists()
    assert list(tmp_path.glob("out.staging-*")) == []


def test_oversized_decimal_after_row_group_cleans_staging(tmp_path: Path) -> None:
    rows = [_row("2026.01.05", "01:05:00.000", "2000.10", "2000.40", "6")]
    start = datetime(2026, 1, 5, 1, 5, 1)
    for index in range(10000):
        stamp = start + timedelta(milliseconds=index)
        rows.append(
            _row(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.%f")[:-3], "2000.10", "2000.40", "6")
        )
    rows.append(_row("2026.01.05", "02:00:00.000", "12345678.5", "2000.40", "6"))
    ticks = _write_ticks(tmp_path / "big.csv", rows)
    out = tmp_path / "out"
    result = ingest_ftmo(ticks=str(ticks), output=str(out), source_timezone=TIMEZONE_CONTRACT)
    assert result["rejected"] == 1
    assert result["accepted"] == 10001
    leftovers = list(tmp_path.glob("out.staging-*"))
    assert leftovers == []


def test_missing_pyarrow_fails_closed(tmp_path: Path, monkeypatch) -> None:
    ticks = _write_ticks(
        tmp_path / "ticks.csv",
        [_row("2026.01.05", "01:05:00.000", "2000.10", "2000.40", "6")],
    )
    import builtins
    import pyarrow

    real_import = builtins.__import__

    def _blocked(name, *args, **kwargs):
        if name == "pyarrow" or name.startswith("pyarrow."):
            raise ImportError("blocked")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _blocked)
    with pytest.raises(QuantdataError) as missing:
        ingest_ftmo(ticks=str(ticks), output=str(tmp_path / "missing"), source_timezone=TIMEZONE_CONTRACT)
    assert reasons.IMPORT_DEPENDENCY_MISSING in missing.value.reason_codes
    assert not (tmp_path / "missing").exists()

    monkeypatch.setattr(builtins, "__import__", real_import)
    monkeypatch.setattr(pyarrow, "__version__", "0.0.0")
    with pytest.raises(QuantdataError) as wrong:
        ingest_ftmo(ticks=str(ticks), output=str(tmp_path / "wrong"), source_timezone=TIMEZONE_CONTRACT)
    assert reasons.IMPORT_DEPENDENCY_MISSING in wrong.value.reason_codes
    assert not (tmp_path / "wrong").exists()


def test_repeat_dataset_id(tmp_path: Path) -> None:
    ticks = _write_ticks(
        tmp_path / "ticks.csv",
        [_row("2026.01.05", "01:05:00.000", "2000.10", "2000.40", "6")],
    )
    first = ingest_ftmo(ticks=str(ticks), output=str(tmp_path / "a"), source_timezone=TIMEZONE_CONTRACT)
    second = ingest_ftmo(ticks=str(ticks), output=str(tmp_path / "b"), source_timezone=TIMEZONE_CONTRACT)
    assert first["dataset_id"] == second["dataset_id"]
