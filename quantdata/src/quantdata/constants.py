"""Pinned QD-002 contract constants. Fixture-only; no vendor acquisition."""

from __future__ import annotations

from datetime import timedelta

ADAPTER_VERSION = "0.1.0"
EVIDENCE_VERSION = "qd002-fixture-v1"
SOURCE_CONTRACT_ID = "fixture_dukascopy_bid_v1"

ALLOWED_SOURCE = "dukascopy"
ALLOWED_SYMBOL = "XAUUSD"
ALLOWED_INSTRUMENT = "spot_xauusd"
ALLOWED_PRICE_SIDE = "BID"
ALLOWED_TIMEFRAMES = ("5m", "15m", "1h")

# Declared modeled identity only. This adapter never acquires vendor data.
DECLARED_PROVIDER_INSTRUMENT_IDENTITY = "INSTRUMENT_FX_METALS_XAU_USD"
SOURCE_ACTUAL_FIXTURE = "fixture"
VOLUME_UNITS = "unknown"

CSV_HEADER = ("timestamp", "open", "high", "low", "close", "volume")
CSV_HEADER_LINE = "timestamp,open,high,low,close,volume"

MAX_INPUT_BYTES = 8 * 1024 * 1024
MAX_INPUT_ROWS = 10_000
MAX_RANGE = timedelta(days=31)

TIMEFRAME_DELTAS = {
    "5m": timedelta(minutes=5),
    "15m": timedelta(minutes=15),
    "1h": timedelta(hours=1),
}

DENIED_SOURCES = frozenset(
    {
        "yfinance",
        "gc=f",
        "gcf",
        "mixed",
        "unknown",
        "auto",
        "ctrader",
        "yahoo",
    }
)
DENIED_SYMBOLS = frozenset({"GC=F", "gc=f", "GCF", "XAUUSD=X"})

CALENDAR_KIND = "synthetic_expected_utc_grid"
