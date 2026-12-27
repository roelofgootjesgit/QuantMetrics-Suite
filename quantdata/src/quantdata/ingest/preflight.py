"""Read-only FTMO preflight. No writer, no dataset output, no PyArrow."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable

from quantdata.errors import QuantdataError
from quantdata.ingest import reasons
from quantdata.ingest.contract import (
    FALL_GMT3_END,
    FALL_REJECT_END,
    SOURCE_ID,
    SPRING_REJECT_END,
    SPRING_REJECT_START,
    TICK_HEADER_LINE,
    TIMEZONE_CONTRACT,
)
from quantdata.ingest.rows import QuoteState, classify_row
from quantdata.ingest.timezone import map_source_to_utc, parse_source_timestamp

PHYSICAL_LINE_LIMIT = 65536
READ_CHUNK = 65536
M1_HEADER = ("<DATE>", "<TIME>", "<OPEN>", "<HIGH>", "<LOW>", "<CLOSE>", "<TICKVOL>", "<VOL>", "<SPREAD>")
M1_HEADER_LINE = "\t".join(M1_HEADER)
DIGEST_RE = re.compile(r"^[0-9a-fA-F]{64}$")
TICK_TIME_RE = re.compile(r"^\d{2}:\d{2}:\d{2}\.\d{3}$")
M1_TIME_RE = re.compile(r"^\d{2}:\d{2}:\d{2}$")
DATE_RE = re.compile(r"^\d{4}\.\d{2}\.\d{2}$")
PROGRESS_EVERY_ROWS = 100_000
PROGRESS_EVERY_SECONDS = 2.0

PHYSICAL_LINE_TOO_LONG = "PHYSICAL_LINE_TOO_LONG"
INVALID_NEWLINE = "INVALID_NEWLINE"
DIGEST_SYNTAX = "DIGEST_SYNTAX"
FILE_MUTATED = "FILE_MUTATED"
HASH_MISMATCH = "HASH_MISMATCH"
BYTE_COUNT_MISMATCH = "BYTE_COUNT_MISMATCH"
ZERO_VALID_ROWS = "ZERO_VALID_ROWS"
ROW_COUNT_MISMATCH = "ROW_COUNT_MISMATCH"
M1_STRUCTURAL = "M1_STRUCTURAL"
TRANSITION_NOT_COVERED = "TRANSITION_NOT_COVERED"
UTC_DISORDER = "UTC_DISORDER"
CLI_INVALID = "CLI_INVALID"
M1_DUPLICATE_TIMESTAMP = "M1_DUPLICATE_TIMESTAMP"
M1_NOT_MINUTE_ALIGNED = "M1_NOT_MINUTE_ALIGNED"


class PreflightAbort(Exception):
    def __init__(self, code: str, message: str = "") -> None:
        self.code = code
        self.message = message or code
        super().__init__(self.message)


class ScanState:
    """Bounded per-file scan diagnostics. Survives abort without row payloads."""

    def __init__(self, kind: str) -> None:
        self.kind = kind
        self.started = False
        self.complete = False
        self.hash_complete = False
        self.source_rows = 0
        self.bytes_read = 0
        self.abort_row: int | None = None
        self.ordered = True
        self.sha256: str | None = None
        self.size_before: int | None = None
        self.size_after: int | None = None
        self.mtime_ns_before: int | None = None
        self.mtime_ns_after: int | None = None
        self.accepted = 0
        self.rejected = 0
        self.reject_reasons: dict[str, int] = {}
        self.equal_timestamps = 0
        self.adjacent_exact_duplicates = 0
        self.gap_resets = 0
        self.stale_valid_after_reject = 0
        self.quote_state_valid = 0
        self.quote_state_partial = 0
        self.valid_rows = 0
        self.invalid_rows = 0
        self.invalid_reasons: dict[str, int] = {}
        self.series = SeriesStats()

    def mark_started(self) -> None:
        self.started = True

    def mark_disorder(self, source_row: int) -> None:
        self.ordered = False
        self.abort_row = source_row

    def snapshot(self) -> dict[str, Any]:
        if not self.started:
            return {
                "kind": self.kind,
                "started": False,
                "complete": False,
                "hash_complete": False,
            }
        required = ["march_2026", "november_2026"] if self.kind == "ticks" else ["november_2026"]
        payload: dict[str, Any] = {
            "kind": self.kind,
            "started": True,
            "complete": self.complete,
            "hash_complete": self.hash_complete,
            "bytes_read": self.bytes_read,
            "source_rows": self.source_rows,
            "ordered": self.ordered,
            "first_source": _fmt_source(self.series.first_source),
            "last_source": _fmt_source(self.series.last_source),
            "first_utc": _fmt_utc(self.series.first_utc),
            "last_utc": _fmt_utc(self.series.last_utc),
            "gap_stats": self.series.gap_stats(),
            "transitions": self.series.coverage(required),
            "transition_neighbors": self.series.neighbors(required),
        }
        if self.abort_row is not None:
            payload["abort_row"] = self.abort_row
        if self.size_before is not None:
            payload["size_before"] = self.size_before
        if self.size_after is not None:
            payload["size_after"] = self.size_after
        if self.mtime_ns_before is not None:
            payload["mtime_ns_before"] = self.mtime_ns_before
        if self.mtime_ns_after is not None:
            payload["mtime_ns_after"] = self.mtime_ns_after
        if self.hash_complete and self.sha256 is not None:
            payload["sha256"] = self.sha256
        if self.kind == "ticks":
            payload.update(
                {
                    "accepted": self.accepted,
                    "rejected": self.rejected,
                    "reject_reasons": dict(self.reject_reasons),
                    "equal_timestamps": self.equal_timestamps,
                    "adjacent_exact_duplicates": self.adjacent_exact_duplicates,
                    "gap_resets": self.gap_resets,
                    "stale_valid_after_reject": self.stale_valid_after_reject,
                    "quote_state_valid": self.quote_state_valid,
                    "quote_state_partial": self.quote_state_partial,
                    "valid_rows": self.valid_rows,
                }
            )
        else:
            payload.update(
                {
                    "valid_rows": self.valid_rows,
                    "invalid_rows": self.invalid_rows,
                    "invalid_reasons": dict(self.invalid_reasons),
                    "price_basis": "UNKNOWN",
                }
            )
        return payload


class SeriesStats:
    """Bounded chronology, gap, and DST-window evidence. No row buffer."""

    def __init__(self) -> None:
        self.first_source: datetime | None = None
        self.last_source: datetime | None = None
        self.first_utc: datetime | None = None
        self.last_utc: datetime | None = None
        self.prev_source: datetime | None = None
        self.prev_utc: datetime | None = None
        self.gap_count = 0
        self.max_gap_source: float | None = None
        self.max_gap_utc: float | None = None
        self.gaps_over_900_source = 0
        self.gaps_over_900_utc = 0
        self.march_before = False
        self.march_after = False
        self.march_inside = False
        self.nov_before = False
        self.nov_after = False
        self.nov_inside = False
        self.march_neighbor_before: datetime | None = None
        self.march_neighbor_after: datetime | None = None
        self.nov_neighbor_before: datetime | None = None
        self.nov_neighbor_after: datetime | None = None

    def observe(self, source_ts: datetime, ts_utc: datetime) -> None:
        if self.prev_source is not None:
            source_gap = (source_ts - self.prev_source).total_seconds()
            utc_gap = (ts_utc - self.prev_utc).total_seconds() if self.prev_utc is not None else 0.0
            self.gap_count += 1
            self.max_gap_source = source_gap if self.max_gap_source is None else max(self.max_gap_source, source_gap)
            self.max_gap_utc = utc_gap if self.max_gap_utc is None else max(self.max_gap_utc, utc_gap)
            if source_gap > 900:
                self.gaps_over_900_source += 1
            if utc_gap > 900:
                self.gaps_over_900_utc += 1
        self.prev_source = source_ts
        self.prev_utc = ts_utc
        if self.first_source is None:
            self.first_source = source_ts
            self.first_utc = ts_utc
        self.last_source = source_ts
        self.last_utc = ts_utc
        self._observe_window(
            source_ts,
            SPRING_REJECT_START,
            SPRING_REJECT_END,
            "march",
        )
        self._observe_window(
            source_ts,
            FALL_GMT3_END,
            FALL_REJECT_END,
            "nov",
        )

    def _observe_window(self, source_ts: datetime, start: datetime, end: datetime, prefix: str) -> None:
        if source_ts < start:
            setattr(self, f"{prefix}_before", True)
            setattr(self, f"{prefix}_neighbor_before", source_ts)
        elif source_ts >= end:
            setattr(self, f"{prefix}_after", True)
            if getattr(self, f"{prefix}_neighbor_after") is None:
                setattr(self, f"{prefix}_neighbor_after", source_ts)
        else:
            setattr(self, f"{prefix}_inside", True)

    def coverage(self, required: list[str]) -> dict[str, str]:
        result: dict[str, str] = {}
        windows = {
            "march_2026": (self.march_before, self.march_after, self.march_inside),
            "november_2026": (self.nov_before, self.nov_after, self.nov_inside),
        }
        for name in ("march_2026", "november_2026"):
            if name not in required:
                result[name] = "NOT_APPLICABLE"
                continue
            before, after, inside = windows[name]
            result[name] = "COVERED" if before and after and not inside else "NOT_COVERED"
        return result

    def neighbors(self, required: list[str]) -> dict[str, dict[str, str | None]]:
        payload: dict[str, dict[str, str | None]] = {}
        if "march_2026" in required:
            payload["march_2026"] = {
                "before": _fmt_source(self.march_neighbor_before),
                "after": _fmt_source(self.march_neighbor_after),
            }
        if "november_2026" in required:
            payload["november_2026"] = {
                "before": _fmt_source(self.nov_neighbor_before),
                "after": _fmt_source(self.nov_neighbor_after),
            }
        return payload

    def gap_stats(self) -> dict[str, Any]:
        return {
            "count": self.gap_count,
            "max_seconds_source": self.max_gap_source,
            "max_seconds_utc": self.max_gap_utc,
            "over_900_source": self.gaps_over_900_source,
            "over_900_utc": self.gaps_over_900_utc,
        }


def _fmt_source(stamp: datetime | None) -> str | None:
    return None if stamp is None else stamp.isoformat(sep=" ")


def _fmt_utc(stamp: datetime | None) -> str | None:
    if stamp is None:
        return None
    return stamp.isoformat().replace("+00:00", "Z")


def _peak_rss() -> tuple[int | None, str | None]:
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
            if psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
                return int(counters.PeakWorkingSetSize), None
            return None, "GetProcessMemoryInfo failed"
        except Exception as exc:  # noqa: BLE001
            return None, f"rss unavailable: {type(exc).__name__}"
    try:
        import resource

        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024), None
    except Exception as exc:  # noqa: BLE001
        return None, f"rss unavailable: {type(exc).__name__}"


def _meta(path: Path) -> dict[str, int]:
    stat = path.stat()
    return {"size": int(stat.st_size), "mtime_ns": int(stat.st_mtime_ns)}


def _progress(kind: str, rows: int, nbytes: int, started: float) -> None:
    elapsed = time.perf_counter() - started
    sys.stderr.write(f"{kind} rows={rows} bytes={nbytes} elapsed_s={elapsed:.3f}\n")
    sys.stderr.flush()


def _iter_lines(path: Path, hasher: hashlib._Hash, chunk_size: int, progress: dict[str, int]):
    leftover = b""
    bytes_read = 0
    first = True
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
            bytes_read += len(chunk)
            progress["bytes_read"] = bytes_read
            data = leftover + chunk
            leftover = b""
            start = 0
            while True:
                nl = data.find(b"\n", start)
                if nl < 0:
                    leftover = data[start:]
                    if len(leftover) > PHYSICAL_LINE_LIMIT:
                        raise PreflightAbort(PHYSICAL_LINE_TOO_LONG)
                    break
                line = data[start : nl + 1]
                start = nl + 1
                if len(line) > PHYSICAL_LINE_LIMIT:
                    raise PreflightAbort(PHYSICAL_LINE_TOO_LONG)
                if first:
                    if line.startswith(b"\xef\xbb\xbf"):
                        raise PreflightAbort(reasons.INPUT_NOT_UTF8, "BOM denied")
                    first = False
                if not line.endswith(b"\r\n"):
                    raise PreflightAbort(INVALID_NEWLINE)
                yield line, bytes_read
        if leftover:
            if len(leftover) > PHYSICAL_LINE_LIMIT:
                raise PreflightAbort(PHYSICAL_LINE_TOO_LONG)
            raise PreflightAbort(INVALID_NEWLINE)
    return bytes_read


def _decode_line(raw: bytes) -> str:
    try:
        return raw[:-2].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PreflightAbort(reasons.INPUT_NOT_UTF8) from exc


def _require_timestamp_text(date_text: str, time_text: str, *, millis: bool) -> None:
    if not DATE_RE.fullmatch(date_text):
        raise PreflightAbort(reasons.TIMESTAMP_INVALID)
    pattern = TICK_TIME_RE if millis else M1_TIME_RE
    if not pattern.fullmatch(time_text):
        raise PreflightAbort(reasons.TIMESTAMP_INVALID)


def _scan_file(
    path: Path,
    *,
    expected_header: str,
    kind: str,
    chunk_size: int,
    started: float,
    row_handler: Callable[[list[str], int], None],
    state: ScanState,
) -> dict[str, Any]:
    state.mark_started()
    if not path.exists():
        raise PreflightAbort(reasons.INPUT_MISSING)
    if not path.is_file():
        raise PreflightAbort(reasons.INPUT_NOT_FILE)
    before = _meta(path)
    state.size_before = before["size"]
    state.mtime_ns_before = before["mtime_ns"]
    hasher = hashlib.sha256()
    rows = 0
    bytes_read = 0
    header_seen = False
    last_progress = started
    progress = {"bytes_read": 0}
    try:
        for raw, bytes_read in _iter_lines(path, hasher, chunk_size, progress):
            state.bytes_read = bytes_read
            text = _decode_line(raw)
            if not header_seen:
                if text != expected_header:
                    raise PreflightAbort(reasons.HEADER_INVALID)
                header_seen = True
                continue
            rows += 1
            state.source_rows = rows
            try:
                row_handler(text.split("\t"), rows)
            except PreflightAbort:
                state.abort_row = rows
                state.bytes_read = progress["bytes_read"]
                raise
            now = time.perf_counter()
            if rows % PROGRESS_EVERY_ROWS == 0 or now - last_progress >= PROGRESS_EVERY_SECONDS:
                _progress(kind, rows, bytes_read, started)
                last_progress = now
    except PreflightAbort:
        state.bytes_read = progress["bytes_read"]
        state.source_rows = rows
        state.complete = False
        state.hash_complete = False
        raise
    except KeyboardInterrupt:
        state.bytes_read = progress["bytes_read"]
        state.source_rows = rows
        if rows:
            state.abort_row = rows
        state.complete = False
        state.hash_complete = False
        raise
    except OSError as exc:
        state.bytes_read = progress["bytes_read"]
        state.source_rows = rows
        state.complete = False
        state.hash_complete = False
        raise PreflightAbort(reasons.INPUT_UNREADABLE) from exc
    if not header_seen:
        raise PreflightAbort(reasons.HEADER_INVALID)
    after = _meta(path)
    state.size_after = after["size"]
    state.mtime_ns_after = after["mtime_ns"]
    if after != before:
        state.complete = False
        state.hash_complete = False
        raise PreflightAbort(FILE_MUTATED)
    digest = hasher.hexdigest()
    state.sha256 = digest
    state.bytes_read = bytes_read
    state.source_rows = rows
    state.complete = True
    state.hash_complete = True
    _progress(kind, rows, bytes_read, started)
    return state.snapshot()


def _scan_ticks(path: Path, chunk_size: int, started: float, scan: ScanState) -> dict[str, Any]:
    quote = QuoteState()
    previous_source: datetime | None = None
    previous_utc: datetime | None = None
    previous_line: str | None = None

    def handle(fields: list[str], source_row: int) -> None:
        nonlocal previous_source, previous_utc, previous_line
        if len(fields) >= 2:
            _require_timestamp_text(fields[0], fields[1], millis=True)
        try:
            result = classify_row(fields, source_row, quote, previous_source)
        except QuantdataError as exc:
            if exc.reason_codes[0] == reasons.TIMESTAMP_DISORDER:
                scan.mark_disorder(source_row)
            raise PreflightAbort(exc.reason_codes[0]) from exc
        if result.source_ts is None:
            raise PreflightAbort(reasons.TIMESTAMP_INVALID)
        try:
            ts_utc = map_source_to_utc(result.source_ts)
        except QuantdataError as exc:
            raise PreflightAbort(exc.reason_codes[0]) from exc
        if previous_utc is not None and ts_utc < previous_utc:
            scan.mark_disorder(source_row)
            raise PreflightAbort(UTC_DISORDER)
        if previous_source is not None and result.source_ts == previous_source:
            scan.equal_timestamps += 1
        line_key = "\t".join(fields)
        if previous_line is not None and line_key == previous_line:
            scan.adjacent_exact_duplicates += 1
        previous_line = line_key
        previous_source = result.source_ts
        previous_utc = ts_utc
        scan.series.observe(result.source_ts, ts_utc)
        if not result.accepted:
            scan.rejected += 1
            code = result.reason or reasons.FIELD_MALFORMED
            scan.reject_reasons[code] = scan.reject_reasons.get(code, 0) + 1
            if quote.bid is not None and quote.ask is not None:
                scan.stale_valid_after_reject += 1
            return
        scan.accepted += 1
        scan.valid_rows = scan.accepted
        assert result.record is not None
        if result.record["state_reset"]:
            scan.gap_resets += 1
        if result.record["quote_state_valid"]:
            scan.quote_state_valid += 1
        else:
            scan.quote_state_partial += 1

    return _scan_file(
        path,
        expected_header=TICK_HEADER_LINE,
        kind="ticks",
        chunk_size=chunk_size,
        started=started,
        row_handler=handle,
        state=scan,
    )


def _parse_decimal(text: str) -> Decimal:
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("malformed") from exc
    if not value.is_finite():
        raise ValueError("non-finite")
    return value


def _scan_m1(path: Path, chunk_size: int, started: float, scan: ScanState) -> dict[str, Any]:
    previous_source: datetime | None = None
    previous_utc: datetime | None = None

    def fail(code: str) -> None:
        scan.invalid_rows += 1
        scan.invalid_reasons[code] = scan.invalid_reasons.get(code, 0) + 1

    def handle(fields: list[str], source_row: int) -> None:
        nonlocal previous_source, previous_utc
        if len(fields) < 2:
            raise PreflightAbort(reasons.TIMESTAMP_INVALID)
        _require_timestamp_text(fields[0], fields[1], millis=False)
        try:
            source_ts = parse_source_timestamp(fields[0], fields[1])
            ts_utc = map_source_to_utc(source_ts)
        except QuantdataError as exc:
            raise PreflightAbort(exc.reason_codes[0]) from exc
        if previous_source is not None and source_ts < previous_source:
            scan.mark_disorder(source_row)
            raise PreflightAbort(reasons.TIMESTAMP_DISORDER)
        if previous_utc is not None and ts_utc < previous_utc:
            scan.mark_disorder(source_row)
            raise PreflightAbort(UTC_DISORDER)
        duplicate = previous_source is not None and source_ts == previous_source
        previous_source = source_ts
        previous_utc = ts_utc
        scan.series.observe(source_ts, ts_utc)
        if duplicate:
            fail(M1_DUPLICATE_TIMESTAMP)
            return
        if len(fields) != 9:
            fail(reasons.ROW_TRUNCATED if len(fields) < 9 else reasons.ROW_EXTRA_COLUMNS)
            return
        if source_ts.second != 0 or source_ts.microsecond != 0 or ts_utc.second != 0 or ts_utc.microsecond != 0:
            fail(M1_NOT_MINUTE_ALIGNED)
            return
        try:
            open_, high, low, close = (_parse_decimal(fields[i]) for i in range(2, 6))
            tickvol, vol, spread = (fields[i] for i in range(6, 9))
            if any(value <= 0 for value in (open_, high, low, close)):
                raise ValueError("non-positive")
            if not (low <= open_ <= high and low <= close <= high and low <= high):
                raise ValueError("ohlc")
            for raw in (tickvol, vol, spread):
                if raw != str(int(raw)) or int(raw) < 0:
                    raise ValueError("int")
        except (ValueError, InvalidOperation):
            fail(M1_STRUCTURAL)
            return
        scan.valid_rows += 1

    return _scan_file(
        path,
        expected_header=M1_HEADER_LINE,
        kind="bars",
        chunk_size=chunk_size,
        started=started,
        row_handler=handle,
        state=scan,
    )


def _intersection(ticks: dict[str, Any], bars: dict[str, Any]) -> dict[str, str | None]:
    if not ticks.get("first_utc") or not bars.get("first_utc") or not ticks.get("last_utc") or not bars.get("last_utc"):
        return {"start_utc": None, "end_utc": None}
    start = max(ticks["first_utc"], bars["first_utc"])
    end = min(ticks["last_utc"], bars["last_utc"])
    if start > end:
        return {"start_utc": None, "end_utc": None}
    return {"start_utc": start, "end_utc": end}


def abort_report(code: str, *, started: float | None = None, fail_reasons: list[str] | None = None,
                 ticks_report: dict[str, Any] | None = None, bars_report: dict[str, Any] | None = None) -> dict[str, Any]:
    rss, rss_reason = _peak_rss()
    elapsed = 0.0 if started is None else time.perf_counter() - started
    ticks_payload = ticks_report or ScanState("ticks").snapshot()
    bars_payload = bars_report or ScanState("bars").snapshot()
    if not ticks_payload.get("complete"):
        ticks_payload = dict(ticks_payload)
        ticks_payload["complete"] = False
        ticks_payload["hash_complete"] = False
        ticks_payload.pop("sha256", None)
    if not bars_payload.get("complete"):
        bars_payload = dict(bars_payload)
        bars_payload["complete"] = False
        bars_payload["hash_complete"] = False
        bars_payload.pop("sha256", None)
    abort_file = None
    abort_row = None
    if ticks_payload.get("started") and not ticks_payload.get("complete"):
        abort_file = "ticks"
        abort_row = ticks_payload.get("abort_row")
    elif bars_payload.get("started") and not bars_payload.get("complete"):
        abort_file = "bars"
        abort_row = bars_payload.get("abort_row")
    return {
        "technical_status": "ABORT",
        "abort_reason": code,
        "abort_file": abort_file,
        "abort_row": abort_row,
        "fail_reasons": fail_reasons or [],
        "ticks": ticks_payload,
        "bars": bars_payload,
        "rights_status": "UNKNOWN",
        "research_eligible": False,
        "conversion_authorized": False,
        "peak_rss_bytes": rss,
        "peak_rss_unavailable_reason": rss_reason,
        "elapsed_seconds": elapsed,
    }


def preflight_ftmo(
    *,
    ticks: str,
    bars: str,
    source_timezone: str,
    ticks_sha256: str,
    bars_sha256: str,
    chunk_size: int = READ_CHUNK,
) -> tuple[dict[str, Any], int]:
    started = time.perf_counter()
    fail_reasons: list[str] = []
    ticks_scan = ScanState("ticks")
    bars_scan = ScanState("bars")

    if source_timezone != TIMEZONE_CONTRACT:
        return abort_report(reasons.TIMEZONE_CONTRACT_DENIED, started=started), 2
    if not DIGEST_RE.fullmatch(ticks_sha256) or not DIGEST_RE.fullmatch(bars_sha256):
        return abort_report(DIGEST_SYNTAX, started=started), 2

    try:
        ticks_report = _scan_ticks(Path(ticks), chunk_size, started, ticks_scan)
        bars_report = _scan_m1(Path(bars), chunk_size, started, bars_scan)
    except PreflightAbort as exc:
        return abort_report(
            exc.code,
            started=started,
            ticks_report=ticks_scan.snapshot(),
            bars_report=bars_scan.snapshot(),
        ), 2
    except QuantdataError as exc:
        return abort_report(
            exc.reason_codes[0],
            started=started,
            ticks_report=ticks_scan.snapshot(),
            bars_report=bars_scan.snapshot(),
        ), 2
    except KeyboardInterrupt:
        return abort_report(
            reasons.RUN_INTERRUPTED,
            started=started,
            ticks_report=ticks_scan.snapshot(),
            bars_report=bars_scan.snapshot(),
        ), 2
    except Exception:
        return abort_report(
            reasons.RUN_INTERRUPTED,
            started=started,
            ticks_report=ticks_scan.snapshot(),
            bars_report=bars_scan.snapshot(),
        ), 2

    if ticks_report["sha256"].lower() != ticks_sha256.lower():
        fail_reasons.append(HASH_MISMATCH)
    if bars_report["sha256"].lower() != bars_sha256.lower():
        fail_reasons.append(HASH_MISMATCH)
    if ticks_report["bytes_read"] != ticks_report["size_before"] or bars_report["bytes_read"] != bars_report["size_before"]:
        fail_reasons.append(BYTE_COUNT_MISMATCH)
    if ticks_report["accepted"] + ticks_report["rejected"] != ticks_report["source_rows"]:
        fail_reasons.append(ROW_COUNT_MISMATCH)
    if bars_report["valid_rows"] + bars_report["invalid_rows"] != bars_report["source_rows"]:
        fail_reasons.append(ROW_COUNT_MISMATCH)
    if ticks_report["rejected"]:
        fail_reasons.append("TICK_ROW_REJECTS")
    if bars_report["invalid_rows"]:
        fail_reasons.append(M1_STRUCTURAL)
    if ticks_report["valid_rows"] == 0 or bars_report["valid_rows"] == 0:
        fail_reasons.append(ZERO_VALID_ROWS)
    for name, status in ticks_report["transitions"].items():
        if status == "NOT_COVERED":
            fail_reasons.append(f"TICKS_{name}_{TRANSITION_NOT_COVERED}")
    if bars_report["transitions"].get("november_2026") == "NOT_COVERED":
        fail_reasons.append(f"BARS_november_2026_{TRANSITION_NOT_COVERED}")

    rss, rss_reason = _peak_rss()
    elapsed = time.perf_counter() - started
    status = "FAIL" if fail_reasons else "PASS"
    report = {
        "technical_status": status,
        "abort_reason": None,
        "fail_reasons": fail_reasons,
        "source_id": SOURCE_ID,
        "timezone_contract": TIMEZONE_CONTRACT,
        "ticks": ticks_report,
        "bars": bars_report,
        "temporal_intersection_utc": _intersection(ticks_report, bars_report),
        "rights_status": "UNKNOWN",
        "research_eligible": False,
        "conversion_authorized": False,
        "peak_rss_bytes": rss,
        "peak_rss_unavailable_reason": rss_reason,
        "elapsed_seconds": elapsed,
        "rows_per_second": (
            (ticks_report["source_rows"] + bars_report["source_rows"]) / elapsed if elapsed else None
        ),
    }
    return report, 1 if fail_reasons else 0


def dumps_report(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, default=str) + "\n"
