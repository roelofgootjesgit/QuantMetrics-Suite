"""Frozen #197 FTMO tick source contract."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

SOURCE_ID = "ftmo_mt5_xauusd_ticks_v1"
TIMEZONE_CONTRACT = "ftmo_mt5_gmt2_us_dst_v1"
PYARROW_PIN = "23.0.1"
TICK_HEADER = ("<DATE>", "<TIME>", "<BID>", "<ASK>", "<LAST>", "<VOLUME>", "<FLAGS>")
TICK_HEADER_LINE = "\t".join(TICK_HEADER)
KNOWN_FLAG_MASK = 2 | 4 | 8 | 16 | 32 | 64
GAP_RESET = timedelta(seconds=900)
PRICE_SCALE = 5
VOLUME_SCALE = 8
DEFAULT_BLOCK_SIZE = 8 * 1024 * 1024
MIN_BLOCK_SIZE = 64 * 1024
MAX_BLOCK_SIZE = 64 * 1024 * 1024
HASH_BUFFER = 1024 * 1024

CONTRACT_START = datetime(2025, 12, 29, 0, 0, 0)
CONTRACT_END = datetime(2026, 12, 25, 0, 0, 0)
SPRING_REJECT_START = datetime(2026, 3, 8, 7, 0, 0)
SPRING_REJECT_END = datetime(2026, 3, 8, 11, 0, 0)
FALL_GMT3_END = datetime(2026, 11, 1, 8, 0, 0)
FALL_REJECT_END = datetime(2026, 11, 1, 10, 0, 0)

PRICE_QUANT = Decimal("0.00001")
VOLUME_QUANT = Decimal("0.00000001")
MID_QUANT = Decimal("0.000001")
