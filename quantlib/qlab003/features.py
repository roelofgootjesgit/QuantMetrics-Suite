"""Causal QLAB-003 features, labels, chronological splits and purge."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from xauusd_m5.aggregate import M5Bar, M5Result

M5 = timedelta(minutes=5)
LABEL_HORIZON = timedelta(minutes=15)
TRAIN_END = datetime(2024, 1, 3, 0, 5, tzinfo=timezone.utc)
VALID_END = datetime(2024, 1, 3, 8, 5, tzinfo=timezone.utc)
FEATURE_NAMES = ("ret_1", "ret_3", "ret_12", "vol_12", "spread", "quote_count")


@dataclass(frozen=True)
class Sample:
    close_utc: datetime
    split: str
    features: tuple[float, ...]
    label: float
    ret_3: float


@dataclass(frozen=True)
class DatasetBuild:
    samples: tuple[Sample, ...]
    dropped: dict[str, int]
    kept: dict[str, int]


def _mid(bar: M5Bar) -> Decimal:
    return bar.mid_close


def _log_return(later: Decimal, earlier: Decimal) -> float:
    return math.log(float(later) / float(earlier))


def _sample_std(values: list[float]) -> float:
    mean = sum(values) / len(values)
    var = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
    return math.sqrt(var)


def _needed_closes(close: datetime) -> tuple[datetime, ...]:
    lookback = tuple(close - i * M5 for i in range(12, -1, -1))
    horizon = tuple(close + i * M5 for i in range(1, 4))
    return lookback + horizon


def _split_for(close: datetime) -> str:
    if close < TRAIN_END:
        return "train"
    if close < VALID_END:
        return "valid"
    return "test"


def _purged(close: datetime, split: str) -> bool:
    endpoint = close + LABEL_HORIZON
    if split == "train" and endpoint >= TRAIN_END:
        return True
    if split == "valid" and endpoint >= VALID_END:
        return True
    return False


def build_samples(result: M5Result) -> DatasetBuild:
    bars = {bar.close_utc: bar for bar in result.bars}
    dropped = {"train": 0, "valid": 0, "test": 0, "unlabeled": 0}
    kept = {"train": 0, "valid": 0, "test": 0}
    samples: list[Sample] = []

    for close in result.calendar_closes_utc:
        split = _split_for(close)
        needed = _needed_closes(close)
        if any(stamp not in bars for stamp in needed) or _purged(close, split):
            if close + LABEL_HORIZON not in result.calendar_closes_utc and split == "test":
                dropped["unlabeled"] += 1
            dropped[split] += 1
            continue

        ret_1 = _log_return(_mid(bars[close]), _mid(bars[close - M5]))
        ret_3 = _log_return(_mid(bars[close]), _mid(bars[close - 3 * M5]))
        ret_12 = _log_return(_mid(bars[close]), _mid(bars[close - 12 * M5]))
        one_bar = [
            _log_return(_mid(bars[close - i * M5]), _mid(bars[close - (i + 1) * M5]))
            for i in range(11, -1, -1)
        ]
        features = (
            ret_1,
            ret_3,
            ret_12,
            _sample_std(one_bar),
            float(bars[close].spread_close),
            float(bars[close].tick_count),
        )
        label = _log_return(_mid(bars[close + LABEL_HORIZON]), _mid(bars[close]))
        samples.append(
            Sample(
                close_utc=close,
                split=split,
                features=features,
                label=label,
                ret_3=ret_3,
            )
        )
        kept[split] += 1

    return DatasetBuild(samples=tuple(samples), dropped=dropped, kept=kept)
