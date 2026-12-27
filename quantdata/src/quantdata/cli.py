"""QD-002 CLI: local fixture structural validation, stdout report only."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

import json

from quantdata.contract import FixtureRequest
from quantdata.errors import QuantdataError
from quantdata.report import dumps_report, empty_report, finalize_report
from quantdata.validation.engine import validate_fixture
from quantdata import reasons


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quantdata",
        description=(
            "Local-only synthetic fixture validator for modeled Dukascopy "
            "XAUUSD BID bars. No network, export, or file publication."
        ),
    )
    sub = parser.add_subparsers(dest="command")
    ingest = sub.add_parser("ingest-ftmo", help="Stream a local FTMO MT5 tick CSV into Parquet")
    ingest.add_argument("--ticks", required=True, help="Local FTMO tick CSV path")
    ingest.add_argument("--output", required=True, help="New local output directory")
    ingest.add_argument("--source-timezone", required=True, help="Must be ftmo_mt5_gmt2_us_dst_v1")
    ingest.add_argument("--bars", help="Denied in the W2 tick-only slice")
    ingest.add_argument("--block-size-bytes", type=int, default=8 * 1024 * 1024)
    preflight = sub.add_parser("preflight-ftmo", help="Read-only FTMO tick and M1 preflight")
    preflight.add_argument("--ticks", required=True, help="Local FTMO tick CSV path")
    preflight.add_argument("--bars", required=True, help="Local FTMO M1 CSV path")
    preflight.add_argument("--source-timezone", required=True, help="Must be ftmo_mt5_gmt2_us_dst_v1")
    preflight.add_argument("--ticks-sha256", required=True, help="Expected tick file SHA-256")
    preflight.add_argument("--bars-sha256", required=True, help="Expected M1 file SHA-256")
    validate = sub.add_parser("validate", help="Validate a local UTF-8 CSV fixture")
    validate.add_argument("--input", required=True, help="Local CSV fixture path")
    validate.add_argument("--calendar", required=True, help="Explicit synthetic calendar JSON")
    validate.add_argument("--source", required=True, help="Must be dukascopy")
    validate.add_argument(
        "--source-contract",
        required=True,
        help="Must be fixture_dukascopy_bid_v1",
    )
    validate.add_argument("--symbol", required=True, help="Must be XAUUSD")
    validate.add_argument("--price-side", required=True, help="Must be BID")
    validate.add_argument("--timeframe", required=True, help="5m, 15m, or 1h")
    validate.add_argument("--start", required=True, help="Inclusive aware UTC start")
    validate.add_argument("--end", required=True, help="Exclusive aware UTC end")
    validate.add_argument(
        "--report",
        help=argparse.SUPPRESS,
    )
    return parser


def _deny_cli(code: str) -> int:
    report = empty_report()
    report["reason_codes"] = [code]
    sys.stdout.write(dumps_report(finalize_report(report)))
    return 2


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args_list = list(sys.argv[1:] if argv is None else argv)
    if args_list and args_list[0] in {"export", "publish", "download", "fetch"}:
        return _deny_cli(reasons.EXPORT_NOT_OFFERED)
    try:
        args = parser.parse_args(args_list)
    except SystemExit as exc:
        code = exc.code
        if args_list and args_list[0] == "preflight-ftmo" and code not in (0, None):
            from quantdata.ingest.preflight import abort_report, dumps_report as dumps_preflight

            sys.stdout.write(dumps_preflight(abort_report("CLI_INVALID")))
            return 2
        return 2 if code not in (0, None) else 0

    if args.command == "preflight-ftmo":
        from quantdata.ingest.preflight import dumps_report as dumps_preflight
        from quantdata.ingest.preflight import preflight_ftmo

        report, code = preflight_ftmo(
            ticks=args.ticks,
            bars=args.bars,
            source_timezone=args.source_timezone,
            ticks_sha256=args.ticks_sha256,
            bars_sha256=args.bars_sha256,
        )
        sys.stdout.write(dumps_preflight(report))
        return code
    if args.command == "ingest-ftmo":
        from quantdata.ingest.engine import ingest_ftmo

        try:
            result = ingest_ftmo(
                ticks=args.ticks,
                output=args.output,
                source_timezone=args.source_timezone,
                bars=args.bars,
                block_size_bytes=args.block_size_bytes,
            )
        except QuantdataError as exc:
            sys.stdout.write(json.dumps({"ok": False, "reason_codes": list(exc.reason_codes)}) + "\n")
            return 2
        sys.stdout.write(json.dumps({"ok": True, **result}, default=str) + "\n")
        return 0
    if args.command != "validate":
        parser.print_help()
        return 2
    if getattr(args, "report", None):
        return _deny_cli(reasons.FILE_REPORT_NOT_OFFERED)

    request = FixtureRequest(
        input_locator=args.input,
        calendar_locator=args.calendar,
        source=args.source,
        source_contract=args.source_contract,
        symbol=args.symbol,
        price_side=args.price_side,
        timeframe=args.timeframe,
        start_raw=args.start,
        end_raw=args.end,
    )
    report = validate_fixture(request)
    sys.stdout.write(dumps_report(report))
    if report["structural_validation"] == "PASS" and not report["reason_codes"]:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
