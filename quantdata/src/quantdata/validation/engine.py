"""Offline structural validation engine for synthetic fixture bars."""

from __future__ import annotations

import hashlib
from datetime import datetime
from decimal import Decimal
from typing import Any

from quantdata.constants import ALLOWED_INSTRUMENT, SOURCE_ACTUAL_FIXTURE
from quantdata.contract import BoundContract, FixtureRequest, bind_contract
from quantdata.errors import QuantdataError
from quantdata.report import empty_report, finalize_report
from quantdata.sources.fixture import FixtureBar, parse_fixture_csv
from quantdata.sources.transport import FixtureTransport, LocalFileTransport
from quantdata.validation.calendar import (
    ExpectedGrid,
    SyntheticCalendar,
    build_expected_grid,
    calendar_report_closures,
    load_calendar_file,
)
from quantdata.validation.timestamps import format_utc, is_aligned
from quantdata import reasons


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _ohlc_reason_codes(bar: FixtureBar) -> list[str]:
    codes: list[str] = []
    prices = (bar.open, bar.high, bar.low, bar.close)
    if any(not value.is_finite() for value in prices):
        codes.append(reasons.OHLC_NONFINITE)
        return codes
    if any(value <= 0 for value in prices):
        codes.append(reasons.OHLC_NONPOSITIVE)
    if bar.low > bar.open:
        codes.append(reasons.OHLC_LOW_GT_OPEN)
    if bar.open > bar.high:
        codes.append(reasons.OHLC_OPEN_GT_HIGH)
    if bar.low > bar.close:
        codes.append(reasons.OHLC_LOW_GT_CLOSE)
    if bar.close > bar.high:
        codes.append(reasons.OHLC_CLOSE_GT_HIGH)
    if bar.low > bar.high:
        codes.append(reasons.OHLC_LOW_GT_HIGH)
    if not bar.volume.is_finite():
        codes.append(reasons.VOLUME_NONFINITE)
    elif bar.volume < 0:
        codes.append(reasons.VOLUME_NEGATIVE)
    return codes


def _bar_identity(bar: FixtureBar) -> tuple[Decimal, Decimal, Decimal, Decimal, Decimal]:
    return (bar.open, bar.high, bar.low, bar.close, bar.volume)


def validate_fixture(
    request: FixtureRequest,
    *,
    transport: FixtureTransport | None = None,
    calendar: SyntheticCalendar | None = None,
    run_utc: str | None = None,
) -> dict[str, Any]:
    """Validate a local fixture. Never writes files or opens network sockets."""
    report = empty_report()
    report["source_requested"] = request.source or None
    report["source_contract"] = request.source_contract or None
    report["symbol"] = request.symbol or None
    report["price_side"] = request.price_side or None
    report["timeframe"] = request.timeframe or None
    report["source_actual"] = SOURCE_ACTUAL_FIXTURE
    report["canonical_instrument"] = ALLOWED_INSTRUMENT

    bound: BoundContract | None = None
    try:
        bound = bind_contract(request)
        report["requested_start_utc"] = format_utc(bound.start_utc)
        report["requested_end_utc"] = format_utc(bound.end_utc)
    except QuantdataError as exc:
        report["reason_codes"].extend(exc.reason_codes)

    loaded_calendar = calendar
    if loaded_calendar is None:
        try:
            loaded_calendar = load_calendar_file(request.calendar_locator)
        except QuantdataError as exc:
            report["reason_codes"].extend(exc.reason_codes)
        except OSError:
            report["reason_codes"].append(reasons.CALENDAR_INVALID)
    if loaded_calendar is not None:
        report["calendar_id"] = loaded_calendar.calendar_id
        report["calendar_sha256"] = loaded_calendar.sha256
        report["calendar_kind"] = loaded_calendar.kind
        report["vendor_sessions_claimed"] = False
        report["gap_report"]["closures"] = calendar_report_closures(loaded_calendar)

    reader = transport if transport is not None else LocalFileTransport()
    data: bytes | None = None
    try:
        data = reader.read_bytes(request.input_locator)
        report["input_sha256"] = _sha256(data)
    except QuantdataError as exc:
        report["reason_codes"].extend(exc.reason_codes)
    except OSError:
        report["reason_codes"].append(reasons.INPUT_UNREADABLE)

    bars: list[FixtureBar] = []
    if data is not None and not any(
        code in report["reason_codes"]
        for code in (
            reasons.INPUT_OVERSIZE_BYTES,
            reasons.INPUT_EMPTY,
            reasons.INPUT_NOT_UTF8,
        )
    ):
        try:
            bars = parse_fixture_csv(data)
            report["row_count_input"] = len(bars)
        except QuantdataError as exc:
            report["reason_codes"].extend(exc.reason_codes)

    if bars:
        report["observed_first_timestamp_utc"] = format_utc(bars[0].timestamp_utc)  # type: ignore[arg-type]
        report["observed_last_timestamp_utc"] = format_utc(bars[-1].timestamp_utc)  # type: ignore[arg-type]
        report["reason_codes"].extend(_validate_bars(bars, bound, loaded_calendar, report))

    if (
        bound is not None
        and loaded_calendar is not None
        and bars
        and not report["reason_codes"]
    ):
        report["structural_validation"] = "PASS"
        report["row_count_accepted"] = len(bars)
    return finalize_report(report, run_utc=run_utc)


