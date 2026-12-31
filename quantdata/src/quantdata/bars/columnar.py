"""Vectorized ordered tick validation for QD-PERF-001."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from quantdata.bars import reasons

PROGRESS_EVERY_ROWS = 100_000


def scan_bounds_vectorized(paths: list[Path], batch_size: int, started: float) -> tuple[datetime, datetime, int]:
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    from quantdata.bars.engine import BuildAbort, _as_utc, _progress

    first = last = None
    previous_utc: datetime | None = None
    previous_row: int | None = None
    rows = 0
    for path in paths:
        parquet = pq.ParquetFile(path)
        for batch in parquet.iter_batches(batch_size=batch_size, columns=["ts_utc", "source_row"]):
            n = batch.num_rows
            if n == 0:
                continue
            ts = batch.column("ts_utc")
            source_row = batch.column("source_row")
            if ts.null_count or source_row.null_count:
                raise BuildAbort(reasons.INPUT_INTEGRITY)
            first_ts = _as_utc(ts[0].as_py())
            first_row = int(source_row[0].as_py())
            if previous_utc is not None and first_ts < previous_utc:
                raise BuildAbort(reasons.INPUT_INTEGRITY)
            if previous_row is not None and first_row <= previous_row:
                raise BuildAbort(reasons.INPUT_INTEGRITY)
            if n > 1:
                if pc.any(pc.less(ts.slice(1), ts.slice(0, n - 1))).as_py():
                    raise BuildAbort(reasons.INPUT_INTEGRITY)
                if pc.any(pc.less_equal(source_row.slice(1), source_row.slice(0, n - 1))).as_py():
                    raise BuildAbort(reasons.INPUT_INTEGRITY)
            last_ts = _as_utc(ts[n - 1].as_py())
            first = first_ts if first is None else first
            last = last_ts
            previous_utc = last_ts
            previous_row = int(source_row[n - 1].as_py())
            rows += n
            if rows % PROGRESS_EVERY_ROWS == 0:
                _progress("ticks-bounds", rows, started)
    if first is None or last is None or rows == 0:
        raise BuildAbort(reasons.INPUT_INTEGRITY)
    _progress("ticks-bounds", rows, started)
    return first, last, rows
