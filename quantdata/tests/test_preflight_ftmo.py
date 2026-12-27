"""Offline FTMO preflight fixtures. Does not open owner Downloads CSVs."""

from __future__ import annotations

import hashlib
import json
import socket
from pathlib import Path

import pytest

from quantdata.cli import main
from quantdata.ingest.contract import TICK_HEADER_LINE, TIMEZONE_CONTRACT
from quantdata.ingest.preflight import (
    M1_HEADER_LINE,
    PHYSICAL_LINE_LIMIT,
    PHYSICAL_LINE_TOO_LONG,
    preflight_ftmo,
)
from quantdata.ingest import reasons

TICK_HEADER = TICK_HEADER_LINE + "\r\n"
M1_HEADER = M1_HEADER_LINE + "\r\n"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_crlf(path: Path, header: str, rows: list[str]) -> Path:
    path.write_bytes((header + "".join(row + "\r\n" for row in rows)).encode("utf-8"))
    return path


def _tick(date: str, time: str, bid: str, ask: str, flags: str, last: str = "", volume: str = "") -> str:
    return "\t".join([date, time, bid, ask, last, volume, flags])


def _m1(
    date: str,
    time: str,
    open_: str = "2000.10",
    high: str = "2000.40",
    low: str = "2000.00",
    close: str = "2000.20",
    tickvol: str = "3",
    vol: str = "0",
    spread: str = "12",
) -> str:
    return "\t".join([date, time, open_, high, low, close, tickvol, vol, spread])


def _pass_ticks() -> list[str]:
    return [
        _tick("2026.03.08", "06:59:59.999", "2000.10", "2000.40", "6"),
        _tick("2026.03.08", "11:00:00.000", "2000.11", "2000.41", "6"),
        _tick("2026.11.01", "07:59:59.999", "", "2000.42", "4"),
        _tick("2026.11.01", "07:59:59.999", "2000.12", "", "2"),
        _tick("2026.11.01", "10:00:00.000", "2000.13", "2000.43", "6"),
    ]


def _pass_bars() -> list[str]:
    return [
        _m1("2026.09.14", "08:46:00"),
        _m1("2026.11.01", "07:59:00"),
        _m1("2026.11.01", "10:00:00"),
    ]


def _pair(tmp_path: Path, ticks: list[str] | None = None, bars: list[str] | None = None) -> tuple[Path, Path]:
    tick_path = _write_crlf(tmp_path / "ticks.csv", TICK_HEADER, ticks if ticks is not None else _pass_ticks())
    bar_path = _write_crlf(tmp_path / "bars.csv", M1_HEADER, bars if bars is not None else _pass_bars())
    return tick_path, bar_path


def _run(tick_path: Path, bar_path: Path, **kwargs):
    return preflight_ftmo(
        ticks=str(tick_path),
        bars=str(bar_path),
        source_timezone=kwargs.get("source_timezone", TIMEZONE_CONTRACT),
        ticks_sha256=kwargs.get("ticks_sha256", _sha256(tick_path) if tick_path.exists() and tick_path.is_file() else "0" * 64),
        bars_sha256=kwargs.get("bars_sha256", _sha256(bar_path) if bar_path.exists() and bar_path.is_file() else "0" * 64),
        chunk_size=kwargs.get("chunk_size", 65536),
    )


def test_pass_fixture_covers_required_transitions(tmp_path: Path) -> None:
    ticks, bars = _pair(tmp_path)
    report, code = _run(ticks, bars)
    assert code == 0
    assert report["technical_status"] == "PASS"
    assert report["rights_status"] == "UNKNOWN"
    assert report["research_eligible"] is False
    assert report["conversion_authorized"] is False
    assert report["ticks"]["transitions"]["march_2026"] == "COVERED"
    assert report["ticks"]["transitions"]["november_2026"] == "COVERED"
    assert report["bars"]["transitions"]["march_2026"] == "NOT_APPLICABLE"
    assert report["bars"]["transitions"]["november_2026"] == "COVERED"
    assert report["ticks"]["equal_timestamps"] == 1
    assert report["ticks"]["accepted"] == 5
    assert report["bars"]["valid_rows"] == 3
    assert report["peak_rss_bytes"] is not None
    assert report["ticks"]["first_utc"] == "2026-03-08T04:59:59.999000Z"
    assert report["ticks"]["last_utc"] == "2026-11-01T08:00:00Z"


