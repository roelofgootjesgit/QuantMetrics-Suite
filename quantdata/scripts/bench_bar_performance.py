"""Synthetic QD-PERF-001 benchmark. Does not read real FTMO ticks."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

from quantdata.bars.columnar import scan_bounds_vectorized
from quantdata.bars.engine import build_bars
from quantdata.bars.engine_w4 import _scan_bounds, build_bars_w4
from quantdata.ingest.contract import TICK_HEADER_LINE, TIMEZONE_CONTRACT
from quantdata.ingest.engine import ingest_ftmo
from quantdata.ingest.preflight import M1_HEADER_LINE

ROWS = 20_000
BATCH_SIZE = 10_000
CAP_SECONDS = 120


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _environment() -> dict:
    ram = None
    if os.name == "nt":
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MEMORYSTATUSEX()
        status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        ram = int(status.ullTotalPhys)
    disk = os.statvfs("C:\\") if hasattr(os, "statvfs") else None
    free = None
    if os.name == "nt":
        import ctypes

        free_bytes = ctypes.c_ulonglong(0)
        ctypes.windll.kernel32.GetDiskFreeSpaceExW(ctypes.c_wchar_p("C:\\"), None, None, ctypes.byref(free_bytes))
        free = int(free_bytes.value)
    import duckdb
    import pyarrow

    return {
        "os": platform.platform(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "ram_bytes": ram,
        "c_free_bytes": free,
        "pyarrow": pyarrow.__version__,
        "duckdb": duckdb.__version__,
        "disk_statvfs": None if disk is None else disk.f_frsize * disk.f_bavail,
    }


def _synthetic(tmp: Path) -> tuple[Path, dict, Path]:
    start = datetime(2026, 1, 5, 3, 0, 0)
    rows = []
    for index in range(ROWS):
        stamp = start + timedelta(seconds=index)
        bid = f"{2000.10 + (index % 50) * 0.01:.2f}"
        ask = f"{2000.20 + (index % 50) * 0.01:.2f}"
        rows.append(
            "\t".join(
                [
                    stamp.strftime("%Y.%m.%d"),
                    stamp.strftime("%H:%M:%S.000"),
                    bid,
                    ask,
                    "",
                    "",
                    "6",
                ]
            )
        )
    ticks = tmp / "ticks.csv"
    ticks.write_bytes((TICK_HEADER_LINE + "\r\n" + "".join(row + "\r\n" for row in rows)).encode("utf-8"))
    dataset = tmp / "v1"
    ingest_ftmo(ticks=str(ticks), output=str(dataset), source_timezone=TIMEZONE_CONTRACT)
    manifest = json.loads((dataset / "dataset_manifest.json").read_text(encoding="utf-8"))
    broker_rows = []
    for index in range(60):
        stamp = start + timedelta(minutes=index)
        broker_rows.append("\t".join([stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S"), "2000.10", "2000.10", "2000.10", "2000.10", "1", "0", "12"]))
    broker = tmp / "m1.csv"
    broker.write_bytes((M1_HEADER_LINE + "\r\n" + "".join(row + "\r\n" for row in broker_rows)).encode("utf-8"))
    return dataset, manifest, broker


def _time_bounds(fn, files, started_label: str) -> dict:
    started = time.perf_counter()
    first, last, count = fn(files, BATCH_SIZE, started)
    elapsed = time.perf_counter() - started
    return {
        "label": started_label,
        "elapsed_s": round(elapsed, 3),
        "rows": count,
        "rows_per_s": round(count / elapsed, 1) if elapsed else None,
        "first": first.isoformat(),
        "last": last.isoformat(),
        "timeout": elapsed > CAP_SECONDS,
    }


def _time_build(engine, dataset, manifest, broker, output: Path, **kwargs) -> dict:
    started = time.perf_counter()
    report, code = engine(
        ticks_dataset=str(dataset),
        expected_dataset_id=manifest["dataset_id"],
        ticks_sha256=manifest["source_sha256"],
        broker_m1=str(broker),
        broker_m1_sha256=_sha256(broker),
        output=str(output),
        source_timezone=TIMEZONE_CONTRACT,
        batch_size=BATCH_SIZE,
        **kwargs,
    )
    elapsed = time.perf_counter() - started
    hashes = {}
    if code == 0:
        for path in sorted(output.joinpath("bars").rglob("*.parquet")):
            hashes[path.relative_to(output).as_posix()] = _sha256(path)
    return {
        "elapsed_s": round(elapsed, 3),
        "rows_per_s": round(ROWS / elapsed, 1) if elapsed else None,
        "code": code,
        "status": report.get("technical_status"),
        "dataset_id": report.get("dataset_id"),
        "peak_rss_bytes": report.get("peak_rss_bytes"),
        "timeout": elapsed > CAP_SECONDS,
        "bar_hashes": hashes,
    }


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="qdperf-bench-"))
    ingest_started = time.perf_counter()
    dataset, manifest, broker = _synthetic(tmp)
    ingest_s = time.perf_counter() - ingest_started
    files = sorted((dataset / "ticks").glob("*.parquet"))
    w4_bounds = _time_bounds(_scan_bounds, files, "w4_bounds")
    vector_bounds = _time_bounds(scan_bounds_vectorized, files, "vectorized_bounds")
    w4 = _time_build(build_bars_w4, dataset, manifest, broker, tmp / "w4")
    duck_runs = []
    for index in range(3):
        duck_runs.append(_time_build(build_bars, dataset, manifest, broker, tmp / f"duck-{index}", threads=1))
    duck_threads = _time_build(build_bars, dataset, manifest, broker, tmp / "duck-t4", threads=4)
    payload = {
        "environment": _environment(),
        "rows": ROWS,
        "batch_size": BATCH_SIZE,
        "ingest_s": round(ingest_s, 3),
        "tmpdir": str(tmp),
        "w4_bounds": w4_bounds,
        "vectorized_bounds": vector_bounds,
        "bounds_speedup": None
        if not w4_bounds["elapsed_s"]
        else round(w4_bounds["elapsed_s"] / vector_bounds["elapsed_s"], 2),
        "w4_e2e": w4,
        "duckdb_e2e_runs": duck_runs,
        "duckdb_e2e_threads4": duck_threads,
        "e2e_speedup_vs_w4": None
        if not duck_runs[0]["elapsed_s"]
        else round(w4["elapsed_s"] / duck_runs[0]["elapsed_s"], 2),
        "hash_parity": w4["bar_hashes"] == duck_runs[0]["bar_hashes"] and w4["dataset_id"] == duck_runs[0]["dataset_id"],
        "thread_hash_parity": duck_runs[0]["bar_hashes"] == duck_threads["bar_hashes"],
    }
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
