"""DuckDB SQL aggregation for causal FTMO bars."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from quantdata.bars import reasons

DUCKDB_PIN = "1.4.5"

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


def _map_duckdb_error(exc: Exception) -> None:
    from quantdata.bars.engine import BuildAbort

    module = type(exc).__module__
    if module.startswith("duckdb") or module.startswith("_duckdb"):
        raise BuildAbort(reasons.INPUT_INTEGRITY) from exc
    raise exc


def require_duckdb() -> str:
    from quantdata.bars.engine import BuildAbort

    try:
        import duckdb
    except ImportError as exc:
        raise BuildAbort(reasons.IMPORT_DEPENDENCY_MISSING) from exc
    if duckdb.__version__ != DUCKDB_PIN:
        raise BuildAbort(reasons.IMPORT_DEPENDENCY_MISSING)
    return duckdb.__version__


def _connect(threads: int):
    import duckdb

    con = duckdb.connect()
    con.execute(f"SET threads TO {int(threads)}")
    con.execute("SET TimeZone = 'UTC'")
    return con


def _register_ticks(con, paths: list[Path]) -> None:
    files = [str(path) for path in paths]
    con.read_parquet(files, hive_partitioning=False).create_view("ticks", replace=True)


def validate_canonical_ticks(paths: list[Path], threads: int = 1) -> int:
    from quantdata.bars.engine import BuildAbort

    require_duckdb()
    con = _connect(threads)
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
        from quantdata.bars.engine import BuildAbort

        if isinstance(exc, BuildAbort):
            raise
        _map_duckdb_error(exc)
        raise
    finally:
        con.close()


def _dec(value: Any) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def aggregate_m1(paths: list[Path], threads: int = 1) -> list[dict[str, Any]]:
    from quantdata.bars.engine import _as_utc, _window_close

    require_duckdb()
    con = _connect(threads)
    try:
        _register_ticks(con, paths)
        rows = con.execute(M1_SQL).fetchall()
        columns = [item[0] for item in con.description]
    except Exception as exc:
        from quantdata.bars.engine import BuildAbort

        if isinstance(exc, BuildAbort):
            raise
        _map_duckdb_error(exc)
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


def aggregate_higher(emitted_m1: list[dict[str, Any]], minutes: list[dict[str, Any]], timeframe: str, span: int, threads: int = 1) -> list[dict[str, Any]]:
    from quantdata.bars.engine import BuildAbort, _as_utc, _floor_window, _window_close

    require_duckdb()
    con = _connect(threads)
    try:
        con.execute(
            """
            CREATE TABLE emitted (
              ts_open_utc TIMESTAMP,
              bid_open DECIMAL(12,5), bid_high DECIMAL(12,5), bid_low DECIMAL(12,5), bid_close DECIMAL(12,5),
              ask_open DECIMAL(12,5), ask_high DECIMAL(12,5), ask_low DECIMAL(12,5), ask_close DECIMAL(12,5),
              mid_open DECIMAL(13,6), mid_high DECIMAL(13,6), mid_low DECIMAL(13,6), mid_close DECIMAL(13,6)
            )
            """
        )
        con.execute(
            """
            CREATE TABLE minutes (
              ts_open_utc TIMESTAMP,
              tick_count BIGINT,
              valid_tick_count BIGINT,
              partial_tick_count BIGINT,
              gap_reset_count BIGINT,
              emitted BOOLEAN
            )
            """
        )
        if emitted_m1:
            con.executemany(
                "INSERT INTO emitted VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        row["ts_open_utc"].replace(tzinfo=None),
                        row["bid_open"], row["bid_high"], row["bid_low"], row["bid_close"],
                        row["ask_open"], row["ask_high"], row["ask_low"], row["ask_close"],
                        row["mid_open"], row["mid_high"], row["mid_low"], row["mid_close"],
                    )
                    for row in emitted_m1
                ],
            )
        if minutes:
            con.executemany(
                "INSERT INTO minutes VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        row["open_ts"].replace(tzinfo=None),
                        row["tick_count"],
                        row["valid_tick_count"],
                        row["partial_tick_count"],
                        row["gap_reset_count"],
                        row["emitted"],
                    )
                    for row in minutes
                ],
            )
        bucket = f"time_bucket(INTERVAL '{span} minutes', ts_open_utc)"
        counts = {
            _as_utc(row[0].replace(tzinfo=timezone.utc) if row[0].tzinfo is None else row[0]): row
            for row in con.execute(
                f"""
                SELECT
                  {bucket} AS open_utc,
                  sum(tick_count)::BIGINT,
                  sum(valid_tick_count)::BIGINT,
                  sum(partial_tick_count)::BIGINT,
                  sum(gap_reset_count)::BIGINT,
                  sum(CASE WHEN valid_tick_count = 0 THEN tick_count ELSE 0 END)::BIGINT,
                  sum(CASE WHEN emitted THEN 1 ELSE 0 END)::BIGINT
                FROM minutes
                GROUP BY 1
                ORDER BY 1
                """
            ).fetchall()
        }
        ohlc_rows = con.execute(
            f"""
            SELECT
              {bucket} AS open_utc,
              first(bid_open ORDER BY ts_open_utc), max(bid_high), min(bid_low), last(bid_close ORDER BY ts_open_utc),
              first(ask_open ORDER BY ts_open_utc), max(ask_high), min(ask_low), last(ask_close ORDER BY ts_open_utc),
              first(mid_open ORDER BY ts_open_utc), max(mid_high), min(mid_low), last(mid_close ORDER BY ts_open_utc)
            FROM emitted
            GROUP BY 1
            ORDER BY 1
            """
        ).fetchall()
    except Exception as exc:
        from quantdata.bars.engine import BuildAbort

        if isinstance(exc, BuildAbort):
            raise
        _map_duckdb_error(exc)
        raise
    finally:
        con.close()
    out: list[dict[str, Any]] = []
    for raw in ohlc_rows:
        open_ts = raw[0]
        if open_ts.tzinfo is None:
            open_ts = open_ts.replace(tzinfo=timezone.utc)
        open_ts = _floor_window(_as_utc(open_ts), span)
        count_row = counts.get(open_ts)
        if count_row is None:
            raise BuildAbort(reasons.INPUT_INTEGRITY)
        out.append(
            {
                "timeframe": timeframe,
                "open_ts": open_ts,
                "close_ts": _window_close(open_ts, span),
                "bid_open": _dec(raw[1]),
                "bid_high": _dec(raw[2]),
                "bid_low": _dec(raw[3]),
                "bid_close": _dec(raw[4]),
                "ask_open": _dec(raw[5]),
                "ask_high": _dec(raw[6]),
                "ask_low": _dec(raw[7]),
                "ask_close": _dec(raw[8]),
                "mid_open": _dec(raw[9]),
                "mid_high": _dec(raw[10]),
                "mid_low": _dec(raw[11]),
                "mid_close": _dec(raw[12]),
                "tick_count": int(count_row[1]),
                "valid_tick_count": int(count_row[2]),
                "partial_tick_count": int(count_row[3]),
                "gap_reset_count": int(count_row[4]),
                "zero_valid_m1_tick_count": int(count_row[5]),
                "observed_m1_count": int(count_row[6]),
                "nominal_m1_count": span,
            }
        )
    return out
