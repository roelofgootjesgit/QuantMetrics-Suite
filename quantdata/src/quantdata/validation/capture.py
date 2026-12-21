"""Private single-capture validation result for QD-003 publication.

Public QD-002 validate/report semantics stay in ``validate_fixture``.
This module reads each input and calendar once, then validates those bytes.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from quantdata.constants import MAX_INPUT_BYTES
from quantdata.contract import BoundContract, FixtureRequest, bind_contract
from quantdata.errors import QuantdataError
from quantdata.sources.fixture import FixtureBar
from quantdata.sources.transport import MemoryTransport
from quantdata.validation.calendar import SyntheticCalendar, load_calendar_bytes
from quantdata.validation.engine import validate_fixture
from quantdata import reasons

MAX_CALENDAR_BYTES = 1 * 1024 * 1024


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_calendar_capture(path: str) -> bytes:
    calendar_path = Path(path)
    if not calendar_path.exists():
        raise QuantdataError(reasons.CALENDAR_MISSING, message="calendar path does not exist")
    if not calendar_path.is_file():
        raise QuantdataError(reasons.CALENDAR_NOT_FILE, message="calendar path is not a file")
    try:
        size = calendar_path.stat().st_size
    except OSError as exc:
        raise QuantdataError(reasons.CALENDAR_INVALID, message="calendar could not be read") from exc
    if size > MAX_CALENDAR_BYTES:
        raise QuantdataError(
            reasons.CALENDAR_OVERSIZE_BYTES,
            message="calendar exceeds 1 MiB bound",
        )
    try:
        data = calendar_path.read_bytes()
    except OSError as exc:
        raise QuantdataError(reasons.CALENDAR_INVALID, message="calendar could not be read") from exc
    if len(data) > MAX_CALENDAR_BYTES:
        raise QuantdataError(
            reasons.CALENDAR_OVERSIZE_BYTES,
            message="calendar exceeds 1 MiB bound",
        )
    return data


def _read_input_capture(path: str) -> bytes:
    input_path = Path(path)
    if not input_path.exists():
        raise QuantdataError(reasons.INPUT_MISSING, message="input path does not exist")
    if not input_path.is_file():
        raise QuantdataError(reasons.INPUT_NOT_FILE, message="input path is not a file")
    try:
        size = input_path.stat().st_size
    except OSError as exc:
        raise QuantdataError(reasons.INPUT_UNREADABLE, message="input could not be read") from exc
    if size > MAX_INPUT_BYTES:
        raise QuantdataError(
            reasons.INPUT_OVERSIZE_BYTES,
            message="input exceeds 8 MiB bound",
        )
    try:
        data = input_path.read_bytes()
    except OSError as exc:
        raise QuantdataError(reasons.INPUT_UNREADABLE, message="input could not be read") from exc
    if len(data) > MAX_INPUT_BYTES:
        raise QuantdataError(
            reasons.INPUT_OVERSIZE_BYTES,
            message="input exceeds 8 MiB bound",
        )
    return data


@dataclass(frozen=True)
class CapturedFixture:
    """Immutable bytes, parsed calendar, bars and deterministic PASS report."""

    request: FixtureRequest
    bound: BoundContract
    input_bytes: bytes
    calendar_bytes: bytes
    input_sha256: str
    calendar_sha256: str
    calendar: SyntheticCalendar
    bars: tuple[FixtureBar, ...]
    report: dict[str, Any]


def capture_validated_fixture(
    request: FixtureRequest,
    *,
    input_bytes: bytes | None = None,
    calendar_bytes: bytes | None = None,
) -> CapturedFixture:
    """Validate one fixture from a single in-memory capture of exact bytes."""
    bound = bind_contract(request)
    captured_calendar = (
        calendar_bytes if calendar_bytes is not None else _read_calendar_capture(request.calendar_locator)
    )
    captured_input = input_bytes if input_bytes is not None else _read_input_capture(request.input_locator)
    if len(captured_calendar) > MAX_CALENDAR_BYTES:
        raise QuantdataError(
            reasons.CALENDAR_OVERSIZE_BYTES,
            message="calendar exceeds 1 MiB bound",
        )
    if len(captured_input) > MAX_INPUT_BYTES:
        raise QuantdataError(
            reasons.INPUT_OVERSIZE_BYTES,
            message="input exceeds 8 MiB bound",
        )

    calendar_sha256 = _sha256(captured_calendar)
    calendar = load_calendar_bytes(captured_calendar, sha256=calendar_sha256)
    report = validate_fixture(
        request,
        transport=MemoryTransport(captured_input),
        calendar=calendar,
        run_utc="1970-01-01T00:00:00Z",
    )
    if report.get("calendar_sha256") != calendar_sha256:
        raise QuantdataError(reasons.CALENDAR_INVALID, message="calendar hash mismatch")
    if report.get("input_sha256") != _sha256(captured_input):
        raise QuantdataError(reasons.INPUT_UNREADABLE, message="input hash mismatch")
    if report.get("structural_validation") != "PASS" or report.get("reason_codes"):
        codes = tuple(report.get("reason_codes") or (reasons.READER_DENIED,))
        raise QuantdataError(*codes, message="structural validation denied")

    from quantdata.sources.fixture import parse_fixture_csv

    bars = tuple(parse_fixture_csv(captured_input))
    if len(bars) != report["row_count_accepted"]:
        raise QuantdataError(reasons.READER_DENIED, message="row count mismatch")
    return CapturedFixture(
        request=request,
        bound=bound,
        input_bytes=captured_input,
        calendar_bytes=captured_calendar,
        input_sha256=_sha256(captured_input),
        calendar_sha256=calendar_sha256,
        calendar=calendar,
        bars=bars,
        report=report,
    )
