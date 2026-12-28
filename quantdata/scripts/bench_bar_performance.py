"""Synthetic QD-PERF-001 benchmark. Does not read real FTMO ticks."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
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

BATCH_SIZE = 10_000
CAP_SECONDS = 120
DEFAULT_SIZES = (100_000, 250_000)
REPEATS = 3


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _peak_rss() -> int | None:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
            wintypes.DWORD,
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        if psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return int(counters.PeakWorkingSetSize)
        return None
    import resource

    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(usage if sys.platform == "darwin" else usage * 1024)


def _environment() -> dict:
    ram = None
    free = None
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
        free_bytes = ctypes.c_ulonglong(0)
        ctypes.windll.kernel32.GetDiskFreeSpaceExW(ctypes.c_wchar_p("C:\\"), None, None, ctypes.byref(free_bytes))
        free = int(free_bytes.value)
    else:
        ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        stat = os.statvfs("/")
        free = int(stat.f_frsize * stat.f_bavail)
    import duckdb
    import pyarrow

    return {
        "os": platform.platform(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "ram_bytes": ram,
        "disk_free_bytes": free,
        "pyarrow": pyarrow.__version__,
        "duckdb": duckdb.__version__,
    }


def _synthetic(tmp: Path, rows: int) -> tuple[Path, dict, Path]:
    start = datetime(2026, 1, 5, 3, 0, 0)
    lines = []
    for index in range(rows):
        stamp = start + timedelta(seconds=index)
        bid = f"{2000.10 + (index % 50) * 0.01:.2f}"
        ask = f"{2000.20 + (index % 50) * 0.01:.2f}"
        lines.append(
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
    ticks.write_bytes((TICK_HEADER_LINE + "\r\n" + "".join(row + "\r\n" for row in lines)).encode("utf-8"))
    dataset = tmp / "v1"
    ingest_ftmo(ticks=str(ticks), output=str(dataset), source_timezone=TIMEZONE_CONTRACT)
    manifest = json.loads((dataset / "dataset_manifest.json").read_text(encoding="utf-8"))
    broker_rows = []
    for index in range(60):
        stamp = start + timedelta(minutes=index)
        broker_rows.append(
            "\t".join([stamp.strftime("%Y.%m.%d"), stamp.strftime("%H:%M:%S"), "2000.10", "2000.10", "2000.10", "2000.10", "1", "0", "12"])
        )
    broker = tmp / "m1.csv"
    broker.write_bytes((M1_HEADER_LINE + "\r\n" + "".join(row + "\r\n" for row in broker_rows)).encode("utf-8"))
    return dataset, manifest, broker


def _worker(args: argparse.Namespace) -> dict:
    tmp = Path(args.workdir)
    dataset = tmp / "v1"
    manifest = json.loads((dataset / "dataset_manifest.json").read_text(encoding="utf-8"))
    broker = tmp / "m1.csv"
    files = sorted((dataset / "ticks").glob("*.parquet"))
    payload: dict = {
        "rows": args.rows,
        "engine": args.engine,
        "phase": args.phase,
        "repeat": args.repeat,
        "timeout": False,
        "cap_seconds": CAP_SECONDS,
    }
    started = time.perf_counter()
    if args.phase == "bounds":
        fn = _scan_bounds if args.engine == "w4" else scan_bounds_vectorized
        first, last, count = fn(files, BATCH_SIZE, started)
        elapsed = time.perf_counter() - started
        payload.update(
            {
                "elapsed_s": round(elapsed, 3),
                "rows_per_s": round(count / elapsed, 1) if elapsed else None,
                "first": first.isoformat(),
                "last": last.isoformat(),
                "peak_rss_bytes": _peak_rss(),
                "code": 0,
                "status": "PASS",
            }
        )
        return payload
    engine = build_bars_w4 if args.engine == "w4" else build_bars
    output = tmp / f"{args.engine}-{args.phase}-{args.repeat}"
    kwargs = {} if args.engine == "w4" else {"threads": 1}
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
    payload.update(
        {
            "elapsed_s": round(elapsed, 3),
            "rows_per_s": round(args.rows / elapsed, 1) if elapsed else None,
            "code": code,
            "status": report.get("technical_status"),
            "dataset_id": report.get("dataset_id"),
            "peak_rss_bytes": report.get("peak_rss_bytes") or _peak_rss(),
            "bar_hashes": hashes,
            "reason_codes": report.get("reason_codes"),
        }
    )
    return payload


def _run_isolated(workdir: Path, rows: int, engine: str, phase: str, repeat: int) -> dict:
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--worker",
        "--workdir",
        str(workdir),
        "--rows",
        str(rows),
        "--engine",
        engine,
        "--phase",
        phase,
        "--repeat",
        str(repeat),
    ]
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=CAP_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return {
            "rows": rows,
            "engine": engine,
            "phase": phase,
            "repeat": repeat,
            "timeout": True,
            "status": "TIMEOUT",
            "elapsed_s": CAP_SECONDS,
            "cap_seconds": CAP_SECONDS,
            "peak_rss_bytes": None,
        }
    elapsed = time.perf_counter() - started
    if completed.returncode != 0:
        return {
            "rows": rows,
            "engine": engine,
            "phase": phase,
            "repeat": repeat,
            "timeout": False,
            "status": "WORKER_FAILED",
            "elapsed_s": round(elapsed, 3),
            "returncode": completed.returncode,
            "stderr": completed.stderr[-2000:],
        }
    payload = json.loads(completed.stdout)
    payload["timeout"] = bool(payload.get("elapsed_s", 0) > CAP_SECONDS)
    if payload["timeout"]:
        payload["status"] = "TIMEOUT"
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--workdir")
    parser.add_argument("--rows", type=int)
    parser.add_argument("--engine", choices=("w4", "duckdb"))
    parser.add_argument("--phase", choices=("bounds", "e2e"))
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--sizes", default="100000,250000")
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(_worker(args)))
        return

    sizes = tuple(int(item) for item in args.sizes.split(",") if item)
    results = {"environment": _environment(), "cap_seconds": CAP_SECONDS, "repeats": REPEATS, "sizes": {}}
    for rows in sizes:
        tmp = Path(tempfile.mkdtemp(prefix=f"qdperf-{rows}-"))
        ingest_started = time.perf_counter()
        _synthetic(tmp, rows)
        ingest_s = time.perf_counter() - ingest_started
        size_result = {"ingest_s": round(ingest_s, 3), "workdir": str(tmp), "runs": []}
        for engine in ("w4", "duckdb"):
            for phase in ("bounds", "e2e"):
                for repeat in range(1, REPEATS + 1):
                    size_result["runs"].append(_run_isolated(tmp, rows, engine, phase, repeat))
        duck_ok = [run for run in size_result["runs"] if run["engine"] == "duckdb" and run["phase"] == "e2e" and run.get("code") == 0]
        w4_ok = [run for run in size_result["runs"] if run["engine"] == "w4" and run["phase"] == "e2e" and run.get("code") == 0]
        size_result["timeouts"] = [run for run in size_result["runs"] if run.get("timeout")]
        size_result["hash_parity"] = bool(duck_ok and w4_ok and duck_ok[0].get("bar_hashes") == w4_ok[0].get("bar_hashes") and duck_ok[0].get("dataset_id") == w4_ok[0].get("dataset_id"))
        results["sizes"][str(rows)] = size_result
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
