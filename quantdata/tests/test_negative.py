"""Negative structural cases. Entire input is denied; no partial success."""

from __future__ import annotations

from pathlib import Path

import pytest

from quantdata.constants import CSV_HEADER_LINE, MAX_INPUT_BYTES
from quantdata.validation.engine import validate_fixture
from quantdata import reasons

from conftest import csv_for_timestamps, make_request, write_calendar, write_csv


def _deny(report: dict, *codes: str) -> None:
    assert report["structural_validation"] == "DENY"
    assert report["row_count_accepted"] == 0
    assert report["research_eligible"] is False
    assert report["availability_time_verified"] is False
    for code in codes:
        assert code in report["reason_codes"], report["reason_codes"]


def _valid_hour_csv() -> str:
    stamps = [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5)]
    return csv_for_timestamps(stamps)


def test_naive_timestamp_denied(tmp_path: Path, calendar_path: Path) -> None:
    text = _valid_hour_csv().replace("2024-01-02T00:00:00Z", "2024-01-02T00:00:00")
    csv_path = write_csv(tmp_path / "naive.csv", text)
    report = validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path))
    _deny(report, reasons.TIMESTAMP_NAIVE)


def test_naive_range_denied(tmp_path: Path, calendar_path: Path) -> None:
    csv_path = write_csv(tmp_path / "ok.csv", _valid_hour_csv())
    request = make_request(
        input_path=csv_path,
        calendar_path=calendar_path,
        start="2024-01-02T00:00:00",
        end="2024-01-02T01:00:00Z",
    )
    _deny(validate_fixture(request), reasons.RANGE_NAIVE)


@pytest.mark.parametrize(
    "field,value,code",
    [
        ("source", "yfinance", reasons.SOURCE_DENIED),
        ("source", "unknown", reasons.SOURCE_UNKNOWN),
        ("source", "mixed", reasons.SOURCE_MIXED),
        ("source", "ctrader", reasons.SOURCE_DENIED),
        ("symbol", "GC=F", reasons.SYMBOL_DENIED),
        ("price_side", "ASK", reasons.PRICE_SIDE_DENIED),
        ("timeframe", "1m", reasons.TIMEFRAME_DENIED),
        ("source_contract", "vendor_live_v1", reasons.CONTRACT_DENIED),
    ],
)
def test_wrong_identity_denied(
    tmp_path: Path,
    calendar_path: Path,
    field: str,
    value: str,
    code: str,
) -> None:
    csv_path = write_csv(tmp_path / "ok.csv", _valid_hour_csv())
    kwargs = {field: value}
    request = make_request(input_path=csv_path, calendar_path=calendar_path, **kwargs)
    _deny(validate_fixture(request), code)


def test_end_boundary_excluded(tmp_path: Path, calendar_path: Path) -> None:
    stamps = [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5)]
    stamps.append("2024-01-02T01:00:00Z")
    csv_path = write_csv(tmp_path / "end.csv", csv_for_timestamps(stamps))
    report = validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path))
    _deny(report, reasons.TIMESTAMP_AT_END_BOUNDARY)


def test_outside_range_rejected_entire_input(tmp_path: Path, calendar_path: Path) -> None:
    stamps = ["2024-01-01T23:55:00Z"] + [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5)]
    csv_path = write_csv(tmp_path / "outside.csv", csv_for_timestamps(stamps))
    report = validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path))
    _deny(report, reasons.TIMESTAMP_OUTSIDE_RANGE)


def test_duplicate_after_utc_normalization(tmp_path: Path, calendar_path: Path) -> None:
    stamps = [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5)]
    text = csv_for_timestamps(stamps)
    text += "2024-01-02T01:00:00+01:00,1900.10,1901.20,1899.50,1900.80,12.5\n"
    csv_path = write_csv(tmp_path / "dup.csv", text)
    report = validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path))
    _deny(report, reasons.TIMESTAMP_DUPLICATE_EXACT)


def test_conflicting_duplicate_denied(tmp_path: Path, calendar_path: Path) -> None:
    stamps = [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5)]
    text = csv_for_timestamps(stamps)
    text += "2024-01-02T00:00:00+00:00,1900.10,1901.20,1899.50,1900.99,12.5\n"
    csv_path = write_csv(tmp_path / "conflict.csv", text)
    report = validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path))
    _deny(report, reasons.TIMESTAMP_DUPLICATE_CONFLICT)


