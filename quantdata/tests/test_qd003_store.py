"""QD-003 publication, identity, decimal and quarantine tests."""

from __future__ import annotations

import hashlib
from decimal import Decimal
from pathlib import Path

import pytest

from quantdata.errors import QuantdataError
from quantdata.store.decimals import require_store_decimal
from quantdata.store.publish import publish_fixture
from quantdata.store.reader import inspect_fixture_snapshot, read_fixture_window, read_research_window
from quantdata.validation.engine import validate_fixture
from quantdata import reasons

from conftest import (
    FIXTURES,
    csv_for_timestamps,
    grid_timestamps,
    make_request,
    utc,
    write_calendar,
    write_csv,
)
from qd003_helpers import minimal_request, store_root

pytestmark = pytest.mark.store


def test_store_sentinel_requires_exact_pyarrow() -> None:
    import pyarrow

    assert pyarrow.__version__ == "26.0.1"


def test_publish_minimal_fixture_and_repeat_bytes(tmp_path: Path) -> None:
    request, csv_path, calendar = minimal_request(tmp_path)
    root = store_root(tmp_path)
    first = publish_fixture(request, root=str(root))
    second = publish_fixture(request, root=str(root))
    assert first["snapshot_id"] == second["snapshot_id"]
    assert first["research_eligible"] is False
    assert first["fixture_synthetic"] is True
    manifest = root / "fixtures" / "manifests" / f"{first['snapshot_id']}.json"
    assert manifest.is_file()
    digest = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    stored = root / "fixtures" / "inputs" / "csv" / f"{digest}.csv"
    assert stored.read_bytes() == csv_path.read_bytes()
    window = read_fixture_window(
        root=str(root),
        snapshot_id=first["snapshot_id"],
        start="2024-01-02T00:00:00Z",
        end="2024-01-02T01:00:00Z",
    )
    assert len(window.rows) == 12
    assert window.rows[0].open == Decimal("1900.10")
    assert window.research_eligible is False
    report = validate_fixture(request, run_utc="2026-12-21T00:00:00Z")
    assert report["structural_validation"] == "PASS"
    assert calendar.exists()


def test_changed_run_clock_does_not_change_snapshot(tmp_path: Path) -> None:
    request, _csv, _calendar = minimal_request(tmp_path)
    root = store_root(tmp_path)
    first = publish_fixture(request, root=str(root))
    second = publish_fixture(request, root=str(root))
    assert first["snapshot_id"] == second["snapshot_id"]


@pytest.mark.parametrize("timeframe,end", [("5m", "2024-01-02T00:15:00Z"), ("15m", "2024-01-02T00:45:00Z"), ("1h", "2024-01-02T03:00:00Z")])
def test_publish_each_timeframe(tmp_path: Path, timeframe: str, end: str) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    stamps = [
        ts.astimezone(utc("2024-01-02T00:00:00+01:00").tzinfo).isoformat()
        for ts in grid_timestamps(utc("2024-01-02T00:00:00Z"), utc(end), timeframe)
    ]
    csv_path = write_csv(tmp_path / f"{timeframe}.csv", csv_for_timestamps(stamps))
    request = make_request(
        input_path=csv_path,
        calendar_path=calendar,
        timeframe=timeframe,
        start="2024-01-02T00:00:00Z",
        end=end,
    )
    root = store_root(tmp_path)
    result = publish_fixture(request, root=str(root))
    window = read_fixture_window(
        root=str(root),
        snapshot_id=result["snapshot_id"],
        start="2024-01-02T00:00:00Z",
        end=end,
    )
    assert len(window.rows) == len(stamps)


def test_cross_month_and_strict_subwindow(tmp_path: Path) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    start = "2024-01-31T23:00:00Z"
    end = "2024-02-01T01:00:00Z"
    stamps = [ts.strftime("%Y-%m-%dT%H:%M:%SZ") for ts in grid_timestamps(utc(start), utc(end), "1h")]
    csv_path = write_csv(tmp_path / "cross.csv", csv_for_timestamps(stamps))
    request = make_request(
        input_path=csv_path,
        calendar_path=calendar,
        timeframe="1h",
        start=start,
        end=end,
    )
    root = store_root(tmp_path)
    result = publish_fixture(request, root=str(root))
    assert result["partition_count"] == 2
    window = read_fixture_window(
        root=str(root),
        snapshot_id=result["snapshot_id"],
        start="2024-02-01T00:00:00Z",
        end="2024-02-01T01:00:00Z",
    )
    assert len(window.rows) == 1
    assert window.rows[0].timestamp_utc == utc("2024-02-01T00:00:00Z")


