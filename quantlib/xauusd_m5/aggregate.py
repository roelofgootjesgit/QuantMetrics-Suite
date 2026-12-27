"""Causal M5 aggregation for one XAUUSD quote stream."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from xauusd_m5.errors import AdapterError
from xauusd_m5.quotes import Quote

M5 = timedelta(minutes=5)


@dataclass(frozen=True)
class M5Bar:
    close_utc: datetime
    first_tick_utc: datetime
    last_tick_utc: datetime
    tick_count: int
    bid_open: Decimal
    bid_high: Decimal
    bid_low: Decimal
    bid_close: Decimal
    ask_open: Decimal
    ask_high: Decimal
    ask_low: Decimal
    ask_close: Decimal
    spread_close: Decimal
    mid_close: Decimal


@dataclass(frozen=True)
class M5Result:
    bars: tuple[M5Bar, ...]
    missing_closes_utc: tuple[datetime, ...]
    calendar_closes_utc: tuple[datetime, ...]
    incomplete_tail: bool


def _as_utc(ts: datetime) -> datetime:
    return ts.astimezone(timezone.utc)


def window_close(ts: datetime) -> datetime:
    """Return the M5 close label for a quote. A quote at exactly t belongs to the next candle."""
    utc = _as_utc(ts)
    floored = utc.replace(second=0, microsecond=0, minute=(utc.minute // 5) * 5)
    return floored + M5


def _ohlc(values: list[Decimal]) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    return values[0], max(values), min(values), values[-1]


def aggregate_m5(quotes: tuple[Quote, ...] | list[Quote]) -> M5Result:
    """Aggregate quotes into causal M5 bars.

    Interval is [t-5min, t), labeled by close/availability t.
    Features at t use only quotes with timestamp < t.
    Empty complete windows stay missing. An unfinished last window is not emitted.
    """
    if not quotes:
        raise AdapterError("no quotes to aggregate")

    ordered = tuple(sorted(quotes, key=lambda quote: (quote.timestamp_utc, quote.source_index)))
    last_ts = ordered[-1].timestamp_utc
    buckets: dict[datetime, list[Quote]] = {}
    for quote in ordered:
        close = window_close(quote.timestamp_utc)
        buckets.setdefault(close, []).append(quote)

    complete_closes = sorted(close for close in buckets if last_ts >= close)
    incomplete_tail = any(close > last_ts for close in buckets)
    if not complete_closes:
        return M5Result(bars=(), missing_closes_utc=(), calendar_closes_utc=(), incomplete_tail=True)

    calendar: list[datetime] = []
    cursor = complete_closes[0]
    # A later quote proves every earlier M5 close is complete, even if that window is empty.
    last_complete = window_close(last_ts) - M5
    while cursor <= last_complete:
        calendar.append(cursor)
        cursor += M5

    bars: list[M5Bar] = []
    missing: list[datetime] = []
    for close in calendar:
        window_quotes = buckets.get(close, [])
        if not window_quotes:
            missing.append(close)
            continue
        bids = [quote.bid for quote in window_quotes]
        asks = [quote.ask for quote in window_quotes]
        bid_open, bid_high, bid_low, bid_close = _ohlc(bids)
        ask_open, ask_high, ask_low, ask_close = _ohlc(asks)
        bars.append(
            M5Bar(
                close_utc=close,
                first_tick_utc=window_quotes[0].timestamp_utc,
                last_tick_utc=window_quotes[-1].timestamp_utc,
                tick_count=len(window_quotes),
                bid_open=bid_open,
                bid_high=bid_high,
                bid_low=bid_low,
                bid_close=bid_close,
                ask_open=ask_open,
                ask_high=ask_high,
                ask_low=ask_low,
                ask_close=ask_close,
                spread_close=ask_close - bid_close,
                mid_close=(bid_close + ask_close) / Decimal(2),
            )
        )

    return M5Result(
        bars=tuple(bars),
        missing_closes_utc=tuple(missing),
        calendar_closes_utc=tuple(calendar),
        incomplete_tail=incomplete_tail,
    )
