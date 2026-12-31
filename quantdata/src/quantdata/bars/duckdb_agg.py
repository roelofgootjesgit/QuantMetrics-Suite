"""DuckDB SQL aggregation for causal FTMO bars."""

from __future__ import annotations

import errno
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from quantdata.bars import reasons

DUCKDB_PIN = "1.4.5"
DUCKDB_MEMORY_LIMIT = "2GB"

# DuckDB 1.4.5 needs pytz to materialize TIMESTAMPTZ in Python. Convert to naive UTC
# in SQL so aggregation stays on the installed wheel without extra packages.
UTC_TS = "timezone('UTC', ts_utc)"

M1_SQL = f"""
SELECT
  date_trunc('minute', {UTC_TS}) AS open_utc,
  count(*)::BIGINT AS tick_count,
  sum(CASE WHEN quote_state_valid THEN 1 ELSE 0 END)::BIGINT AS valid_tick_count,
  sum(CASE WHEN quote_state_valid THEN 0 ELSE 1 END)::BIGINT AS partial_tick_count,
  sum(CASE WHEN state_reset THEN 1 ELSE 0 END)::BIGINT AS gap_reset_count,
  first(bid_state ORDER BY source_row) FILTER (WHERE quote_state_valid) AS bid_open,
  max(bid_state) FILTER (WHERE quote_state_valid) AS bid_high,
  min(bid_state) FILTER (WHERE quote_state_valid) AS bid_low,
  last(bid_state ORDER BY source_row) FILTER (WHERE quote_state_valid) AS bid_close,
  first(ask_state ORDER BY source_row) FILTER (WHERE quote_state_valid) AS ask_open,
  max(ask_state) FILTER (WHERE quote_state_valid) AS ask_high,
  min(ask_state) FILTER (WHERE quote_state_valid) AS ask_low,
  last(ask_state ORDER BY source_row) FILTER (WHERE quote_state_valid) AS ask_close,
  first(mid_state ORDER BY source_row) FILTER (WHERE quote_state_valid) AS mid_open,
  max(mid_state) FILTER (WHERE quote_state_valid) AS mid_high,
  min(mid_state) FILTER (WHERE quote_state_valid) AS mid_low,
  last(mid_state ORDER BY source_row) FILTER (WHERE quote_state_valid) AS mid_close
FROM ticks
GROUP BY 1
ORDER BY 1
"""

_DISK_ERRNOS = {
    errno.EIO,
    errno.ENOSPC,
    errno.EROFS,
    getattr(errno, "EDQUOT", -1),
    getattr(errno, "ENOENT", -1),
}


def require_duckdb() -> str:
    from quantdata.bars.engine import BuildAbort

    try:
        import duckdb
    except ImportError as exc:
        raise BuildAbort(reasons.IMPORT_DEPENDENCY_MISSING) from exc
    if duckdb.__version__ != DUCKDB_PIN:
        raise BuildAbort(reasons.IMPORT_DEPENDENCY_MISSING)
    return duckdb.__version__


def _caused_by_interrupt(exc: BaseException) -> bool:
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, KeyboardInterrupt) or type(current).__name__ == "InterruptException":
            return True
        current = current.__cause__
    return False


def classify_runtime_error(exc: BaseException) -> str:
    name = type(exc).__name__
    module = type(exc).__module__
    if isinstance(exc, MemoryError) or name == "OutOfMemoryException":
        return reasons.MEMORY_EXHAUSTED
    if _caused_by_interrupt(exc):
        return reasons.RUN_INTERRUPTED
    if isinstance(exc, OSError) and getattr(exc, "errno", None) in _DISK_ERRNOS:
        return reasons.DISK_IO_ERROR
    if name in {"IOException", "PermissionException"}:
        return reasons.DISK_IO_ERROR
    if module.startswith("duckdb") or module.startswith("_duckdb"):
        return reasons.ENGINE_ERROR
    if isinstance(exc, OSError):
        return reasons.DISK_IO_ERROR
    return reasons.ENGINE_ERROR