def test_sparse_and_adjacent_duplicate_are_diagnostics(tmp_path: Path) -> None:
    ticks, bars = _pair(
        tmp_path,
        ticks=_pass_ticks()
        + [
            _tick("2026.11.01", "10:00:00.000", "2000.13", "2000.43", "6"),
        ],
    )
    report, code = _run(ticks, bars)
    assert code == 0
    assert report["ticks"]["adjacent_exact_duplicates"] == 1
    assert report["ticks"]["quote_state_valid"] >= 1


def test_tick_rejects_fail_after_complete_scan(tmp_path: Path) -> None:
    ticks, bars = _pair(
        tmp_path,
        ticks=_pass_ticks() + [_tick("2026.11.01", "10:00:01.000", "abc", "2000.40", "6")],
    )
    report, code = _run(ticks, bars)
    assert code == 1
    assert report["technical_status"] == "FAIL"
    assert "TICK_ROW_REJECTS" in report["fail_reasons"]
    assert report["ticks"]["reject_reasons"][reasons.FIELD_MALFORMED] == 1
    assert report["ticks"]["accepted"] + report["ticks"]["rejected"] == report["ticks"]["source_rows"]


def test_zero_valid_rows_fail(tmp_path: Path) -> None:
    ticks, bars = _pair(
        tmp_path,
        ticks=[
            _tick("2026.03.08", "06:59:59.999", "abc", "2000.40", "6"),
            _tick("2026.03.08", "11:00:00.000", "abc", "2000.40", "6"),
            _tick("2026.11.01", "07:59:59.999", "abc", "2000.40", "6"),
            _tick("2026.11.01", "10:00:00.000", "abc", "2000.40", "6"),
        ],
    )
    report, code = _run(ticks, bars)
    assert code == 1
    assert "ZERO_VALID_ROWS" in report["fail_reasons"]


def test_m1_structural_and_duplicate_fail(tmp_path: Path) -> None:
    ticks, bars = _pair(
        tmp_path,
        bars=_pass_bars()
        + [
            _m1("2026.11.01", "10:00:00"),
            _m1("2026.11.01", "10:01:30"),
            _m1("2026.11.01", "10:02:00", high="1999.00"),
        ],
    )
    report, code = _run(ticks, bars)
    assert code == 1
    assert report["technical_status"] == "FAIL"
    assert "M1_STRUCTURAL" in report["fail_reasons"]
    assert report["bars"]["invalid_reasons"]["M1_DUPLICATE_TIMESTAMP"] == 1
    assert report["bars"]["invalid_reasons"]["M1_NOT_MINUTE_ALIGNED"] == 1
    assert report["bars"]["invalid_reasons"]["M1_STRUCTURAL"] == 1


def test_required_transition_not_covered_fails(tmp_path: Path) -> None:
    ticks, bars = _pair(
        tmp_path,
        ticks=[
            _tick("2026.03.08", "06:59:59.999", "2000.10", "2000.40", "6"),
            _tick("2026.03.08", "11:00:00.000", "2000.11", "2000.41", "6"),
            _tick("2026.11.01", "07:59:59.999", "2000.12", "2000.42", "6"),
        ],
    )
    report, code = _run(ticks, bars)
    assert code == 1
    assert "TICKS_november_2026_TRANSITION_NOT_COVERED" in report["fail_reasons"]

    ticks, bars = _pair(
        tmp_path,
        bars=[_m1("2026.09.14", "08:46:00"), _m1("2026.11.01", "07:59:00")],
    )
    report, code = _run(ticks, bars)
    assert code == 1
    assert "BARS_november_2026_TRANSITION_NOT_COVERED" in report["fail_reasons"]
    assert report["bars"]["transitions"]["march_2026"] == "NOT_APPLICABLE"


