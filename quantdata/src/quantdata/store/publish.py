"""Publish a validated synthetic fixture into the local quarantine store."""

from __future__ import annotations

import os
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from quantdata.contract import FixtureRequest
from quantdata.errors import QuantdataError
from quantdata.sources.fixture import FixtureBar
from quantdata.store.constants import (
    MAX_MANIFEST_BYTES,
    MAX_PARQUET_OBJECT_BYTES,
    MAX_PARQUET_TOTAL_BYTES,
    MAX_PARTITIONS,
)
from quantdata.store.deps import require_pyarrow
from quantdata.store.fs import (
    capability_test,
    open_dir_chain,
    open_root,
    publish_bytes,
    read_regular,
    sha256_hex,
)
from quantdata.store import hooks
from quantdata.store.keys import (
    input_calendar_key,
    input_csv_key,
    manifest_key,
    parquet_key,
    split_key,
)
from quantdata.store.manifest import (
    build_identity,
    envelope_bytes,
    partition_descriptor,
    snapshot_id_for,
)
from quantdata.store.parquet_io import write_partition_bytes
from quantdata.validation.capture import MAX_CALENDAR_BYTES, CapturedFixture, capture_validated_fixture
from quantdata.validation.timestamps import format_utc
from quantdata.constants import MAX_INPUT_BYTES
from quantdata import reasons


def _month_groups(bars: tuple[FixtureBar, ...]) -> list[tuple[int, int, list[FixtureBar]]]:
    grouped: dict[tuple[int, int], list[FixtureBar]] = defaultdict(list)
    previous: datetime | None = None
    seen: set[datetime] = set()
    for bar in bars:
        ts = bar.timestamp_utc
        assert isinstance(ts, datetime)
        utc = ts.astimezone(timezone.utc)
        if previous is not None and utc <= previous:
            raise QuantdataError(reasons.TIMESTAMP_NOT_MONOTONIC, message="bars must be strictly ascending")
        if utc in seen:
            raise QuantdataError(reasons.TIMESTAMP_DUPLICATE_EXACT, message="duplicate timestamp")
        seen.add(utc)
        previous = utc
        grouped[(utc.year, utc.month)].append(bar)
    items = sorted(grouped.items())
    if not items or len(items) > MAX_PARTITIONS:
        raise QuantdataError(reasons.STORE_BOUNDS, message="partition count out of bounds")
    return [(year, month, rows) for (year, month), rows in items]


def _publish_key(root_fd: int, key: str, data: bytes, *, max_bytes: int) -> None:
    parts = split_key(key)
    dir_fd = open_dir_chain(root_fd, parts[:-1], create=True)
    try:
        publish_bytes(dir_fd, parts[-1], data, max_bytes=max_bytes)
    finally:
        os.close(dir_fd)


def _read_key(root_fd: int, key: str, *, max_bytes: int) -> bytes:
    parts = split_key(key)
    dir_fd = open_dir_chain(root_fd, parts[:-1], create=False)
    try:
        return read_regular(dir_fd, parts[-1], max_bytes=max_bytes)
    finally:
        os.close(dir_fd)


def publish_fixture(request: FixtureRequest, *, root: str) -> dict[str, Any]:
    require_pyarrow()
    captured = capture_validated_fixture(request)
    return publish_captured(captured, root=root)


def publish_captured(captured: CapturedFixture, *, root: str) -> dict[str, Any]:
    require_pyarrow()
    groups = _month_groups(captured.bars)
    parquet_objects: list[tuple[str, bytes, dict[str, Any]]] = []
    total = 0
    descriptors: list[dict[str, Any]] = []
    for year, month, rows in groups:
        payload = write_partition_bytes(rows)
        digest = sha256_hex(payload)
        total += len(payload)
        if total > MAX_PARQUET_TOTAL_BYTES:
            raise QuantdataError(reasons.PARQUET_BOUNDS, message="total parquet bytes exceed 48 MiB")
        key = parquet_key(
            timeframe=captured.request.timeframe,
            year=year,
            month=month,
            sha256=digest,
        )
        descriptor = partition_descriptor(
            timeframe=captured.request.timeframe,
            year=year,
            month=month,
            sha256=digest,
            byte_length=len(payload),
            row_count=len(rows),
            first_utc=format_utc(rows[0].timestamp_utc),  # type: ignore[arg-type]
            last_utc=format_utc(rows[-1].timestamp_utc),  # type: ignore[arg-type]
        )
        parquet_objects.append((key, payload, descriptor))
        descriptors.append(descriptor)
    descriptors.sort(key=lambda item: (item["year"], item["month"], item["key"]))

    identity = build_identity(captured, descriptors)
    snapshot_id = snapshot_id_for(identity)
    manifest = envelope_bytes(identity, snapshot_id)

    root_fd = open_root(root)
    try:
        capability_test(root_fd)
        _publish_key(root_fd, input_csv_key(captured.input_sha256), captured.input_bytes, max_bytes=MAX_INPUT_BYTES)
        _publish_key(
            root_fd,
            input_calendar_key(captured.calendar_sha256),
            captured.calendar_bytes,
            max_bytes=MAX_CALENDAR_BYTES,
        )
        for key, payload, _descriptor in parquet_objects:
            _publish_key(root_fd, key, payload, max_bytes=MAX_PARQUET_OBJECT_BYTES)

        # Re-open and verify every referenced object before the manifest commit.
        csv_bytes = _read_key(root_fd, input_csv_key(captured.input_sha256), max_bytes=MAX_INPUT_BYTES)
        cal_bytes = _read_key(
            root_fd,
            input_calendar_key(captured.calendar_sha256),
            max_bytes=MAX_CALENDAR_BYTES,
        )
        if csv_bytes != captured.input_bytes or cal_bytes != captured.calendar_bytes:
            raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="lineage bytes mismatch")
        for key, payload, descriptor in parquet_objects:
            stored = _read_key(root_fd, key, max_bytes=MAX_PARQUET_OBJECT_BYTES)
            if stored != payload or sha256_hex(stored) != descriptor["sha256"] or len(stored) != descriptor["byte_length"]:
                raise QuantdataError(reasons.SNAPSHOT_CORRUPT, message="parquet verify failed")

        hooks.fire("before_manifest")
        _publish_key(root_fd, manifest_key(snapshot_id), manifest, max_bytes=MAX_MANIFEST_BYTES)
    finally:
        os.close(root_fd)

    return {
        "snapshot_id": snapshot_id,
        "row_count": len(captured.bars),
        "partition_count": len(descriptors),
        "fixture_synthetic": True,
        "availability_time_verified": False,
        "research_eligible": False,
        "source_actual": "fixture",
    }
