"""Fail-closed adapter errors."""

from __future__ import annotations


class AdapterError(ValueError):
    """Raised when quote input or aggregation cannot proceed safely."""