def test_m1_march_not_applicable_alone_is_not_failure(tmp_path: Path) -> None:
    ticks, bars = _pair(tmp_path)
    report, code = _run(ticks, bars)
    assert code == 0
    assert report["bars"]["transitions"]["march_2026"] == "NOT_APPLICABLE"


def test_hash_mismatch_fail_and_digest_syntax_abort(tmp_path: Path) -> None:
    ticks, bars = _pair(tmp_path)
    report, code = _run(ticks, bars, ticks_sha256="ab" * 32)
    assert code == 1
    assert report["technical_status"] == "FAIL"
    assert "HASH_MISMATCH" in report["fail_reasons"]
    report, code = _run(ticks, bars, ticks_sha256="not-a-digest")
    assert code == 2
    assert report["technical_status"] == "ABORT"
    assert report["abort_reason"] == "DIGEST_SYNTAX"


def test_abort_windows_disorder_and_timestamp_text(tmp_path: Path) -> None:
    ticks, bars = _pair(tmp_path, ticks=[_tick("2026.03.08", "07:00:00.000", "2000.10", "2000.40", "6")])
    report, code = _run(ticks, bars)
    assert code == 2
    assert report["abort_reason"] == reasons.TIMESTAMP_TRANSITION_WINDOW

    ticks, bars = _pair(tmp_path, ticks=[_tick("2026.11.01", "08:00:00.000", "2000.10", "2000.40", "6")])
    report, code = _run(ticks, bars)
    assert code == 2
    assert report["abort_reason"] == reasons.TIMESTAMP_TRANSITION_WINDOW

    ticks, bars = _pair(
        tmp_path,
        ticks=[
            _tick("2026.03.08", "11:00:00.000", "2000.10", "2000.40", "6"),
            _tick("2026.03.08", "06:59:59.999", "2000.11", "2000.41", "6"),
        ],
    )
    report, code = _run(ticks, bars)
    assert code == 2
    assert report["abort_reason"] == reasons.TIMESTAMP_DISORDER

    ticks, bars = _pair(tmp_path, ticks=[_tick("2026.03.08", "06:59:59", "2000.10", "2000.40", "6")])
    report, code = _run(ticks, bars)
    assert code == 2
    assert report["abort_reason"] == reasons.TIMESTAMP_INVALID

    ticks, bars = _pair(tmp_path, bars=[_m1("2026.09.14", "08:46:00.000")])
    report, code = _run(ticks, bars)
    assert code == 2
    assert report["abort_reason"] == reasons.TIMESTAMP_INVALID


def test_header_encoding_newline_missing_and_empty(tmp_path: Path) -> None:
    ticks, bars = _pair(tmp_path)
    ticks.write_bytes(b"not-a-header\r\n")
    report, code = _run(ticks, bars, ticks_sha256="0" * 64)
    assert code == 2
    assert report["abort_reason"] == reasons.HEADER_INVALID

    ticks, bars = _pair(tmp_path)
    ticks.write_bytes(b"\xef\xbb\xbf" + TICK_HEADER.encode("utf-8"))
    report, code = _run(ticks, bars, ticks_sha256="0" * 64)
    assert code == 2
    assert report["abort_reason"] == reasons.INPUT_NOT_UTF8

    ticks, bars = _pair(tmp_path)
    ticks.write_bytes((TICK_HEADER_LINE + "\n").encode("utf-8"))
    report, code = _run(ticks, bars, ticks_sha256="0" * 64)
    assert code == 2
    assert report["abort_reason"] == "INVALID_NEWLINE"

    missing = tmp_path / "missing.csv"
    report, code = _run(missing, bars, ticks_sha256="0" * 64)
    assert code == 2
    assert report["abort_reason"] == reasons.INPUT_MISSING

    empty = tmp_path / "empty.csv"
    empty.write_bytes(b"")
    report, code = _run(empty, bars, ticks_sha256=_sha256(empty))
    assert code == 2
    assert report["abort_reason"] == reasons.HEADER_INVALID


