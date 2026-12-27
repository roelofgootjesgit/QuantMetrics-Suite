"""Deterministic synthetic XAUUSD bid/ask quotes for QLAB-003."""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path

SEED = 193003
INSTRUMENT = "XAUUSD"
FIRST_CLOSE = datetime(2024, 1, 2, 0, 5, tzinfo=timezone.utc)
N_CLOSES = 480
MISSING_CLOSE = datetime(2024, 1, 2, 12, 0, tzinfo=timezone.utc)
START_MID = Decimal("1900.00")
HALF_SPREAD = Decimal("0.10")
STEP_SIGMA = 0.05
QUOTE_OFFSETS = (timedelta(minutes=4), timedelta(minutes=3), timedelta(minutes=1))
M5 = timedelta(minutes=5)
TWOPLACES = Decimal("0.01")


def calendar_closes() -> tuple[datetime, ...]:
    return tuple(FIRST_CLOSE + i * M5 for i in range(N_CLOSES))


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(TWOPLACES, rounding=ROUND_HALF_EVEN)


def generate_quotes() -> list[tuple[datetime, Decimal, Decimal]]:
    """Return synthetic quotes. The walk steps only when a quote is emitted."""
    rng = random.Random(SEED)
    mid = START_MID
    rows: list[tuple[datetime, Decimal, Decimal]] = []
    closes = calendar_closes()
    for close in closes:
        if close == MISSING_CLOSE:
            continue
        for offset in QUOTE_OFFSETS:
            mid = _quantize(mid + Decimal(str(rng.gauss(0.0, STEP_SIGMA))))
            if mid <= HALF_SPREAD:
                mid = HALF_SPREAD + TWOPLACES
            stamp = close - offset
            rows.append((stamp, mid - HALF_SPREAD, mid + HALF_SPREAD))
    last_close = closes[-1]
    rows.append((last_close, rows[-1][1], rows[-1][2]))
    return rows


def write_quotes(path: str | Path) -> str:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = ["timestamp_utc,bid,ask"]
    for stamp, bid, ask in generate_quotes():
        iso = stamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        lines.append(f"{iso},{bid},{ask}")
    payload = ("\n".join(lines) + "\n").encode("utf-8")
    target.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()