def test_dst_us_spring_forward_publish(tmp_path: Path) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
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
    root = store_root(tmp_path)
    result = publish_fixture(request, root=str(root))
    window = read_fixture_window(
        root=str(root),
        snapshot_id=result["snapshot_id"],
        start="2024-03-10T06:00:00Z",
        end="2024-03-10T08:00:00Z",
    )
    assert [row.timestamp_utc for row in window.rows] == [
        utc("2024-03-10T06:00:00Z"),
        utc("2024-03-10T07:00:00Z"),
    ]


def test_closures_preserved(tmp_path: Path) -> None:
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
    root = store_root(tmp_path)
    result = publish_fixture(request, root=str(root))
    window = read_fixture_window(
        root=str(root),
        snapshot_id=result["snapshot_id"],
        start="2024-01-02T00:00:00Z",
        end="2024-01-02T00:30:00Z",
    )
    assert [row.timestamp_utc for row in window.rows] == [utc(item) for item in stamps]


def test_negative_zero_denied_without_manifest(tmp_path: Path) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    stamps = [f"2024-01-02T00:{minute:02d}:00Z" for minute in range(0, 60, 5)]
    lines = ["timestamp,open,high,low,close,volume"]
    for index, ts in enumerate(stamps):
        volume = "-0" if index == 0 else "12.5"
        lines.append(f"{ts},1900.10,1901.20,1899.50,1900.80,{volume}")
    csv_path = write_csv(tmp_path / "negzero.csv", "\n".join(lines) + "\n")
    request = make_request(input_path=csv_path, calendar_path=calendar)
    report = validate_fixture(request)
    assert report["structural_validation"] == "PASS"
    root = store_root(tmp_path)
    with pytest.raises(QuantdataError) as exc:
        publish_fixture(request, root=str(root))
    assert reasons.DECIMAL_NEGATIVE_ZERO in exc.value.reason_codes
    manifests = root / "fixtures" / "manifests"
    assert not manifests.exists() or list(manifests.glob("*.json")) == []


def test_inexact_decimal_denied(tmp_path: Path) -> None:
    with pytest.raises(QuantdataError) as exc:
        require_store_decimal(Decimal("1.1234567890123"), field="open")
    assert reasons.DECIMAL_INEXACT in exc.value.reason_codes


def test_research_reader_always_denies(tmp_path: Path) -> None:
    request, _csv, _calendar = minimal_request(tmp_path)
    root = store_root(tmp_path)
    result = publish_fixture(request, root=str(root))
    with pytest.raises(QuantdataError) as exc:
        read_research_window(
            root=str(root),
            snapshot_id=result["snapshot_id"],
            start="2024-01-02T00:00:00Z",
            end="2024-01-02T01:00:00Z",
        )
    assert reasons.RESEARCH_DENIED in exc.value.reason_codes


def test_inspect_returns_count_only(tmp_path: Path) -> None:
    request, _csv, _calendar = minimal_request(tmp_path)
    root = store_root(tmp_path)
    result = publish_fixture(request, root=str(root))
    payload = inspect_fixture_snapshot(
        root=str(root),
        snapshot_id=result["snapshot_id"],
        start="2024-01-02T00:00:00Z",
        end="2024-01-02T01:00:00Z",
    )
    assert payload["row_count"] == 12
    assert "rows" not in payload
    assert payload["export_offered"] is False


def test_structural_deny_writes_nothing(tmp_path: Path) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    csv_path = write_csv(tmp_path / "empty.csv", "")
    request = make_request(input_path=csv_path, calendar_path=calendar)
    root = store_root(tmp_path)
    with pytest.raises(QuantdataError):
        publish_fixture(request, root=str(root))
    assert list(root.iterdir()) == []
