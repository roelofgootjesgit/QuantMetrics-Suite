"""Shared QD-003 helpers. Store roots stay in pytest tmp directories."""

from __future__ import annotations

from pathlib import Path

from quantdata.contract import FixtureRequest

from conftest import FIXTURES, make_request, write_calendar


def store_root(tmp_path: Path) -> Path:
    root = tmp_path / "store_root"
    root.mkdir()
    return root


def minimal_request(tmp_path: Path) -> tuple[FixtureRequest, Path, Path]:
    calendar = write_calendar(tmp_path / "calendar.json")
    csv_path = FIXTURES / "xauusd_bid_5m_minimal.csv"
    request = make_request(input_path=csv_path, calendar_path=calendar)
    return request, csv_path, calendar
