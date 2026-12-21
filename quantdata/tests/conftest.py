"""Shared synthetic fixture helpers. No network, no vendor data."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from quantdata.constants import CSV_HEADER_LINE, TIMEFRAME_DELTAS
from quantdata.contract import FixtureRequest
from quantdata.validation.timestamps import format_utc

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def utc(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def write_calendar(
    path: Path,
    *,
    calendar_id: str = "synthetic_fixture_utc_v1",
    closures: list[dict[str, str]] | None = None,
    kind: str = "synthetic_expected_utc_grid",
    vendor_sessions_claimed: bool = False,
) -> Path:
    payload = {
        "calendar_id": calendar_id,
        "kind": kind,
        "vendor_sessions_claimed": vendor_sessions_claimed,
        "closures": closures or [],
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def grid_timestamps(start: datetime, end: datetime, timeframe: str) -> list[datetime]:
    step = TIMEFRAME_DELTAS[timeframe]
    out: list[datetime] = []
    cursor = start
    while cursor < end:
        out.append(cursor)
        cursor = cursor + step
    return out


def csv_for_timestamps(
    timestamps: list[str],
    *,
    open_: str = "1900.10",
    high: str = "1901.20",
    low: str = "1899.50",
    close: str = "1900.80",
    volume: str = "12.5",
) -> str:
    lines = [CSV_HEADER_LINE]
    for ts in timestamps:
        lines.append(f"{ts},{open_},{high},{low},{close},{volume}")
    return "\n".join(lines) + "\n"


def write_csv(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def make_request(
    *,
    input_path: Path,
    calendar_path: Path,
    timeframe: str = "5m",
    start: str = "2024-01-02T00:00:00Z",
    end: str = "2024-01-02T01:00:00Z",
    source: str = "dukascopy",
    source_contract: str = "fixture_dukascopy_bid_v1",
    symbol: str = "XAUUSD",
    price_side: str = "BID",
) -> FixtureRequest:
    return FixtureRequest(
        input_locator=str(input_path),
        calendar_locator=str(calendar_path),
        source=source,
        source_contract=source_contract,
        symbol=symbol,
        price_side=price_side,
        timeframe=timeframe,
        start_raw=start,
        end_raw=end,
    )


@pytest.fixture
def calendar_path(tmp_path: Path) -> Path:
    return write_calendar(tmp_path / "calendar.json")


@pytest.fixture
def hourly_window() -> tuple[str, str]:
    return ("2024-01-02T00:00:00Z", "2024-01-02T01:00:00Z")
