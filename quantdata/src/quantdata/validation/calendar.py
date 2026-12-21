"""Explicit synthetic expected UTC grid. Not a Dukascopy session calendar."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from quantdata.constants import CALENDAR_KIND, TIMEFRAME_DELTAS
from quantdata.errors import QuantdataError
from quantdata.validation.timestamps import format_utc, parse_aware_utc
from quantdata import reasons


@dataclass(frozen=True)
class Closure:
    start_utc: datetime
    end_utc: datetime
    label: str


@dataclass(frozen=True)
class SyntheticCalendar:
    calendar_id: str
    kind: str
    vendor_sessions_claimed: bool
    closures: tuple[Closure, ...]
    sha256: str | None = None


@dataclass(frozen=True)
class ExpectedGrid:
    expected_utc: tuple[datetime, ...]
    closed_slots_utc: tuple[datetime, ...]


def load_calendar_bytes(data: bytes, *, sha256: str | None = None) -> SyntheticCalendar:
    if not data:
        raise QuantdataError(reasons.CALENDAR_INVALID, message="empty calendar")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise QuantdataError(reasons.CALENDAR_INVALID, message="calendar is not UTF-8") from exc
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise QuantdataError(reasons.CALENDAR_INVALID, message="calendar JSON is invalid") from exc
    return parse_calendar_payload(payload, sha256=sha256)


def load_calendar_file(path: str) -> SyntheticCalendar:
    calendar_path = Path(path)
    if not calendar_path.exists():
        raise QuantdataError(reasons.CALENDAR_MISSING, message="calendar path does not exist")
    if not calendar_path.is_file():
        raise QuantdataError(reasons.CALENDAR_NOT_FILE, message="calendar path is not a file")
    data = calendar_path.read_bytes()
    import hashlib

    digest = hashlib.sha256(data).hexdigest()
    return load_calendar_bytes(data, sha256=digest)


def parse_calendar_payload(payload: Any, *, sha256: str | None = None) -> SyntheticCalendar:
    if not isinstance(payload, dict):
        raise QuantdataError(reasons.CALENDAR_INVALID, message="calendar must be a JSON object")
    calendar_id = payload.get("calendar_id")
    kind = payload.get("kind")
    claimed = payload.get("vendor_sessions_claimed")
    closures_raw = payload.get("closures")
    if not isinstance(calendar_id, str) or not calendar_id.strip():
        raise QuantdataError(reasons.CALENDAR_INVALID, message="calendar_id required")
    if kind != CALENDAR_KIND:
        raise QuantdataError(
            reasons.CALENDAR_INVALID,
            message="calendar kind must be synthetic_expected_utc_grid",
        )
    if claimed is not False:
        raise QuantdataError(
            reasons.CALENDAR_INVALID,
            message="vendor_sessions_claimed must be false",
        )
    if not isinstance(closures_raw, list):
        raise QuantdataError(reasons.CALENDAR_INVALID, message="closures must be a list")
    closures: list[Closure] = []
    for item in closures_raw:
        if not isinstance(item, dict):
            raise QuantdataError(reasons.CALENDAR_INVALID, message="closure must be an object")
        start = parse_aware_utc(
            str(item.get("start", "")),
            naive_code=reasons.CALENDAR_INVALID,
            invalid_code=reasons.CALENDAR_INVALID,
        )
        end = parse_aware_utc(
            str(item.get("end", "")),
            naive_code=reasons.CALENDAR_INVALID,
            invalid_code=reasons.CALENDAR_INVALID,
        )
        if start >= end:
            raise QuantdataError(reasons.CALENDAR_INVALID, message="closure range invalid")
        label = item.get("label")
        if not isinstance(label, str) or not label.strip():
            raise QuantdataError(reasons.CALENDAR_INVALID, message="closure label required")
        closures.append(Closure(start_utc=start, end_utc=end, label=label.strip()))
    return SyntheticCalendar(
        calendar_id=calendar_id.strip(),
        kind=kind,
        vendor_sessions_claimed=False,
        closures=tuple(closures),
        sha256=sha256,
    )


def slot_is_closed(ts: datetime, calendar: SyntheticCalendar) -> bool:
    for closure in calendar.closures:
        if closure.start_utc <= ts < closure.end_utc:
            return True
    return False


def build_expected_grid(
    *,
    start_utc: datetime,
    end_utc: datetime,
    timeframe: str,
    calendar: SyntheticCalendar,
) -> ExpectedGrid:
    step = TIMEFRAME_DELTAS[timeframe]
    expected: list[datetime] = []
    closed: list[datetime] = []
    cursor = start_utc
    # Bound the walk: 31 days of 5m bars is 8928 slots.
    max_slots = int((end_utc - start_utc) / step) + 2
    slots = 0
    while cursor < end_utc:
        slots += 1
        if slots > max_slots:
            raise QuantdataError(reasons.RANGE_INVALID, message="grid walk exceeded range")
        if slot_is_closed(cursor, calendar):
            closed.append(cursor)
        else:
            expected.append(cursor)
        cursor = cursor + step
    return ExpectedGrid(expected_utc=tuple(expected), closed_slots_utc=tuple(closed))


def calendar_report_closures(calendar: SyntheticCalendar) -> list[dict[str, str]]:
    return [
        {
            "start_utc": format_utc(item.start_utc),
            "end_utc": format_utc(item.end_utc),
            "label": item.label,
        }
        for item in calendar.closures
    ]
