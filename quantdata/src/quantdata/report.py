"""Deterministic structural validation report. Stdout only in QD-002."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from quantdata.constants import (
    ADAPTER_VERSION,
    ALLOWED_INSTRUMENT,
    DECLARED_PROVIDER_INSTRUMENT_IDENTITY,
    EVIDENCE_VERSION,
    SOURCE_ACTUAL_FIXTURE,
    VOLUME_UNITS,
)
from quantdata import reasons


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def eligibility_reason_codes() -> list[str]:
    return [
        reasons.FIXTURE_SYNTHETIC,
        reasons.VENDOR_CONTRACT_UNVERIFIED,
        reasons.AVAILABILITY_TIME_UNVERIFIED,
    ]


def empty_report() -> dict[str, Any]:
    return {
        "adapter_version": ADAPTER_VERSION,
        "evidence_version": EVIDENCE_VERSION,
        "canonical_instrument": ALLOWED_INSTRUMENT,
        "declared_provider_instrument_identity": DECLARED_PROVIDER_INSTRUMENT_IDENTITY,
        "provider_identity_provenance": "fixture_declared_not_acquired",
        "source_actual": SOURCE_ACTUAL_FIXTURE,
        "source_requested": None,
        "source_contract": None,
        "symbol": None,
        "price_side": None,
        "timeframe": None,
        "data_kind": "ohlcv_bar",
        "volume_units": VOLUME_UNITS,
        "requested_start_utc": None,
        "requested_end_utc": None,
        "observed_first_timestamp_utc": None,
        "observed_last_timestamp_utc": None,
        "row_count_input": 0,
        "row_count_accepted": 0,
        "input_sha256": None,
        "calendar_id": None,
        "calendar_sha256": None,
        "calendar_kind": None,
        "vendor_sessions_claimed": False,
        "timestamp_normalization": "aware_offset_to_utc",
        "vendor_timezone_attested": False,
        "bar_open_semantics_verified": False,
        "fixture_synthetic": True,
        "vendor_contract_verified": False,
        "availability_time_verified": False,
        "research_eligible": False,
        "export_offered": False,
        "structural_validation": "DENY",
        "reason_codes": [],
        "eligibility_reason_codes": eligibility_reason_codes(),
        "gap_report": {
            "expected_bar_count": 0,
            "observed_bar_count": 0,
            "missing_expected_utc": [],
            "unexpected_observed_utc": [],
            "closed_slots_utc": [],
            "closures": [],
        },
        "run_utc": None,
    }


def finalize_report(report: dict[str, Any], *, run_utc: str | None = None) -> dict[str, Any]:
    report["availability_time_verified"] = False
    report["research_eligible"] = False
    report["export_offered"] = False
    report["fixture_synthetic"] = True
    report["vendor_contract_verified"] = False
    report["vendor_timezone_attested"] = False
    report["eligibility_reason_codes"] = eligibility_reason_codes()
    report["reason_codes"] = sorted(set(report.get("reason_codes") or []))
    if report["reason_codes"]:
        report["structural_validation"] = "DENY"
        report["row_count_accepted"] = 0
    elif report.get("structural_validation") != "PASS":
        report["structural_validation"] = "DENY"
        report["row_count_accepted"] = 0
    report["run_utc"] = run_utc or utc_now_iso()
    return report


def dumps_report(report: dict[str, Any]) -> str:
    deterministic = dict(report)
    run_utc = deterministic.pop("run_utc", None)
    payload = {
        "deterministic": deterministic,
        "run_metadata": {"run_utc": run_utc},
    }
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
