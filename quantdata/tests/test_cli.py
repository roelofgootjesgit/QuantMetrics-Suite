"""CLI contract: stdout report, nonzero on invalid input, no file writes."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from quantdata.cli import main
from quantdata.report import dumps_report
from quantdata.validation.engine import validate_fixture

from conftest import FIXTURES, make_request, write_calendar, write_csv, csv_for_timestamps

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


def _cli_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _run_cli(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "quantdata", *args],
        cwd=str(cwd),
        env=_cli_env(),
        text=True,
        capture_output=True,
        check=False,
    )


def _validate_args(csv_path: Path, calendar_path: Path) -> list[str]:
    return [
        "validate",
        "--input",
        str(csv_path),
        "--calendar",
        str(calendar_path),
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


def test_cli_success_stdout_only(tmp_path: Path) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    csv_path = FIXTURES / "xauusd_bid_5m_minimal.csv"
    before = {path.name for path in tmp_path.iterdir()}
    result = _run_cli(_validate_args(csv_path, calendar), cwd=tmp_path)
    after = {path.name for path in tmp_path.iterdir()}
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["deterministic"]["structural_validation"] == "PASS"
    assert payload["deterministic"]["research_eligible"] is False
    assert payload["deterministic"]["availability_time_verified"] is False
    assert payload["deterministic"]["export_offered"] is False
    assert "run_utc" in payload["run_metadata"]
    assert after == before
    assert result.stderr == ""


def test_cli_invalid_nonzero_and_no_success(tmp_path: Path) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    csv_path = write_csv(tmp_path / "empty.csv", "")
    result = _run_cli(_validate_args(csv_path, calendar), cwd=tmp_path)
    assert result.returncode != 0
    payload = json.loads(result.stdout)
    assert payload["deterministic"]["structural_validation"] == "DENY"
    assert payload["deterministic"]["row_count_accepted"] == 0
    assert "INPUT_EMPTY" in payload["deterministic"]["reason_codes"]


def test_cli_export_not_offered(tmp_path: Path) -> None:
    result = _run_cli(["export"], cwd=tmp_path)
    assert result.returncode != 0
    payload = json.loads(result.stdout)
    assert "EXPORT_NOT_OFFERED" in payload["deterministic"]["reason_codes"]


def test_cli_report_file_flag_denied(tmp_path: Path) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    csv_path = FIXTURES / "xauusd_bid_5m_minimal.csv"
    dest = tmp_path / "report.json"
    result = _run_cli(_validate_args(csv_path, calendar) + ["--report", str(dest)], cwd=tmp_path)
    assert result.returncode != 0
    assert not dest.exists()
    payload = json.loads(result.stdout)
    assert "FILE_REPORT_NOT_OFFERED" in payload["deterministic"]["reason_codes"]


def test_cli_missing_required_option_nonzero(tmp_path: Path) -> None:
    result = _run_cli(["validate", "--input", "x.csv"], cwd=tmp_path)
    assert result.returncode != 0


def test_main_matches_library_report(tmp_path: Path, capsys) -> None:
    calendar = write_calendar(tmp_path / "calendar.json")
    csv_path = FIXTURES / "xauusd_bid_5m_minimal.csv"
    request = make_request(input_path=csv_path, calendar_path=calendar)
    report = validate_fixture(request, run_utc="2026-12-21T00:00:00Z")
    code = main(_validate_args(csv_path, calendar))
    captured = capsys.readouterr()
    assert code == 0
    payload = json.loads(captured.out)
    assert payload["deterministic"]["input_sha256"] == report["input_sha256"]
    assert dumps_report(report)
