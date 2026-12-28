"""Bounded daily Parquet writers for accepted FTMO ticks."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

TICK_SCHEMA_FIELDS = (
    ("source_row", "int64"),
    ("source_date", "string"),
    ("source_time", "string"),
    ("ts_source_naive", "timestamp_ms"),
    ("ts_utc", "timestamp_ms_utc"),
    ("bid", "decimal"),
    ("ask", "decimal"),
    ("last", "decimal"),
    ("volume", "decimal_vol"),
    ("flags", "int32"),
    ("bid_updated", "bool"),
    ("ask_updated", "bool"),
    ("bid_state", "decimal"),
    ("ask_state", "decimal"),
    ("quote_state_valid", "bool"),
    ("mid_state", "decimal_mid"),
    ("spread_state", "decimal"),
    ("state_reset", "bool"),
)


def arrow_schema():
    import pyarrow as pa

    return pa.schema(
        [
            ("source_row", pa.int64()),
            ("source_date", pa.string()),
            ("source_time", pa.string()),
            ("ts_source_naive", pa.timestamp("ms")),
            ("ts_utc", pa.timestamp("ms", tz="UTC")),
            ("bid", pa.decimal128(12, 5)),
            ("ask", pa.decimal128(12, 5)),
            ("last", pa.decimal128(12, 5)),
            ("volume", pa.decimal128(18, 8)),
            ("flags", pa.int32()),
            ("bid_updated", pa.bool_()),
            ("ask_updated", pa.bool_()),
            ("bid_state", pa.decimal128(12, 5)),
            ("ask_state", pa.decimal128(12, 5)),
            ("quote_state_valid", pa.bool_()),
            ("mid_state", pa.decimal128(13, 6)),
            ("spread_state", pa.decimal128(12, 5)),
            ("state_reset", pa.bool_()),
        ]
    )


def _decimal_or_none(value: Decimal | None):
    return value


class DailyTickWriter:
    def __init__(self, ticks_dir: Path) -> None:
        self.ticks_dir = ticks_dir
        self.ticks_dir.mkdir(parents=True, exist_ok=True)
        self._day: str | None = None
        self._writer = None
        self._buffer: list[dict[str, Any]] = []
        self.files: list[Path] = []
        self.row_counts: dict[str, int] = {}

    def append(self, record: dict[str, Any]) -> None:
        day = record["ts_utc"].strftime("%Y-%m-%d")
        if self._day is None:
            self._day = day
        if day != self._day:
            self.flush()
            self.close_day()
            self._day = day
        self._buffer.append(record)
        if len(self._buffer) >= 10000:
            self.flush()

    def flush(self) -> None:
        if not self._buffer or self._day is None:
            return
        import pyarrow as pa
        import pyarrow.parquet as pq

        table = pa.Table.from_pylist(self._buffer, schema=arrow_schema())
        path = self.ticks_dir / f"{self._day}.parquet"
        if self._writer is None:
            self._writer = pq.ParquetWriter(
                path,
                arrow_schema(),
                compression="zstd",
                compression_level=3,
            )
            self.files.append(path)
            self.row_counts[path.name] = 0
        self._writer.write_table(table, row_group_size=10000)
        self.row_counts[path.name] += len(self._buffer)
        self._buffer.clear()

    def close_day(self) -> None:
        self.flush()
        if self._writer is not None:
            self._writer.close()
            self._writer = None

    def close(self) -> None:
        self.close_day()

    def abort_close(self) -> None:
        self._buffer.clear()
        if self._writer is not None:
            try:
                self._writer.close()
            except Exception:
                pass
            self._writer = None
