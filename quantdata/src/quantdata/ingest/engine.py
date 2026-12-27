"""Streaming FTMO tick importer. Fixture-safe; no pandas; no full-file load."""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from quantdata.errors import QuantdataError
from quantdata.ingest import reasons
from quantdata.ingest.contract import (
    DEFAULT_BLOCK_SIZE,
    MAX_BLOCK_SIZE,
    MIN_BLOCK_SIZE,
    PYARROW_PIN,
    SOURCE_ID,
    TICK_HEADER,
    TICK_HEADER_LINE,
    TIMEZONE_CONTRACT,
)
from quantdata.ingest.hashing import sha256_bytes, sha256_file
from quantdata.ingest.rows import Counters, QuoteState, classify_row
from quantdata.ingest.writer import DailyTickWriter


def _require_pyarrow() -> str:
    try:
        import pyarrow
    except ImportError as exc:
        raise QuantdataError(reasons.IMPORT_DEPENDENCY_MISSING, message="pyarrow is required") from exc
    if pyarrow.__version__ != PYARROW_PIN:
        raise QuantdataError(
            reasons.IMPORT_DEPENDENCY_MISSING,
            message=f"pyarrow {PYARROW_PIN} required",
        )
    return pyarrow.__version__


def _peak_rss_bytes() -> int | None:
    if sys.platform == "win32":
        try:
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
            handle = kernel32.GetCurrentProcess()
            if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return int(counters.PeakWorkingSetSize)
        except Exception:
            return None
        return None
    try:
        import resource

        usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(usage * 1024)
    except Exception:
        return None


def _canonical_dataset_id(file_records: list[dict[str, Any]]) -> str:
    payload = [
        {"path": item["path"], "sha256": item["sha256"]}
        for item in sorted(file_records, key=lambda row: row["path"])
    ]
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return sha256_bytes(encoded)