def test_missing_expected_bar_is_gap(tmp_path: Path, calendar_path: Path) -> None:
    stamps = [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5) if minute != 20]
    csv_path = write_csv(tmp_path / "gap.csv", csv_for_timestamps(stamps))
    report = validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path))
    _deny(report, reasons.GAP_UNEXPLAINED)
    assert "2024-01-02T00:20:00Z" in report["gap_report"]["missing_expected_utc"]


def test_off_grid_row_denied(tmp_path: Path, calendar_path: Path) -> None:
    stamps = [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5)]
    stamps[3] = "2024-01-02T00:16:00Z"
    csv_path = write_csv(tmp_path / "offgrid.csv", csv_for_timestamps(stamps))
    report = validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path))
    _deny(report, reasons.TIMESTAMP_OFF_GRID)


def test_late_row_denied(tmp_path: Path, calendar_path: Path) -> None:
    stamps = [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5)]
    stamps.append("2024-01-02T01:05:00Z")
    csv_path = write_csv(tmp_path / "late.csv", csv_for_timestamps(stamps))
    report = validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path))
    _deny(report, reasons.TIMESTAMP_OUTSIDE_RANGE)


def test_invalid_range_denied(tmp_path: Path, calendar_path: Path) -> None:
    csv_path = write_csv(tmp_path / "ok.csv", _valid_hour_csv())
    request = make_request(
        input_path=csv_path,
        calendar_path=calendar_path,
        start="2024-01-02T01:00:00Z",
        end="2024-01-02T00:00:00Z",
    )
    _deny(validate_fixture(request), reasons.RANGE_INVALID)


def test_range_longer_than_31_days_denied(tmp_path: Path, calendar_path: Path) -> None:
    csv_path = write_csv(tmp_path / "ok.csv", _valid_hour_csv())
    request = make_request(
        input_path=csv_path,
        calendar_path=calendar_path,
        start="2024-01-01T00:00:00Z",
        end="2024-02-02T00:00:00Z",
    )
    _deny(validate_fixture(request), reasons.RANGE_TOO_LONG)


@pytest.mark.parametrize(
    "open_,high,low,close,code",
    [
        ("1900.10", "1901.20", "1900.50", "1900.80", reasons.OHLC_LOW_GT_OPEN),
        ("1901.30", "1901.20", "1899.50", "1900.80", reasons.OHLC_OPEN_GT_HIGH),
        ("1900.10", "1901.20", "1900.90", "1900.80", reasons.OHLC_LOW_GT_CLOSE),
        ("1900.10", "1901.20", "1899.50", "1901.30", reasons.OHLC_CLOSE_GT_HIGH),
    ],
)
def test_each_ohlc_bound(
    tmp_path: Path,
    calendar_path: Path,
    open_: str,
    high: str,
    low: str,
    close: str,
    code: str,
) -> None:
    stamps = [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5)]
    lines = [CSV_HEADER_LINE]
    for index, ts in enumerate(stamps):
        if index == 0:
            lines.append(f"{ts},{open_},{high},{low},{close},12.5")
        else:
            lines.append(f"{ts},1900.10,1901.20,1899.50,1900.80,12.5")
    csv_path = write_csv(tmp_path / "ohlc.csv", "\n".join(lines) + "\n")
    _deny(validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path)), code)


@pytest.mark.parametrize(
    "open_,volume,code",
    [
        ("nan", "12.5", reasons.OHLC_NONFINITE),
        ("inf", "12.5", reasons.OHLC_NONFINITE),
        ("-1900.10", "12.5", reasons.OHLC_NONPOSITIVE),
        ("0", "12.5", reasons.OHLC_NONPOSITIVE),
        ("1900.10", "-1", reasons.VOLUME_NEGATIVE),
        ("1900.10", "nan", reasons.VOLUME_NONFINITE),
    ],
)
def test_nonfinite_and_negative_values(
    tmp_path: Path,
    calendar_path: Path,
    open_: str,
    volume: str,
    code: str,
) -> None:
    stamps = [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5)]
    lines = [CSV_HEADER_LINE, f"{stamps[0]},{open_},1901.20,1899.50,1900.80,{volume}"]
    for ts in stamps[1:]:
        lines.append(f"{ts},1900.10,1901.20,1899.50,1900.80,12.5")
    csv_path = write_csv(tmp_path / "badnum.csv", "\n".join(lines) + "\n")
    _deny(validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path)), code)


