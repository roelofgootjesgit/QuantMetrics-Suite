"""Prove the adapter stays offline and does not import execution modules."""

from __future__ import annotations

import ast
import socket
from pathlib import Path

from quantdata.validation.engine import validate_fixture

from conftest import FIXTURES, make_request

SRC = Path(__file__).resolve().parents[1] / "src" / "quantdata"
FORBIDDEN_MODULES = {
    "dukascopy_python",
    "yfinance",
    "requests",
    "urllib.request",
    "http.client",
    "boto3",
    "botocore",
    "quantbuild",
    "socket",
}


def test_validate_opens_no_sockets(monkeypatch, calendar_path: Path) -> None:
    def _blocked(*_args, **_kwargs):
        raise AssertionError("network sockets are forbidden in QD-002")

    monkeypatch.setattr(socket, "socket", _blocked)
    report = validate_fixture(
        make_request(
            input_path=FIXTURES / "xauusd_bid_5m_minimal.csv",
            calendar_path=calendar_path,
        )
    )
    assert report["structural_validation"] == "PASS"


def test_package_sources_do_not_import_network_or_quantbuild() -> None:
    for path in SRC.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
            for name in names:
                root = name.split(".")[0]
                assert name not in FORBIDDEN_MODULES, path
                assert root not in FORBIDDEN_MODULES, path
                assert not name.startswith("quantbuild"), path


def test_no_cache_or_output_mutation(tmp_path: Path, calendar_path: Path) -> None:
    marker = tmp_path / "untouched.txt"
    marker.write_text("keep\n", encoding="utf-8")
    before = {path.relative_to(tmp_path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    validate_fixture(
        make_request(
            input_path=FIXTURES / "xauusd_bid_5m_minimal.csv",
            calendar_path=calendar_path,
        )
    )
    after = {path.relative_to(tmp_path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    assert after == before
