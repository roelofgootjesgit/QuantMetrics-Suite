"""QLAB-004 metrics. Reuses QLAB-003 score definitions."""

from __future__ import annotations

import random
from collections.abc import Sequence

from qlab003.metrics import score_predictions

BLOCK_SIZE = 16
MIN_BLOCKS = 8
BOOTSTRAP_SEED = 195004
BOOTSTRAP_RESAMPLES = 200


def paired_abs_error_diff(
    actual: Sequence[float],
    model: Sequence[float],
    baseline: Sequence[float],
) -> float:
    if not (len(actual) == len(model) == len(baseline)) or not actual:
        raise ValueError("paired series must be non-empty and aligned")
    diffs = [
        abs(model_score - truth) - abs(baseline_score - truth)
        for truth, model_score, baseline_score in zip(actual, model, baseline)
    ]
    return sum(diffs) / len(diffs)


def block_bootstrap_mean_interval(values: Sequence[float]) -> dict[str, float] | None:
    if len(values) < BLOCK_SIZE * MIN_BLOCKS:
        return None
    blocks = [
        list(values[index : index + BLOCK_SIZE])
        for index in range(0, len(values) - BLOCK_SIZE + 1, BLOCK_SIZE)
    ]
    if len(blocks) < MIN_BLOCKS:
        return None
    rng = random.Random(BOOTSTRAP_SEED)
    means: list[float] = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        drawn = [blocks[rng.randrange(len(blocks))] for _ in range(len(blocks))]
        flat = [item for block in drawn for item in block]
        means.append(sum(flat) / len(flat))
    means.sort()
    low = means[int(0.025 * (len(means) - 1))]
    high = means[int(0.975 * (len(means) - 1))]
    return {"low": low, "high": high, "n_blocks": float(len(blocks))}


__all__ = [
    "block_bootstrap_mean_interval",
    "paired_abs_error_diff",
    "score_predictions",
]
