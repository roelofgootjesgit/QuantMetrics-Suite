"""Per-row FTMO tick validation and causal quote state."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from quantdata.errors import QuantdataError
from quantdata.ingest import reasons
from quantdata.ingest.contract import (
    GAP_RESET,
    KNOWN_FLAG_MASK,
    MID_QUANT,
    PRICE_QUANT,
    PRICE_SCALE,
    TICK_HEADER,
    VOLUME_QUANT,
    VOLUME_SCALE,
)
from quantdata.ingest.timezone import map_source_to_utc, parse_source_timestamp


@dataclass
class QuoteState:
    bid: Decimal | None = None
    ask: Decimal | None = None
    last_accepted_utc: datetime | None = None
    stale_after_reject: int = 0

    def reset(self) -> None:
        self.bid = None
        self.ask = None


@dataclass
class RowResult:
    accepted: bool
    reason: str | None = None
    record: dict[str, Any] | None = None
    source_ts: datetime | None = None


@dataclass
class Counters:
    source_rows: int = 0
    accepted: int = 0
    rejected: int = 0
    gap_resets: int = 0
    stale_valid_after_reject: int = 0
    reasons: dict[str, int] = field(default_factory=dict)

    def reject(self, code: str) -> None:
        self.rejected += 1
        self.reasons[code] = self.reasons.get(code, 0) + 1


def _parse_decimal(text: str, scale: int) -> Decimal:
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("malformed decimal") from exc
    if not value.is_finite():
        raise ValueError("non-finite decimal")
    exponent = value.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -scale:
        raise ValueError("excess precision")
    digits = len(value.as_tuple().digits)
    if digits > 12 and scale == PRICE_SCALE:
        raise ValueError("excess precision")
    if digits > 18 and scale == VOLUME_SCALE:
        raise ValueError("excess precision")
    if scale == PRICE_SCALE and abs(value) >= Decimal("10000000"):
        raise ValueError("excess precision")
    if scale == VOLUME_SCALE and abs(value) >= Decimal("10000000000"):
        raise ValueError("excess precision")
    return value


def _blank(text: str) -> bool:
    return text == ""


def classify_row(fields: list[str], source_row: int, state: QuoteState, previous_ts: datetime | None) -> RowResult:
    if len(fields) < len(TICK_HEADER):
        if len(fields) < 2:
            raise QuantdataError(reasons.TIMESTAMP_INVALID, message="truncated row missing timestamp")
        source_ts = parse_source_timestamp(fields[0], fields[1])
        _check_order(source_ts, previous_ts)
        map_source_to_utc(source_ts)
        return RowResult(False, reasons.ROW_TRUNCATED, source_ts=source_ts)
    if len(fields) > len(TICK_HEADER):
        source_ts = parse_source_timestamp(fields[0], fields[1])
        _check_order(source_ts, previous_ts)
        map_source_to_utc(source_ts)
        return RowResult(False, reasons.ROW_EXTRA_COLUMNS, source_ts=source_ts)

    date_text, time_text, bid_text, ask_text, last_text, volume_text, flags_text = fields
    source_ts = parse_source_timestamp(date_text, time_text)
    _check_order(source_ts, previous_ts)
    ts_utc = map_source_to_utc(source_ts)

    try:
        flags = int(flags_text)
        if flags_text != str(flags):
            raise ValueError("flags not canonical int")
        bid = None if _blank(bid_text) else _parse_decimal(bid_text, PRICE_SCALE)
        ask = None if _blank(ask_text) else _parse_decimal(ask_text, PRICE_SCALE)
        last = None if _blank(last_text) else _parse_decimal(last_text, PRICE_SCALE)
        volume = None if _blank(volume_text) else _parse_decimal(volume_text, VOLUME_SCALE)
    except ValueError:
        return RowResult(False, reasons.FIELD_MALFORMED, source_ts=source_ts)

    if flags == 0:
        return RowResult(False, reasons.FLAGS_EMPTY, source_ts=source_ts)
    if flags & ~KNOWN_FLAG_MASK:
        return RowResult(False, reasons.FLAGS_UNKNOWN_BITS, source_ts=source_ts)
    if bid is None and ask is None:
        return RowResult(False, reasons.QUOTE_BOTH_BLANK, source_ts=source_ts)
    if (bid is not None and bid <= 0) or (ask is not None and ask <= 0):
        return RowResult(False, reasons.QUOTE_NON_POSITIVE, source_ts=source_ts)
    if last is not None and last <= 0:
        return RowResult(False, reasons.QUOTE_NON_POSITIVE, source_ts=source_ts)
    if volume is not None and volume < 0:
        return RowResult(False, reasons.QUOTE_NON_POSITIVE, source_ts=source_ts)

    bid_flag = bool(flags & 2)
    ask_flag = bool(flags & 4)
    last_flag = bool(flags & 8)
    volume_flag = bool(flags & 16)
    if (bid is not None) != bid_flag or (ask is not None) != ask_flag:
        return RowResult(False, reasons.FLAG_QUOTE_MISMATCH, source_ts=source_ts)
    if (last is not None) != last_flag or (volume is not None) != volume_flag:
        return RowResult(False, reasons.FLAG_QUOTE_MISMATCH, source_ts=source_ts)

    reset = False
    if state.last_accepted_utc is not None and ts_utc - state.last_accepted_utc > GAP_RESET:
        state.reset()
        reset = True

    next_bid = bid if bid is not None else state.bid
    next_ask = ask if ask is not None else state.ask
    if next_bid is not None and next_ask is not None and next_ask < next_bid:
        if reset:
            state.reset()
        return RowResult(False, reasons.QUOTE_CROSSED, source_ts=source_ts)

    state.bid = next_bid
    state.ask = next_ask
    state.last_accepted_utc = ts_utc
    valid = state.bid is not None and state.ask is not None and state.ask >= state.bid
    mid = ((state.bid + state.ask) / Decimal(2)).quantize(MID_QUANT) if valid else None
    spread = (state.ask - state.bid).quantize(PRICE_QUANT) if valid else None
    record = {
        "source_row": source_row,
        "source_date": date_text,
        "source_time": time_text,
        "ts_source_naive": source_ts,
        "ts_utc": ts_utc,
        "bid": bid,
        "ask": ask,
        "last": last,
        "volume": volume,
        "flags": flags,
        "bid_updated": bid is not None,
        "ask_updated": ask is not None,
        "bid_state": state.bid,
        "ask_state": state.ask,
        "quote_state_valid": valid,
        "mid_state": mid,
        "spread_state": spread,
        "state_reset": reset,
    }
    return RowResult(True, record=record, source_ts=source_ts)


def _check_order(source_ts: datetime, previous_ts: datetime | None) -> None:
    if previous_ts is not None and source_ts < previous_ts:
        raise QuantdataError(reasons.TIMESTAMP_DISORDER, message="source timestamps are out of order")