def test_empty_fixture_denied(tmp_path: Path, calendar_path: Path) -> None:
    csv_path = write_csv(tmp_path / "empty.csv", "")
    _deny(validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path)), reasons.INPUT_EMPTY)


def test_header_only_denied(tmp_path: Path, calendar_path: Path) -> None:
    csv_path = write_csv(tmp_path / "header.csv", CSV_HEADER_LINE + "\n")
    _deny(validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path)), reasons.INPUT_EMPTY)


def test_invalid_header_denied(tmp_path: Path, calendar_path: Path) -> None:
    csv_path = write_csv(tmp_path / "header.csv", "time,open,high,low,close,volume\n")
    _deny(validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path)), reasons.HEADER_INVALID)


def test_truncated_row_denied(tmp_path: Path, calendar_path: Path) -> None:
    csv_path = write_csv(tmp_path / "trunc.csv", CSV_HEADER_LINE + "\n2024-01-02T00:00:00Z,1900.10\n")
    _deny(validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path)), reasons.ROW_TRUNCATED)


def test_extra_column_denied(tmp_path: Path, calendar_path: Path) -> None:
    csv_path = write_csv(
        tmp_path / "extra.csv",
        CSV_HEADER_LINE + "\n2024-01-02T00:00:00Z,1900.10,1901.20,1899.50,1900.80,12.5,extra\n",
    )
    _deny(
        validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path)),
        reasons.ROW_EXTRA_COLUMNS,
    )


def test_oversize_bytes_denied(tmp_path: Path, calendar_path: Path) -> None:
    csv_path = tmp_path / "huge.csv"
    csv_path.write_bytes(b"x" * (MAX_INPUT_BYTES + 1))
    _deny(
        validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path)),
        reasons.INPUT_OVERSIZE_BYTES,
    )


def test_oversize_rows_denied(tmp_path: Path, calendar_path: Path) -> None:
    lines = [CSV_HEADER_LINE]
    for index in range(10_001):
        lines.append(f"2024-01-02T00:00:00Z,1900.10,1901.20,1899.50,1900.80,{index}")
    csv_path = write_csv(tmp_path / "rows.csv", "\n".join(lines) + "\n")
    _deny(
        validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path)),
        reasons.INPUT_OVERSIZE_ROWS,
    )


def test_missing_calendar_denied(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path / "ok.csv", _valid_hour_csv())
    request = make_request(input_path=csv_path, calendar_path=tmp_path / "missing.json")
    _deny(validate_fixture(request), reasons.CALENDAR_MISSING)


def test_inferred_vendor_calendar_denied(tmp_path: Path) -> None:
    calendar = write_calendar(tmp_path / "calendar.json", vendor_sessions_claimed=True)
    csv_path = write_csv(tmp_path / "ok.csv", _valid_hour_csv())
    _deny(
        validate_fixture(make_request(input_path=csv_path, calendar_path=calendar)),
        reasons.CALENDAR_INVALID,
    )


def test_range_with_no_expected_bars_denied(tmp_path: Path) -> None:
    calendar = write_calendar(
        tmp_path / "calendar.json",
        closures=[
            {
                "start": "2024-01-02T00:00:00Z",
                "end": "2024-01-02T01:00:00Z",
                "label": "synthetic_full_closure",
            }
        ],
    )
    csv_path = write_csv(tmp_path / "ok.csv", _valid_hour_csv())
    _deny(
        validate_fixture(make_request(input_path=csv_path, calendar_path=calendar)),
        reasons.RANGE_NO_EXPECTED_BARS,
    )


def test_non_monotonic_denied(tmp_path: Path, calendar_path: Path) -> None:
    stamps = [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5)]
    stamps[1], stamps[2] = stamps[2], stamps[1]
    csv_path = write_csv(tmp_path / "order.csv", csv_for_timestamps(stamps))
    _deny(
        validate_fixture(make_request(input_path=csv_path, calendar_path=calendar_path)),
        reasons.TIMESTAMP_NOT_MONOTONIC,
    )
