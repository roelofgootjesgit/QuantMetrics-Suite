"""Offline W4 causal bar fixtures. Does not open owner Downloads or real v1 data."""

from __future__ import annotations

import hashlib
import json
import socket
from datetime import datetime, timedelta
from pathlib import Path

import pyarrow.parquet as pq

from quantdata.bars.engine import build_bars
from quantdata.cli import main
from quantdata.ingest.contract import TICK_HEADER_LINE, TIMEZONE_CONTRACT
from quantdata.ingest.engine import ingest_ftmo
from quantdata.ingest.preflight import M1_HEADER_LINE

TICK_HEADER = TICK_HEADER_LINE + "\r\n"
M1_HEADER = M1_HEADER_LINE + "\r\n"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tick(date: str, time: str, bid: str, ask: str, flags: str) -> str:
    return "\t".join([date, time, bid, ask, "", "", flags])


def _write_ticks(path: Path, rows: list[str]) -> Path:
    path.write_bytes((TICK_HEADER + "".join(row + "\r\n" for row in rows)).encode("utf-8"))
    return path


def _write_m1(path: Path, rows: list[str]) -> Path:
    path.write_bytes((M1_HEADER + "".join(row + "\r\n" for row in rows)).encode("utf-8"))
    return path


def _m1(date: str, time: str, open_: str, high: str, low: str, close: str, tickvol: str = "1") -> str:
    return "\t".join([date, time, open_, high, low, close, tickvol, "0", "12"])


