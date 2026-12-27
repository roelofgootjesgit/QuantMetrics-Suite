"""Read-only paired bid/ask quote loader."""

from __future__ import annotations

import csv
import hashlib
import sys
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from xauusd_m5.errors import AdapterError

_REPO_ROOT = Path(__file__).resolve().parents[2]
_QUANTDATA_SRC = _REPO_ROOT / "quantdata" / "src"
if str(_QUANTDATA_SRC) not in sys.path:
    sys.path.insert(0, str(_QUANTDATA_SRC))

from quantdata.errors import QuantdataError  # noqa: E402
from quantdata.validation.decimals import parse_decimal  # noqa: E402
from quantdata.validation.timestamps import parse_aware_utc  # noqa: E402

QUOTE_HEADER = ("timestamp_utc", "bid", "ask")
QUOTE_HEADER_LINE = "timestamp_utc,bid,ask"


@dataclass(frozen=True)
class Quote:
    timestamp_utc: datetime
    bid: Decimal
    ask: Decimal
    source_index: int


@dataclass(frozen=True)
class QuoteBatch:
    path: str
    sha256: str
    quotes: tuple[Quote, ...]
    exact_duplicate_count: int


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_quotes(path: str | Path) -> QuoteBatch:
    """Load quotes from an immutable local CSV. The source file is not rewritten."""
    source = Path(path)
    raw = source.read_bytes()
    digest = sha256_bytes(raw)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AdapterError("quote file must be UTF-8") from exc

    lines = text.splitlines()
    if not lines:
        raise AdapterError("quote file is empty")
    if lines[0].strip() != QUOTE_HEADER_LINE:
        raise AdapterError("quote header must be timestamp_utc,bid,ask")

    parsed: list[Quote] = []
    reader = csv.reader(lines[1:])
    for index, row in enumerate(reader, start=2):
        if not row or all(cell.strip() == "" for cell in row):
            raise AdapterError(f"empty quote row at line {index}")
        if len(row) != 3:
            raise AdapterError(f"quote row at line {index} must have 3 columns")
        try:
            timestamp = parse_aware_utc(
                row[0],
                naive_code="TIMESTAMP_NAIVE",
                invalid_code="TIMESTAMP_INVALID",
            )
            bid = parse_decimal(row[1], field="bid")
            ask = parse_decimal(row[2], field="ask")
        except QuantdataError as exc:
            raise AdapterError(f"invalid quote at line {index}: {exc}") from exc
        if bid <= 0 or ask <= 0:
            raise AdapterError(f"nonpositive bid/ask at line {index}")
        if ask < bid:
            raise AdapterError(f"crossed quote at line {index}")
        parsed.append(Quote(timestamp_utc=timestamp, bid=bid, ask=ask, source_index=index))

    if not parsed:
        raise AdapterError("quote file has no data rows")

    parsed.sort(key=lambda quote: (quote.timestamp_utc, quote.source_index))
    deduped: list[Quote] = []
    duplicate_count = 0
    for quote in parsed:
        if not deduped:
            deduped.append(quote)
            continue
        previous = deduped[-1]
        if quote.timestamp_utc != previous.timestamp_utc:
            deduped.append(quote)
            continue
        if quote.bid == previous.bid and quote.ask == previous.ask:
            duplicate_count += 1
            continue
        raise AdapterError(
            f"conflicting quotes at {quote.timestamp_utc.isoformat()} without a proven source sequence"
        )

    after = source.read_bytes()
    if sha256_bytes(after) != digest:
        raise AdapterError("source quote file changed during read")

    return QuoteBatch(
        path=str(source),
        sha256=digest,
        quotes=tuple(deduped),
        exact_duplicate_count=duplicate_count,
    )
