"""Streaming causal M1/M5/M15/H1 derivation from verified tick Parquet."""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterator

from quantdata.bars import reasons
from quantdata.bars.broker import BrokerM1Error, hash_file, iter_broker_m1
from quantdata.bars.schema import (
    COMPRESSION,
    COMPRESSION_LEVEL,
    DEFAULT_BATCH_SIZE,
    ROW_GROUP_SIZE,
    TIMEFRAMES,
    bar_schema,
)
from quantdata.ingest.contract import PYARROW_PIN, SOURCE_ID, TIMEZONE_CONTRACT
from quantdata.ingest.hashing import sha256_bytes, sha256_file
from quantdata.ingest.writer import arrow_schema

DIGEST_RE = re.compile(r"^[0-9a-fA-F]{64}$")
PROGRESS_EVERY_ROWS = 100_000
MAX_DATASET_RELPATH = 240
UTF16_BOMS = (b"\xff\xfe", b"\xfe\xff")


class BuildAbort(Exception):
    def __init__(self, code: str, message: str = "", timeframe: str | None = None) -> None:
        self.code = code
        self.message = message or code
        self.timeframe = timeframe
        super().__init__(self.message)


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


def _require_pyarrow() -> str:
    try:
        import pyarrow
    except ImportError as exc:
        raise BuildAbort(reasons.IMPORT_DEPENDENCY_MISSING) from exc
    if pyarrow.__version__ != PYARROW_PIN:
        raise BuildAbort(reasons.IMPORT_DEPENDENCY_MISSING)
    return pyarrow.__version__


def _canonical_dataset_id(file_records: list[dict[str, Any]]) -> str:
    payload = [
        {"path": item["path"], "sha256": item["sha256"]}
        for item in sorted(file_records, key=lambda row: row["path"])
    ]
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return sha256_bytes(encoded)