def _hour_ticks() -> list[str]:
    rows = []
    start = datetime(2026, 1, 5, 3, 0, 0)
    for index in range(61):
        stamp = start + timedelta(minutes=index)
        bid = f"{2000.10 + index * 0.01:.2f}"
        ask = f"{2000.20 + index * 0.01:.2f}"
        rows.append(_tick(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.000"), bid, ask, "6"))
        if index == 0:
            rows.append(_tick(stamp.strftime("%Y.%m.%d"), "03:00:00.000", "", "2000.21", "4"))
    return rows


def _hour_broker() -> list[str]:
    rows = []
    start = datetime(2026, 1, 5, 3, 0, 0)
    for index in range(60):
        stamp = start + timedelta(minutes=index)
        bid = f"{2000.10 + index * 0.01:.2f}"
        rows.append(_m1(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S"), bid, bid, bid, bid, "2" if index == 0 else "1"))
    return rows


def _dataset(tmp_path: Path, ticks: list[str] | None = None) -> tuple[Path, dict]:
    csv_path = _write_ticks(tmp_path / "ticks.csv", ticks if ticks is not None else _hour_ticks())
    out = tmp_path / "v1"
    ingest_ftmo(ticks=str(csv_path), output=str(out), source_timezone=TIMEZONE_CONTRACT)
    manifest = json.loads((out / "dataset_manifest.json").read_text(encoding="utf-8"))
    return out, manifest


def _run(dataset: Path, manifest: dict, broker: Path, output: Path, **kwargs):
    return build_bars(
        ticks_dataset=str(dataset),
        expected_dataset_id=kwargs.get("expected_dataset_id", manifest["dataset_id"]),
        ticks_sha256=kwargs.get("ticks_sha256", manifest["source_sha256"]),
        broker_m1=str(broker),
        broker_m1_sha256=kwargs.get("broker_m1_sha256", _sha256(broker)),
        output=str(output),
        source_timezone=kwargs.get("source_timezone", TIMEZONE_CONTRACT),
        batch_size=kwargs.get("batch_size", 8),
    )


def test_build_bars_hour_fixture_reconciles_and_compares(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    output = tmp_path / "bars-v1"
    report, code = _run(dataset, manifest, broker, output)
    assert code == 0
    assert report["ok"] is True
    assert report["technical_status"] == "PASS"
    assert report["comparison_status"] == "OVERLAP_REPORTED"
    assert report["research_eligible"] is False
    assert report["comparison"]["basis"] == "BASIS_UNCONFIRMED"
    assert report["comparison"]["spread_units"] == "SPREAD_UNIT_UNCONFIRMED"
    assert report["comparison"]["overlap_windows"] == 60
    assert report["comparison"]["candidates"]["bid"]["ohlc_exact"] == 60
    m1 = pq.read_table(output / "bars" / "1m" / "2026-01-05.parquet")
    assert m1.num_rows == 60
    first = m1.slice(0, 1).to_pylist()[0]
    assert first["tick_count"] == 2
    assert first["bid_open"] == first["bid_close"]
    assert str(first["mid_open"]) == "2000.150000"
    assert str(first["mid_close"]) == "2000.155000"
    h1 = pq.read_table(output / "bars" / "1h" / "2026-01-05.parquet")
    assert h1.num_rows == 1
    hour = h1.to_pylist()[0]
    assert hour["observed_m1_count"] == 60
    assert hour["tick_count"] == 61
    for name in ("1m", "5m", "15m", "1h"):
        recon = report["reconciliation"][name]
        assert recon["emitted_tick_count"] + recon["zero_valid_omitted_rows"] + recon["edge_rows"] == report["source_rows"]
    sums = (output / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    for line in sums:
        digest, rel = line.split("  ", 1)
        assert _sha256(output / rel) == digest
    assert (dataset / "dataset_manifest.json").exists()


def test_boundary_equal_timestamps_and_half_tick(tmp_path: Path) -> None:
    ticks = [
        _tick("2026.01.05", "03:00:00.000", "2000.10", "2000.11", "6"),
        _tick("2026.01.05", "03:00:59.999", "2000.12", "2000.13", "6"),
        _tick("2026.01.05", "03:01:00.000", "2000.14", "2000.15", "6"),
        _tick("2026.01.05", "03:02:00.000", "2000.16", "2000.17", "6"),
    ]
    # Need later ticks so M5/M15/H1 can emit: extend through 04:00 source / 02:00 UTC.
    start = datetime(2026, 1, 5, 3, 3, 0)
    for index in range(58):
        stamp = start + timedelta(minutes=index)
        ticks.append(_tick(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.000"), "2000.20", "2000.30", "6"))
    dataset, manifest = _dataset(tmp_path, ticks)
    broker = _write_m1(tmp_path / "m1.csv", [_m1("2026.01.05", "03:00:00", "2000.10", "2000.12", "2000.10", "2000.12", "2")])
    report, code = _run(dataset, manifest, broker, tmp_path / "out")
    assert code == 0
    table = pq.read_table(tmp_path / "out" / "bars" / "1m" / "2026-01-05.parquet")
    rows = table.to_pylist()
    first = rows[0]
    assert first["ts_open_utc"].isoformat().startswith("2026-01-05T01:00:00")
    assert first["tick_count"] == 2
    assert str(first["bid_open"]) == "2000.10000"
    assert str(first["bid_close"]) == "2000.12000"
    assert str(first["mid_open"]) == "2000.105000"
    second = rows[1]
    assert second["tick_count"] == 1
    assert str(second["bid_open"]) == "2000.14000"


def test_zero_valid_minute_counts_in_higher_bar(tmp_path: Path) -> None:
    ticks = [_tick("2026.01.05", "03:00:00.000", "2000.10", "2000.20", "6")]
    # After a >900s gap, three ASK-only rows leave the minute zero-valid.
    ticks.extend(
        [
            _tick("2026.01.05", "03:20:00.000", "", "2000.21", "4"),
            _tick("2026.01.05", "03:20:10.000", "", "2000.22", "4"),
            _tick("2026.01.05", "03:20:20.000", "", "2000.23", "4"),
            _tick("2026.01.05", "03:21:00.000", "2000.11", "2000.24", "6"),
        ]
    )
    start = datetime(2026, 1, 5, 3, 22, 0)
    for index in range(39):
        stamp = start + timedelta(minutes=index)
        ticks.append(_tick(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.000"), "2000.30", "2000.40", "6"))
    ticks.append(_tick("2026.01.05", "04:00:00.000", "2000.30", "2000.40", "6"))
    dataset, manifest = _dataset(tmp_path, ticks)
    broker = _write_m1(tmp_path / "m1.csv", [_m1("2026.09.14", "08:46:00", "2000.10", "2000.40", "2000.00", "2000.20")])
    report, code = _run(dataset, manifest, broker, tmp_path / "out")
    assert code == 0
    assert report["comparison_status"] == "OVERLAP_NONE"
    assert report["comparison"]["overlap_windows"] == 0
    assert report["comparison"]["candidates"]["bid"]["ohlc_match_rate"] is None
    m5 = pq.read_table(tmp_path / "out" / "bars" / "5m" / "2026-01-05.parquet").to_pylist()
    target = [row for row in m5 if row["ts_open_utc"].strftime("%H:%M") == "01:20"][0]
    assert target["tick_count"] == 7
    assert target["zero_valid_m1_tick_count"] == 3
    assert target["observed_m1_count"] == 4
    m1_opens = [
        row["ts_open_utc"].strftime("%H:%M")
        for row in pq.read_table(tmp_path / "out" / "bars" / "1m" / "2026-01-05.parquet").to_pylist()
    ]
    assert "01:20" not in m1_opens
    assert "01:21" in m1_opens
    assert report["reconciliation"]["1m"]["zero_valid_omitted_windows"] == 1
    assert report["reconciliation"]["1m"]["missing_windows"] == 19
    quality = json.loads((tmp_path / "out" / "quality_report.json").read_text(encoding="utf-8"))
    assert quality["gap_reset_count"] >= 1
    assert quality["reconciliation"]["1m"]["zero_valid_omitted_windows"] == 1


def test_identity_pins_and_output_guards(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    report, code = _run(dataset, manifest, broker, tmp_path / "bad-id", expected_dataset_id="ab" * 32)
    assert code == 2
    assert report["technical_status"] == "ABORT"
    assert report["reason_codes"] == ["INPUT_INTEGRITY"]
    assert not (tmp_path / "bad-id").exists()

    report, code = _run(dataset, manifest, broker, tmp_path / "bad-sha", ticks_sha256="cd" * 32)
    assert code == 2
    assert not (tmp_path / "bad-sha").exists()

    existing = tmp_path / "exists"
    existing.mkdir()
    report, code = _run(dataset, manifest, broker, existing)
    assert code == 2
    assert report["reason_codes"] == ["OUTPUT_EXISTS"]

    inside = dataset / "nested-out"
    report, code = _run(dataset, manifest, broker, inside)
    assert code == 2
    assert report["reason_codes"] == ["OUTPUT_INSIDE_INPUT"]
    assert not inside.exists()


def test_broker_invalid_and_hash_mismatch_abort(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(
        tmp_path / "m1.csv",
        [
            _m1("2026.01.05", "03:01:00", "2000.10", "2000.40", "2000.00", "2000.20"),
            _m1("2026.01.05", "03:00:00", "2000.10", "2000.40", "2000.00", "2000.20"),
        ],
    )
    report, code = _run(dataset, manifest, broker, tmp_path / "out")
    assert code == 2
    assert report["reason_codes"] == ["BROKER_M1_INVALID"]
    assert not (tmp_path / "out").exists()

    broker = _write_m1(tmp_path / "ok.csv", _hour_broker())
    report, code = _run(dataset, manifest, broker, tmp_path / "out2", broker_m1_sha256="11" * 32)
    assert code == 2
    assert report["reason_codes"] == ["BROKER_M1_INVALID"]


def test_no_bars_and_batch_invariance(tmp_path: Path) -> None:
    short = [
        _tick("2026.01.05", "03:00:00.000", "2000.10", "2000.20", "6"),
        _tick("2026.01.05", "03:00:10.000", "2000.11", "2000.21", "6"),
    ]
    dataset, manifest = _dataset(tmp_path, short)
    broker = _write_m1(tmp_path / "m1.csv", [_m1("2026.01.05", "03:00:00", "2000.10", "2000.20", "2000.10", "2000.20")])
    report, code = _run(dataset, manifest, broker, tmp_path / "short-out")
    assert code == 2
    assert report["reason_codes"][0] == "NO_BARS"
    assert report["affected_timeframe"] == "1m"
    assert "NO_BARS_1m" in report["reason_codes"]
    assert not (tmp_path / "short-out").exists()

    full = tmp_path / "full"
    full.mkdir()
    dataset, manifest = _dataset(full)
    broker = _write_m1(full / "m1.csv", _hour_broker())
    left, left_code = _run(dataset, manifest, broker, tmp_path / "a", batch_size=3)
    right, right_code = _run(dataset, manifest, broker, tmp_path / "b", batch_size=64)
    assert left_code == right_code == 0
    assert left["dataset_id"] == right["dataset_id"]
    for name in ("1m", "5m", "15m", "1h"):
        left_files = sorted((tmp_path / "a" / "bars" / name).glob("*.parquet"))
        right_files = sorted((tmp_path / "b" / "bars" / name).glob("*.parquet"))
        assert [path.name for path in left_files] == [path.name for path in right_files]
        for left_path, right_path in zip(left_files, right_files):
            assert _sha256(left_path) == _sha256(right_path)


def test_cli_progress_no_network_or_source_writes(tmp_path: Path, capsys, monkeypatch) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    before = {
        path.relative_to(tmp_path).as_posix(): path.read_bytes()
        for path in tmp_path.rglob("*")
        if path.is_file()
    }

    def _blocked_socket(*args, **kwargs):
        raise AssertionError("network invoked")

    monkeypatch.setattr(socket, "socket", _blocked_socket)
    code = main(
        [
            "build-bars",
            "--ticks-dataset",
            str(dataset),
            "--expected-dataset-id",
            manifest["dataset_id"],
            "--ticks-sha256",
            manifest["source_sha256"],
            "--broker-m1",
            str(broker),
            "--broker-m1-sha256",
            _sha256(broker),
            "--output",
            str(tmp_path / "cli-out"),
            "--source-timezone",
            TIMEZONE_CONTRACT,
        ]
    )
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    after_inputs = {
        path.relative_to(tmp_path).as_posix(): path.read_bytes()
        for path in tmp_path.rglob("*")
        if path.is_file() and "cli-out" not in path.parts
    }
    assert code == 0
    assert payload["technical_status"] == "PASS"
    assert after_inputs == before
    assert str(dataset) not in captured.err
    assert "rows=" in captured.err

    code = main(["build-bars", "--ticks-dataset", str(dataset)])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert code == 2
    assert payload["reason_codes"] == ["CLI_INVALID"]


def test_cross_utc_date_partitions_and_interruption(tmp_path: Path, monkeypatch) -> None:
    ticks = []
    start = datetime(2026, 1, 6, 1, 0, 0)
    for index in range(62):
        stamp = start + timedelta(minutes=index)
        ticks.append(_tick(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.000"), "2000.10", "2000.20", "6"))
    dataset, manifest = _dataset(tmp_path, ticks)
    broker = _write_m1(
        tmp_path / "m1.csv",
        [_m1("2026.01.06", "01:00:00", "2000.10", "2000.10", "2000.10", "2000.10")],
    )
    report, code = _run(dataset, manifest, broker, tmp_path / "cross")
    assert code == 0
    days = sorted(path.name for path in (tmp_path / "cross" / "bars" / "1m").glob("*.parquet"))
    assert days == ["2026-01-05.parquet", "2026-01-06.parquet"]

    from quantdata.bars import engine as module

    real = module._iter_ticks
    calls = {"n": 0}

    def _interrupt(paths, batch_size):
        for row in real(paths, batch_size):
            calls["n"] += 1
            if calls["n"] > 70:
                raise KeyboardInterrupt
            yield row

    monkeypatch.setattr(module, "_iter_ticks", _interrupt)
    report, code = _run(dataset, manifest, broker, tmp_path / "interrupted")
    assert code == 2
    assert report["reason_codes"] == ["RUN_INTERRUPTED"]
    assert not (tmp_path / "interrupted").exists()
    assert list(tmp_path.glob("interrupted.staging-*")) == []


def test_dst_broker_alignment(tmp_path: Path) -> None:
    ticks = []
    # 2026-03-08 11:00 source = 08:00 UTC after March transition.
    start = datetime(2026, 3, 8, 11, 0, 0)
    for index in range(61):
        stamp = start + timedelta(minutes=index)
        ticks.append(_tick(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.000"), "2000.10", "2000.20", "6"))
    dataset, manifest = _dataset(tmp_path, ticks)
    broker = _write_m1(
        tmp_path / "m1.csv",
        [_m1("2026.03.08", "11:00:00", "2000.10", "2000.10", "2000.10", "2000.10")],
    )
    report, code = _run(dataset, manifest, broker, tmp_path / "out")
    assert code == 0
    first = pq.read_table(tmp_path / "out" / "bars" / "1m" / "2026-03-08.parquet").to_pylist()[0]
    assert first["ts_open_utc"].isoformat().startswith("2026-03-08T08:00:00")
    assert report["comparison"]["overlap_windows"] == 1


def test_foreign_staging_directory_is_preserved(tmp_path: Path) -> None:
    import os

    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    output = tmp_path / "bars-v1"
    staging = tmp_path / f"bars-v1.staging-{os.getpid()}"
    staging.mkdir()
    keep = staging / "keep.txt"
    keep.write_text("keep", encoding="utf-8")
    report, code = _run(dataset, manifest, broker, output)
    assert code == 2
    assert report["reason_codes"] == ["OUTPUT_EXISTS"]
    assert keep.read_text(encoding="utf-8") == "keep"
    assert not output.exists()


def test_malformed_tickvol_sums_and_missing_manifest_checksum(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = tmp_path / "bad-tickvol.csv"
    broker.write_bytes(
        (M1_HEADER + "2026.01.05\t03:00:00\t2000.10\t2000.20\t2000.10\t2000.20\tabc\t0\t12\r\n").encode("utf-8")
    )
    report, code = _run(dataset, manifest, broker, tmp_path / "tickvol-out")
    assert code == 2
    assert report["reason_codes"] == ["BROKER_M1_INVALID"]
    assert not (tmp_path / "tickvol-out").exists()

    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    sums = dataset / "SHA256SUMS"
    original = sums.read_text(encoding="utf-8")
    sums.write_text("not-a-checksum\n", encoding="utf-8")
    report, code = _run(dataset, manifest, broker, tmp_path / "sums-out")
    assert code == 2
    assert report["reason_codes"] == ["INPUT_INTEGRITY"]
    assert not (tmp_path / "sums-out").exists()
    sums.write_text(original, encoding="utf-8")

    lines = [line for line in original.splitlines() if not line.endswith("dataset_manifest.json")]
    sums.write_text("\n".join(lines) + "\n", encoding="utf-8")
    report, code = _run(dataset, manifest, broker, tmp_path / "manifest-out")
    assert code == 2
    assert report["reason_codes"] == ["INPUT_INTEGRITY"]
    assert not (tmp_path / "manifest-out").exists()


def test_hand_calculated_higher_ohlc_edges_spread_and_footer_counts(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    output = tmp_path / "bars-v1"
    report, code = _run(dataset, manifest, broker, output)
    assert code == 0
    hour = pq.read_table(output / "bars" / "1h" / "2026-01-05.parquet").to_pylist()[0]
    assert str(hour["bid_open"]) == "2000.10000"
    assert str(hour["bid_high"]) == "2000.69000"
    assert str(hour["bid_low"]) == "2000.10000"
    assert str(hour["bid_close"]) == "2000.69000"
    assert str(hour["ask_open"]) == "2000.20000"
    assert str(hour["ask_high"]) == "2000.79000"
    assert str(hour["ask_close"]) == "2000.79000"
    m5 = pq.read_table(output / "bars" / "5m" / "2026-01-05.parquet").to_pylist()[0]
    assert str(m5["bid_open"]) == "2000.10000"
    assert str(m5["bid_high"]) == "2000.14000"
    assert str(m5["bid_low"]) == "2000.10000"
    assert str(m5["bid_close"]) == "2000.14000"
    assert str(m5["ask_open"]) == "2000.20000"
    assert str(m5["ask_high"]) == "2000.24000"
    assert str(m5["ask_close"]) == "2000.24000"
    assert report["reconciliation"]["1m"]["edge_rows"] == 1
    assert report["reconciliation"]["1m"]["edge_windows"] == 1
    assert report["reconciliation"]["1m"]["missing_windows"] == 0
    quality = json.loads((output / "quality_report.json").read_text(encoding="utf-8"))
    assert quality["derived_coverage"]["1h"]["first_emitted_open_utc"].startswith("2026-01-05T01:00:00")
    comparison = report["comparison"]
    assert comparison["broker_spread_raw"]["min"] == 12
    assert comparison["broker_spread_raw"]["max"] == 12
    assert str(comparison["candidate_close_spread"]["min"]) == "0.10000"
    assert str(comparison["candidate_close_spread"]["max"]) == "0.11000"
    assert comparison["spread_units"] == "SPREAD_UNIT_UNCONFIRMED"
    manifest_out = json.loads((output / "dataset_manifest.json").read_text(encoding="utf-8"))
    for item in manifest_out["files"]:
        if str(item["path"]).startswith("bars/"):
            footer = pq.ParquetFile(output / item["path"]).metadata.num_rows
            assert footer == item["rows"]


def test_low_match_rate_still_passes_and_gap_spread_fixture(tmp_path: Path) -> None:
    ticks = []
    start = datetime(2026, 1, 5, 3, 0, 0)
    for index in range(61):
        if index == 10:
            continue
        stamp = start + timedelta(minutes=index)
        ticks.append(_tick(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.000"), "2000.10", "2000.20", "6"))
    dataset, manifest = _dataset(tmp_path, ticks)
    broker_rows = []
    for index in range(60):
        stamp = start + timedelta(minutes=index)
        broker_rows.append(
            _m1(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S"), "1999.00", "1999.10", "1998.90", "1999.05")
        )
    broker = _write_m1(tmp_path / "m1.csv", broker_rows)
    output = tmp_path / "low-match"
    report, code = _run(dataset, manifest, broker, output)
    assert code == 0
    assert report["technical_status"] == "PASS"
    assert report["comparison_status"] == "OVERLAP_REPORTED"
    overlap = report["comparison"]["overlap_windows"]
    assert overlap == 59
    assert report["comparison"]["candidates"]["bid"]["ohlc_match_rate"] == 0
    assert report["comparison"]["candidates"]["bid"]["ohlc_mismatch"] == overlap
    assert str(report["comparison"]["candidates"]["bid"]["abs_diff_max"]) == "4.35000"
    assert str(report["comparison"]["candidates"]["bid"]["abs_diff_sum"]) == "256.65000"
    assert report["comparison"]["discrepancy_classes"]["ohlc_mismatch"]["bid"] == overlap
    assert report["comparison"]["missing_broker_m1"] == 1
    assert report["reconciliation"]["1m"]["missing_windows"] == 1
    assert output.exists()
    quality = json.loads((output / "quality_report.json").read_text(encoding="utf-8"))
    assert quality["reconciliation"]["1m"]["missing_windows"] == 1
    assert quality["gap_reset_count"] == 0
    assert any("abs_diff_max is the maximum" in note for note in report["comparison"]["notes"])


def _assert_integrity_abort(dataset: Path, manifest: dict, broker: Path, output: Path, preserved: list[Path]) -> dict:
    before = {path: path.read_bytes() for path in preserved if path.is_file()}
    report, code = _run(dataset, manifest, broker, output)
    assert code == 2
    assert report["reason_codes"] == ["INPUT_INTEGRITY"]
    assert report["technical_status"] == "ABORT"
    assert not output.exists()
    for path, payload in before.items():
        assert path.exists()
        assert path.read_bytes() == payload
    return report


def test_non_utf8_sha256sums_aborts_input_integrity(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    keep = tmp_path / "keep.txt"
    keep.write_text("keep", encoding="utf-8")
    (dataset / "SHA256SUMS").write_bytes(b"\xff\x80\xfe not-utf8\n")
    _assert_integrity_abort(
        dataset,
        manifest,
        broker,
        tmp_path / "non-utf8-sums",
        [keep, dataset / "dataset_manifest.json", dataset / "SHA256SUMS"],
    )


def test_utf16_sha256sums_aborts_input_integrity(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    keep = tmp_path / "keep.txt"
    keep.write_text("keep", encoding="utf-8")
    original = (dataset / "SHA256SUMS").read_text(encoding="utf-8")
    (dataset / "SHA256SUMS").write_bytes(original.encode("utf-16"))
    _assert_integrity_abort(
        dataset,
        manifest,
        broker,
        tmp_path / "utf16-sums",
        [keep, dataset / "dataset_manifest.json", dataset / "SHA256SUMS"],
    )


def test_non_utf8_manifest_aborts_input_integrity(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    keep = tmp_path / "keep.txt"
    keep.write_text("keep", encoding="utf-8")
    (dataset / "dataset_manifest.json").write_bytes(b"\xff\xfe\x00\x80manifest")
    _assert_integrity_abort(
        dataset,
        manifest,
        broker,
        tmp_path / "non-utf8-manifest",
        [keep, dataset / "dataset_manifest.json", dataset / "SHA256SUMS"],
    )


def test_manifest_json_list_root_aborts_input_integrity(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    keep = tmp_path / "keep.txt"
    keep.write_text("keep", encoding="utf-8")
    (dataset / "dataset_manifest.json").write_text("[]\n", encoding="utf-8")
    _assert_integrity_abort(
        dataset,
        manifest,
        broker,
        tmp_path / "list-manifest",
        [keep, dataset / "dataset_manifest.json", dataset / "SHA256SUMS"],
    )


def test_manifest_rejected_non_int_aborts_input_integrity(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    keep = tmp_path / "keep.txt"
    keep.write_text("keep", encoding="utf-8")
    payload = json.loads((dataset / "dataset_manifest.json").read_text(encoding="utf-8"))
    payload["rejected"] = "x"
    (dataset / "dataset_manifest.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    _assert_integrity_abort(
        dataset,
        manifest,
        broker,
        tmp_path / "rejected-x",
        [keep, dataset / "dataset_manifest.json", dataset / "SHA256SUMS"],
    )


def test_manifest_accepted_null_aborts_input_integrity(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    keep = tmp_path / "keep.txt"
    keep.write_text("keep", encoding="utf-8")
    payload = json.loads((dataset / "dataset_manifest.json").read_text(encoding="utf-8"))
    payload["accepted"] = None
    (dataset / "dataset_manifest.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    _assert_integrity_abort(
        dataset,
        manifest,
        broker,
        tmp_path / "accepted-null",
        [keep, dataset / "dataset_manifest.json", dataset / "SHA256SUMS"],
    )


def test_invalid_or_too_long_sha256sums_path_aborts_input_integrity(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    keep = tmp_path / "keep.txt"
    keep.write_text("keep", encoding="utf-8")
    original = (dataset / "SHA256SUMS").read_text(encoding="utf-8")
    digest = "ab" * 32
    (dataset / "SHA256SUMS").write_text(original + f"{digest}  ../keep.txt\n", encoding="utf-8")
    _assert_integrity_abort(
        dataset,
        manifest,
        broker,
        tmp_path / "escape-path",
        [keep, dataset / "dataset_manifest.json", dataset / "SHA256SUMS"],
    )
    long_rel = "ticks/" + ("a" * 300) + ".parquet"
    (dataset / "SHA256SUMS").write_text(original + f"{digest}  {long_rel}\n", encoding="utf-8")
    _assert_integrity_abort(
        dataset,
        manifest,
        broker,
        tmp_path / "long-path",
        [keep, dataset / "dataset_manifest.json", dataset / "SHA256SUMS"],
    )


def test_hand_calculated_m15_ohlc(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    output = tmp_path / "m15-out"
    report, code = _run(dataset, manifest, broker, output)
    assert code == 0
    rows = pq.read_table(output / "bars" / "15m" / "2026-01-05.parquet").to_pylist()
    first = rows[0]
    # UTC 01:00-01:15 covers emitted M1 minutes 0-14: bid 2000.10..2000.24, ask 2000.20..2000.34.
    assert first["ts_open_utc"].isoformat().startswith("2026-01-05T01:00:00")
    assert str(first["bid_open"]) == "2000.10000"
    assert str(first["bid_high"]) == "2000.24000"
    assert str(first["bid_low"]) == "2000.10000"
    assert str(first["bid_close"]) == "2000.24000"
    assert str(first["ask_open"]) == "2000.20000"
    assert str(first["ask_high"]) == "2000.34000"
    assert str(first["ask_low"]) == "2000.20000"
    assert str(first["ask_close"]) == "2000.34000"
    assert first["observed_m1_count"] == 15
    assert report["reconciliation"]["15m"]["emitted_bars"] == 4


def test_manifest_5000_digit_integer_aborts_input_integrity(tmp_path: Path) -> None:
    dataset, manifest = _dataset(tmp_path)
    broker = _write_m1(tmp_path / "m1.csv", _hour_broker())
    keep = tmp_path / "keep.txt"
    keep.write_text("keep", encoding="utf-8")
    huge = "1" + ("0" * 4999)
    (dataset / "dataset_manifest.json").write_text(
        '{"accepted": ' + huge + "}\n",
        encoding="utf-8",
    )
    _assert_integrity_abort(
        dataset,
        manifest,
        broker,
        tmp_path / "huge-int-manifest",
        [keep, dataset / "dataset_manifest.json", dataset / "SHA256SUMS"],
    )
