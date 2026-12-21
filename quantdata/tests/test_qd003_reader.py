"""QD-003 fail-closed reader, tamper and path-safety tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from quantdata.errors import QuantdataError
from quantdata.store.canonical import canonical_bytes
from quantdata.store.publish import publish_fixture
from quantdata.store.reader import read_fixture_window
from quantdata import reasons

from qd003_helpers import minimal_request, store_root

pytestmark = pytest.mark.store


def _publish(tmp_path: Path):
    request, _csv, _calendar = minimal_request(tmp_path)
    root = store_root(tmp_path)
    result = publish_fixture(request, root=str(root))
    return root, result["snapshot_id"]


def _read(root: Path, snapshot_id: str, start: str = "2024-01-02T00:00:00Z", end: str = "2024-01-02T01:00:00Z"):
    return read_fixture_window(root=str(root), snapshot_id=snapshot_id, start=start, end=end)


def test_missing_snapshot_returns_no_rows(tmp_path: Path) -> None:
    root = store_root(tmp_path)
    with pytest.raises(QuantdataError) as exc:
        _read(root, "a" * 64)
    assert exc.value.reason_codes
    assert not hasattr(exc.value, "rows")


def test_tampered_manifest_denied(tmp_path: Path) -> None:
    root, snapshot_id = _publish(tmp_path)
    path = root / "fixtures" / "manifests" / f"{snapshot_id}.json"
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(QuantdataError) as exc:
        _read(root, snapshot_id)
    assert reasons.MANIFEST_NONCANONICAL in exc.value.reason_codes


def test_reordered_manifest_denied(tmp_path: Path) -> None:
    root, snapshot_id = _publish(tmp_path)
    path = root / "fixtures" / "manifests" / f"{snapshot_id}.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(payload, indent=2, sort_keys=False), encoding="utf-8")
    with pytest.raises(QuantdataError) as exc:
        _read(root, snapshot_id)
    assert reasons.MANIFEST_NONCANONICAL in exc.value.reason_codes


def test_corrupt_parquet_denied(tmp_path: Path) -> None:
    root, snapshot_id = _publish(tmp_path)
    parquet_files = list((root / "fixtures" / "curated").rglob("*.parquet"))
    assert parquet_files
    parquet_files[0].write_bytes(b"not-parquet")
    with pytest.raises(QuantdataError):
        _read(root, snapshot_id)


def test_missing_partition_denied(tmp_path: Path) -> None:
    from conftest import csv_for_timestamps, grid_timestamps, make_request, utc, write_calendar, write_csv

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
    parquet_files = list((root / "fixtures" / "curated").rglob("*.parquet"))
    assert len(parquet_files) == 2
    parquet_files[0].unlink()
    with pytest.raises(QuantdataError):
        read_fixture_window(
            root=str(root),
            snapshot_id=result["snapshot_id"],
            start="2024-01-31T23:00:00Z",
            end="2024-02-01T00:00:00Z",
        )


def test_missing_input_denied(tmp_path: Path) -> None:
    root, snapshot_id = _publish(tmp_path)
    csv_files = list((root / "fixtures" / "inputs" / "csv").glob("*.csv"))
    csv_files[0].unlink()
    with pytest.raises(QuantdataError):
        _read(root, snapshot_id)


def test_filename_must_match_snapshot_id(tmp_path: Path) -> None:
    root, snapshot_id = _publish(tmp_path)
    src = root / "fixtures" / "manifests" / f"{snapshot_id}.json"
    dest = root / "fixtures" / "manifests" / f"{'b' * 64}.json"
    dest.write_bytes(src.read_bytes())
    with pytest.raises(QuantdataError) as exc:
        _read(root, "b" * 64)
    assert exc.value.reason_codes


def test_window_outside_published_range_denied(tmp_path: Path) -> None:
    root, snapshot_id = _publish(tmp_path)
    with pytest.raises(QuantdataError) as exc:
        _read(root, snapshot_id, start="2024-01-02T00:00:00Z", end="2024-01-02T02:00:00Z")
    assert reasons.READER_WINDOW_INVALID in exc.value.reason_codes


def test_root_inside_git_denied(tmp_path: Path) -> None:
    request, _csv, _calendar = minimal_request(tmp_path)
    repo_root = Path(__file__).resolve().parents[2]
    with pytest.raises(QuantdataError) as exc:
        publish_fixture(request, root=str(repo_root))
    assert reasons.STORE_ROOT_IN_GIT in exc.value.reason_codes


def test_symlink_root_denied(tmp_path: Path) -> None:
    request, _csv, _calendar = minimal_request(tmp_path)
    real = store_root(tmp_path)
    link = tmp_path / "store_link"
    link.symlink_to(real)
    with pytest.raises(QuantdataError) as exc:
        publish_fixture(request, root=str(link))
    assert reasons.STORE_SYMLINK in exc.value.reason_codes or reasons.STORE_ROOT_INVALID in exc.value.reason_codes


def test_traversal_snapshot_id_denied(tmp_path: Path) -> None:
    root = store_root(tmp_path)
    with pytest.raises(QuantdataError) as exc:
        _read(root, "../" + "a" * 61)
    assert reasons.SNAPSHOT_ID_INVALID in exc.value.reason_codes


def test_read_does_not_write(tmp_path: Path) -> None:
    root, snapshot_id = _publish(tmp_path)
    before = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}
    _read(root, snapshot_id)
    after = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}
    assert after == before


def test_forged_eligibility_still_denied_for_research_and_fixture_verify(tmp_path: Path) -> None:
    root, snapshot_id = _publish(tmp_path)
    path = root / "fixtures" / "manifests" / f"{snapshot_id}.json"
    envelope = json.loads(path.read_bytes().decode("utf-8"))
    envelope["identity"]["research_eligible"] = True
    envelope["identity"]["availability_time_verified"] = True
    from quantdata.store.manifest import snapshot_id_for

    new_id = snapshot_id_for(envelope["identity"])
    forged = {
        "identity": envelope["identity"],
        "schema_version": 1,
        "snapshot_id": new_id,
    }
    forged_path = root / "fixtures" / "manifests" / f"{new_id}.json"
    forged_path.write_bytes(canonical_bytes(forged))
    with pytest.raises(QuantdataError):
        _read(root, new_id)
