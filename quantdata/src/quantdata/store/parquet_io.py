"""Pinned Parquet writer/reader for synthetic fixture bars. Lazy PyArrow import."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO

from quantdata.errors import QuantdataError
from quantdata.sources.fixture import FixtureBar
from quantdata.store.constants import (
    DECIMAL_PRECISION,
    DECIMAL_SCALE,
    MAX_PARQUET_OBJECT_BYTES,
    WRITER_RECIPE,
)
from quantdata.store.decimals import require_store_decimal
from quantdata.store.deps import require_parquet, require_pyarrow
from quantdata.validation.timestamps import format_utc
from quantdata import reasons

COLUMN_NAMES = ("timestamp", "open", "high", "low", "close", "volume")


def arrow_schema():
    pa = require_pyarrow()
    decimal_type = pa.decimal128(DECIMAL_PRECISION, DECIMAL_SCALE)
    return pa.schema(
        [
            pa.field("timestamp", pa.timestamp("us", tz="UTC"), nullable=False),
            pa.field("open", decimal_type, nullable=False),
            pa.field("high", decimal_type, nullable=False),
            pa.field("low", decimal_type, nullable=False),
            pa.field("close", decimal_type, nullable=False),
            pa.field("volume", decimal_type, nullable=False),
        ]
    )


def _bar_decimals(bar: FixtureBar) -> tuple[Decimal, Decimal, Decimal, Decimal, Decimal]:
    return (
        require_store_decimal(bar.open, field="open"),
        require_store_decimal(bar.high, field="high"),
        require_store_decimal(bar.low, field="low"),
        require_store_decimal(bar.close, field="close"),
        require_store_decimal(bar.volume, field="volume"),
    )


def write_partition_bytes(bars: list[FixtureBar]) -> bytes:
    if not bars:
        raise QuantdataError(reasons.PARQUET_BOUNDS, message="empty partition denied")
    pa = require_pyarrow()
    pq = require_parquet()
    schema = arrow_schema()
    timestamps = []
    opens: list[Decimal] = []
    highs: list[Decimal] = []
    lows: list[Decimal] = []
    closes: list[Decimal] = []
    volumes: list[Decimal] = []
    previous: datetime | None = None
    for bar in bars:
        ts = bar.timestamp_utc
        if not isinstance(ts, datetime) or ts.tzinfo is None:
            raise QuantdataError(reasons.TIMESTAMP_INVALID, message="timestamp must be aware")
        utc = ts.astimezone(timezone.utc)
        if previous is not None and utc <= previous:
            raise QuantdataError(reasons.TIMESTAMP_NOT_MONOTONIC, message="partition order invalid")
        previous = utc
        open_, high, low, close, volume = _bar_decimals(bar)
        timestamps.append(utc)
        opens.append(open_)
        highs.append(high)
        lows.append(low)
        closes.append(close)
        volumes.append(volume)
    table = pa.Table.from_arrays(
        [
            pa.array(timestamps, type=schema.field("timestamp").type),
            pa.array(opens, type=schema.field("open").type),
            pa.array(highs, type=schema.field("high").type),
            pa.array(lows, type=schema.field("low").type),
            pa.array(closes, type=schema.field("close").type),
            pa.array(volumes, type=schema.field("volume").type),
        ],
        schema=schema,
    )
    sink = pa.BufferOutputStream()
    pq.write_table(
        table,
        sink,
        version=WRITER_RECIPE["version"],
        data_page_version=WRITER_RECIPE["data_page_version"],
        compression=WRITER_RECIPE["compression"],
        compression_level=WRITER_RECIPE["compression_level"],
        use_dictionary=WRITER_RECIPE["use_dictionary"],
        write_statistics=WRITER_RECIPE["write_statistics"],
        row_group_size=WRITER_RECIPE["row_group_size"],
        write_page_index=WRITER_RECIPE["write_page_index"],
        store_schema=WRITER_RECIPE["store_schema"],
    )
    data = sink.getvalue().to_pybytes()
    if len(data) > MAX_PARQUET_OBJECT_BYTES:
        raise QuantdataError(reasons.PARQUET_BOUNDS, message="parquet object exceeds 16 MiB")
    return data


def read_partition_bytes(data: bytes) -> list[FixtureBar]:
    if len(data) > MAX_PARQUET_OBJECT_BYTES:
        raise QuantdataError(reasons.PARQUET_BOUNDS, message="parquet object exceeds 16 MiB")
    pa = require_pyarrow()
    pq = require_parquet()
    schema = arrow_schema()
    try:
        parquet_file = pq.ParquetFile(pa.BufferReader(data))
    except Exception as exc:
        raise QuantdataError(reasons.PARQUET_SCHEMA_INVALID, message="parquet could not be decoded") from exc
    file_schema = parquet_file.schema_arrow
    if file_schema.names != list(COLUMN_NAMES):
        raise QuantdataError(reasons.PARQUET_SCHEMA_INVALID, message="parquet columns invalid")
    metadata = parquet_file.metadata
    if metadata is None:
        raise QuantdataError(reasons.PARQUET_SCHEMA_INVALID, message="parquet metadata missing")
    if metadata.num_rows < 1 or metadata.num_rows > 10_000:
        raise QuantdataError(reasons.PARQUET_BOUNDS, message="parquet row count out of bounds")
    try:
        table = parquet_file.read()
    except Exception as exc:
        raise QuantdataError(reasons.PARQUET_SCHEMA_INVALID, message="parquet read failed") from exc
    if table.schema != schema:
        # Compare types/nullability explicitly; metadata may differ.
        if table.schema.names != schema.names:
            raise QuantdataError(reasons.PARQUET_SCHEMA_INVALID, message="decoded schema names invalid")
        for expected, actual in zip(schema, table.schema, strict=True):
            if expected.type != actual.type or actual.nullable:
                raise QuantdataError(reasons.PARQUET_SCHEMA_INVALID, message="decoded schema type invalid")
    if table.num_rows != metadata.num_rows:
        raise QuantdataError(reasons.PARQUET_SCHEMA_INVALID, message="decoded row count mismatch")
    bars: list[FixtureBar] = []
    columns = {name: table.column(name) for name in COLUMN_NAMES}
    previous: datetime | None = None
    for index in range(table.num_rows):
        raw_ts = columns["timestamp"][index].as_py()
        if not isinstance(raw_ts, datetime):
            raise QuantdataError(reasons.PARQUET_SCHEMA_INVALID, message="timestamp type invalid")
        if raw_ts.tzinfo is None:
            raw_ts = raw_ts.replace(tzinfo=timezone.utc)
        utc = raw_ts.astimezone(timezone.utc)
        if previous is not None and utc <= previous:
            raise QuantdataError(reasons.TIMESTAMP_NOT_MONOTONIC, message="decoded order invalid")
        previous = utc
        values = []
        for field in ("open", "high", "low", "close", "volume"):
            raw = columns[field][index].as_py()
            if not isinstance(raw, Decimal):
                raise QuantdataError(reasons.PARQUET_SCHEMA_INVALID, message="decimal type invalid")
            values.append(require_store_decimal(raw, field=field))
        bars.append(
            FixtureBar(
                timestamp_utc=utc,
                open=values[0],
                high=values[1],
                low=values[2],
                close=values[3],
                volume=values[4],
                raw_timestamp=format_utc(utc),
            )
        )
    return bars
