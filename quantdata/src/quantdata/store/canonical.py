"""Strict canonical JSON for QD-003 manifests."""

from __future__ import annotations

import json
from typing import Any

from quantdata.errors import QuantdataError
from quantdata import reasons

_INT_MIN = -(2**53 - 1)
_INT_MAX = 2**53 - 1
_MAX_DEPTH = 64


def _deny(message: str = "manifest is not canonical") -> None:
    raise QuantdataError(reasons.MANIFEST_NONCANONICAL, message=message)


def _check_value(value: Any, *, depth: int) -> None:
    if depth > _MAX_DEPTH:
        _deny("canonical JSON exceeds depth bound")
    if value is None or isinstance(value, str):
        if isinstance(value, str):
            try:
                value.encode("utf-8")
            except UnicodeEncodeError:
                _deny("string is not valid UTF-8")
        return
    if isinstance(value, bool):
        return
    if type(value) is int:
        if value < _INT_MIN or value > _INT_MAX:
            _deny("integer out of range")
        return
    if isinstance(value, list):
        for item in value:
            _check_value(item, depth=depth + 1)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                _deny("object keys must be strings")
            try:
                key.encode("utf-8")
            except UnicodeEncodeError:
                _deny("object key is not valid UTF-8")
            _check_value(item, depth=depth + 1)
        return
    _deny("unsupported canonical JSON type")


def canonical_bytes(obj: Any) -> bytes:
    """Serialize ``obj`` with the normative QD-003 canonical JSON encoding."""
    try:
        _check_value(obj, depth=0)
        return json.dumps(
            obj,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except QuantdataError:
        raise
    except (UnicodeEncodeError, TypeError, ValueError, RecursionError, OverflowError):
        _deny("canonical serialization failed")
    raise AssertionError("unreachable")


def _reject_duplicates(pairs: list[tuple[Any, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            _deny("duplicate JSON key")
        out[key] = value
    return out


def _reject_float(_value: str) -> Any:
    _deny("floats are not accepted")
    raise AssertionError("unreachable")


def _reject_constant(_value: str) -> Any:
    _deny("non-finite JSON constants are not accepted")
    raise AssertionError("unreachable")


def parse_canonical_bytes(data: bytes) -> Any:
    """Parse strict UTF-8 canonical JSON. Any deviation is denied."""
    if data.startswith(b"\xef\xbb\xbf"):
        _deny("BOM is not accepted")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        _deny("manifest is not UTF-8")
    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_reject_duplicates,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
        )
        _check_value(parsed, depth=0)
        encoded = canonical_bytes(parsed)
    except QuantdataError:
        raise
    except (UnicodeEncodeError, TypeError, ValueError, RecursionError, json.JSONDecodeError):
        _deny("canonical parse failed")
    if encoded != data:
        _deny("stored bytes are not canonical")
    return parsed
