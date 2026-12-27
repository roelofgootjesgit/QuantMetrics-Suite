"""Canonical fixture-quarantine keys derived only from validated enums and hashes."""

from __future__ import annotations

from quantdata.constants import ALLOWED_INSTRUMENT, ALLOWED_PRICE_SIDE, ALLOWED_SOURCE, ALLOWED_TIMEFRAMES
from quantdata.errors import QuantdataError
from quantdata.store.constants import QUARANTINE_PREFIX
from quantdata.store.fs import is_sha256_hex
from quantdata import reasons


def _require_hash(value: str) -> str:
    if not is_sha256_hex(value):
        raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="object id is not 64 lowercase hex")
    return value


def input_csv_key(input_sha: str) -> str:
    return f"{QUARANTINE_PREFIX}/inputs/csv/{_require_hash(input_sha)}.csv"


def input_calendar_key(calendar_sha: str) -> str:
    return f"{QUARANTINE_PREFIX}/inputs/calendar/{_require_hash(calendar_sha)}.json"


def parquet_key(*, timeframe: str, year: int, month: int, sha256: str) -> str:
    if timeframe not in ALLOWED_TIMEFRAMES:
        raise QuantdataError(reasons.TIMEFRAME_DENIED, message="timeframe denied")
    if type(year) is not int or type(month) is not int or month < 1 or month > 12:
        raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="partition month invalid")
    return (
        f"{QUARANTINE_PREFIX}/curated/{ALLOWED_SOURCE}/{ALLOWED_INSTRUMENT}/"
        f"ohlcv_bar/{ALLOWED_PRICE_SIDE}/{timeframe}/year={year:04d}/month={month:02d}/"
        f"{_require_hash(sha256)}.parquet"
    )


def manifest_key(snapshot_id: str) -> str:
    return f"{QUARANTINE_PREFIX}/manifests/{_require_hash(snapshot_id)}.json"


def split_key(key: str) -> tuple[str, ...]:
    if not isinstance(key, str) or not key.startswith(QUARANTINE_PREFIX + "/"):
        raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="key is outside fixtures namespace")
    if "\\" in key or key.startswith("/") or "//" in key:
        raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="key path unsafe")
    parts = tuple(key.split("/"))
    if any(part in {"", ".", ".."} for part in parts):
        raise QuantdataError(reasons.STORE_PATH_UNSAFE, message="key traversal denied")
    return parts
