"""Thin Qlib handler so LGBModel can train one XAUUSD bar series."""

from __future__ import annotations

from typing import Any

import pandas as pd
from qlib.data.dataset import DatasetH
from qlib.data.dataset.handler import DataHandler
from qlib.data.dataset.loader import DataLoader

from qlab004.features import FEATURE_NAMES, Sample


class FrameLoader(DataLoader):
    def __init__(self, frame: pd.DataFrame):
        self._frame = frame

    def load(self, instruments=None, start_time=None, end_time=None) -> pd.DataFrame:
        return self._frame


class FrameHandler(DataHandler):
    def __init__(self, frame: pd.DataFrame):
        self._frame = frame
        super().__init__(
            instruments=None,
            start_time=None,
            end_time=None,
            data_loader=FrameLoader(frame),
            init_data=False,
        )

    def fetch(
        self,
        selector: Any = slice(None, None),
        level: str | int = "datetime",
        col_set: Any = DataHandler.CS_ALL,
        data_key: Any = DataHandler.DK_I,
        squeeze: bool = False,
        proc_func: Any = None,
    ) -> pd.DataFrame:
        frame = self._frame
        if isinstance(selector, slice):
            start, stop = selector.start, selector.stop
            if start is not None or stop is not None:
                frame = frame.loc[slice(start, stop)]
        elif isinstance(selector, tuple) and len(selector) == 2:
            frame = frame.loc[slice(selector[0], selector[1])]
        if isinstance(col_set, list):
            out = frame.loc[:, col_set]
        elif col_set in (DataHandler.CS_ALL, "__all__"):
            out = frame
        else:
            out = frame[col_set]
        if squeeze and out.shape[1] == 1:
            return out.iloc[:, 0]
        return out


def samples_to_frame(samples: tuple[Sample, ...]) -> pd.DataFrame:
    index = pd.MultiIndex.from_tuples(
        [(pd.Timestamp(sample.close_utc), "XAUUSD") for sample in samples],
        names=["datetime", "instrument"],
    )
    feature = pd.DataFrame(
        [sample.features for sample in samples],
        index=index,
        columns=list(FEATURE_NAMES),
    )
    label = pd.DataFrame(
        {"label": [sample.label for sample in samples]},
        index=index,
    )
    feature.columns = pd.MultiIndex.from_product([["feature"], feature.columns])
    label.columns = pd.MultiIndex.from_product([["label"], label.columns])
    return pd.concat([feature, label], axis=1).sort_index()


def build_dataset(samples: tuple[Sample, ...], *, require_train: bool = True) -> DatasetH:
    if any(sample.split == "holdout" for sample in samples) and any(
        sample.split in {"train", "valid"} for sample in samples
    ):
        raise ValueError("holdout rows must not share a development DatasetH")
    frame = samples_to_frame(samples)
    by_split: dict[str, list] = {}
    for sample in samples:
        by_split.setdefault(sample.split, []).append(sample.close_utc)
    if require_train and "train" not in by_split:
        raise ValueError("empty train split")
    segments = {}
    for split, stamps in by_split.items():
        if not stamps:
            raise ValueError(f"empty {split} split")
        segments[split] = (pd.Timestamp(min(stamps)), pd.Timestamp(max(stamps)))
    return DatasetH(handler=FrameHandler(frame), segments=segments)
