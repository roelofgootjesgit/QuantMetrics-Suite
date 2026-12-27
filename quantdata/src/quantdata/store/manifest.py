"""Versioned canonical snapshot identity and envelope."""

from __future__ import annotations

import hashlib
from typing import Any

from quantdata.constants import (
    ADAPTER_VERSION,
    ALLOWED_INSTRUMENT,
    ALLOWED_PRICE_SIDE,
    ALLOWED_SOURCE,
    DECLARED_PROVIDER_INSTRUMENT_IDENTITY,
    SOURCE_ACTUAL_FIXTURE,
    SOURCE_CONTRACT_ID,
    VOLUME_UNITS,
)
from quantdata.errors import QuantdataError
from quantdata.store.canonical import canonical_bytes, parse_canonical_bytes
from quantdata.store.constants import (
    AVAILABILITY_CONTRACT_ID,
    ELIGIBILITY_REASON_CODES,
    MAX_MANIFEST_BYTES,
    PRICE_CONTRACT_ID,
    PYARROW_REQUIRED_VERSION,
    SCHEMA_ID,
    SCHEMA_VERSION,
    SOURCE_TERMS,
    STORE_EVIDENCE_VERSION,
    TIMESTAMP_CONTRACT_ID,
    VOLUME_CONTRACT_ID,
    WRITER_RECIPE,
    WRITER_RECIPE_ID,
)
from quantdata.store.fs import is_sha256_hex
from quantdata.store.keys import parquet_key
from quantdata.validation.capture import CapturedFixture
from quantdata.validation.timestamps import format_utc
from quantdata import reasons

ENVELOPE_KEYS = frozenset({"schema_version", "snapshot_id", "identity"})


def snapshot_id_for(identity: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_bytes(identity)).hexdigest()


def envelope_bytes(identity: dict[str, Any], snapshot_id: str) -> bytes:
    envelope = {
        "identity": identity,
        "schema_version": SCHEMA_VERSION,
        "snapshot_id": snapshot_id,
    }
    data = canonical_bytes(envelope)
    if len(data) > MAX_MANIFEST_BYTES:
        raise QuantdataError(reasons.MANIFEST_OVERSIZE, message="manifest exceeds 4 MiB")
    return data


def _require_bool(value: Any, expected: bool, *, field: str) -> None:
    if type(value) is not bool or value is not expected:
        raise QuantdataError(reasons.MANIFEST_INVALID, message=f"{field} invalid")


def _require_str(value: Any, *, field: str) -> str:
    if not isinstance(value, str) or value == "":
        raise QuantdataError(reasons.MANIFEST_INVALID, message=f"{field} invalid")
    return value


def _require_int(value: Any, *, field: str) -> int:
    if type(value) is not int:
        raise QuantdataError(reasons.MANIFEST_INVALID, message=f"{field} invalid")
    return value


