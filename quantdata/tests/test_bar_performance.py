"""QD-PERF-001 differential fixtures. Synthetic ticks only; no real FTMO files."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from quantdata.bars.columnar import scan_bounds_vectorized
from quantdata.bars.duckdb_agg import aggregate_m1, validate_canonical_ticks
from quantdata.bars.engine import BuildAbort, _canonical_dataset_id, build_bars
from quantdata.bars.engine_w4 import _scan_bounds, build_bars_w4
from quantdata.ingest.contract import TICK_HEADER_LINE, TIMEZONE_CONTRACT
from quantdata.ingest.engine import ingest_ftmo
from quantdata.ingest.hashing import sha256_file
from quantdata.ingest.preflight import M1_HEADER_LINE
from quantdata.ingest.writer import arrow_schema

TICK_HEADER = TICK_HEADER_LINE + "\r\n"
M1_HEADER = M1_HEADER_LINE + "\r\n"


def _tick(date: str, time: str, bid: str, ask: str, flags: str) -> str:
    return "\t".join([date, time, bid, ask, "", "", flags])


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


def _write_dataset(tmp_path: Path, ticks: list[str] | None = None) -> tuple[Path, dict, Path]:
    csv_path = tmp_path / "ticks.csv"
    csv_path.write_bytes((TICK_HEADER + "".join(row + "\r\n" for row in (ticks or _hour_ticks()))).encode("utf-8"))
    dataset = tmp_path / "v1"
    ingest_ftmo(ticks=str(csv_path), output=str(dataset), source_timezone=TIMEZONE_CONTRACT)
    manifest = json.loads((dataset / "dataset_manifest.json").read_text(encoding="utf-8"))
    broker = tmp_path / "m1.csv"
    broker.write_bytes((M1_HEADER + "".join(row + "\r\n" for row in _hour_broker())).encode("utf-8"))
    return dataset, manifest, broker


def _run(engine, dataset: Path, manifest: dict, broker: Path, output: Path, **kwargs):
    return engine(
        ticks_dataset=str(dataset),
        expected_dataset_id=kwargs.get("expected_dataset_id", manifest["dataset_id"]),
        ticks_sha256=manifest["source_sha256"],
        broker_m1=str(broker),
        broker_m1_sha256=hashlib.sha256(broker.read_bytes()).hexdigest(),
        output=str(output),
        source_timezone=TIMEZONE_CONTRACT,
        batch_size=kwargs.get("batch_size", 8),
        **({} if engine is build_bars_w4 else {"threads": kwargs.get("threads", 1)}),
    )


def _bar_hashes(output: Path) -> dict[str, str]:
    hashes = {}
    for path in sorted(output.joinpath("bars").rglob("*.parquet")):
        hashes[path.relative_to(output).as_posix()] = sha256_file(path)
    return hashes


def _rehash_dataset(dataset: Path) -> dict:
    manifest_path = dataset / "dataset_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    tick_records = []
    for item in manifest["files"]:
        path = dataset / item["path"]
        item["bytes"] = path.stat().st_size
        item["sha256"] = sha256_file(path)
        if str(item["path"]).startswith("ticks/"):
            item["rows"] = pq.ParquetFile(path).metadata.num_rows
            tick_records.append({"path": item["path"], "sha256": item["sha256"]})
    manifest["dataset_id"] = _canonical_dataset_id(tick_records)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    lines = [f"{item['sha256']}  {item['path']}" for item in manifest["files"]]
    lines.append(f"{sha256_file(manifest_path)}  dataset_manifest.json")
    (dataset / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest


def _mutate_first_tick(dataset: Path, **changes) -> dict:
    path = next((dataset / "ticks").glob("*.parquet"))
    table = pq.read_table(path)
    arrays = []
    for field in arrow_schema():
        column = table[field.name]
        if field.name in changes:
            values = column.to_pylist()
            values[0] = changes[field.name]
            column = pa.array(values, type=field.type)
        arrays.append(column)
    pq.write_table(pa.Table.from_arrays(arrays, schema=arrow_schema()), path)
    return _rehash_dataset(dataset)


def test_duckdb_matches_w4_bar_hashes_across_batch_and_threads(tmp_path: Path) -> None:
    dataset, manifest, broker = _write_dataset(tmp_path)
    w4_out = tmp_path / "w4"
    w4_report, w4_code = _run(build_bars_w4, dataset, manifest, broker, w4_out, batch_size=8)
    assert w4_code == 0
    w4_hashes = _bar_hashes(w4_out)
    for batch_size in (3, 8, 64):
        for threads in (1, 2, 4):
            output = tmp_path / f"duck-{batch_size}-{threads}"
            report, code = _run(
                build_bars,
                dataset,
                manifest,
                broker,
                output,
                batch_size=batch_size,
                threads=threads,
            )
            assert code == 0
            assert report["dataset_id"] == w4_report["dataset_id"]
            assert _bar_hashes(output) == w4_hashes
            for name in ("1m", "5m", "15m", "1h"):
                left = pq.read_table(w4_out / "bars" / name / "2026-01-05.parquet")
                right = pq.read_table(output / "bars" / name / "2026-01-05.parquet")
                assert left.schema == right.schema
                assert left.to_pylist() == right.to_pylist()
            assert report["reconciliation"] == w4_report["reconciliation"]


def test_vectorized_bounds_match_w4_and_reject_nulls(tmp_path: Path) -> None:
    dataset, manifest, _broker = _write_dataset(tmp_path)
    files = sorted((dataset / "ticks").glob("*.parquet"))
    started = 0.0
    assert scan_bounds_vectorized(files, 3, started) == _scan_bounds(files, 3, started)
    mutated = _mutate_first_tick(dataset, ts_utc=None)
    files = sorted((dataset / "ticks").glob("*.parquet"))
    try:
        scan_bounds_vectorized(files, 8, started)
        raise AssertionError("null ts_utc must abort")
    except BuildAbort as exc:
        assert exc.code == "INPUT_INTEGRITY"
    mutated = _mutate_first_tick(dataset, source_row=None)
    files = sorted((dataset / "ticks").glob("*.parquet"))
    try:
        scan_bounds_vectorized(files, 8, started)
        raise AssertionError("null source_row must abort")
    except BuildAbort as exc:
        assert exc.code == "INPUT_INTEGRITY"
    assert mutated["dataset_id"]


def test_null_quote_state_and_order_regressions_abort(tmp_path: Path) -> None:
    dataset, manifest, broker = _write_dataset(tmp_path)
    mutated = _mutate_first_tick(dataset, quote_state_valid=None)
    report, code = _run(build_bars, dataset, mutated, broker, tmp_path / "null-valid")
    assert code == 2
    assert report["reason_codes"] == ["INPUT_INTEGRITY"]
    assert not (tmp_path / "null-valid").exists()

    (tmp_path / "order").mkdir()
    dataset, manifest, broker = _write_dataset(tmp_path / "order")
    path = next((dataset / "ticks").glob("*.parquet"))
    table = pq.read_table(path)
    rows = table.to_pylist()
    rows[0]["source_row"], rows[1]["source_row"] = rows[1]["source_row"], rows[0]["source_row"]
    pq.write_table(pa.Table.from_pylist(rows, schema=arrow_schema()), path)
    mutated = _rehash_dataset(dataset)
    report, code = _run(build_bars, dataset, mutated, broker, tmp_path / "order-out")
    assert code == 2
    assert report["reason_codes"] == ["INPUT_INTEGRITY"]

    (tmp_path / "utc").mkdir()
    dataset, manifest, broker = _write_dataset(tmp_path / "utc")
    path = next((dataset / "ticks").glob("*.parquet"))
    table = pq.read_table(path)
    rows = table.to_pylist()
    rows[1]["ts_utc"] = rows[0]["ts_utc"] - timedelta(seconds=1)
    pq.write_table(pa.Table.from_pylist(rows, schema=arrow_schema()), path)
    mutated = _rehash_dataset(dataset)
    report, code = _run(build_bars, dataset, mutated, broker, tmp_path / "utc-out")
    assert code == 2
    assert report["reason_codes"] == ["INPUT_INTEGRITY"]


def test_equal_timestamps_use_source_row_order(tmp_path: Path) -> None:
    ticks = [
        _tick("2026.01.05", "03:00:00.000", "2000.10", "2000.20", "6"),
        _tick("2026.01.05", "03:00:00.000", "2000.30", "2000.40", "6"),
    ]
    start = datetime(2026, 1, 5, 3, 1, 0)
    for index in range(60):
        stamp = start + timedelta(minutes=index)
        ticks.append(_tick(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.000"), "2000.50", "2000.60", "6"))
    dataset, manifest, broker = _write_dataset(tmp_path, ticks)
    w4_report, w4_code = _run(build_bars_w4, dataset, manifest, broker, tmp_path / "w4")
    report, code = _run(build_bars, dataset, manifest, broker, tmp_path / "duck", threads=4)
    assert w4_code == code == 0
    first = pq.read_table(tmp_path / "duck" / "bars" / "1m" / "2026-01-05.parquet").to_pylist()[0]
    assert str(first["bid_open"]) == "2000.10000"
    assert str(first["bid_close"]) == "2000.30000"
    assert report["dataset_id"] == w4_report["dataset_id"]
    files = sorted((dataset / "ticks").glob("*.parquet"))
    minutes = aggregate_m1(files, threads=4)
    assert minutes[0]["bid_open"] == minutes[0]["bid_low"]
    assert validate_canonical_ticks(files, threads=2) == 0
