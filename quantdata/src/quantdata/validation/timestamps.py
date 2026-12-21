"""Aware timestamp parsing and UTC normalization.

Conversion to UTC is not vendor timezone attestation.
Naive fixture timestamps are denied in v1.
"""

from __future__ import annotations

from datetime import datetime, timezone

from quantdata.errors import QuantdataError
from quantdata import reasons


def parse_aware_utc(raw: str, *, naive_code: str, invalid_code: str) -> datetime:
    """Parse an ISO-8601 timestamp that must include an offset, then convert to UTC."""
    text = "" if raw is None else str(raw).strip()
    if text == "":
        raise QuantdataError(reasons.FIELD_MISSING, message="missing timestamp")
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00") if text.endswith("Z") else text)
    except ValueError as exc:
        raise QuantdataError(invalid_code, message="invalid timestamp") from exc
    if parsed.tzinfo is None or parsed.tzinfo.utcoffset(parsed) is None:
        raise QuantdataError(naive_code, message="naive timestamp denied")
    return parsed.astimezone(timezone.utc)


def format_utc(ts: datetime) -> str:
    """Deterministic UTC ISO-8601 with offset."""
    utc = ts.astimezone(timezone.utc)
    return utc.isoformat().replace("+00:00", "Z")


def is_aligned(ts: datetime, timeframe: str) -> bool:
    utc = ts.astimezone(timezone.utc)
    if utc.second != 0 or utc.microsecond != 0:
        return False
    if timeframe == "5m":
        return utc.minute % 5 == 0
    if timeframe == "15m":
        return utc.minute % 15 == 0
    if timeframe == "1h":
        return utc.minute == 0
    return False
