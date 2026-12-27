"""Prediction metrics for the QLAB-003 fixture baseline."""

from __future__ import annotations

import math
from collections.abc import Sequence


def _sign(value: float) -> int:
    if value > 0:
        return 1
    if value < 0:
        return -1
    return 0


def score_predictions(actual: Sequence[float], predicted: Sequence[float]) -> dict[str, float]:
    if len(actual) != len(predicted) or not actual:
        raise ValueError("actual and predicted must be non-empty and aligned")
    errors = [pred - truth for pred, truth in zip(predicted, actual)]
    mae = sum(abs(error) for error in errors) / len(errors)
    rmse = math.sqrt(sum(error * error for error in errors) / len(errors))
    hits = sum(_sign(pred) == _sign(truth) for pred, truth in zip(predicted, actual))
    return {
        "n": float(len(actual)),
        "mae": mae,
        "rmse": rmse,
        "directional_accuracy": hits / len(actual),
    }