def test_physical_line_bound_including_header(tmp_path: Path) -> None:
    ticks, bars = _pair(tmp_path)
    admissible = b"x" * (PHYSICAL_LINE_LIMIT - 2) + b"\r\n"
    ticks.write_bytes(TICK_HEADER.encode("utf-8") + admissible)
    report, code = _run(ticks, bars, ticks_sha256=_sha256(ticks))
    assert report["abort_reason"] != PHYSICAL_LINE_TOO_LONG
    assert code == 2
    assert report["abort_reason"] == reasons.TIMESTAMP_INVALID

    too_long = b"x" * (PHYSICAL_LINE_LIMIT - 1) + b"\r\n"
    assert len(too_long) == PHYSICAL_LINE_LIMIT + 1
    ticks.write_bytes(TICK_HEADER.encode("utf-8") + too_long)
    report, code = _run(ticks, bars, ticks_sha256=_sha256(ticks))
    assert code == 2
    assert report["abort_reason"] == PHYSICAL_LINE_TOO_LONG
    assert report["ticks"]["complete"] is False

    header_long = b"x" * (PHYSICAL_LINE_LIMIT - 1) + b"\r\n"
    ticks.write_bytes(header_long)
    report, code = _run(ticks, bars, ticks_sha256=_sha256(ticks))
    assert code == 2
    assert report["abort_reason"] == PHYSICAL_LINE_TOO_LONG


def test_multi_block_invariance_and_mutation(tmp_path: Path, monkeypatch) -> None:
    ticks, bars = _pair(tmp_path)
    left, left_code = _run(ticks, bars, chunk_size=17)
    right, right_code = _run(ticks, bars, chunk_size=65536)
    assert left_code == right_code == 0
    assert left["ticks"]["sha256"] == right["ticks"]["sha256"] == _sha256(ticks)
    assert left["bars"]["sha256"] == right["bars"]["sha256"] == _sha256(bars)
    assert left["ticks"]["accepted"] == right["ticks"]["accepted"]

    from quantdata.ingest import preflight as module

    calls = {"n": 0}
    real_meta = module._meta

    def _mutated(path: Path) -> dict[str, int]:
        payload = real_meta(path)
        calls["n"] += 1
        if calls["n"] > 1:
            payload = dict(payload)
            payload["size"] = payload["size"] + 1
        return payload

    monkeypatch.setattr(module, "_meta", _mutated)
    report, code = _run(ticks, bars)
    assert code == 2
    assert report["abort_reason"] == "FILE_MUTATED"


def test_abort_overrides_fail_and_cli_contract(tmp_path: Path, capsys, monkeypatch) -> None:
    ticks, bars = _pair(
        tmp_path,
        ticks=_pass_ticks() + [_tick("2026.11.01", "10:00:01.000", "abc", "2000.40", "6")],
    )
    report, code = _run(ticks, bars, ticks_sha256="not-a-digest")
    assert code == 2
    assert report["technical_status"] == "ABORT"

    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    code = main(
        [
            "preflight-ftmo",
            "--ticks",
            str(ticks),
            "--bars",
            str(bars),
            "--source-timezone",
            TIMEZONE_CONTRACT,
            "--ticks-sha256",
            _sha256(ticks),
            "--bars-sha256",
            _sha256(bars),
        ]
    )
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    after = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert code == 1
    assert payload["technical_status"] == "FAIL"
    assert after == before
    assert str(ticks) not in captured.err
    assert str(bars) not in captured.err
    assert "rows=" in captured.err

    code = main(["preflight-ftmo", "--ticks", str(ticks)])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert code == 2
    assert payload["technical_status"] == "ABORT"
    assert payload["abort_reason"] == "CLI_INVALID"