def _validate_bars(
    bars: list[FixtureBar],
    bound: BoundContract | None,
    calendar: SyntheticCalendar | None,
    report: dict[str, Any],
) -> list[str]:
    codes: list[str] = []
    seen: dict[datetime, tuple[Decimal, Decimal, Decimal, Decimal, Decimal]] = {}
    previous: datetime | None = None

    for bar in bars:
        ts = bar.timestamp_utc
        assert isinstance(ts, datetime)
        codes.extend(_ohlc_reason_codes(bar))

        if previous is not None and ts < previous:
            codes.append(reasons.TIMESTAMP_NOT_MONOTONIC)
        previous = ts if previous is None or ts >= previous else previous

        identity = _bar_identity(bar)
        if ts in seen:
            if seen[ts] == identity:
                codes.append(reasons.TIMESTAMP_DUPLICATE_EXACT)
            else:
                codes.append(reasons.TIMESTAMP_DUPLICATE_CONFLICT)
        else:
            seen[ts] = identity

        if bound is not None:
            if ts == bound.end_utc:
                codes.append(reasons.TIMESTAMP_AT_END_BOUNDARY)
            elif ts < bound.start_utc or ts > bound.end_utc:
                codes.append(reasons.TIMESTAMP_OUTSIDE_RANGE)
            if not is_aligned(ts, bound.request.timeframe):
                codes.append(reasons.TIMESTAMP_OFF_GRID)

    grid: ExpectedGrid | None = None
    if bound is not None and calendar is not None:
        try:
            grid = build_expected_grid(
                start_utc=bound.start_utc,
                end_utc=bound.end_utc,
                timeframe=bound.request.timeframe,
                calendar=calendar,
            )
        except QuantdataError as exc:
            codes.extend(exc.reason_codes)
        if grid is not None:
            expected = set(grid.expected_utc)
            observed = [bar.timestamp_utc for bar in bars]
            observed_set = set(observed)
            missing = [format_utc(ts) for ts in grid.expected_utc if ts not in observed_set]
            unexpected = [
                format_utc(ts)  # type: ignore[arg-type]
                for ts in observed
                if ts not in expected
            ]
            report["gap_report"]["expected_bar_count"] = len(grid.expected_utc)
            report["gap_report"]["observed_bar_count"] = len(bars)
            report["gap_report"]["missing_expected_utc"] = missing
            report["gap_report"]["unexpected_observed_utc"] = unexpected
            report["gap_report"]["closed_slots_utc"] = [
                format_utc(ts) for ts in grid.closed_slots_utc
            ]
            if not grid.expected_utc:
                codes.append(reasons.RANGE_NO_EXPECTED_BARS)
            if missing:
                codes.append(reasons.GAP_UNEXPLAINED)
            if unexpected:
                codes.append(reasons.UNEXPECTED_COVERAGE)
    return codes
