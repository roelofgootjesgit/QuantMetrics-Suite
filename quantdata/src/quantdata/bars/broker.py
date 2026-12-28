"""Read-only broker M1 verification and UTC mapping for W4 overlap."""

from __future__ import annotations

import hashlib
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterator

from quantdata.errors import QuantdataError
from quantdata.ingest.preflight import (
    DATE_RE,
    M1_HEADER_LINE,
    M1_TIME_RE,
    PHYSICAL_LINE_LIMIT,
)
from quantdata.ingest.timezone import map_source_to_utc, parse_source_timestamp
from quantdata.bars import reasons


class BrokerM1Error(Exception):
    def __init__(self, code: str = reasons.BROKER_M1_INVALID) -> None:
        self.code = code
        super().__init__(code)


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_decimal(text: str) -> Decimal:
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError) as exc:
        raise BrokerM1Error() from exc
    if not value.is_finite() or value <= 0:
        raise BrokerM1Error()
    return value


def iter_broker_m1(path: Path) -> Iterator[dict[str, Any]]:
    if not path.exists() or not path.is_file():
        raise BrokerM1Error(reasons.INPUT_MISSING)
    previous: datetime | None = None
    leftover = b""
    header_seen = False
    with path.open("rb") as handle:
        first = True
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            data = leftover + chunk
            leftover = b""
            start = 0
            while True:
                nl = data.find(b"\n", start)
                if nl < 0:
                    leftover = data[start:]
                    if len(leftover) > PHYSICAL_LINE_LIMIT:
                        raise BrokerM1Error()
                    break
                raw = data[start : nl + 1]
                start = nl + 1
                if len(raw) > PHYSICAL_LINE_LIMIT or not raw.endswith(b"\r\n"):
                    raise BrokerM1Error()
                if first:
                    if raw.startswith(b"\xef\xbb\xbf"):
                        raise BrokerM1Error()
                    first = False
                try:
                    text = raw[:-2].decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise BrokerM1Error() from exc
                if not header_seen:
                    if text != M1_HEADER_LINE:
                        raise BrokerM1Error()
                    header_seen = True
                    continue
                fields = text.split("\t")
                if len(fields) != 9:
                    raise BrokerM1Error()
                if not DATE_RE.fullmatch(fields[0]) or not M1_TIME_RE.fullmatch(fields[1]):
                    raise BrokerM1Error()
                try:
                    source_ts = parse_source_timestamp(fields[0], fields[1])
                    ts_utc = map_source_to_utc(source_ts)
                except QuantdataError as exc:
                    raise BrokerM1Error() from exc
                if source_ts.second != 0 or source_ts.microsecond != 0:
                    raise BrokerM1Error()
                if previous is not None and source_ts <= previous:
                    raise BrokerM1Error()
                previous = source_ts
                open_, high, low, close = (_parse_decimal(fields[i]) for i in range(2, 6))
                if not (low <= open_ <= high and low <= close <= high and low <= high):
                    raise BrokerM1Error()
                ints: list[int] = []
                for raw_int in fields[6:9]:
                    try:
                        value = int(raw_int)
                    except ValueError as exc:
                        raise BrokerM1Error() from exc
                    if raw_int != str(value) or value < 0:
                        raise BrokerM1Error()
                    ints.append(value)
                yield {
                    "ts_open_utc": ts_utc,
                    "open": open_,
                    "high": high,
                    "low": low,
                    "close": close,
                    "tickvol": ints[0],
                    "vol": ints[1],
                    "spread": ints[2],
                }
        if leftover:
            raise BrokerM1Error()
    if not header_seen:
        raise BrokerM1Error()