def raise_classified(exc: BaseException) -> None:
    from quantdata.bars.engine import BuildAbort

    if isinstance(exc, BuildAbort):
        raise exc
    raise BuildAbort(classify_runtime_error(exc)) from exc


def _sql_path(path: Path) -> str:
    return str(path).replace("\\", "/").replace("'", "''")


def _connect(threads: int, temp_directory: Path, memory_limit: str = DUCKDB_MEMORY_LIMIT):
    import duckdb

    temp_directory.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET threads TO {int(threads)}")
    con.execute("SET TimeZone = 'UTC'")
    con.execute(f"SET memory_limit = '{memory_limit}'")
    con.execute(f"SET temp_directory = '{_sql_path(temp_directory)}'")
    return con


def _register_ticks(con, paths: list[Path]) -> None:
    files = [str(path) for path in paths]
    con.read_parquet(files, hive_partitioning=False).create_view("ticks", replace=True)


def validate_canonical_ticks(
    paths: list[Path],
    threads: int = 1,
    *,
    temp_directory: Path,
    memory_limit: str = DUCKDB_MEMORY_LIMIT,
) -> int:
    from quantdata.bars.engine import BuildAbort

    require_duckdb()
    con = _connect(threads, temp_directory, memory_limit)
    try:
        _register_ticks(con, paths)
        nulls = con.execute(
            """
            SELECT count(*) FROM ticks
            WHERE ts_utc IS NULL
               OR source_row IS NULL
               OR quote_state_valid IS NULL
               OR state_reset IS NULL
            """
        ).fetchone()[0]
        if int(nulls) != 0:
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        missing_state = con.execute(
            """
            SELECT count(*) FROM ticks
            WHERE quote_state_valid
              AND (bid_state IS NULL OR ask_state IS NULL OR mid_state IS NULL)
            """
        ).fetchone()[0]
        if int(missing_state) != 0:
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        crossed = con.execute(
            """
            SELECT count(*) FROM ticks
            WHERE quote_state_valid AND ask_state < bid_state
            """
        ).fetchone()[0]
        if int(crossed) != 0:
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        resets = con.execute("SELECT coalesce(sum(CASE WHEN state_reset THEN 1 ELSE 0 END), 0) FROM ticks").fetchone()[0]
        return int(resets)
    except Exception as exc:
        raise_classified(exc)
        raise
    finally:
        con.close()


def _dec(value: Any) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def aggregate_m1(
    paths: list[Path],
    threads: int = 1,
    *,
    temp_directory: Path,
    memory_limit: str = DUCKDB_MEMORY_LIMIT,
) -> list[dict[str, Any]]:
    from quantdata.bars.engine import _as_utc, _window_close

    require_duckdb()
    con = _connect(threads, temp_directory, memory_limit)
    try:
        _register_ticks(con, paths)
        rows = con.execute(M1_SQL).fetchall()
        columns = [item[0] for item in con.description]
    except Exception as exc:
        raise_classified(exc)
        raise
    finally:
        con.close()
    minutes: list[dict[str, Any]] = []
    for raw in rows:
        item = dict(zip(columns, raw))
        open_ts = _as_utc(item["open_utc"])
        minutes.append(
            {
                "open_ts": open_ts,
                "close_ts": _window_close(open_ts, 1),
                "tick_count": int(item["tick_count"]),
                "valid_tick_count": int(item["valid_tick_count"]),
                "partial_tick_count": int(item["partial_tick_count"]),
                "gap_reset_count": int(item["gap_reset_count"]),
                "bid_open": _dec(item["bid_open"]),
                "bid_high": _dec(item["bid_high"]),
                "bid_low": _dec(item["bid_low"]),
                "bid_close": _dec(item["bid_close"]),
                "ask_open": _dec(item["ask_open"]),
                "ask_high": _dec(item["ask_high"]),
                "ask_low": _dec(item["ask_low"]),
                "ask_close": _dec(item["ask_close"]),
                "mid_open": _dec(item["mid_open"]),
                "mid_high": _dec(item["mid_high"]),
                "mid_low": _dec(item["mid_low"]),
                "mid_close": _dec(item["mid_close"]),
            }
        )
    return minutes
