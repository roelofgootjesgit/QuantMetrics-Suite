"""Lazy PyArrow dependency gate. Store commands fail closed without 26.0.1."""

from __future__ import annotations

from quantdata.errors import QuantdataError
from quantdata.store.constants import PYARROW_REQUIRED_VERSION
from quantdata import reasons


def require_pyarrow():
    """Import PyArrow only when a store operation needs it."""
    try:
        import pyarrow as pa
    except ImportError as exc:
        raise QuantdataError(
            reasons.STORE_DEPENDENCY_MISSING,
            message="pyarrow is required for store operations",
        ) from exc
    version = getattr(pa, "__version__", None)
    if version != PYARROW_REQUIRED_VERSION:
        raise QuantdataError(
            reasons.STORE_DEPENDENCY_VERSION,
            message="pyarrow version is not 26.0.1",
        )
    return pa


def require_parquet():
    require_pyarrow()
    try:
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise QuantdataError(
            reasons.STORE_DEPENDENCY_MISSING,
            message="pyarrow.parquet is required for store operations",
        ) from exc
    return pq
