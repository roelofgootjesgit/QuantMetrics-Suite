"""QD-PERF-001 differential fixtures. Synthetic ticks only; no real FTMO files."""

from __future__ import annotations

import hashlib
import json
import select
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from quantdata.bars.columnar import scan_bounds_vectorized
from quantdata.bars.duckdb_agg import aggregate_m1, classify_runtime_error, validate_canonical_ticks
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
    temp_directory = tmp_path / "duckdb-tmp"
    minutes = aggregate_m1(files, threads=4, temp_directory=temp_directory)
    assert minutes[0]["bid_open"] == minutes[0]["bid_low"]
    assert validate_canonical_ticks(files, threads=2, temp_directory=temp_directory) == 0


def _assert_w4_parity(tmp_path: Path, ticks: list[str], broker_rows: list[str]) -> None:
    dataset, manifest, broker = _write_dataset(tmp_path, ticks)
    broker.write_bytes((M1_HEADER + "".join(row + "\r\n" for row in broker_rows)).encode("utf-8"))
    w4_report, w4_code = _run(build_bars_w4, dataset, manifest, broker, tmp_path / "w4")
    report, code = _run(build_bars, dataset, manifest, broker, tmp_path / "duck")
    assert w4_code == code == 0
    assert report["dataset_id"] == w4_report["dataset_id"]
    assert _bar_hashes(tmp_path / "duck") == _bar_hashes(tmp_path / "w4")
    assert report["reconciliation"] == w4_report["reconciliation"]
    for path in sorted((tmp_path / "w4" / "bars").rglob("*.parquet")):
        rel = path.relative_to(tmp_path / "w4")
        left = pq.read_table(path)
        right = pq.read_table(tmp_path / "duck" / rel)
        assert left.schema == right.schema
        assert left.to_pylist() == right.to_pylist()


def test_w4_parity_gaps_resets_and_empty_minutes(tmp_path: Path) -> None:
    ticks = [_tick("2026.01.05", "03:00:00.000", "2000.10", "2000.20", "6")]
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
    broker = [_m1("2026.09.14", "08:46:00", "2000.10", "2000.40", "2000.00", "2000.20")]
    _assert_w4_parity(tmp_path, ticks, broker)


