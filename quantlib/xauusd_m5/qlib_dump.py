"""Write a one-instrument Qlib directory from causal M5 bars."""

from __future__ import annotations

import csv
import struct
from datetime import datetime, timezone
from pathlib import Path

from xauusd_m5.aggregate import M5Bar, M5Result

INSTRUMENT = "XAUUSD"
FREQ = "5min"
FEATURE_FIELDS = (
    "bid_open",
    "bid_high",
    "bid_low",
    "bid_close",
    "ask_open",
    "ask_high",
    "ask_low",
    "ask_close",
    "spread_close",
    "mid_close",
    "tick_count",
)


def _format_calendar(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _write_bin(path: Path, values: list[float]) -> None:
    with path.open("wb") as handle:
        handle.write(struct.pack("<f", 0.0))
        for value in values:
            handle.write(struct.pack("<f", float(value)))


def dump_qlib_dir(result: M5Result, output_dir: str | Path, *, instrument: str = INSTRUMENT) -> Path:
    """Dump calendars, instruments, and float32 feature bins for one instrument.

    Missing complete windows stay on the calendar and are stored as NaN.
    """
    root = Path(output_dir)
    calendars = root / "calendars"
    instruments = root / "instruments"
    features = root / "features" / instrument.lower()
    calendars.mkdir(parents=True, exist_ok=True)
    instruments.mkdir(parents=True, exist_ok=True)
    features.mkdir(parents=True, exist_ok=True)

    calendar = list(result.calendar_closes_utc)
    (calendars / f"{FREQ}.txt").write_text(
        "".join(f"{_format_calendar(ts)}\n" for ts in calendar),
        encoding="utf-8",
    )
    if calendar:
        start = _format_calendar(calendar[0])
        end = _format_calendar(calendar[-1])
        (instruments / "all.txt").write_text(f"{instrument}\t{start}\t{end}\n", encoding="utf-8")
    else:
        (instruments / "all.txt").write_text("", encoding="utf-8")

    bars_by_close = {bar.close_utc: bar for bar in result.bars}
    nan = float("nan")
    for field in FEATURE_FIELDS:
        values: list[float] = []
        for close in calendar:
            bar = bars_by_close.get(close)
            if bar is None:
                values.append(nan)
            else:
                values.append(float(getattr(bar, field)))
        _write_bin(features / f"{field}.{FREQ}.bin", values)
    return root


def export_predictions(result: M5Result, output_csv: str | Path, *, instrument: str = INSTRUMENT) -> Path:
    """Export timestamped fixture scores. This is not a trained model."""
    path = Path(output_csv)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "instrument",
                "feature_cutoff_utc",
                "prediction_available_at_utc",
                "score",
                "model_id",
                "data_id",
            ]
        )
        for bar in result.bars:
            stamp = bar.close_utc.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
            writer.writerow(
                [
                    instrument,
                    stamp,
                    stamp,
                    format(bar.bid_close, "f"),
                    "qlab002-fixture-identity",
                    "synthetic-fixture",
                ]
            )
    return path


def bar_feature_map(bar: M5Bar) -> dict[str, str]:
    return {field: format(getattr(bar, field), "f") for field in FEATURE_FIELDS}
