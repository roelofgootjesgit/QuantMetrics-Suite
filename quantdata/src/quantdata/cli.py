"""QD-002/QD-003 CLI: validate remains stdout-only; store commands are explicit."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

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
            "XAUUSD BID bars. No network, export, or research publication."
        ),
    )
    sub = parser.add_subparsers(dest="command")
    validate = sub.add_parser("validate", help="Validate a local UTF-8 CSV fixture")
    _add_fixture_arguments(validate)
    validate.add_argument(
        "--report",
        help=argparse.SUPPRESS,
    )
    publish = sub.add_parser(
        "publish-fixture",
        help="Publish a validated synthetic fixture into an explicit local store root",
    )
    _add_fixture_arguments(publish)
    publish.add_argument("--root", required=True, help="Existing local store root outside git checkouts")
    inspect = sub.add_parser(
        "inspect-fixture",
        help="Inspect a verified fixture snapshot window; stdout metadata only",
    )
    inspect.add_argument("--root", required=True, help="Existing local store root outside git checkouts")
    inspect.add_argument("--snapshot-id", required=True, help="64 lowercase hex snapshot id")
    inspect.add_argument("--start", required=True, help="Inclusive aware UTC start")
    inspect.add_argument("--end", required=True, help="Exclusive aware UTC end")
    return parser


def _add_fixture_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--input", required=True, help="Local CSV fixture path")
    parser.add_argument("--calendar", required=True, help="Explicit synthetic calendar JSON")
    parser.add_argument("--source", required=True, help="Must be dukascopy")
    parser.add_argument(
        "--source-contract",
        required=True,
        help="Must be fixture_dukascopy_bid_v1",
    )
    parser.add_argument("--symbol", required=True, help="Must be XAUUSD")
    parser.add_argument("--price-side", required=True, help="Must be BID")
    parser.add_argument("--timeframe", required=True, help="5m, 15m, or 1h")
    parser.add_argument("--start", required=True, help="Inclusive aware UTC start")
    parser.add_argument("--end", required=True, help="Exclusive aware UTC end")


def _deny_cli(code: str) -> int:
    report = empty_report()
    report["reason_codes"] = [code]
    sys.stdout.write(dumps_report(finalize_report(report)))
    return 2


def _store_error(codes: tuple[str, ...] | list[str]) -> int:
    payload = {
        "ok": False,
        "reason_codes": sorted(set(codes)),
        "research_eligible": False,
        "export_offered": False,
    }
    sys.stdout.write(json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n")
    return 2


def _request_from_args(args: argparse.Namespace) -> FixtureRequest:
    return FixtureRequest(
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


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args_list = list(sys.argv[1:] if argv is None else argv)
    if args_list and args_list[0] in {"export", "publish", "download", "fetch"}:
        return _deny_cli(reasons.EXPORT_NOT_OFFERED)
    try:
        args = parser.parse_args(args_list)
    except SystemExit as exc:
        code = exc.code
        return 2 if code not in (0, None) else 0

    if args.command == "validate":
        if getattr(args, "report", None):
            return _deny_cli(reasons.FILE_REPORT_NOT_OFFERED)
        report = validate_fixture(_request_from_args(args))
        sys.stdout.write(dumps_report(report))
        if report["structural_validation"] == "PASS" and not report["reason_codes"]:
            return 0
        return 1

    if args.command == "publish-fixture":
        try:
            from quantdata.store.publish import publish_fixture

            result = publish_fixture(_request_from_args(args), root=args.root)
        except QuantdataError as exc:
            return _store_error(exc.reason_codes)
        except Exception:
            return _store_error((reasons.STORE_WRITE_FAILED,))
        sys.stdout.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
        return 0

    if args.command == "inspect-fixture":
        try:
            from quantdata.store.reader import inspect_fixture_snapshot

            result = inspect_fixture_snapshot(
                root=args.root,
                snapshot_id=args.snapshot_id,
                start=args.start,
                end=args.end,
            )
        except QuantdataError as exc:
            return _store_error(exc.reason_codes)
        except Exception:
            return _store_error((reasons.READER_DENIED,))
        sys.stdout.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
