"""Positive structural cases. Success never grants research eligibility."""

from __future__ import annotations

import hashlib
from pathlib import Path

from quantdata.validation.engine import validate_fixture
from quantdata.validation.timestamps import format_utc

from conftest import (
    FIXTURES,
    csv_for_timestamps,
    grid_timestamps,
    make_request,
    utc,
    write_calendar,
    write_csv,
)


def _assert_ineligible(report: dict) -> None:
    assert report["availability_time_verified"] is False
    assert report["research_eligible"] is False
    assert report["export_offered"] is False
    assert report["fixture_synthetic"] is True
    assert report["vendor_contract_verified"] is False
    assert report["vendor_timezone_attested"] is False
    assert report["source_actual"] == "fixture"
    assert "FIXTURE_SYNTHETIC" in report["eligibility_reason_codes"]


def test_documented_5m_offset_fixture_passes(calendar_path: Path) -> None:
    csv_path = FIXTURES / "xauusd_bid_5m_minimal.csv"
    request = make_request(input_path=csv_path, calendar_path=calendar_path)
    report = validate_fixture(request, run_utc="2026-12-21T00:00:00Z")
    assert report["structural_validation"] == "PASS"
    assert report["reason_codes"] == []
    assert report["row_count_input"] == 12
    assert report["row_count_accepted"] == 12
    assert report["observed_first_timestamp_utc"] == "2024-01-02T00:00:00Z"
    assert report["observed_last_timestamp_utc"] == "2024-01-02T00:55:00Z"
    digest = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    assert report["input_sha256"] == digest
    _assert_ineligible(report)


def test_positive_minimal_each_timeframe_with_offset(tmp_path: Path, calendar_path: Path) -> None:
    windows = {
        "5m": ("2024-01-02T00:00:00Z", "2024-01-02T00:15:00Z"),
        "15m": ("2024-01-02T00:00:00Z", "2024-01-02T00:45:00Z"),
        "1h": ("2024-01-02T00:00:00Z", "2024-01-02T03:00:00Z"),
    }
    for timeframe, (start, end) in windows.items():
        stamps = [
            format_utc(ts).replace("Z", "+00:00")
            for ts in grid_timestamps(utc(start), utc(end), timeframe)
        ]
        # Represent the same instants with a +01:00 offset.
        offset_stamps = []
        for ts in grid_timestamps(utc(start), utc(end), timeframe):
            local = ts.astimezone(utc("2024-01-02T00:00:00+01:00").tzinfo)
            offset_stamps.append(local.isoformat())
        csv_path = write_csv(tmp_path / f"{timeframe}.csv", csv_for_timestamps(offset_stamps))
        request = make_request(
            input_path=csv_path,
            calendar_path=calendar_path,
            timeframe=timeframe,
            start=start,
            end=end,
        )
        report = validate_fixture(request, run_utc="2026-12-21T00:00:00Z")
        assert report["structural_validation"] == "PASS", (timeframe, report["reason_codes"])
        assert report["row_count_accepted"] == len(offset_stamps)
        _assert_ineligible(report)
        assert stamps  # generated UTC labels stay unused except as a sanity length check


def test_dst_us_spring_forward_offsets(tmp_path: Path) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    # 1h bars around US DST start 2024-03-10: 01:00 EST then 03:00 EDT.
    rows = [
        "2024-03-10T01:00:00-05:00,1900.10,1901.20,1899.50,1900.80,12.5",
        "2024-03-10T03:00:00-04:00,1900.80,1901.00,1900.10,1900.40,11.0",
    ]
    csv_path = write_csv(
        tmp_path / "dst.csv",
        "timestamp,open,high,low,close,volume\n" + "\n".join(rows) + "\n",
    )
    request = make_request(
        input_path=csv_path,
        calendar_path=calendar,
        timeframe="1h",
        start="2024-03-10T06:00:00Z",
        end="2024-03-10T08:00:00Z",
    )
    report = validate_fixture(request, run_utc="2026-12-21T00:00:00Z")
    assert report["structural_validation"] == "PASS", report["reason_codes"]
    assert report["observed_first_timestamp_utc"] == "2024-03-10T06:00:00Z"
    assert report["observed_last_timestamp_utc"] == "2024-03-10T07:00:00Z"
    _assert_ineligible(report)


def test_dst_eu_spring_forward_offsets(tmp_path: Path) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    rows = [
        "2024-03-31T01:00:00+01:00,1900.10,1901.20,1899.50,1900.80,12.5",
        "2024-03-31T03:00:00+02:00,1900.80,1901.00,1900.10,1900.40,11.0",
    ]
    csv_path = write_csv(
        tmp_path / "eu_dst.csv",
        "timestamp,open,high,low,close,volume\n" + "\n".join(rows) + "\n",
    )
    request = make_request(
        input_path=csv_path,
        calendar_path=calendar,
        timeframe="1h",
        start="2024-03-31T00:00:00Z",
        end="2024-03-31T02:00:00Z",
    )
    report = validate_fixture(request, run_utc="2026-12-21T00:00:00Z")
    assert report["structural_validation"] == "PASS", report["reason_codes"]
    _assert_ineligible(report)


def test_closed_slots_reported_separately(tmp_path: Path) -> None:
    calendar = write_calendar(
        tmp_path / "calendar.json",
        closures=[
            {
                "start": "2024-01-02T00:10:00Z",
                "end": "2024-01-02T00:20:00Z",
                "label": "synthetic_fixture_closure",
            }
        ],
    )
    stamps = [
        "2024-01-02T00:00:00Z",
        "2024-01-02T00:05:00Z",
        "2024-01-02T00:20:00Z",
        "2024-01-02T00:25:00Z",
    ]
    csv_path = write_csv(tmp_path / "closed.csv", csv_for_timestamps(stamps))
    request = make_request(
        input_path=csv_path,
        calendar_path=calendar,
        start="2024-01-02T00:00:00Z",
        end="2024-01-02T00:30:00Z",
    )
    report = validate_fixture(request, run_utc="2026-12-21T00:00:00Z")
    assert report["structural_validation"] == "PASS", report["reason_codes"]
    assert report["gap_report"]["closed_slots_utc"] == [
        "2024-01-02T00:10:00Z",
        "2024-01-02T00:15:00Z",
    ]
    assert report["gap_report"]["missing_expected_utc"] == []
    _assert_ineligible(report)


def test_deterministic_fields_ignore_run_utc(calendar_path: Path) -> None:
    csv_path = FIXTURES / "xauusd_bid_5m_minimal.csv"
    request = make_request(input_path=csv_path, calendar_path=calendar_path)
    first = validate_fixture(request, run_utc="2026-12-21T00:00:00Z")
    second = validate_fixture(request, run_utc="2026-12-21T01:00:00Z")
    first_det = dict(first)
    second_det = dict(second)
    first_det.pop("run_utc")
    second_det.pop("run_utc")
    assert first_det == second_det
    assert first["run_utc"] != second["run_utc"]