def build_identity(
    captured: CapturedFixture,
    partitions: list[dict[str, Any]],
) -> dict[str, Any]:
    report = captured.report
    first = captured.bars[0].timestamp_utc
    last = captured.bars[-1].timestamp_utc
    identity = {
        "actual_first_utc": format_utc(first),  # type: ignore[arg-type]
        "actual_last_utc": format_utc(last),  # type: ignore[arg-type]
        "adapter_version": ADAPTER_VERSION,
        "availability_contract_id": AVAILABILITY_CONTRACT_ID,
        "availability_time_verified": False,
        "bar_open_semantics_verified": False,
        "calendar": {
            "byte_length": len(captured.calendar_bytes),
            "calendar_id": captured.calendar.calendar_id,
            "role": "synthetic_calendar_json",
            "sha256": captured.calendar_sha256,
        },
        "canonical_instrument": ALLOWED_INSTRUMENT,
        "data_kind": "ohlcv_bar",
        "declared_provider_instrument_identity": DECLARED_PROVIDER_INSTRUMENT_IDENTITY,
        "eligibility_reason_codes": list(ELIGIBILITY_REASON_CODES),
        "evidence_version": STORE_EVIDENCE_VERSION,
        "fixture_synthetic": True,
        "gap_report": {
            "closed_slots_utc": list(report["gap_report"]["closed_slots_utc"]),
            "closures": list(report["gap_report"]["closures"]),
            "expected_bar_count": int(report["gap_report"]["expected_bar_count"]),
            "missing_expected_utc": list(report["gap_report"]["missing_expected_utc"]),
            "observed_bar_count": int(report["gap_report"]["observed_bar_count"]),
            "unexpected_observed_utc": list(report["gap_report"]["unexpected_observed_utc"]),
        },
        "input": {
            "byte_length": len(captured.input_bytes),
            "role": "synthetic_fixture_csv",
            "sha256": captured.input_sha256,
        },
        "partitions": partitions,
        "price_contract_id": PRICE_CONTRACT_ID,
        "price_side": ALLOWED_PRICE_SIDE,
        "provider_identity_provenance": "fixture_declared_not_acquired",
        "pyarrow_version": PYARROW_REQUIRED_VERSION,
        "requested_end_utc": format_utc(captured.bound.end_utc),
        "requested_start_utc": format_utc(captured.bound.start_utc),
        "research_eligible": False,
        "row_count": len(captured.bars),
        "schema_id": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "single_source": True,
        "source_actual": SOURCE_ACTUAL_FIXTURE,
        "source_contract": SOURCE_CONTRACT_ID,
        "source_requested": ALLOWED_SOURCE,
        "source_terms": SOURCE_TERMS,
        "structural_validation": "PASS",
        "symbol": captured.request.symbol,
        "timeframe": captured.request.timeframe,
        "timestamp_contract_id": TIMESTAMP_CONTRACT_ID,
        "timestamp_normalization": "aware_offset_to_utc",
        "vendor_contract_verified": False,
        "vendor_sessions_claimed": False,
        "vendor_timezone_attested": False,
        "volume_contract_id": VOLUME_CONTRACT_ID,
        "volume_units": VOLUME_UNITS,
        "writer_recipe": dict(WRITER_RECIPE),
        "writer_recipe_id": WRITER_RECIPE_ID,
    }
    return identity


def partition_descriptor(
    *,
    timeframe: str,
    year: int,
    month: int,
    sha256: str,
    byte_length: int,
    row_count: int,
    first_utc: str,
    last_utc: str,
) -> dict[str, Any]:
    return {
        "availability_time_verified": False,
        "byte_length": byte_length,
        "first_utc": first_utc,
        "fixture_synthetic": True,
        "key": parquet_key(timeframe=timeframe, year=year, month=month, sha256=sha256),
        "last_utc": last_utc,
        "month": month,
        "research_eligible": False,
        "row_count": row_count,
        "schema_id": SCHEMA_ID,
        "sha256": sha256,
        "year": year,
    }


def parse_envelope(data: bytes, *, filename: str) -> tuple[dict[str, Any], str]:
    if len(data) > MAX_MANIFEST_BYTES:
        raise QuantdataError(reasons.MANIFEST_OVERSIZE, message="manifest exceeds 4 MiB")
    parsed = parse_canonical_bytes(data)
    if not isinstance(parsed, dict) or set(parsed) != ENVELOPE_KEYS:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="envelope fields invalid")
    if parsed.get("schema_version") != SCHEMA_VERSION or type(parsed.get("schema_version")) is not int:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="unsupported schema")
    snapshot_id = parsed.get("snapshot_id")
    identity = parsed.get("identity")
    if not isinstance(snapshot_id, str) or not is_sha256_hex(snapshot_id):
        raise QuantdataError(reasons.SNAPSHOT_ID_INVALID, message="snapshot id invalid")
    if filename != f"{snapshot_id}.json":
        raise QuantdataError(reasons.MANIFEST_INVALID, message="manifest filename mismatch")
    if not isinstance(identity, dict):
        raise QuantdataError(reasons.MANIFEST_INVALID, message="identity missing")
    expected = snapshot_id_for(identity)
    if expected != snapshot_id:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="snapshot id mismatch")
    if envelope_bytes(identity, snapshot_id) != data:
        raise QuantdataError(reasons.MANIFEST_NONCANONICAL, message="envelope bytes mismatch")
    verify_identity(identity)
    return identity, snapshot_id


