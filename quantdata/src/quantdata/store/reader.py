"""Verified all-or-nothing fixture reader. Research reads always deny."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from quantdata.constants import MAX_INPUT_BYTES
from quantdata.contract import FixtureRequest
from quantdata.errors import QuantdataError
from quantdata.sources.fixture import FixtureBar
from quantdata.store.constants import (
    MAX_MANIFEST_BYTES,
    MAX_PARQUET_OBJECT_BYTES,
    MAX_PARQUET_TOTAL_BYTES,
)
from quantdata.store.deps import require_pyarrow
from quantdata.store.fs import is_sha256_hex, open_dir_chain, open_root, read_regular, sha256_hex
from quantdata.store.keys import input_calendar_key, input_csv_key, manifest_key, split_key
from quantdata.store.manifest import parse_envelope
from quantdata.store.parquet_io import read_partition_bytes
from quantdata.validation.capture import MAX_CALENDAR_BYTES, capture_validated_fixture
from quantdata.validation.calendar import build_expected_grid
from quantdata.validation.timestamps import format_utc, is_aligned, parse_aware_utc
from quantdata import reasons


@dataclass(frozen=True)
class FixtureRow:
    timestamp_utc: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


@dataclass(frozen=True)
class FixtureWindow:
    snapshot_id: str
    requested_start_utc: str
    requested_end_utc: str
    rows: tuple[FixtureRow, ...]
    fixture_synthetic: bool
    availability_time_verified: bool
    research_eligible: bool
    source_actual: str


def _read_key(root_fd: int, key: str, *, max_bytes: int) -> bytes:
    parts = split_key(key)
    dir_fd = open_dir_chain(root_fd, parts[:-1], create=False)
    try:
        return read_regular(dir_fd, parts[-1], max_bytes=max_bytes)
    finally:
        os.close(dir_fd)


def _bar_tuple(bar: FixtureBar) -> tuple[datetime, Decimal, Decimal, Decimal, Decimal, Decimal]:
    ts = bar.timestamp_utc
    assert isinstance(ts, datetime)
    return (ts, bar.open, bar.high, bar.low, bar.close, bar.volume)


def _load_verified_snapshot(root: str, snapshot_id: str) -> tuple[dict[str, Any], list[FixtureBar], Any]:
    if not isinstance(snapshot_id, str) or not is_sha256_hex(snapshot_id):
        raise QuantdataError(reasons.SNAPSHOT_ID_INVALID, message="snapshot id invalid")
    root_fd = open_root(root)
    try:
        try:
            manifest_bytes = _read_key(root_fd, manifest_key(snapshot_id), max_bytes=MAX_MANIFEST_BYTES)
        except QuantdataError as exc:
            if reasons.SNAPSHOT_CORRUPT in exc.reason_codes:
                raise QuantdataError(reasons.SNAPSHOT_NOT_FOUND, message="snapshot not found") from exc
            raise
        identity, parsed_id = parse_envelope(manifest_bytes, filename=f"{snapshot_id}.json")
        if parsed_id != snapshot_id:
            raise QuantdataError(reasons.MANIFEST_INVALID, message="snapshot id mismatch")

        csv_bytes = _read_key(
            root_fd,
            input_csv_key(identity["input"]["sha256"]),
            max_bytes=MAX_INPUT_BYTES,
        )
        calendar_bytes = _read_key(
            root_fd,
            input_calendar_key(identity["calendar"]["sha256"]),
            max_bytes=MAX_CALENDAR_BYTES,
        )
        if sha256_hex(csv_bytes) != identity["input"]["sha256"] or len(csv_bytes) != identity["input"]["byte_length"]:
            raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="input lineage mismatch")
        if (
            sha256_hex(calendar_bytes) != identity["calendar"]["sha256"]
            or len(calendar_bytes) != identity["calendar"]["byte_length"]
        ):
            raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="calendar lineage mismatch")

        request = FixtureRequest(
            input_locator="captured.csv",
            calendar_locator="captured.json",
            source=identity["source_requested"],
            source_contract=identity["source_contract"],
            symbol=identity["symbol"],
            price_side=identity["price_side"],
            timeframe=identity["timeframe"],
            start_raw=identity["requested_start_utc"],
            end_raw=identity["requested_end_utc"],
        )
        captured = capture_validated_fixture(
            request,
            input_bytes=csv_bytes,
            calendar_bytes=calendar_bytes,
        )

        decoded: list[FixtureBar] = []
        total = 0
        seen: set[datetime] = set()
        for descriptor in identity["partitions"]:
            payload = _read_key(root_fd, descriptor["key"], max_bytes=MAX_PARQUET_OBJECT_BYTES)
            total += len(payload)
            if total > MAX_PARQUET_TOTAL_BYTES:
                raise QuantdataError(reasons.PARQUET_BOUNDS, message="total parquet bytes exceed bound")
            if sha256_hex(payload) != descriptor["sha256"] or len(payload) != descriptor["byte_length"]:
                raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="parquet hash mismatch")
            bars = read_partition_bytes(payload)
            if len(bars) != descriptor["row_count"]:
                raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="parquet row count mismatch")
            if format_utc(bars[0].timestamp_utc) != descriptor["first_utc"]:  # type: ignore[arg-type]
                raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="partition first timestamp mismatch")
            if format_utc(bars[-1].timestamp_utc) != descriptor["last_utc"]:  # type: ignore[arg-type]
                raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="partition last timestamp mismatch")
            for bar in bars:
                ts = bar.timestamp_utc
                assert isinstance(ts, datetime)
                if ts.year != descriptor["year"] or ts.month != descriptor["month"]:
                    raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="partition month mismatch")
                if ts in seen:
                    raise QuantdataError(reasons.TIMESTAMP_DUPLICATE_EXACT, message="cross-partition duplicate")
                seen.add(ts)
            decoded.extend(bars)

        if len(decoded) != captured.report["row_count_accepted"]:
            raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="decoded coverage mismatch")
        if [_bar_tuple(bar) for bar in decoded] != [_bar_tuple(bar) for bar in captured.bars]:
            raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="decoded rows differ from source")

        grid = build_expected_grid(
            start_utc=captured.bound.start_utc,
            end_utc=captured.bound.end_utc,
            timeframe=captured.request.timeframe,
            calendar=captured.calendar,
        )
        observed = [bar.timestamp_utc for bar in decoded]
        if tuple(observed) != grid.expected_utc:
            raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="grid coverage mismatch")
        if identity["gap_report"]["closed_slots_utc"] != [format_utc(ts) for ts in grid.closed_slots_utc]:
            raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="closure report mismatch")
        return identity, decoded, captured
    finally:
        os.close(root_fd)


def read_fixture_window(
    *,
    root: str,
    snapshot_id: str,
    start: str,
    end: str,
) -> FixtureWindow:
    require_pyarrow()
    identity, decoded, captured = _load_verified_snapshot(root, snapshot_id)
    start_utc = parse_aware_utc(start, naive_code=reasons.RANGE_NAIVE, invalid_code=reasons.READER_WINDOW_INVALID)
    end_utc = parse_aware_utc(end, naive_code=reasons.RANGE_NAIVE, invalid_code=reasons.READER_WINDOW_INVALID)
    if start_utc >= end_utc:
        raise QuantdataError(reasons.READER_WINDOW_INVALID, message="window must be half-open and nonempty")
    if not is_aligned(start_utc, identity["timeframe"]) or not is_aligned(end_utc, identity["timeframe"]):
        raise QuantdataError(reasons.READER_WINDOW_INVALID, message="window is not aligned")
    if start_utc < captured.bound.start_utc or end_utc > captured.bound.end_utc:
        raise QuantdataError(reasons.READER_WINDOW_INVALID, message="window is outside published range")

    selected = [
        bar
        for bar in decoded
        if isinstance(bar.timestamp_utc, datetime) and start_utc <= bar.timestamp_utc < end_utc
    ]
    expected = [
        ts
        for ts in build_expected_grid(
            start_utc=start_utc,
            end_utc=end_utc,
            timeframe=identity["timeframe"],
            calendar=captured.calendar,
        ).expected_utc
    ]
    if not expected:
        raise QuantdataError(reasons.READER_EMPTY_WINDOW, message="requested window has no expected bars")
    if [bar.timestamp_utc for bar in selected] != expected:
        raise QuantdataError(reasons.READER_DENIED, message="window coverage mismatch")

    rows = tuple(
        FixtureRow(
            timestamp_utc=bar.timestamp_utc,  # type: ignore[arg-type]
            open=bar.open,
            high=bar.high,
            low=bar.low,
            close=bar.close,
            volume=bar.volume,
        )
        for bar in selected
    )
    return FixtureWindow(
        snapshot_id=snapshot_id,
        requested_start_utc=format_utc(start_utc),
        requested_end_utc=format_utc(end_utc),
        rows=rows,
        fixture_synthetic=True,
        availability_time_verified=False,
        research_eligible=False,
        source_actual="fixture",
    )


def read_research_window(
    *,
    root: str,
    snapshot_id: str,
    start: str,
    end: str,
) -> None:
    """Research access is denied for every QD-003 v1 snapshot."""
    require_pyarrow()
    # Verify the snapshot so tampering cannot become a research success path,
    # then deny regardless of stored eligibility flags.
    try:
        identity, _decoded, _captured = _load_verified_snapshot(root, snapshot_id)
    except QuantdataError:
        raise QuantdataError(reasons.RESEARCH_DENIED, message="research reader denied")
    flags = (
        identity.get("fixture_synthetic"),
        identity.get("availability_time_verified"),
        identity.get("research_eligible"),
    )
    if any(type(flag) is not bool for flag in flags):
        raise QuantdataError(reasons.RESEARCH_DENIED, message="research reader denied")
    raise QuantdataError(reasons.RESEARCH_DENIED, message="research reader denied")


def inspect_fixture_snapshot(
    *,
    root: str,
    snapshot_id: str,
    start: str,
    end: str,
) -> dict[str, Any]:
    window = read_fixture_window(root=root, snapshot_id=snapshot_id, start=start, end=end)
    return {
        "snapshot_id": window.snapshot_id,
        "requested_start_utc": window.requested_start_utc,
        "requested_end_utc": window.requested_end_utc,
        "row_count": len(window.rows),
        "fixture_synthetic": True,
        "availability_time_verified": False,
        "research_eligible": False,
        "source_actual": "fixture",
        "export_offered": False,
    }
