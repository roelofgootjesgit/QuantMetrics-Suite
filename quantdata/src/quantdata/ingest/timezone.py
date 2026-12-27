"""Explicit FTMO MT5 source-clock mapping. No zoneinfo and no guessed folds."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from quantdata.errors import QuantdataError
from quantdata.ingest import reasons
from quantdata.ingest.contract import (
    CONTRACT_END,
    CONTRACT_START,
    FALL_GMT3_END,
    FALL_REJECT_END,
    SPRING_REJECT_END,
    SPRING_REJECT_START,
)


def parse_source_timestamp(date_text: str, time_text: str) -> datetime:
    stamp = f"{date_text} {time_text}"
    for fmt in ("%Y.%m.%d %H:%M:%S.%f", "%Y.%m.%d %H:%M:%S"):
        try:
            return datetime.strptime(stamp, fmt)
        except ValueError:
            continue
    raise QuantdataError(reasons.TIMESTAMP_INVALID, message="unparsable source timestamp")


def map_source_to_utc(ts_source: datetime) -> datetime:
    if ts_source.tzinfo is not None:
        raise QuantdataError(reasons.TIMESTAMP_INVALID, message="source timestamp must be naive")
    if ts_source < CONTRACT_START or ts_source >= CONTRACT_END:
        raise QuantdataError(reasons.TIMESTAMP_OUT_OF_CONTRACT, message="timestamp outside frozen export window")
    if SPRING_REJECT_START <= ts_source < SPRING_REJECT_END:
        raise QuantdataError(reasons.TIMESTAMP_TRANSITION_WINDOW, message="timestamp in March transition window")
    if FALL_GMT3_END <= ts_source < FALL_REJECT_END:
        raise QuantdataError(reasons.TIMESTAMP_TRANSITION_WINDOW, message="timestamp in November transition window")
    if ts_source < SPRING_REJECT_START or ts_source >= FALL_REJECT_END:
        offset_hours = 2
    else:
        offset_hours = 3
    return (ts_source - timedelta(hours=offset_hours)).replace(tzinfo=timezone.utc)