def _progress(kind: str, rows: int, started: float) -> None:
    elapsed = time.perf_counter() - started
    sys.stderr.write(f"{kind} rows={rows} elapsed_s={elapsed:.3f}\n")
    sys.stderr.flush()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _floor_window(ts: datetime, minutes: int) -> datetime:
    utc = _as_utc(ts)
    if minutes == 60:
        return utc.replace(minute=0, second=0, microsecond=0)
    minute = (utc.minute // minutes) * minutes
    return utc.replace(minute=minute, second=0, microsecond=0)


def _window_close(open_ts: datetime, minutes: int) -> datetime:
    return open_ts + timedelta(minutes=minutes)


def _covered(open_ts: datetime, close_ts: datetime, first: datetime, last: datetime) -> bool:
    return open_ts >= first and close_ts <= last


def _decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _is_inside(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


class SideOHLC:
    def __init__(self) -> None:
        self.open: Decimal | None = None
        self.high: Decimal | None = None
        self.low: Decimal | None = None
        self.close: Decimal | None = None

    def update(self, price: Decimal) -> None:
        if self.open is None:
            self.open = price
            self.high = price
            self.low = price
        else:
            if price > self.high:
                self.high = price
            if price < self.low:
                self.low = price
        self.close = price

    def payload(self, prefix: str) -> dict[str, Decimal | None]:
        return {
            f"{prefix}_open": self.open,
            f"{prefix}_high": self.high,
            f"{prefix}_low": self.low,
            f"{prefix}_close": self.close,
        }


class MinuteWindow:
    def __init__(self, open_ts: datetime) -> None:
        self.open_ts = open_ts
        self.close_ts = _window_close(open_ts, 1)
        self.bid = SideOHLC()
        self.ask = SideOHLC()
        self.mid = SideOHLC()
        self.tick_count = 0
        self.valid_tick_count = 0
        self.partial_tick_count = 0
        self.gap_reset_count = 0

    def add(self, row: dict[str, Any]) -> None:
        self.tick_count += 1
        if row.get("state_reset"):
            self.gap_reset_count += 1
        if row.get("quote_state_valid"):
            bid = row.get("bid_state")
            ask = row.get("ask_state")
            mid = row.get("mid_state")
            if bid is None or ask is None or mid is None:
                raise BuildAbort(reasons.INPUT_INTEGRITY, "valid quote state missing")
            bid_d, ask_d, mid_d = _decimal(bid), _decimal(ask), _decimal(mid)
            if ask_d < bid_d:
                raise BuildAbort(reasons.INPUT_INTEGRITY, "crossed canonical state")
            self.bid.update(bid_d)
            self.ask.update(ask_d)
            self.mid.update(mid_d)
            self.valid_tick_count += 1
        else:
            self.partial_tick_count += 1


class HigherWindow:
    def __init__(self, timeframe: str, minutes: int, open_ts: datetime) -> None:
        self.timeframe = timeframe
        self.minutes = minutes
        self.open_ts = open_ts
        self.close_ts = _window_close(open_ts, minutes)
        self.bid = SideOHLC()
        self.ask = SideOHLC()
        self.mid = SideOHLC()
        self.tick_count = 0
        self.valid_tick_count = 0
        self.partial_tick_count = 0
        self.gap_reset_count = 0
        self.zero_valid_m1_tick_count = 0
        self.observed_m1_count = 0
        self.source_rows = 0

    def add_minute(self, minute: MinuteWindow, emitted: dict[str, Any] | None) -> None:
        self.source_rows += minute.tick_count
        self.tick_count += minute.tick_count
        self.valid_tick_count += minute.valid_tick_count
        self.partial_tick_count += minute.partial_tick_count
        self.gap_reset_count += minute.gap_reset_count
        if emitted is None:
            if minute.valid_tick_count == 0:
                self.zero_valid_m1_tick_count += minute.tick_count
            return
        self.observed_m1_count += 1
        for side, prefix in ((self.bid, "bid"), (self.ask, "ask"), (self.mid, "mid")):
            open_ = emitted[f"{prefix}_open"]
            high = emitted[f"{prefix}_high"]
            low = emitted[f"{prefix}_low"]
            close = emitted[f"{prefix}_close"]
            if side.open is None:
                side.open = open_
                side.high = high
                side.low = low
            else:
                if high > side.high:
                    side.high = high
                if low < side.low:
                    side.low = low
            side.close = close


class DayBarWriter:
    def __init__(self, root: Path, timeframe: str) -> None:
        self.dir = root / "bars" / timeframe
        self.dir.mkdir(parents=True, exist_ok=True)
        self.timeframe = timeframe
        self._day: str | None = None
        self._writer = None
        self._buffer: list[dict[str, Any]] = []
        self.files: list[Path] = []
        self.row_counts: dict[str, int] = {}

    def append(self, record: dict[str, Any]) -> None:
        day = record["ts_open_utc"].strftime("%Y-%m-%d")
        if self._day is None:
            self._day = day
        if day != self._day:
            self.flush()
            self.close_day()
            self._day = day
        self._buffer.append(record)
        if len(self._buffer) >= ROW_GROUP_SIZE:
            self.flush()

    def flush(self) -> None:
        if not self._buffer or self._day is None:
            return
        import pyarrow as pa
        import pyarrow.parquet as pq

        table = pa.Table.from_pylist(self._buffer, schema=bar_schema())
        path = self.dir / f"{self._day}.parquet"
        if self._writer is None:
            self._writer = pq.ParquetWriter(
                path,
                bar_schema(),
                compression=COMPRESSION,
                compression_level=COMPRESSION_LEVEL,
                use_dictionary=False,
                write_statistics=True,
            )
            self.files.append(path)
            self.row_counts[path.name] = 0
        self._writer.write_table(table, row_group_size=ROW_GROUP_SIZE)
        self.row_counts[path.name] += len(self._buffer)
        self._buffer.clear()

    def close_day(self) -> None:
        self.flush()
        if self._writer is not None:
            self._writer.close()
            self._writer = None

    def close(self) -> None:
        self.close_day()

    def abort_close(self) -> None:
        self._buffer.clear()
        if self._writer is not None:
            try:
                self._writer.close()
            except Exception:
                pass
            self._writer = None


def _bar_record(timeframe: str, open_ts: datetime, close_ts: datetime, window: MinuteWindow | HigherWindow) -> dict[str, Any]:
    record = {
        "timeframe": timeframe,
        "ts_open_utc": open_ts,
        "ts_close_utc": close_ts,
        "available_at_utc": close_ts,
        "tick_count": window.tick_count,
        "valid_tick_count": window.valid_tick_count,
        "partial_tick_count": window.partial_tick_count,
        "gap_reset_count": window.gap_reset_count,
        "zero_valid_m1_tick_count": 0 if isinstance(window, MinuteWindow) else window.zero_valid_m1_tick_count,
        "observed_m1_count": 1 if isinstance(window, MinuteWindow) else window.observed_m1_count,
        "nominal_m1_count": 1 if isinstance(window, MinuteWindow) else window.minutes,
    }
    record.update(window.bid.payload("bid"))
    record.update(window.ask.payload("ask"))
    record.update(window.mid.payload("mid"))
    return record


def _read_utf8(path: Path) -> str:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
    if raw.startswith(UTF16_BOMS):
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
    if "\x00" in text:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    return text


def _read_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(_read_utf8(path))
    except (json.JSONDecodeError, ValueError) as exc:
        raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
    if not isinstance(payload, dict):
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    return payload


def _manifest_int(manifest: dict[str, Any], key: str) -> int:
    if key not in manifest:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    value = manifest[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    return value


def _dataset_target(dataset: Path, rel: str) -> Path:
    if not rel or "\x00" in rel or len(rel) > MAX_DATASET_RELPATH:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    candidate = Path(rel)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    try:
        target = (dataset / rel).resolve()
        target.relative_to(dataset.resolve())
    except (OSError, ValueError) as exc:
        raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
    return target


def _verify_tick_dataset(dataset: Path, expected_dataset_id: str, ticks_sha256: str) -> dict[str, Any]:
    try:
        dataset_is_dir = dataset.exists() and dataset.is_dir()
    except OSError as exc:
        raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
    if not dataset_is_dir:
        raise BuildAbort(reasons.INPUT_MISSING)
    manifest_path = dataset / "dataset_manifest.json"
    sums_path = dataset / "SHA256SUMS"
    try:
        manifest_ok = manifest_path.is_file()
        sums_ok = sums_path.is_file()
    except OSError as exc:
        raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
    if not manifest_ok or not sums_ok:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    manifest = _read_json(manifest_path)
    if manifest.get("source_id") != SOURCE_ID or manifest.get("timezone_contract") != TIMEZONE_CONTRACT:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    if manifest.get("schema") != SOURCE_ID:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    rejected = _manifest_int(manifest, "rejected")
    accepted = _manifest_int(manifest, "accepted")
    source_rows = _manifest_int(manifest, "source_rows")
    if rejected != 0 or accepted != source_rows:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    if str(manifest.get("source_sha256", "")).lower() != ticks_sha256.lower():
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    if str(manifest.get("dataset_id", "")).lower() != expected_dataset_id.lower():
        raise BuildAbort(reasons.INPUT_INTEGRITY)

    listed: dict[str, str] = {}
    sum_lines = _read_utf8(sums_path).splitlines()
    for line in sum_lines:
        if not line.strip():
            continue
        if "  " not in line:
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        digest, rel = line.split("  ", 1)
        if not DIGEST_RE.fullmatch(digest) or not rel or rel in listed:
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        listed[rel] = digest.lower()
        target = _dataset_target(dataset, rel)
        try:
            target_ok = target.is_file()
            target_digest = sha256_file(target).lower() if target_ok else ""
        except OSError as exc:
            raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
        if not target_ok or target_digest != digest.lower():
            raise BuildAbort(reasons.INPUT_INTEGRITY)
    if "dataset_manifest.json" not in listed:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    try:
        manifest_digest = sha256_file(manifest_path).lower()
    except OSError as exc:
        raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
    if listed["dataset_manifest.json"] != manifest_digest:
        raise BuildAbort(reasons.INPUT_INTEGRITY)

    files = manifest.get("files")
    if not isinstance(files, list):
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    tick_files = []
    for item in files:
        if not isinstance(item, dict):
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        path_value = item.get("path")
        if not isinstance(path_value, str):
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        if path_value.startswith("ticks/"):
            tick_files.append(item)
    if not tick_files:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    recomputed_files = []
    footer_rows = 0
    import pyarrow.parquet as pq

    expected_schema = arrow_schema()
    for item in sorted(tick_files, key=lambda row: row["path"]):
        path = _dataset_target(dataset, item["path"])
        try:
            if not path.is_file():
                raise BuildAbort(reasons.INPUT_INTEGRITY)
            digest = sha256_file(path)
            size = path.stat().st_size
            parquet = pq.ParquetFile(path)
            rows = parquet.metadata.num_rows
            schema = parquet.schema_arrow
        except BuildAbort:
            raise
        except (OSError, ValueError, TypeError) as exc:
            raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
        except Exception as exc:
            # pyarrow read failures are input integrity, not programming errors.
            if type(exc).__module__.startswith("pyarrow"):
                raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
            raise
        expected_bytes = item.get("bytes")
        expected_rows = item.get("rows")
        if isinstance(expected_bytes, bool) or not isinstance(expected_bytes, int):
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        if isinstance(expected_rows, bool) or not isinstance(expected_rows, int):
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        if digest != item.get("sha256") or size != expected_bytes:
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        if listed.get(item["path"], "") != digest.lower():
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        if rows != expected_rows:
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        if schema != expected_schema:
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        footer_rows += rows
        recomputed_files.append({"path": item["path"], "sha256": digest})
    if footer_rows != accepted:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    recomputed_id = _canonical_dataset_id(recomputed_files)
    if recomputed_id.lower() != expected_dataset_id.lower():
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    try:
        manifest_sha256 = sha256_file(manifest_path)
    except OSError as exc:
        raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
    return {
        "manifest": manifest,
        "manifest_sha256": manifest_sha256,
        "dataset_id": recomputed_id,
        "tick_files": [_dataset_target(dataset, item["path"]) for item in sorted(tick_files, key=lambda row: row["path"])],
        "accepted": accepted,
    }


def _iter_ticks(paths: list[Path], batch_size: int) -> Iterator[dict[str, Any]]:
    import pyarrow.parquet as pq

    previous_utc: datetime | None = None
    previous_row: int | None = None
    for path in paths:
        parquet = pq.ParquetFile(path)
        for batch in parquet.iter_batches(batch_size=batch_size):
            for row in batch.to_pylist():
                ts = _as_utc(row["ts_utc"])
                source_row = int(row["source_row"])
                if previous_utc is not None and ts < previous_utc:
                    raise BuildAbort(reasons.INPUT_INTEGRITY)
                if previous_row is not None and source_row <= previous_row:
                    raise BuildAbort(reasons.INPUT_INTEGRITY)
                previous_utc = ts
                previous_row = source_row
                row["ts_utc"] = ts
                yield row


def _scan_bounds(paths: list[Path], batch_size: int, started: float) -> tuple[datetime, datetime, int]:
    first = last = None
    rows = 0
    for row in _iter_ticks(paths, batch_size):
        rows += 1
        ts = row["ts_utc"]
        first = ts if first is None else first
        last = ts
        if rows % PROGRESS_EVERY_ROWS == 0:
            _progress("ticks-bounds", rows, started)
    if first is None or last is None or rows == 0:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    _progress("ticks-bounds", rows, started)
    return first, last, rows


def _empty_recon() -> dict[str, Any]:
    return {
        "emitted_tick_count": 0,
        "zero_valid_omitted_rows": 0,
        "edge_rows": 0,
        "emitted_bars": 0,
        "edge_windows": 0,
        "zero_valid_omitted_windows": 0,
        "missing_windows": 0,
        "gap_reset_count": 0,
        "first_emitted_open_utc": None,
        "last_emitted_close_utc": None,
    }


def _note_emitted(recon: dict[str, Any], open_ts: datetime, close_ts: datetime) -> None:
    open_text = open_ts.isoformat().replace("+00:00", "Z")
    close_text = close_ts.isoformat().replace("+00:00", "Z")
    if recon["first_emitted_open_utc"] is None:
        recon["first_emitted_open_utc"] = open_text
    recon["last_emitted_close_utc"] = close_text


def _missing_between(previous_open: datetime | None, current_open: datetime, minutes: int, first: datetime, last: datetime) -> int:
    if previous_open is None:
        return 0
    missing = 0
    cursor = previous_open + timedelta(minutes=minutes)
    while cursor < current_open:
        if _covered(cursor, _window_close(cursor, minutes), first, last):
            missing += 1
        cursor += timedelta(minutes=minutes)
    return missing


def _iter_generated_m1(output: Path, batch_size: int) -> Iterator[dict[str, Any]]:
    import pyarrow.parquet as pq

    folder = output / "bars" / "1m"
    for path in sorted(folder.glob("*.parquet")):
        parquet = pq.ParquetFile(path)
        for batch in parquet.iter_batches(batch_size=batch_size):
            for row in batch.to_pylist():
                row["ts_open_utc"] = _as_utc(row["ts_open_utc"])
                yield row


def _compare_overlap(staging: Path, broker_path: Path, batch_size: int) -> dict[str, Any]:
    generated = _iter_generated_m1(staging, batch_size)
    broker = iter_broker_m1(broker_path)
    current_bar = next(generated, None)
    current_broker = next(broker, None)
    overlap = 0
    unmatched_generated = 0
    unmatched_broker = 0
    edge_generated = 0
    edge_broker = 0
    missing_generated = 0
    missing_broker = 0
    generated_first = generated_last = None
    broker_first = broker_last = None
    candidates = {
        side: {
            "ohlc_exact": 0,
            "open_exact": 0,
            "high_exact": 0,
            "low_exact": 0,
            "close_exact": 0,
            "abs_diff_sum": Decimal("0"),
            "abs_diff_max": Decimal("0"),
            "ohlc_mismatch": 0,
        }
        for side in ("bid", "ask", "mid")
    }
    tickvol_exact = 0
    tickvol_mismatch = 0
    spread_pairs = 0
    broker_spread_sum = 0
    broker_spread_min: int | None = None
    broker_spread_max: int | None = None
    candidate_spread_sum = Decimal("0")
    candidate_spread_min: Decimal | None = None
    candidate_spread_max: Decimal | None = None
    while current_bar is not None or current_broker is not None:
        if current_bar is not None:
            generated_first = current_bar["ts_open_utc"] if generated_first is None else generated_first
            generated_last = current_bar["ts_open_utc"]
        if current_broker is not None:
            broker_first = current_broker["ts_open_utc"] if broker_first is None else broker_first
            broker_last = current_broker["ts_open_utc"]
        if current_bar is None:
            unmatched_broker += 1
            if generated_first is not None and generated_last is not None and generated_first <= current_broker["ts_open_utc"] <= generated_last:
                missing_broker += 1
            else:
                edge_broker += 1
            current_broker = next(broker, None)
            continue
        if current_broker is None:
            unmatched_generated += 1
            if broker_first is not None and broker_last is not None and broker_first <= current_bar["ts_open_utc"] <= broker_last:
                missing_generated += 1
            else:
                edge_generated += 1
            current_bar = next(generated, None)
            continue
        bar_ts = current_bar["ts_open_utc"]
        broker_ts = current_broker["ts_open_utc"]
        if bar_ts < broker_ts:
            unmatched_generated += 1
            if broker_first is not None and broker_last is not None and broker_first <= bar_ts <= broker_last:
                missing_generated += 1
            else:
                edge_generated += 1
            current_bar = next(generated, None)
            continue
        if broker_ts < bar_ts:
            unmatched_broker += 1
            if generated_first is not None and generated_last is not None and generated_first <= broker_ts <= generated_last:
                missing_broker += 1
            else:
                edge_broker += 1
            current_broker = next(broker, None)
            continue
        overlap += 1
        for side in ("bid", "ask", "mid"):
            exact = True
            side_abs = Decimal("0")
            for field, broker_field in (("open", "open"), ("high", "high"), ("low", "low"), ("close", "close")):
                left = _decimal(current_bar[f"{side}_{field}"])
                right = current_broker[broker_field]
                diff = abs(left - right)
                side_abs += diff
                if left == right:
                    candidates[side][f"{field}_exact"] += 1
                else:
                    exact = False
            candidates[side]["abs_diff_sum"] += side_abs
            if side_abs > candidates[side]["abs_diff_max"]:
                candidates[side]["abs_diff_max"] = side_abs
            if exact:
                candidates[side]["ohlc_exact"] += 1
            else:
                candidates[side]["ohlc_mismatch"] += 1
        if int(current_bar["tick_count"]) == int(current_broker["tickvol"]):
            tickvol_exact += 1
        else:
            tickvol_mismatch += 1
        raw_spread = int(current_broker["spread"])
        candidate_spread = _decimal(current_bar["ask_close"]) - _decimal(current_bar["bid_close"])
        broker_spread_sum += raw_spread
        broker_spread_min = raw_spread if broker_spread_min is None else min(broker_spread_min, raw_spread)
        broker_spread_max = raw_spread if broker_spread_max is None else max(broker_spread_max, raw_spread)
        candidate_spread_sum += candidate_spread
        candidate_spread_min = candidate_spread if candidate_spread_min is None else min(candidate_spread_min, candidate_spread)
        candidate_spread_max = candidate_spread if candidate_spread_max is None else max(candidate_spread_max, candidate_spread)
        spread_pairs += 1
        current_bar = next(generated, None)
        current_broker = next(broker, None)

    def _rate(count: int) -> float | None:
        return None if overlap == 0 else count / overlap

    status = reasons.OVERLAP_NONE if overlap == 0 else reasons.OVERLAP_REPORTED
    return {
        "comparison_status": status,
        "overlap_windows": overlap,
        "unmatched_generated_m1": unmatched_generated,
        "unmatched_broker_m1": unmatched_broker,
        "edge_generated_m1": edge_generated,
        "edge_broker_m1": edge_broker,
        "missing_generated_m1": missing_generated,
        "missing_broker_m1": missing_broker,
        "basis": reasons.BASIS_UNCONFIRMED,
        "spread_units": reasons.SPREAD_UNIT_UNCONFIRMED,
        "candidates": {
            side: {
                **candidates[side],
                "ohlc_match_rate": _rate(candidates[side]["ohlc_exact"]),
            }
            for side in candidates
        },
        "discrepancy_classes": {
            "ohlc_mismatch": {side: candidates[side]["ohlc_mismatch"] for side in candidates},
            "tickvol_mismatch": tickvol_mismatch,
            "edge_generated_m1": edge_generated,
            "edge_broker_m1": edge_broker,
            "missing_generated_m1": missing_generated,
            "missing_broker_m1": missing_broker,
        },
        "tickvol_vs_tick_count_exact": tickvol_exact,
        "tickvol_match_rate": _rate(tickvol_exact),
        "spread_pairs_reported": spread_pairs,
        "broker_spread_raw": {
            "count": spread_pairs,
            "sum": broker_spread_sum,
            "min": broker_spread_min,
            "max": broker_spread_max,
        },
        "candidate_close_spread": {
            "count": spread_pairs,
            "sum": candidate_spread_sum,
            "min": candidate_spread_min,
            "max": candidate_spread_max,
            "units": "price",
        },
        "notes": [
            "Broker M1 price basis is unconfirmed; numeric comparison is diagnostic only.",
            "Broker SPREAD units and convention are unconfirmed; no converted match rate is reported.",
            "Comparison uses exact UTC window opens only; no nearest-join or forward-fill.",
            "abs_diff_max is the maximum, across overlapping windows, of the sum of absolute open, high, low and close differences for that candidate side. abs_diff_sum is the sum of those per-window OHLC absolute-difference totals.",
        ],
    }


def abort_report(code: str, *, started: float | None = None, timeframe: str | None = None) -> dict[str, Any]:
    rss, rss_reason = _peak_rss()
    report = {
        "ok": False,
        "technical_status": "ABORT",
        "reason_codes": [code],
        "research_eligible": False,
        "availability_time_verified": False,
        "rights_status": "UNKNOWN",
        "peak_rss_bytes": rss,
        "peak_rss_unavailable_reason": rss_reason,
        "elapsed_seconds": 0.0 if started is None else time.perf_counter() - started,
    }
    if timeframe is not None:
        report["affected_timeframe"] = timeframe
        report["reason_codes"] = [code, f"{code}_{timeframe}"]
    return report


def dumps_report(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, default=str) + "\n"


def build_bars(
    *,
    ticks_dataset: str,
    expected_dataset_id: str,
    ticks_sha256: str,
    broker_m1: str,
    broker_m1_sha256: str,
    output: str,
    source_timezone: str,
    batch_size: int = DEFAULT_BATCH_SIZE,
    threads: int = 1,
) -> tuple[dict[str, Any], int]:
    started = time.perf_counter()
    staging: Path | None = None
    writers: dict[str, DayBarWriter] = {}
    output_path = Path(output)
    dataset_path = Path(ticks_dataset)
    broker_path = Path(broker_m1)
    try:
        pyarrow_version = _require_pyarrow()
        if source_timezone != TIMEZONE_CONTRACT:
            raise BuildAbort(reasons.TIMEZONE_CONTRACT_DENIED)
        for digest in (expected_dataset_id, ticks_sha256, broker_m1_sha256):
            if not DIGEST_RE.fullmatch(digest):
                raise BuildAbort(reasons.DIGEST_SYNTAX)
        if output_path.exists():
            raise BuildAbort(reasons.OUTPUT_EXISTS)
        if _is_inside(output_path, dataset_path) or output_path.resolve() == dataset_path.resolve():
            raise BuildAbort(reasons.OUTPUT_INSIDE_INPUT)
        verified = _verify_tick_dataset(dataset_path, expected_dataset_id, ticks_sha256)
        if not broker_path.is_file():
            raise BuildAbort(reasons.INPUT_MISSING)
        broker_digest = hash_file(broker_path)
        if broker_digest.lower() != broker_m1_sha256.lower():
            raise BuildAbort(reasons.BROKER_M1_INVALID)
        # Validate broker structure before publication.
        broker_rows = 0
        for _ in iter_broker_m1(broker_path):
            broker_rows += 1

        from quantdata.bars.columnar import scan_bounds_vectorized
        from quantdata.bars.duckdb_agg import aggregate_higher, aggregate_m1, require_duckdb, validate_canonical_ticks

        duckdb_version = require_duckdb()
        if threads < 1:
            raise BuildAbort(reasons.CLI_INVALID)
        first_utc, last_utc, source_rows = scan_bounds_vectorized(verified["tick_files"], batch_size, started)
        if source_rows != verified["accepted"]:
            raise BuildAbort(reasons.INPUT_INTEGRITY)

        staging_path = output_path.with_name(f"{output_path.name}.staging-{os.getpid()}")
        if staging_path.exists():
            raise BuildAbort(reasons.OUTPUT_EXISTS)
        staging_path.mkdir(parents=True)
        staging = staging_path
        writers = {name: DayBarWriter(staging, name) for name, _ in TIMEFRAMES}
        recon = {name: _empty_recon() for name, _ in TIMEFRAMES}
        previous_opens: dict[str, datetime | None] = {name: None for name, _ in TIMEFRAMES}
        processed = source_rows
        gap_resets = validate_canonical_ticks(verified["tick_files"], threads=threads)
        minute_summaries = aggregate_m1(verified["tick_files"], threads=threads)

        emitted_m1: list[dict[str, Any]] = []
        counted_minutes: list[dict[str, Any]] = []
        higher_minutes: dict[str, list[dict[str, Any]]] = {name: [] for name, span in TIMEFRAMES if span > 1}

        def close_minute_summary(summary: dict[str, Any]) -> None:
            emitted = None
            recon["1m"]["missing_windows"] += _missing_between(
                previous_opens["1m"], summary["open_ts"], 1, first_utc, last_utc
            )
            previous_opens["1m"] = summary["open_ts"]
            recon["1m"]["gap_reset_count"] += summary["gap_reset_count"]
            if not _covered(summary["open_ts"], summary["close_ts"], first_utc, last_utc):
                recon["1m"]["edge_rows"] += summary["tick_count"]
                recon["1m"]["edge_windows"] += 1
            elif summary["valid_tick_count"] == 0:
                recon["1m"]["zero_valid_omitted_rows"] += summary["tick_count"]
                recon["1m"]["zero_valid_omitted_windows"] += 1
            else:
                emitted = {
                    "timeframe": "1m",
                    "ts_open_utc": summary["open_ts"],
                    "ts_close_utc": summary["close_ts"],
                    "available_at_utc": summary["close_ts"],
                    "tick_count": summary["tick_count"],
                    "valid_tick_count": summary["valid_tick_count"],
                    "partial_tick_count": summary["partial_tick_count"],
                    "gap_reset_count": summary["gap_reset_count"],
                    "zero_valid_m1_tick_count": 0,
                    "observed_m1_count": 1,
                    "nominal_m1_count": 1,
                    "bid_open": summary["bid_open"],
                    "bid_high": summary["bid_high"],
                    "bid_low": summary["bid_low"],
                    "bid_close": summary["bid_close"],
                    "ask_open": summary["ask_open"],
                    "ask_high": summary["ask_high"],
                    "ask_low": summary["ask_low"],
                    "ask_close": summary["ask_close"],
                    "mid_open": summary["mid_open"],
                    "mid_high": summary["mid_high"],
                    "mid_low": summary["mid_low"],
                    "mid_close": summary["mid_close"],
                }
                writers["1m"].append(emitted)
                emitted_m1.append(emitted)
                recon["1m"]["emitted_tick_count"] += summary["tick_count"]
                recon["1m"]["emitted_bars"] += 1
                _note_emitted(recon["1m"], summary["open_ts"], summary["close_ts"])
            counted_minutes.append(
                {
                    "open_ts": summary["open_ts"],
                    "tick_count": summary["tick_count"],
                    "valid_tick_count": summary["valid_tick_count"],
                    "partial_tick_count": summary["partial_tick_count"],
                    "gap_reset_count": summary["gap_reset_count"],
                    "emitted": emitted is not None,
                }
            )
            for name, span in TIMEFRAMES:
                if span == 1:
                    continue
                higher_minutes[name].append(counted_minutes[-1])

        for summary in minute_summaries:
            close_minute_summary(summary)
        higher_bars = {
            name: {
                row["open_ts"]: row
                for row in aggregate_higher(emitted_m1, counted_minutes, name, span, threads=threads)
            }
            for name, span in TIMEFRAMES
            if span > 1
        }
        for name, span in TIMEFRAMES:
            if span == 1:
                continue
            windows: dict[datetime, dict[str, int]] = {}
            order: list[datetime] = []
            for item in higher_minutes[name]:
                open_ts = _floor_window(item["open_ts"], span)
                if open_ts not in windows:
                    windows[open_ts] = {
                        "source_rows": 0,
                        "gap_reset_count": 0,
                        "observed_m1_count": 0,
                    }
                    order.append(open_ts)
                windows[open_ts]["source_rows"] += item["tick_count"]
                windows[open_ts]["gap_reset_count"] += item["gap_reset_count"]
                if item["emitted"]:
                    windows[open_ts]["observed_m1_count"] += 1
            for open_ts in order:
                close_ts = _window_close(open_ts, span)
                stats = windows[open_ts]
                recon[name]["missing_windows"] += _missing_between(
                    previous_opens[name], open_ts, span, first_utc, last_utc
                )
                previous_opens[name] = open_ts
                recon[name]["gap_reset_count"] += stats["gap_reset_count"]
                if not _covered(open_ts, close_ts, first_utc, last_utc):
                    recon[name]["edge_rows"] += stats["source_rows"]
                    recon[name]["edge_windows"] += 1
                elif stats["observed_m1_count"] == 0:
                    recon[name]["zero_valid_omitted_rows"] += stats["source_rows"]
                    recon[name]["zero_valid_omitted_windows"] += 1
                else:
                    bar = higher_bars[name][open_ts]
                    writers[name].append(
                        {
                            "timeframe": name,
                            "ts_open_utc": open_ts,
                            "ts_close_utc": close_ts,
                            "available_at_utc": close_ts,
                            "tick_count": bar["tick_count"],
                            "valid_tick_count": bar["valid_tick_count"],
                            "partial_tick_count": bar["partial_tick_count"],
                            "gap_reset_count": bar["gap_reset_count"],
                            "zero_valid_m1_tick_count": bar["zero_valid_m1_tick_count"],
                            "observed_m1_count": bar["observed_m1_count"],
                            "nominal_m1_count": bar["nominal_m1_count"],
                            "bid_open": bar["bid_open"],
                            "bid_high": bar["bid_high"],
                            "bid_low": bar["bid_low"],
                            "bid_close": bar["bid_close"],
                            "ask_open": bar["ask_open"],
                            "ask_high": bar["ask_high"],
                            "ask_low": bar["ask_low"],
                            "ask_close": bar["ask_close"],
                            "mid_open": bar["mid_open"],
                            "mid_high": bar["mid_high"],
                            "mid_low": bar["mid_low"],
                            "mid_close": bar["mid_close"],
                        }
                    )
                    recon[name]["emitted_tick_count"] += bar["tick_count"]
                    recon[name]["emitted_bars"] += 1
                    _note_emitted(recon[name], open_ts, close_ts)
        for writer in writers.values():
            writer.close()
        _progress("ticks-bars", processed, started)

        for name, _ in TIMEFRAMES:
            total = (
                recon[name]["emitted_tick_count"]
                + recon[name]["zero_valid_omitted_rows"]
                + recon[name]["edge_rows"]
            )
            if total != source_rows:
                raise BuildAbort(reasons.INPUT_INTEGRITY, f"{name} reconciliation failed")
            if recon[name]["emitted_bars"] == 0:
                raise BuildAbort(reasons.NO_BARS, name, timeframe=name)

        comparison = _compare_overlap(staging, broker_path, batch_size)
        comparison_path = staging / "comparison_report.json"
        comparison_path.write_text(json.dumps(comparison, indent=2, default=str) + "\n", encoding="utf-8")

        bar_files: list[dict[str, Any]] = []
        for name, _ in TIMEFRAMES:
            writer = writers[name]
            for path in writer.files:
                rel = f"bars/{name}/{path.name}"
                bar_files.append(
                    {
                        "path": rel,
                        "bytes": path.stat().st_size,
                        "sha256": sha256_file(path),
                        "rows": writer.row_counts[path.name],
                    }
                )
        dataset_id = _canonical_dataset_id(bar_files)
        elapsed = time.perf_counter() - started
        rss, rss_reason = _peak_rss()
        quality = {
            "source_rows": source_rows,
            "first_ts_utc": first_utc.isoformat().replace("+00:00", "Z"),
            "last_ts_utc": last_utc.isoformat().replace("+00:00", "Z"),
            "reconciliation": recon,
            "gap_reset_count": gap_resets,
            "derived_coverage": {
                name: {
                    "first_emitted_open_utc": recon[name]["first_emitted_open_utc"],
                    "last_emitted_close_utc": recon[name]["last_emitted_close_utc"],
                }
                for name, _ in TIMEFRAMES
            },
            "broker_m1_rows": broker_rows,
            "comparison_status": comparison["comparison_status"],
            "wall_time_seconds": elapsed,
            "rows_per_second": (source_rows / elapsed) if elapsed else None,
            "peak_rss_bytes": rss,
            "peak_rss_unavailable_reason": rss_reason,
            "research_eligible": False,
            "availability_time_verified": False,
            "rights_status": "UNKNOWN",
        }
        quality_path = staging / "quality_report.json"
        quality_path.write_text(json.dumps(quality, indent=2, default=str) + "\n", encoding="utf-8")
        inventory = list(bar_files)
        for extra in (comparison_path, quality_path):
            inventory.append({"path": extra.name, "bytes": extra.stat().st_size, "sha256": sha256_file(extra)})
        manifest = {
            "dataset_id": dataset_id,
            "parent_dataset_id": verified["dataset_id"],
            "parent_manifest_sha256": verified["manifest_sha256"],
            "broker_m1_sha256": broker_digest,
            "source_id": SOURCE_ID,
            "timezone_contract": TIMEZONE_CONTRACT,
            "python_version": sys.version.split()[0],
            "pyarrow_version": pyarrow_version,
            "duckdb_version": duckdb_version,
            "batch_size": batch_size,
            "duckdb_threads": threads,
            "coverage": quality["first_ts_utc"] and {
                "first_ts_utc": quality["first_ts_utc"],
                "last_ts_utc": quality["last_ts_utc"],
            },
            "research_eligible": False,
            "availability_time_verified": False,
            "rights_status": "UNKNOWN",
            "files": inventory,
        }
        manifest_path = staging / "dataset_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, default=str) + "\n", encoding="utf-8")
        sums = [f"{item['sha256']}  {item['path']}" for item in inventory]
        sums.append(f"{sha256_file(manifest_path)}  dataset_manifest.json")
        (staging / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
        quality["peak_disk_bytes"] = sum(path.stat().st_size for path in staging.rglob("*") if path.is_file())
        quality_path.write_text(json.dumps(quality, indent=2, default=str) + "\n", encoding="utf-8")
        for item in inventory:
            if item["path"] == "quality_report.json":
                item["bytes"] = quality_path.stat().st_size
                item["sha256"] = sha256_file(quality_path)
        manifest["files"] = inventory
        manifest_path.write_text(json.dumps(manifest, indent=2, default=str) + "\n", encoding="utf-8")
        sums = [f"{item['sha256']}  {item['path']}" for item in inventory]
        sums.append(f"{sha256_file(manifest_path)}  dataset_manifest.json")
        (staging / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
        staging.rename(output_path)
        staging = None
        report = {
            "ok": True,
            "technical_status": "PASS",
            "reason_codes": [comparison["comparison_status"], reasons.BASIS_UNCONFIRMED, reasons.SPREAD_UNIT_UNCONFIRMED],
            "comparison_status": comparison["comparison_status"],
            "dataset_id": dataset_id,
            "parent_dataset_id": verified["dataset_id"],
            "source_rows": source_rows,
            "reconciliation": recon,
            "comparison": comparison,
            "elapsed_seconds": elapsed,
            "rows_per_second": quality["rows_per_second"],
            "peak_rss_bytes": rss,
            "peak_disk_bytes": quality["peak_disk_bytes"],
            "research_eligible": False,
            "availability_time_verified": False,
            "rights_status": "UNKNOWN",
        }
        return report, 0
    except BuildAbort as exc:
        return abort_report(exc.code, started=started, timeframe=exc.timeframe), 2
    except BrokerM1Error as exc:
        return abort_report(exc.code, started=started), 2
    except KeyboardInterrupt:
        return abort_report(reasons.RUN_INTERRUPTED, started=started), 2
    except Exception:
        return abort_report(reasons.RUN_INTERRUPTED, started=started), 2
    finally:
        for writer in writers.values():
            writer.abort_close()
        if staging is not None and staging.exists() and not output_path.exists():
            shutil.rmtree(staging, ignore_errors=True)