def test_no_writer_network_or_real_downloads(tmp_path: Path, monkeypatch) -> None:
    ticks, bars = _pair(tmp_path)

    def _blocked_writer(*args, **kwargs):
        raise AssertionError("writer invoked")

    def _blocked_socket(*args, **kwargs):
        raise AssertionError("network invoked")

    monkeypatch.setattr("quantdata.ingest.engine.ingest_ftmo", _blocked_writer)
    monkeypatch.setattr(socket, "socket", _blocked_socket)
    report, code = _run(ticks, bars)
    assert code == 0
    downloads = Path.home() / "Downloads"
    assert ticks.parent != downloads
    assert "XAUUSD_202512290105_202612242044.csv" not in str(ticks)


def test_timezone_denied_and_m1_disorder(tmp_path: Path) -> None:
    ticks, bars = _pair(tmp_path)
    report, code = _run(ticks, bars, source_timezone="UTC")
    assert code == 2
    assert report["abort_reason"] == reasons.TIMEZONE_CONTRACT_DENIED

    ticks, bars = _pair(
        tmp_path,
        bars=[_m1("2026.11.01", "10:00:00"), _m1("2026.11.01", "07:59:00")],
    )
    report, code = _run(ticks, bars)
    assert code == 2
    assert report["abort_reason"] == reasons.TIMESTAMP_DISORDER


def _assert_no_payload_or_path(report: dict, ticks: Path, bars: Path) -> None:
    dumped = json.dumps(report)
    assert str(ticks) not in dumped
    assert str(bars) not in dumped
    assert "2000.10" not in dumped
    assert "2000.40" not in dumped


def test_tick_disorder_preserves_partial_diagnostics(tmp_path: Path) -> None:
    ticks, bars = _pair(
        tmp_path,
        ticks=[
            _tick("2026.03.08", "11:00:00.000", "2000.10", "2000.40", "6"),
            _tick("2026.03.08", "06:59:59.999", "2000.11", "2000.41", "6"),
        ],
    )
    report, code = _run(ticks, bars)
    assert code == 2
    assert report["technical_status"] == "ABORT"
    assert report["abort_reason"] == reasons.TIMESTAMP_DISORDER
    assert report["abort_file"] == "ticks"
    assert report["abort_row"] == 2
    assert report["ticks"]["kind"] == "ticks"
    assert report["ticks"]["started"] is True
    assert report["ticks"]["complete"] is False
    assert report["ticks"]["hash_complete"] is False
    assert "sha256" not in report["ticks"]
    assert report["ticks"]["abort_row"] == 2
    assert report["ticks"]["ordered"] is False
    assert report["ticks"]["source_rows"] == 2
    assert report["ticks"]["accepted"] == 1
    assert report["ticks"]["bytes_read"] > 0
    assert report["ticks"]["first_source"] == "2026-03-08 11:00:00"
    assert report["ticks"]["last_source"] == "2026-03-08 11:00:00"
    assert report["bars"]["kind"] == "bars"
    assert report["bars"]["started"] is False
    assert report["bars"]["complete"] is False
    assert report["bars"]["hash_complete"] is False
    _assert_no_payload_or_path(report, ticks, bars)


def test_m1_disorder_preserves_partial_diagnostics(tmp_path: Path) -> None:
    ticks, bars = _pair(
        tmp_path,
        bars=[
            _m1("2026.11.01", "10:00:00"),
            _m1("2026.11.01", "07:59:00"),
        ],
    )
    report, code = _run(ticks, bars)
    assert code == 2
    assert report["technical_status"] == "ABORT"
    assert report["abort_reason"] == reasons.TIMESTAMP_DISORDER
    assert report["abort_file"] == "bars"
    assert report["abort_row"] == 2
    assert report["ticks"]["complete"] is True
    assert report["ticks"]["hash_complete"] is True
    assert report["bars"]["kind"] == "bars"
    assert report["bars"]["started"] is True
    assert report["bars"]["complete"] is False
    assert report["bars"]["hash_complete"] is False
    assert "sha256" not in report["bars"]
    assert report["bars"]["abort_row"] == 2
    assert report["bars"]["ordered"] is False
    assert report["bars"]["source_rows"] == 2
    assert report["bars"]["valid_rows"] == 1
    assert report["bars"]["bytes_read"] > 0
    assert report["bars"]["first_source"] == "2026-11-01 10:00:00"
    assert report["bars"]["last_source"] == "2026-11-01 10:00:00"
    _assert_no_payload_or_path(report, ticks, bars)