def ingest_ftmo(
    *,
    ticks: str,
    output: str,
    source_timezone: str,
    bars: str | None = None,
    block_size_bytes: int = DEFAULT_BLOCK_SIZE,
) -> dict[str, Any]:
    started = time.perf_counter()
    if bars:
        raise QuantdataError(reasons.BARS_NOT_IN_SLICE, message="bars are not in the W2 slice")
    if source_timezone != TIMEZONE_CONTRACT:
        raise QuantdataError(reasons.TIMEZONE_CONTRACT_DENIED, message="source timezone contract denied")
    if block_size_bytes < MIN_BLOCK_SIZE or block_size_bytes > MAX_BLOCK_SIZE:
        raise QuantdataError(reasons.BLOCK_SIZE_DENIED, message="block size out of bounds")

    pyarrow_version = _require_pyarrow()
    tick_path = Path(ticks)
    output_path = Path(output)
    if output_path.exists():
        raise QuantdataError(reasons.OUTPUT_EXISTS, message="output path already exists")
    if not tick_path.exists():
        raise QuantdataError(reasons.INPUT_MISSING, message="tick input missing")
    if not tick_path.is_file():
        raise QuantdataError(reasons.INPUT_NOT_FILE, message="tick input is not a file")

    staging = output_path.with_name(f"{output_path.name}.staging-{os.getpid()}")
    if staging.exists():
        raise QuantdataError(reasons.OUTPUT_EXISTS, message="staging path already exists")

    writer: DailyTickWriter | None = None
    try:
        source_sha = sha256_file(tick_path)
        source_bytes = tick_path.stat().st_size
        staging.mkdir(parents=True)
        writer = DailyTickWriter(staging / "ticks")
        counters = Counters()
        state = QuoteState()
        previous_ts = None
        first_utc = None
        last_utc = None

        with tick_path.open("r", encoding="utf-8", newline="") as handle:
            header = handle.readline()
            if header == "":
                raise QuantdataError(reasons.HEADER_INVALID, message="missing header")
            header_line = header.rstrip("\r\n")
            if header_line != TICK_HEADER_LINE:
                raise QuantdataError(reasons.HEADER_INVALID, message="unexpected tick header")

            pending: list[str] = []
            pending_bytes = 0
            source_row = 0

            def consume_lines(lines: list[str]) -> None:
                nonlocal source_row, previous_ts, first_utc, last_utc
                if not lines:
                    return
                import pyarrow as pa
                import pyarrow.csv as pacsv

                payload = TICK_HEADER_LINE + "\n" + "\n".join(lines) + "\n"
                def _skip_invalid(_row):
                    return "skip"

                reader = pacsv.open_csv(
                    pa.BufferReader(payload.encode("utf-8")),
                    read_options=pacsv.ReadOptions(block_size=max(block_size_bytes, 65536)),
                    parse_options=pacsv.ParseOptions(
                        delimiter="\t",
                        quote_char=False,
                        ignore_empty_lines=False,
                        invalid_row_handler=_skip_invalid,
                    ),
                    convert_options=pacsv.ConvertOptions(
                        column_types={name: pa.string() for name in TICK_HEADER}
                    ),
                )
                for batch in reader:
                    batch.num_rows
                for raw_line in lines:
                    source_row += 1
                    counters.source_rows += 1
                    fields = raw_line.split("\t")
                    result = classify_row(fields, source_row, state, previous_ts)
                    if result.source_ts is not None:
                        previous_ts = result.source_ts
                    if not result.accepted:
                        counters.reject(result.reason or reasons.FIELD_MALFORMED)
                        if state.bid is not None and state.ask is not None:
                            counters.stale_valid_after_reject += 1
                        continue
                    assert result.record is not None
                    if result.record["state_reset"]:
                        counters.gap_resets += 1
                    writer.append(result.record)
                    counters.accepted += 1
                    ts_utc = result.record["ts_utc"]
                    first_utc = ts_utc if first_utc is None else first_utc
                    last_utc = ts_utc

            for raw in handle:
                line = raw.rstrip("\r\n")
                pending.append(line)
                pending_bytes += len(raw.encode("utf-8"))
                if pending_bytes >= block_size_bytes:
                    consume_lines(pending)
                    pending = []
                    pending_bytes = 0
            consume_lines(pending)

        writer.close()
        if counters.accepted == 0:
            raise QuantdataError(reasons.NO_ACCEPTED_ROWS, message="no accepted rows")
        if counters.accepted + counters.rejected != counters.source_rows:
            raise QuantdataError(reasons.RUN_INTERRUPTED, message="row reconciliation failed")

        output_files: list[dict[str, Any]] = []
        for path in writer.files:
            rel = f"ticks/{path.name}"
            output_files.append(
                {
                    "path": rel,
                    "bytes": path.stat().st_size,
                    "sha256": sha256_file(path),
                    "rows": writer.row_counts[path.name],
                }
            )

        elapsed = time.perf_counter() - started
        quality = {
            "source_id": SOURCE_ID,
            "timezone_contract": TIMEZONE_CONTRACT,
            "source_rows": counters.source_rows,
            "accepted": counters.accepted,
            "rejected": counters.rejected,
            "reject_reasons": counters.reasons,
            "gap_resets": counters.gap_resets,
            "stale_valid_after_reject": counters.stale_valid_after_reject,
            "first_ts_utc": None if first_utc is None else first_utc.isoformat().replace("+00:00", "Z"),
            "last_ts_utc": None if last_utc is None else last_utc.isoformat().replace("+00:00", "Z"),
            "wall_time_seconds": elapsed,
            "rows_per_second": (counters.source_rows / elapsed) if elapsed else None,
            "peak_rss_bytes": _peak_rss_bytes(),
            "research_eligible": False,
            "availability_time_verified": False,
            "rights_status": "UNKNOWN",
        }
        quality_path = staging / "quality_report.json"
        quality_path.write_text(json.dumps(quality, indent=2) + "\n", encoding="utf-8")
        output_files.append(
            {
                "path": "quality_report.json",
                "bytes": quality_path.stat().st_size,
                "sha256": sha256_file(quality_path),
            }
        )

        tick_files = [item for item in output_files if item["path"].startswith("ticks/")]
        dataset_id = _canonical_dataset_id(tick_files)
        manifest = {
            "dataset_id": dataset_id,
            "source_id": SOURCE_ID,
            "timezone_contract": TIMEZONE_CONTRACT,
            "source_path": str(tick_path),
            "source_bytes": source_bytes,
            "source_sha256": source_sha,
            "python_version": sys.version.split()[0],
            "pyarrow_version": pyarrow_version,
            "schema": "ftmo_mt5_xauusd_ticks_v1",
            "coverage": {
                "first_ts_utc": quality["first_ts_utc"],
                "last_ts_utc": quality["last_ts_utc"],
            },
            "source_rows": counters.source_rows,
            "accepted": counters.accepted,
            "rejected": counters.rejected,
            "research_eligible": False,
            "availability_time_verified": False,
            "rights_status": "UNKNOWN",
            "files": output_files,
            "command": {
                "ticks": str(tick_path),
                "output": str(output_path),
                "source_timezone": source_timezone,
                "block_size_bytes": block_size_bytes,
            },
        }
        manifest_path = staging / "dataset_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        sums_path = staging / "SHA256SUMS"
        lines = [f"{item['sha256']}  {item['path']}" for item in output_files]
        lines.append(f"{sha256_file(manifest_path)}  dataset_manifest.json")
        sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        quality["peak_disk_bytes"] = sum(path.stat().st_size for path in staging.rglob("*") if path.is_file())
        quality_path.write_text(json.dumps(quality, indent=2) + "\n", encoding="utf-8")
        for item in output_files:
            if item["path"] == "quality_report.json":
                item["bytes"] = quality_path.stat().st_size
                item["sha256"] = sha256_file(quality_path)
        manifest["files"] = output_files
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        lines = [f"{item['sha256']}  {item['path']}" for item in output_files]
        lines.append(f"{sha256_file(manifest_path)}  dataset_manifest.json")
        sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        staging.rename(output_path)
        quality["output"] = str(output_path)
        quality["dataset_id"] = dataset_id
        return quality
    except UnicodeDecodeError as exc:
        raise QuantdataError(reasons.INPUT_NOT_UTF8, message="tick input is not UTF-8") from exc
    except QuantdataError:
        raise
    except KeyboardInterrupt as exc:
        raise QuantdataError(reasons.RUN_INTERRUPTED, message="ingest interrupted") from exc
    except Exception as exc:  # noqa: BLE001
        raise QuantdataError(reasons.RUN_INTERRUPTED, message="ingest interrupted") from exc
    finally:
        if writer is not None:
            if output_path.exists():
                try:
                    writer.close()
                except Exception:
                    pass
            else:
                writer.abort_close()
        if staging.exists() and not output_path.exists():
            shutil.rmtree(staging, ignore_errors=True)
