"""Deterministic synthetic XAUUSD M5 bars for QLAB-004."""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path

SEED = 195004
INSTRUMENT = "XAUUSD"
FIRST_CLOSE = datetime(2024, 1, 2, 0, 5, tzinfo=timezone.utc)
N_CLOSES = 480
MISSING_CLOSE = datetime(2024, 1, 2, 12, 0, tzinfo=timezone.utc)
START_CLOSE = Decimal("1900.00")
STEP_SIGMA = 0.05
WICK = Decimal("0.10")
M5 = timedelta(minutes=5)
TWOPLACES = Decimal("0.01")


def calendar_closes() -> tuple[datetime, ...]:
    return tuple(FIRST_CLOSE + i * M5 for i in range(N_CLOSES))


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(TWOPLACES, rounding=ROUND_HALF_EVEN)


def generate_bars() -> list[tuple[datetime, Decimal, Decimal, Decimal, Decimal, Decimal]]:
    """Return synthetic close-labeled bars. The walk does not step on the missing close."""
    rng = random.Random(SEED)
    previous = START_CLOSE
    rows: list[tuple[datetime, Decimal, Decimal, Decimal, Decimal, Decimal]] = []
    for close_utc in calendar_closes():
        if close_utc == MISSING_CLOSE:
            continue
        close = _quantize(previous + Decimal(str(rng.gauss(0.0, STEP_SIGMA))))
        if close <= TWOPLACES:
            close = TWOPLACES
        open_ = previous
        high = max(open_, close) + WICK
        low = min(open_, close) - WICK
        if low <= TWOPLACES:
            low = TWOPLACES
        volume = Decimal("1.00")
        rows.append((close_utc, open_, high, low, close, volume))
        previous = close
    return rows


def write_bars(path: str | Path, timestamp_label: str = "close") -> str:
    if timestamp_label not in {"open", "close"}:
        raise ValueError("timestamp_label must be open or close")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = ["timestamp_utc,open,high,low,close,volume"]
    shift = M5 if timestamp_label == "open" else timedelta(0)
    for close_utc, open_, high, low, close, volume in generate_bars():
        stamp = close_utc - shift
        iso = stamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        lines.append(f"{iso},{open_},{high},{low},{close},{volume}")
    payload = ("\n".join(lines) + "\n").encode("utf-8")
    target.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()
