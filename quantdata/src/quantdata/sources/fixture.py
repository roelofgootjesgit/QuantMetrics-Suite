"""UTF-8 CSV fixture reader with exact header and bounded rows."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from decimal import Decimal

from quantdata.constants import CSV_HEADER, MAX_INPUT_ROWS
from quantdata.errors import QuantdataError
from quantdata.validation.decimals import parse_decimal
from quantdata.validation.timestamps import parse_aware_utc
from quantdata import reasons


@dataclass(frozen=True)
class FixtureBar:
    timestamp_utc: object
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    raw_timestamp: str


def decode_utf8(data: bytes) -> str:
    if data.startswith(b"\xef\xbb\xbf"):
        raise QuantdataError(reasons.HEADER_INVALID, message="UTF-8 BOM is not accepted")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise QuantdataError(reasons.INPUT_NOT_UTF8, message="input is not UTF-8") from exc


def parse_fixture_csv(data: bytes) -> list[FixtureBar]:
    if not data:
        raise QuantdataError(reasons.INPUT_EMPTY, message="input is empty")
    text = decode_utf8(data)
    if text.strip() == "":
        raise QuantdataError(reasons.INPUT_EMPTY, message="input is empty")

    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration as exc:
        raise QuantdataError(reasons.INPUT_EMPTY, message="input is empty") from exc

    if tuple(header) != CSV_HEADER:
        raise QuantdataError(reasons.HEADER_INVALID, message="CSV header must match exactly")

    bars: list[FixtureBar] = []
    row_number = 1
    for row in reader:
        row_number += 1
        if len(bars) >= MAX_INPUT_ROWS:
            raise QuantdataError(
                reasons.INPUT_OVERSIZE_ROWS,
                message="input exceeds 10000 row bound",
            )
        if row == [] or all(cell.strip() == "" for cell in row):
            raise QuantdataError(reasons.ROW_TRUNCATED, message="empty CSV row")
        if len(row) < len(CSV_HEADER):
            raise QuantdataError(reasons.ROW_TRUNCATED, message="truncated CSV row")
        if len(row) > len(CSV_HEADER):
            raise QuantdataError(reasons.ROW_EXTRA_COLUMNS, message="extra CSV columns")
        timestamp_raw, open_raw, high_raw, low_raw, close_raw, volume_raw = row
        timestamp_utc = parse_aware_utc(
            timestamp_raw,
            naive_code=reasons.TIMESTAMP_NAIVE,
            invalid_code=reasons.TIMESTAMP_INVALID,
        )
        bars.append(
            FixtureBar(
                timestamp_utc=timestamp_utc,
                open=parse_decimal(open_raw, field="open"),
                high=parse_decimal(high_raw, field="high"),
                low=parse_decimal(low_raw, field="low"),
                close=parse_decimal(close_raw, field="close"),
                volume=parse_decimal(volume_raw, field="volume"),
                raw_timestamp=timestamp_raw.strip(),
            )
        )
    if not bars:
        raise QuantdataError(reasons.INPUT_EMPTY, message="fixture has no data rows")
    return bars