def test_w4_parity_missing_minute_gap(tmp_path: Path) -> None:
    ticks = []
    start = datetime(2026, 1, 5, 3, 0, 0)
    for index in range(61):
        if index == 10:
            continue
        stamp = start + timedelta(minutes=index)
        ticks.append(_tick(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.000"), "2000.10", "2000.20", "6"))
    _assert_w4_parity(tmp_path, ticks, _hour_broker())


def test_w4_parity_cross_utc_days(tmp_path: Path) -> None:
    ticks = []
    start = datetime(2026, 1, 6, 1, 0, 0)
    for index in range(62):
        stamp = start + timedelta(minutes=index)
        ticks.append(_tick(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.000"), "2000.10", "2000.20", "6"))
    broker = [_m1("2026.01.06", "01:00:00", "2000.10", "2000.10", "2000.10", "2000.10")]
    _assert_w4_parity(tmp_path, ticks, broker)
    days = sorted(path.name for path in (tmp_path / "duck" / "bars" / "1m").glob("*.parquet"))
    assert days == ["2026-01-05.parquet", "2026-01-06.parquet"]


def test_w4_parity_dst_adjacent_utc(tmp_path: Path) -> None:
    ticks = []
    start = datetime(2026, 3, 8, 11, 0, 0)
    for index in range(61):
        stamp = start + timedelta(minutes=index)
        ticks.append(_tick(stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S.000"), "2000.10", "2000.20", "6"))
    broker = [_m1("2026.03.08", "11:00:00", "2000.10", "2000.10", "2000.10", "2000.10")]
    _assert_w4_parity(tmp_path, ticks, broker)
    first = pq.read_table(tmp_path / "duck" / "bars" / "1m" / "2026-03-08.parquet").to_pylist()[0]
    assert first["ts_open_utc"].isoformat().startswith("2026-03-08T08:00:00")


def test_forced_duckdb_failures_are_classified(tmp_path: Path, monkeypatch) -> None:
    import duckdb

    dataset, manifest, broker = _write_dataset(tmp_path)

    def _raise(exc):
        def _inner(*args, **kwargs):
            raise exc

        return _inner

    from quantdata.bars import duckdb_agg as module

    cases = [
        (duckdb.OutOfMemoryException("forced memory"), "MEMORY_EXHAUSTED"),
        (duckdb.IOException("forced disk"), "DISK_IO_ERROR"),
        (duckdb.InterruptException("forced interrupt"), "RUN_INTERRUPTED"),
        (MemoryError("forced memoryerror"), "MEMORY_EXHAUSTED"),
        (OSError(28, "No space left on device"), "DISK_IO_ERROR"),
    ]
    for index, (exc, code) in enumerate(cases):
        monkeypatch.setattr(module, "aggregate_m1", _raise(exc))
        report, status = _run(build_bars, dataset, manifest, broker, tmp_path / f"fail-{index}")
        assert status == 2
        assert report["reason_codes"] == [code]
        assert report["reason_codes"] != ["INPUT_INTEGRITY"]
        assert not (tmp_path / f"fail-{index}").exists()


def test_interrupt_cause_is_run_interrupted_without_blanket_runtimeerror() -> None:
    interrupted = RuntimeError("Query interrupted")
    interrupted.__cause__ = KeyboardInterrupt()
    assert classify_runtime_error(interrupted) == "RUN_INTERRUPTED"
    assert classify_runtime_error(RuntimeError("Query interrupted")) == "ENGINE_ERROR"
    assert classify_runtime_error(RuntimeError("unrelated engine failure")) == "ENGINE_ERROR"
    nested = RuntimeError("wrapper")
    nested.__cause__ = interrupted
    assert classify_runtime_error(nested) == "RUN_INTERRUPTED"


def test_linux_sigint_during_duckdb_query_reports_run_interrupted(tmp_path: Path) -> None:
    if sys.platform != "linux":
        pytest.skip("real DuckDB SIGINT regression is specified for Linux")

    child = tmp_path / "duckdb_sigint_child.py"
    child.write_text(
        "\n".join(
            [
                "import json",
                "import sys",
                "from pathlib import Path",
                "from quantdata.bars.duckdb_agg import _connect, raise_classified",
                "from quantdata.bars.engine import BuildAbort",
                "",
                "con = _connect(1, Path(sys.argv[1]))",
                "try:",
                "    print('READY', flush=True)",
                "    try:",
                "        con.execute(",
                "            'SELECT sum(sin(CAST(i AS DOUBLE))) FROM range(100000000000) AS t(i)'",
                "        ).fetchall()",
                "        print(json.dumps({'reason': 'COMPLETED'}), flush=True)",
                "    except Exception as exc:",
                "        payload = {",
                "            'exc_type': type(exc).__name__,",
                "            'cause_type': None if exc.__cause__ is None else type(exc.__cause__).__name__,",
                "        }",
                "        try:",
                "            raise_classified(exc)",
                "        except BuildAbort as abort:",
                "            payload['reason'] = abort.code",
                "            print(json.dumps(payload), flush=True)",
                "finally:",
                "    con.close()",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    proc = subprocess.Popen(
        [sys.executable, str(child), str(tmp_path / "duckdb-tmp")],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 10
        ready = ""
        while time.monotonic() < deadline:
            if proc.stdout is None:
                break
            remaining = max(0.0, deadline - time.monotonic())
            readable, _, _ = select.select([proc.stdout], [], [], remaining)
            if not readable:
                break
            line = proc.stdout.readline()
            if line.strip() == "READY":
                ready = line
                break
            if proc.poll() is not None:
                break
        assert ready.strip() == "READY", proc.stderr.read() if proc.stderr is not None else "child exited before READY"
        time.sleep(0.4)
        assert proc.poll() is None, "DuckDB query finished before SIGINT"
        proc.send_signal(signal.SIGINT)
        stdout, stderr = proc.communicate(timeout=15)
    except Exception:
        proc.kill()
        proc.communicate()
        raise
    lines = [line for line in stdout.splitlines() if line.strip()]
    assert lines, stderr
    payload = json.loads(lines[-1])
    assert payload["reason"] == "RUN_INTERRUPTED", payload
    assert payload["exc_type"] == "RuntimeError", payload
    assert payload["cause_type"] == "KeyboardInterrupt", payload


def test_duckdb_memory_limit_and_temp_directory(tmp_path: Path) -> None:
    from quantdata.bars.duckdb_agg import DUCKDB_MEMORY_LIMIT, _connect

    temp_directory = tmp_path / "duckdb-tmp"
    con = _connect(1, temp_directory)
    try:
        memory = con.execute("SELECT current_setting('memory_limit')").fetchone()[0]
        temp = con.execute("SELECT current_setting('temp_directory')").fetchone()[0]
    finally:
        con.close()
    assert str(memory)
    assert "GiB" in str(memory) or "GB" in str(memory)
    assert Path(str(temp)).resolve() == temp_directory.resolve()
    assert DUCKDB_MEMORY_LIMIT == "2GB"
