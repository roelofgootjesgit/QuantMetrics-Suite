"""Frozen W4 bar Parquet schema and writer settings."""

from __future__ import annotations

TIMEFRAMES = (("1m", 1), ("5m", 5), ("15m", 15), ("1h", 60))
ROW_GROUP_SIZE = 10000
COMPRESSION = "zstd"
COMPRESSION_LEVEL = 3
DEFAULT_BATCH_SIZE = 10000


def bar_schema():
    import pyarrow as pa

    price = pa.decimal128(12, 5)
    mid = pa.decimal128(13, 6)
    ts = pa.timestamp("ms", tz="UTC")
    fields = [
        ("timeframe", pa.string()),
        ("ts_open_utc", ts),
        ("ts_close_utc", ts),
        ("available_at_utc", ts),
        ("bid_open", price),
        ("bid_high", price),
        ("bid_low", price),
        ("bid_close", price),
        ("ask_open", price),
        ("ask_high", price),
        ("ask_low", price),
        ("ask_close", price),
        ("mid_open", mid),
        ("mid_high", mid),
        ("mid_low", mid),
        ("mid_close", mid),
        ("tick_count", pa.int64()),
        ("valid_tick_count", pa.int64()),
        ("partial_tick_count", pa.int64()),
        ("gap_reset_count", pa.int64()),
        ("zero_valid_m1_tick_count", pa.int64()),
        ("observed_m1_count", pa.int64()),
        ("nominal_m1_count", pa.int64()),
    ]
    return pa.schema(fields)
