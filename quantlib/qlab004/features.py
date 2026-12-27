"""Causal QLAB-004 close-only features, folds, holdout and purge."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from qlab004.bars import Bar, BarSeries

M5 = timedelta(minutes=5)
LABEL_HORIZON = timedelta(minutes=15)
HOLDOUT_START = datetime(2024, 1, 3, 8, 5, tzinfo=timezone.utc)
FEATURE_NAMES = ("ret_1", "ret_3", "ret_12", "vol_12")
FOLDS = (
    {
        "id": 1,
        "train_end": datetime(2024, 1, 2, 16, 5, tzinfo=timezone.utc),
        "valid_end": datetime(2024, 1, 2, 21, 25, tzinfo=timezone.utc),
    },
    {
        "id": 2,
        "train_end": datetime(2024, 1, 2, 21, 25, tzinfo=timezone.utc),
        "valid_end": datetime(2024, 1, 3, 2, 45, tzinfo=timezone.utc),
    },
    {
        "id": 3,
        "train_end": datetime(2024, 1, 3, 2, 45, tzinfo=timezone.utc),
        "valid_end": HOLDOUT_START,
    },
)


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


def _log_return(later, earlier) -> float:
    return math.log(float(later) / float(earlier))


def _sample_std(values: list[float]) -> float:
    mean = sum(values) / len(values)
    var = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
    return math.sqrt(var)


def _needed_closes(close: datetime) -> tuple[datetime, ...]:
    lookback = tuple(close - i * M5 for i in range(12, -1, -1))
    horizon = tuple(close + i * M5 for i in range(1, 4))
    return lookback + horizon


def _missing_cause(close: datetime, bars: dict[datetime, Bar]) -> str | None:
    if any(stamp not in bars for stamp in _needed_closes(close)):
        if close not in bars or any((close - i * M5) not in bars for i in range(1, 13)):
            return "missing_feature_window"
        return "missing_label_window"
    return None


def _features_and_label(close: datetime, bars: dict[datetime, Bar]) -> tuple[tuple[float, ...], float, float]:
    ret_1 = _log_return(bars[close].close, bars[close - M5].close)
    ret_3 = _log_return(bars[close].close, bars[close - 3 * M5].close)
    ret_12 = _log_return(bars[close].close, bars[close - 12 * M5].close)
    one_bar = [
        _log_return(bars[close - i * M5].close, bars[close - (i + 1) * M5].close)
        for i in range(11, -1, -1)
    ]
    features = (ret_1, ret_3, ret_12, _sample_std(one_bar))
    label = _log_return(bars[close + LABEL_HORIZON].close, bars[close].close)
    return features, label, ret_3


def _purged(close: datetime, split_end: datetime | None) -> bool:
    if split_end is None:
        return False
    return close + LABEL_HORIZON >= split_end


def _eligible_sample(close: datetime, split: str, bars: dict[datetime, Bar]) -> Sample:
    features, label, ret_3 = _features_and_label(close, bars)
    return Sample(close_utc=close, split=split, features=features, label=label, ret_3=ret_3)


def build_fold_samples(series: BarSeries, fold_id: int) -> DatasetBuild:
    fold = next(item for item in FOLDS if item["id"] == fold_id)
    bars = {bar.close_utc: bar for bar in series.bars}
    dropped = {"train": 0, "valid": 0, "holdout_excluded": 0, "missing_feature_window": 0, "missing_label_window": 0, "purge": 0}
    kept = {"train": 0, "valid": 0}
    samples: list[Sample] = []
    for close in series.calendar_closes_utc:
        if close >= HOLDOUT_START:
            dropped["holdout_excluded"] += 1
            continue
        if close < fold["train_end"]:
            split = "train"
            split_end = fold["train_end"]
        elif close < fold["valid_end"]:
            split = "valid"
            split_end = fold["valid_end"]
        else:
            continue
        cause = _missing_cause(close, bars)
        if cause is not None:
            dropped[split] += 1
            dropped[cause] += 1
            continue
        if _purged(close, split_end):
            dropped[split] += 1
            dropped["purge"] += 1
            continue
        samples.append(_eligible_sample(close, split, bars))
        kept[split] += 1
    return DatasetBuild(samples=tuple(samples), dropped=dropped, kept=kept)


def build_development_samples(series: BarSeries) -> DatasetBuild:
    bars = {bar.close_utc: bar for bar in series.bars}
    dropped = {"train": 0, "holdout_excluded": 0, "missing_feature_window": 0, "missing_label_window": 0, "purge": 0}
    kept = {"train": 0}
    samples: list[Sample] = []
    for close in series.calendar_closes_utc:
        if close >= HOLDOUT_START:
            dropped["holdout_excluded"] += 1
            continue
        cause = _missing_cause(close, bars)
        if cause is not None:
            dropped["train"] += 1
            dropped[cause] += 1
            continue
        if _purged(close, HOLDOUT_START):
            dropped["train"] += 1
            dropped["purge"] += 1
            continue
        samples.append(_eligible_sample(close, "train", bars))
        kept["train"] += 1
    return DatasetBuild(samples=tuple(samples), dropped=dropped, kept=kept)


def build_holdout_samples(series: BarSeries) -> DatasetBuild:
    bars = {bar.close_utc: bar for bar in series.bars}
    dropped = {"holdout": 0, "missing_feature_window": 0, "missing_label_window": 0}
    kept = {"holdout": 0}
    samples: list[Sample] = []
    for close in series.calendar_closes_utc:
        if close < HOLDOUT_START:
            continue
        cause = _missing_cause(close, bars)
        if cause is not None:
            dropped["holdout"] += 1
            dropped[cause] += 1
            continue
        samples.append(_eligible_sample(close, "holdout", bars))
        kept["holdout"] += 1
    return DatasetBuild(samples=tuple(samples), dropped=dropped, kept=kept)
