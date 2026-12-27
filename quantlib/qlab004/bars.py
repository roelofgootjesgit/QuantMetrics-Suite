"""Fail-closed offline M5 bar loader for QLAB-004."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

M5 = timedelta(minutes=5)
ALLOWED_PRICE_BASIS = frozenset({"BID", "ASK", "MID"})
ALLOWED_TIMESTAMP_LABEL = frozenset({"open", "close"})
REQUIRED_COLUMNS = ("timestamp_utc", "open", "high", "low", "close", "volume")


class BarLoadError(ValueError):
    """Raised when a bar file or its declared semantics are invalid."""


@dataclass(frozen=True)
class Bar:
    close_utc: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


@dataclass(frozen=True)
class BarSeries:
    bars: tuple[Bar, ...]
    calendar_closes_utc: tuple[datetime, ...]
    missing_closes_utc: tuple[datetime, ...]
    price_basis: str
    timestamp_label: str


def _parse_utc(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError as exc:
        raise BarLoadError(f"invalid timestamp: {value}") from exc
    if stamp.tzinfo is None:
        raise BarLoadError("naive timestamps are rejected")
    return stamp.astimezone(timezone.utc)


def _parse_decimal(value: str, field: str) -> Decimal:
    try:
        number = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise BarLoadError(f"invalid {field}: {value}") from exc
    if not number.is_finite():
        raise BarLoadError(f"non-finite {field}")
    return number


def load_bars(path: str | Path, *, price_basis: str, timestamp_label: str) -> BarSeries:
    target = Path(path)
    if target.suffix.lower() == ".parquet":
        raise BarLoadError("QLAB-004 fixture loader rejects Parquet; real data remains blocked")
    if price_basis not in ALLOWED_PRICE_BASIS:
        raise BarLoadError("price_basis must be BID, ASK, or MID")
    if timestamp_label not in ALLOWED_TIMESTAMP_LABEL:
        raise BarLoadError("timestamp_label must be open or close")

    with target.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or tuple(reader.fieldnames) != REQUIRED_COLUMNS:
            raise BarLoadError("bar CSV must have timestamp_utc,open,high,low,close,volume")
        bars: list[Bar] = []
        seen: set[datetime] = set()
        for row in reader:
            stamp = _parse_utc(row["timestamp_utc"])
            close_utc = stamp + M5 if timestamp_label == "open" else stamp
            if close_utc in seen:
                raise BarLoadError(f"duplicate close timestamp: {close_utc.isoformat()}")
            seen.add(close_utc)
            open_ = _parse_decimal(row["open"], "open")
            high = _parse_decimal(row["high"], "high")
            low = _parse_decimal(row["low"], "low")
            close = _parse_decimal(row["close"], "close")
            volume = _parse_decimal(row["volume"], "volume")
            if min(open_, high, low, close) <= 0:
                raise BarLoadError("OHLC prices must be positive")
            if volume < 0:
                raise BarLoadError("volume must be non-negative")
            if high < max(open_, close) or low > min(open_, close) or high < low:
                raise BarLoadError("OHLC invariants failed")
            bars.append(Bar(close_utc, open_, high, low, close, volume))

    if not bars:
        raise BarLoadError("bar file is empty")
    bars.sort(key=lambda bar: bar.close_utc)
    first = bars[0].close_utc
    last = bars[-1].close_utc
    calendar: list[datetime] = []
    cursor = first
    while cursor <= last:
        calendar.append(cursor)
        cursor += M5
    present = {bar.close_utc for bar in bars}
    missing = tuple(stamp for stamp in calendar if stamp not in present)
    return BarSeries(
        bars=tuple(bars),
        calendar_closes_utc=tuple(calendar),
        missing_closes_utc=missing,
        price_basis=price_basis,
        timestamp_label=timestamp_label,
    )
