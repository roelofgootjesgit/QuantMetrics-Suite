"""Exact decimal128(38,12) conversion. No rounding, truncation or floats."""

from __future__ import annotations

from decimal import Decimal

from quantdata.errors import QuantdataError
from quantdata.store.constants import DECIMAL_PRECISION, DECIMAL_SCALE
from quantdata import reasons

_SCALE_FACTOR = Decimal(10) ** DECIMAL_SCALE
_MAX_UNSCALED = Decimal(10) ** DECIMAL_PRECISION - 1


def require_store_decimal(value: Decimal, *, field: str) -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise QuantdataError(reasons.DECIMAL_INEXACT, message=f"nonfinite {field}")
    if value.is_zero() and value.is_signed():
        raise QuantdataError(
            reasons.DECIMAL_NEGATIVE_ZERO,
            message=f"negative zero denied for {field}",
        )
    scaled = value * _SCALE_FACTOR
    if scaled != scaled.to_integral_value():
        raise QuantdataError(
            reasons.DECIMAL_INEXACT,
            message=f"inexact decimal128 conversion for {field}",
        )
    unscaled = scaled.to_integral_value()
    if unscaled.copy_abs() > _MAX_UNSCALED:
        raise QuantdataError(
            reasons.DECIMAL_OVERFLOW,
            message=f"decimal128 overflow for {field}",
        )
    return value
