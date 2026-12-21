"""Explicit Dukascopy-only fixture request contract."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from quantdata.constants import (
    ALLOWED_PRICE_SIDE,
    ALLOWED_SOURCE,
    ALLOWED_SYMBOL,
    ALLOWED_TIMEFRAMES,
    DENIED_SOURCES,
    DENIED_SYMBOLS,
    MAX_RANGE,
    SOURCE_CONTRACT_ID,
)
from quantdata.errors import QuantdataError
from quantdata.validation.timestamps import is_aligned, parse_aware_utc
from quantdata import reasons


@dataclass(frozen=True)
class FixtureRequest:
    input_locator: str
    calendar_locator: str
    source: str
    source_contract: str
    symbol: str
    price_side: str
    timeframe: str
    start_raw: str
    end_raw: str


@dataclass(frozen=True)
class BoundContract:
    request: FixtureRequest
    start_utc: datetime
    end_utc: datetime


def _norm(value: str | None) -> str:
    return "" if value is None else str(value).strip()


def bind_contract(request: FixtureRequest) -> BoundContract:
    codes: list[str] = []

    source = _norm(request.source)
    source_key = source.lower()
    if source == "":
        codes.append(reasons.CONTRACT_MISSING)
    elif source_key in {"unknown"}:
        codes.append(reasons.SOURCE_UNKNOWN)
    elif source_key in {"mixed"}:
        codes.append(reasons.SOURCE_MIXED)
    elif source_key != ALLOWED_SOURCE or source_key in DENIED_SOURCES:
        codes.append(reasons.SOURCE_DENIED)

    contract = _norm(request.source_contract)
    if contract == "":
        codes.append(reasons.CONTRACT_MISSING)
    elif contract != SOURCE_CONTRACT_ID:
        codes.append(reasons.CONTRACT_DENIED)

    symbol = _norm(request.symbol)
    if symbol == "":
        codes.append(reasons.CONTRACT_MISSING)
    elif symbol != ALLOWED_SYMBOL or symbol in DENIED_SYMBOLS or symbol.upper() in {
        item.upper() for item in DENIED_SYMBOLS
    }:
        codes.append(reasons.SYMBOL_DENIED)

    side = _norm(request.price_side)
    if side == "":
        codes.append(reasons.CONTRACT_MISSING)
    elif side != ALLOWED_PRICE_SIDE:
        codes.append(reasons.PRICE_SIDE_DENIED)

    timeframe = _norm(request.timeframe)
    if timeframe == "":
        codes.append(reasons.CONTRACT_MISSING)
    elif timeframe not in ALLOWED_TIMEFRAMES:
        codes.append(reasons.TIMEFRAME_DENIED)

    start_raw = _norm(request.start_raw)
    end_raw = _norm(request.end_raw)
    start_utc = None
    end_utc = None
    if start_raw == "" or end_raw == "":
        codes.append(reasons.RANGE_MISSING)
    else:
        try:
            start_utc = parse_aware_utc(
                start_raw,
                naive_code=reasons.RANGE_NAIVE,
                invalid_code=reasons.RANGE_INVALID,
            )
        except QuantdataError as exc:
            codes.extend(exc.reason_codes)
        try:
            end_utc = parse_aware_utc(
                end_raw,
                naive_code=reasons.RANGE_NAIVE,
                invalid_code=reasons.RANGE_INVALID,
            )
        except QuantdataError as exc:
            codes.extend(exc.reason_codes)

    if start_utc is not None and end_utc is not None:
        if start_utc >= end_utc:
            codes.append(reasons.RANGE_INVALID)
        elif (end_utc - start_utc) > MAX_RANGE:
            codes.append(reasons.RANGE_TOO_LONG)
        if timeframe in ALLOWED_TIMEFRAMES:
            if not is_aligned(start_utc, timeframe):
                codes.append(reasons.RANGE_START_OFF_GRID)
            if not is_aligned(end_utc, timeframe):
                codes.append(reasons.RANGE_END_OFF_GRID)

    if _norm(request.input_locator) == "":
        codes.append(reasons.INPUT_MISSING)
    if _norm(request.calendar_locator) == "":
        codes.append(reasons.CALENDAR_MISSING)

    unique = tuple(dict.fromkeys(codes))
    if unique:
        raise QuantdataError(*unique, message="request contract denied")
    assert start_utc is not None and end_utc is not None
    return BoundContract(request=request, start_utc=start_utc, end_utc=end_utc)