def test_interruption_aborts_with_partial_scan(tmp_path: Path, monkeypatch) -> None:
    ticks, bars = _pair(tmp_path)
    from quantdata.ingest import preflight as module

    real = module.classify_row
    calls = {"n": 0}

    def _interrupt(fields, source_row, state, previous_ts):
        calls["n"] += 1
        if calls["n"] >= 2:
            raise KeyboardInterrupt
        return real(fields, source_row, state, previous_ts)

    monkeypatch.setattr(module, "classify_row", _interrupt)
    report, code = _run(ticks, bars)
    assert code == 2
    assert report["technical_status"] == "ABORT"
    assert report["abort_reason"] == reasons.RUN_INTERRUPTED
    assert report["ticks"]["started"] is True
    assert report["ticks"]["complete"] is False
    assert report["ticks"]["hash_complete"] is False
    assert report["ticks"]["accepted"] == 1
    assert report["ticks"]["abort_row"] == 2
    assert report["bars"]["started"] is False


def test_contract_window_bounds_and_out_of_contract(tmp_path: Path) -> None:
    ticks, bars = _pair(tmp_path)
    report, code = _run(ticks, bars)
    assert code == 0
    assert report["ticks"]["first_utc"] == "2026-03-08T04:59:59.999000Z"
    assert report["ticks"]["last_utc"] == "2026-11-01T08:00:00Z"

    for stamp, reason in (
        (("2026.03.08", "07:00:00.000"), reasons.TIMESTAMP_TRANSITION_WINDOW),
        (("2026.11.01", "08:00:00.000"), reasons.TIMESTAMP_TRANSITION_WINDOW),
        (("2026.11.01", "09:30:00.000"), reasons.TIMESTAMP_TRANSITION_WINDOW),
        (("2025.12.28", "23:59:59.999"), reasons.TIMESTAMP_OUT_OF_CONTRACT),
        (("2026.12.25", "00:00:00.000"), reasons.TIMESTAMP_OUT_OF_CONTRACT),
    ):
        bad_ticks, bad_bars = _pair(tmp_path, ticks=[_tick(stamp[0], stamp[1], "2000.10", "2000.40", "6")])
        report, code = _run(bad_ticks, bad_bars)
        assert code == 2
        assert report["abort_reason"] == reason
        assert report["ticks"]["complete"] is False
        assert report["ticks"]["hash_complete"] is False


def test_tick_reject_then_m1_disorder_aborts(tmp_path: Path) -> None:
    ticks, bars = _pair(
        tmp_path,
        ticks=_pass_ticks() + [_tick("2026.11.01", "10:00:01.000", "abc", "2000.40", "6")],
        bars=[_m1("2026.11.01", "10:00:00"), _m1("2026.11.01", "07:59:00")],
    )
    report, code = _run(ticks, bars)
    assert code == 2
    assert report["technical_status"] == "ABORT"
    assert report["abort_reason"] == reasons.TIMESTAMP_DISORDER
    assert report["ticks"]["complete"] is True
    assert report["ticks"]["rejected"] == 1
    assert report["bars"]["complete"] is False
    assert report["bars"]["ordered"] is False
    assert report["bars"]["abort_row"] == 2
    assert report["abort_file"] == "bars"


def test_invalid_utf8_bytes_abort(tmp_path: Path) -> None:
    ticks, bars = _pair(tmp_path)
    ticks.write_bytes(TICK_HEADER.encode("utf-8") + b"\xff\xfe\xfd\r\n")
    report, code = _run(ticks, bars, ticks_sha256=_sha256(ticks))
    assert code == 2
    assert report["technical_status"] == "ABORT"
    assert report["abort_reason"] == reasons.INPUT_NOT_UTF8
    assert report["ticks"]["complete"] is False
    assert report["ticks"]["hash_complete"] is False
    assert report["bars"]["started"] is False
