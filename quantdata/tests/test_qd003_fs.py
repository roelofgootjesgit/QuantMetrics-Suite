"""QD-003 atomic publication, collision, crash and concurrency tests."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from quantdata.errors import QuantdataError
from quantdata.store import hooks
from quantdata.store.fs import capability_test, open_root, publish_bytes
from quantdata.store.publish import publish_fixture
from quantdata.store.reader import read_fixture_window
from quantdata import reasons

from qd003_helpers import minimal_request, store_root

pytestmark = pytest.mark.store

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


def test_capability_on_temp_root(tmp_path: Path) -> None:
    root = store_root(tmp_path)
    fd = open_root(str(root))
    try:
        capability_test(fd)
    finally:
        os.close(fd)


def test_identical_retry_reuses_bytes(tmp_path: Path) -> None:
    request, _csv, _calendar = minimal_request(tmp_path)
    root = store_root(tmp_path)
    first = publish_fixture(request, root=str(root))
    before = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    second = publish_fixture(request, root=str(root))
    after = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    assert first["snapshot_id"] == second["snapshot_id"]
    assert before == after


def test_conflicting_existing_object_fails_closed(tmp_path: Path) -> None:
    request, csv_path, _calendar = minimal_request(tmp_path)
    root = store_root(tmp_path)
    result = publish_fixture(request, root=str(root))
    digest = __import__("hashlib").sha256(csv_path.read_bytes()).hexdigest()
    target = root / "fixtures" / "inputs" / "csv" / f"{digest}.csv"
    original = target.read_bytes()
    target.write_bytes(original + b"x")
    with pytest.raises(QuantdataError) as exc:
        publish_fixture(request, root=str(root))
    assert reasons.STORE_CONFLICT in exc.value.reason_codes
    assert target.read_bytes() == original + b"x"
    # Previously committed snapshot remains readable only if objects still match.
    # Corrupted lineage must deny reads.
    with pytest.raises(QuantdataError):
        read_fixture_window(
            root=str(root),
            snapshot_id=result["snapshot_id"],
            start="2024-01-02T00:00:00Z",
            end="2024-01-02T01:00:00Z",
        )


def test_fault_before_manifest_leaves_no_snapshot(tmp_path: Path) -> None:
    request, _csv, _calendar = minimal_request(tmp_path)
    root = store_root(tmp_path)

    def _boom(name: str) -> None:
        raise RuntimeError(name)

    hooks.set_hook("before_manifest", _boom)
    try:
        with pytest.raises(RuntimeError):
            publish_fixture(request, root=str(root))
    finally:
        hooks.clear_hooks()
    manifests = root / "fixtures" / "manifests"
    assert not manifests.exists() or list(manifests.glob("*.json")) == []


def test_no_overwrite_publish_bytes(tmp_path: Path) -> None:
    root = store_root(tmp_path)
    fd = open_root(str(root))
    try:
        name = "a" * 64 + ".bin"
        publish_bytes(fd, name, b"one", max_bytes=16)
        with pytest.raises(QuantdataError) as exc:
            publish_bytes(fd, name, b"two", max_bytes=16)
        assert reasons.STORE_CONFLICT in exc.value.reason_codes
        assert (root / name).read_bytes() == b"one"
    finally:
        os.close(fd)


def _worker_script() -> str:
    return r"""
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from quantdata.contract import FixtureRequest
from quantdata.store.publish import publish_fixture
root, csv_path, calendar, start_flag, ready_flag = sys.argv[2:7]
Path(ready_flag).write_text("ready", encoding="utf-8")
while not Path(start_flag).exists():
    time.sleep(0.01)
request = FixtureRequest(
    input_locator=csv_path,
    calendar_locator=calendar,
    source="dukascopy",
    source_contract="fixture_dukascopy_bid_v1",
    symbol="XAUUSD",
    price_side="BID",
    timeframe="5m",
    start_raw="2024-01-02T00:00:00Z",
    end_raw="2024-01-02T01:00:00Z",
)
result = publish_fixture(request, root=root)
print(result["snapshot_id"])
"""


def test_concurrent_equal_publishers(tmp_path: Path) -> None:
    request, csv_path, calendar = minimal_request(tmp_path)
    root = store_root(tmp_path)
    start_flag = tmp_path / "start"
    ready_a = tmp_path / "ready_a"
    ready_b = tmp_path / "ready_b"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC)
    script = tmp_path / "worker.py"
    script.write_text(_worker_script(), encoding="utf-8")
    procs = []
    for ready in (ready_a, ready_b):
        procs.append(
            subprocess.Popen(
                [sys.executable, str(script), str(SRC), str(root), str(csv_path), str(calendar), str(start_flag), str(ready)],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        )
    deadline = time.time() + 10
    while time.time() < deadline and not (ready_a.exists() and ready_b.exists()):
        time.sleep(0.01)
    start_flag.write_text("go", encoding="utf-8")
    ids = []
    for proc in procs:
        out, err = proc.communicate(timeout=30)
        assert proc.returncode == 0, err
        ids.append(out.strip())
    assert ids[0] == ids[1]
    window = read_fixture_window(
        root=str(root),
        snapshot_id=ids[0],
        start=request.start_raw,
        end=request.end_raw,
    )
    assert len(window.rows) == 12


def test_interrupted_staging_leaves_no_partial_final(tmp_path: Path) -> None:
    request, csv_path, calendar = minimal_request(tmp_path)
    root = store_root(tmp_path)
    script = tmp_path / "crash.py"
    script.write_text(
        """
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from quantdata.contract import FixtureRequest
from quantdata.store import hooks
from quantdata.store.publish import publish_fixture

def _stall(name):
    Path(sys.argv[3]).write_text(name, encoding="utf-8")
    time.sleep(30)

hooks.set_hook("stage_write", _stall)
request = FixtureRequest(
    input_locator=sys.argv[4],
    calendar_locator=sys.argv[5],
    source="dukascopy",
    source_contract="fixture_dukascopy_bid_v1",
    symbol="XAUUSD",
    price_side="BID",
    timeframe="5m",
    start_raw="2024-01-02T00:00:00Z",
    end_raw="2024-01-02T01:00:00Z",
)
publish_fixture(request, root=sys.argv[2])
""",
        encoding="utf-8",
    )
    marker = tmp_path / "stalled"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC)
    proc = subprocess.Popen(
        [sys.executable, str(script), str(SRC), str(root), str(marker), str(csv_path), str(calendar)],
        env=env,
    )
    deadline = time.time() + 10
    while time.time() < deadline and not marker.exists():
        time.sleep(0.01)
    proc.kill()
    proc.wait(timeout=10)
    finals = [path for path in root.rglob("*") if path.is_file() and not path.name.endswith(".tmp")]
    assert all(path.stat().st_size > 0 for path in finals)
    manifests = list((root / "fixtures" / "manifests").glob("*.json")) if (root / "fixtures" / "manifests").exists() else []
    assert manifests == []
    # Safe retry after interruption.
    result = publish_fixture(request, root=str(root))
    window = read_fixture_window(
        root=str(root),
        snapshot_id=result["snapshot_id"],
        start="2024-01-02T00:00:00Z",
        end="2024-01-02T01:00:00Z",
    )
    assert len(window.rows) == 12
