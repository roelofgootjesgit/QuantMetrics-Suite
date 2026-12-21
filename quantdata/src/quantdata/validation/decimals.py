"""Exact finite decimal parsing for fixture OHLC and volume."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from quantdata.errors import QuantdataError
from quantdata import reasons

_NONFINITE_TOKENS = frozenset(
    {
        "nan",
        "+nan",
        "-nan",
        "inf",
        "+inf",
        "-inf",
        "infinity",
        "+infinity",
        "-infinity",
    }
)


def parse_decimal(raw: str, *, field: str) -> Decimal:
    """Parse a finite Decimal from original CSV text.

    Binary float is not used. Non-finite tokens are rejected.
    """
    text = "" if raw is None else str(raw).strip()
    if text == "":
        raise QuantdataError(reasons.FIELD_MISSING, message=f"missing {field}")
    if text.lower() in _NONFINITE_TOKENS:
        code = reasons.VOLUME_NONFINITE if field == "volume" else reasons.OHLC_NONFINITE
        raise QuantdataError(code, message=f"nonfinite {field}")
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError) as exc:
        code = reasons.VOLUME_MALFORMED if field == "volume" else reasons.FIELD_MALFORMED
        raise QuantdataError(code, message=f"malformed {field}") from exc
    if not value.is_finite():
        code = reasons.VOLUME_NONFINITE if field == "volume" else reasons.OHLC_NONFINITE
        raise QuantdataError(code, message=f"nonfinite {field}")
    return value