def verify_identity(identity: dict[str, Any]) -> None:
    _require_int(identity.get("schema_version"), field="schema_version")
    if identity["schema_version"] != SCHEMA_VERSION:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="unsupported identity schema")
    if identity.get("schema_id") != SCHEMA_ID:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="schema id invalid")
    if identity.get("evidence_version") != STORE_EVIDENCE_VERSION:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="evidence version invalid")
    if identity.get("pyarrow_version") != PYARROW_REQUIRED_VERSION:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="pyarrow version invalid")
    if identity.get("writer_recipe_id") != WRITER_RECIPE_ID:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="writer recipe invalid")
    if identity.get("writer_recipe") != WRITER_RECIPE:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="writer recipe parameters invalid")
    if identity.get("source_requested") != ALLOWED_SOURCE:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="source_requested invalid")
    if identity.get("source_actual") != SOURCE_ACTUAL_FIXTURE:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="source_actual invalid")
    if identity.get("source_contract") != SOURCE_CONTRACT_ID:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="source_contract invalid")
    if identity.get("canonical_instrument") != ALLOWED_INSTRUMENT:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="instrument invalid")
    if identity.get("price_side") != ALLOWED_PRICE_SIDE:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="price side invalid")
    if identity.get("structural_validation") != "PASS":
        raise QuantdataError(reasons.MANIFEST_INVALID, message="structural validation invalid")
    _require_bool(identity.get("single_source"), True, field="single_source")
    _require_bool(identity.get("fixture_synthetic"), True, field="fixture_synthetic")
    _require_bool(identity.get("availability_time_verified"), False, field="availability_time_verified")
    _require_bool(identity.get("research_eligible"), False, field="research_eligible")
    _require_bool(identity.get("vendor_contract_verified"), False, field="vendor_contract_verified")
    _require_bool(identity.get("vendor_timezone_attested"), False, field="vendor_timezone_attested")
    _require_bool(identity.get("vendor_sessions_claimed"), False, field="vendor_sessions_claimed")
    _require_bool(identity.get("bar_open_semantics_verified"), False, field="bar_open_semantics_verified")
    if identity.get("eligibility_reason_codes") != list(ELIGIBILITY_REASON_CODES):
        raise QuantdataError(reasons.MANIFEST_INVALID, message="eligibility reasons invalid")
    partitions = identity.get("partitions")
    if not isinstance(partitions, list) or not partitions:
        raise QuantdataError(reasons.MANIFEST_INVALID, message="partitions missing")
    previous: tuple[int, int, str] | None = None
    total_rows = 0
    for item in partitions:
        if not isinstance(item, dict):
            raise QuantdataError(reasons.MANIFEST_INVALID, message="partition descriptor invalid")
        year = _require_int(item.get("year"), field="year")
        month = _require_int(item.get("month"), field="month")
        key = _require_str(item.get("key"), field="key")
        sha = _require_str(item.get("sha256"), field="sha256")
        if not is_sha256_hex(sha):
            raise QuantdataError(reasons.MANIFEST_INVALID, message="partition hash invalid")
        expected_key = parquet_key(
            timeframe=_require_str(identity.get("timeframe"), field="timeframe"),
            year=year,
            month=month,
            sha256=sha,
        )
        if key != expected_key:
            raise QuantdataError(reasons.MANIFEST_INVALID, message="partition key mismatch")
        _require_bool(item.get("fixture_synthetic"), True, field="partition.fixture_synthetic")
        _require_bool(
            item.get("availability_time_verified"),
            False,
            field="partition.availability_time_verified",
        )
        _require_bool(item.get("research_eligible"), False, field="partition.research_eligible")
        if item.get("schema_id") != SCHEMA_ID:
            raise QuantdataError(reasons.MANIFEST_INVALID, message="partition schema invalid")
        row_count = _require_int(item.get("row_count"), field="row_count")
        byte_length = _require_int(item.get("byte_length"), field="byte_length")
        if row_count < 1 or byte_length < 1:
            raise QuantdataError(reasons.MANIFEST_INVALID, message="partition counts invalid")
        total_rows += row_count
        order = (year, month, key)
        if previous is not None and order <= previous:
            raise QuantdataError(reasons.MANIFEST_INVALID, message="partition order invalid")
        previous = order
    if total_rows != identity.get("row_count"):
        raise QuantdataError(reasons.MANIFEST_INVALID, message="row count mismatch")
    for descriptor_name in ("input", "calendar"):
        descriptor = identity.get(descriptor_name)
        if not isinstance(descriptor, dict):
            raise QuantdataError(reasons.MANIFEST_INVALID, message=f"{descriptor_name} descriptor missing")
        sha = descriptor.get("sha256")
        if not isinstance(sha, str) or not is_sha256_hex(sha):
            raise QuantdataError(reasons.MANIFEST_INVALID, message=f"{descriptor_name} hash invalid")
        _require_int(descriptor.get("byte_length"), field=f"{descriptor_name}.byte_length")
