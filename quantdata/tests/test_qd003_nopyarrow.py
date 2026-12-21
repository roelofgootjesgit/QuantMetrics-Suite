"""QD-003 checks that must pass with or without PyArrow installed."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

from quantdata.cli import main
from quantdata.errors import QuantdataError
from quantdata.store.canonical import canonical_bytes, parse_canonical_bytes
from quantdata.store.deps import require_pyarrow
from quantdata import reasons

from conftest import FIXTURES, write_calendar
from qd003_helpers import store_root

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


def test_import_quantdata_and_cli_do_not_import_pyarrow() -> None:
    sys.modules.pop("pyarrow", None)
    import quantdata
    import quantdata.cli

    assert quantdata.__version__
    assert quantdata.cli.main
    assert "pyarrow" not in sys.modules


def test_validate_cli_still_works_without_store_extra(tmp_path: Path, capsys) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    code = main(
        [
            "validate",
            "--input",
            str(FIXTURES / "xauusd_bid_5m_minimal.csv"),
            "--calendar",
            str(calendar),
            "--source",
            "dukascopy",
            "--source-contract",
            "fixture_dukascopy_bid_v1",
            "--symbol",
            "XAUUSD",
            "--price-side",
            "BID",
            "--timeframe",
            "5m",
            "--start",
            "2024-01-02T00:00:00Z",
            "--end",
            "2024-01-02T01:00:00Z",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    payload = json.loads(captured.out)
    assert payload["deterministic"]["structural_validation"] == "PASS"


def test_require_pyarrow_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pyarrow", None)
    with pytest.raises(QuantdataError) as exc:
        require_pyarrow()
    assert reasons.STORE_DEPENDENCY_MISSING in exc.value.reason_codes


def test_require_pyarrow_wrong_version(monkeypatch: pytest.MonkeyPatch) -> None:
    stub = types.ModuleType("pyarrow")
    stub.__version__ = "25.0.0"
    monkeypatch.setitem(sys.modules, "pyarrow", stub)
    with pytest.raises(QuantdataError) as exc:
        require_pyarrow()
    assert reasons.STORE_DEPENDENCY_VERSION in exc.value.reason_codes


def _run_store_cli_with_pyarrow_module(module_setup: str, args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    script = (
        "import sys, types\n"
        f"{module_setup}\n"
        "from quantdata.cli import main\n"
        "raise SystemExit(main(sys.argv[1:]))\n"
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-c", script, *args],
        cwd=str(cwd),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def test_publish_cli_missing_dependency_is_bounded(tmp_path: Path) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    root = store_root(tmp_path)
    result = _run_store_cli_with_pyarrow_module(
        "sys.modules['pyarrow'] = None",
        [
            "publish-fixture",
            "--root",
            str(root),
            "--input",
            str(FIXTURES / "xauusd_bid_5m_minimal.csv"),
            "--calendar",
            str(calendar),
            "--source",
            "dukascopy",
            "--source-contract",
            "fixture_dukascopy_bid_v1",
            "--symbol",
            "XAUUSD",
            "--price-side",
            "BID",
            "--timeframe",
            "5m",
            "--start",
            "2024-01-02T00:00:00Z",
            "--end",
            "2024-01-02T01:00:00Z",
        ],
        tmp_path,
    )
    assert result.returncode != 0
    payload = json.loads(result.stdout)
    assert payload["reason_codes"] == [reasons.STORE_DEPENDENCY_MISSING]
    assert result.stderr == ""
    assert list(root.iterdir()) == []


def test_inspect_cli_wrong_version_is_bounded(tmp_path: Path) -> None:
    root = store_root(tmp_path)
    result = _run_store_cli_with_pyarrow_module(
        "stub = types.ModuleType('pyarrow'); stub.__version__ = '25.0.0'; sys.modules['pyarrow'] = stub",
        [
            "inspect-fixture",
            "--root",
            str(root),
            "--snapshot-id",
            "a" * 64,
            "--start",
            "2024-01-02T00:00:00Z",
            "--end",
            "2024-01-02T01:00:00Z",
        ],
        tmp_path,
    )
    assert result.returncode != 0
    payload = json.loads(result.stdout)
    assert payload["reason_codes"] == [reasons.STORE_DEPENDENCY_VERSION]
    assert "Traceback" not in result.stderr


def test_canonical_roundtrip_and_snapshot_material() -> None:
    obj = {"b": 1, "a": True, "c": None, "d": ["x"]}
    encoded = canonical_bytes(obj)
    assert encoded == b'{"a":true,"b":1,"c":null,"d":["x"]}'
    assert parse_canonical_bytes(encoded) == obj


@pytest.mark.parametrize(
    "payload",
    [
        b'{"b":1,"a":2}',
        b'{"a":1, "b":2}',
        b'{"a":1}\n',
        b'\xef\xbb\xbf{"a":1}',
        b'{"a":1.0}',
        b'{"a":1e2}',
        b'{"a":9007199254740992}',
        b'{"a":NaN}',
        b'{"a":Infinity}',
        b'{"a":1,"a":2}',
    ],
)
def test_noncanonical_payloads_denied(payload: bytes) -> None:
    with pytest.raises(QuantdataError) as exc:
        parse_canonical_bytes(payload)
    assert reasons.MANIFEST_NONCANONICAL in exc.value.reason_codes


def test_lone_surrogate_maps_to_bounded_reason() -> None:
    with pytest.raises(QuantdataError) as exc:
        canonical_bytes({"a": "\ud800"})
    assert reasons.MANIFEST_NONCANONICAL in exc.value.reason_codes


def test_true_is_not_an_integer() -> None:
    from quantdata.store.manifest import verify_identity

    with pytest.raises(QuantdataError) as exc:
        verify_identity({"schema_version": True})
    assert reasons.MANIFEST_INVALID in exc.value.reason_codes
