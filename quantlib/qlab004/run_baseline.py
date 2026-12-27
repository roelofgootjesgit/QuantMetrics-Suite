"""Run the QLAB-004 synthetic bar-path LightGBM fixture baseline."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

QUANTLIB = Path(__file__).resolve().parents[1]
if str(QUANTLIB) not in sys.path:
    sys.path.insert(0, str(QUANTLIB))

from qlab004.bars import load_bars
from qlab004.features import (
    FEATURE_NAMES,
    HOLDOUT_START,
    LABEL_HORIZON,
    Sample,
    build_development_samples,
    build_fold_samples,
    build_holdout_samples,
)
from qlab004.generate import SEED, write_bars
from qlab004.metrics import paired_abs_error_diff, score_predictions

CONFIG_PATH = QUANTLIB / "experiments" / "QLAB-004" / "config.json"
OUTPUT_DIR = QUANTLIB / "experiments" / "QLAB-004" / "outputs"
MIN_KEPT = 20


def _import_qlib():
    quantlib_str = str(QUANTLIB)
    removed = False
    if quantlib_str in sys.path:
        sys.path.remove(quantlib_str)
        removed = True
    try:
        import qlib
        from qlib.contrib.model.gbdt import LGBModel
    finally:
        if removed or quantlib_str not in sys.path:
            sys.path.insert(0, quantlib_str)
    from qlab004.qlib_dataset import build_dataset

    return qlib, LGBModel, build_dataset


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_config() -> dict:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if config.get("source") != "SYNTHETIC_BARS":
        raise RuntimeError("QLAB-004 runner accepts only SYNTHETIC_BARS while the data gate is blocked")
    if config.get("price_basis") not in {"BID", "ASK", "MID"}:
        raise RuntimeError("fixture price_basis must be declared")
    if config.get("timestamp_label") not in {"open", "close"}:
        raise RuntimeError("fixture timestamp_label must be declared")
    return config


def _make_model(LGBModel, config: dict):
    lgb_cfg = dict(config["lgb"])
    return LGBModel(
        loss=lgb_cfg.pop("loss"),
        early_stopping_rounds=lgb_cfg.pop("early_stopping_rounds"),
        num_boost_round=lgb_cfg.pop("num_boost_round"),
        **lgb_cfg,
    )


def _init_qlib(qlib) -> None:
    mlruns = (OUTPUT_DIR / "mlruns").resolve()
    mlruns.mkdir(parents=True, exist_ok=True)
    provider = (OUTPUT_DIR / "qlib_provider").resolve()
    provider.mkdir(parents=True, exist_ok=True)
    qlib.init(
        provider_uri=str(provider),
        region="us",
        exp_manager={
            "class": "MLflowExpManager",
            "module_path": "qlib.workflow.expm",
            "kwargs": {
                "uri": mlruns.as_uri(),
                "default_exp_name": "QLAB-004",
            },
        },
    )


def _predict_scores(model, dataset, samples: list[Sample], segment: str) -> list[float]:
    predicted = model.predict(dataset, segment=segment)
    scores: list[float] = []
    for sample in samples:
        key_aware = (sample.close_utc, "XAUUSD")
        key_naive = (sample.close_utc.replace(tzinfo=None), "XAUUSD")
        if key_aware in predicted.index:
            scores.append(float(predicted.loc[key_aware]))
        else:
            scores.append(float(predicted.loc[key_naive]))
    return scores


def _score_split(samples: list[Sample], lgb_scores: list[float]) -> dict:
    actual = [sample.label for sample in samples]
    baseline_scores = {
        "null": [0.0] * len(samples),
        "momentum_ret_3": [sample.ret_3 for sample in samples],
        "lightgbm": lgb_scores,
    }
    scored = {name: score_predictions(actual, scores) for name, scores in baseline_scores.items()}
    scored["paired_abs_error"] = {
        "lightgbm_minus_null": paired_abs_error_diff(actual, lgb_scores, baseline_scores["null"]),
        "lightgbm_minus_momentum": paired_abs_error_diff(
            actual, lgb_scores, baseline_scores["momentum_ret_3"]
        ),
    }
    return scored


def fit_model_string(samples: tuple[Sample, ...]) -> str:
    _qlib, LGBModel, build_dataset = _import_qlib()
    config = _load_config()
    model = _make_model(LGBModel, config)
    model.fit(build_dataset(samples), verbose_eval=0)
    return model.model.model_to_string()


def _perturb_holdout_bars(source: Path, target: Path) -> None:
    lines = source.read_text(encoding="utf-8").splitlines()
    out = [lines[0]]
    changed = 0
    for line in lines[1:]:
        stamp_text, open_, high, low, close, volume = line.split(",")
        close_utc = datetime.fromisoformat(stamp_text.replace("Z", "+00:00"))
        if close_utc >= HOLDOUT_START:
            open_ = format(float(open_) + 1.0, ".2f")
            high = format(float(high) + 1.0, ".2f")
            low = format(float(low) + 1.0, ".2f")
            close = format(float(close) + 1.0, ".2f")
            changed += 1
        out.append(f"{stamp_text},{open_},{high},{low},{close},{volume}")
    if changed == 0:
        raise RuntimeError("holdout perturbation did not change any bar")
    target.write_text("\n".join(out) + "\n", encoding="utf-8")


def training_only_fit_probe(bars_path: Path) -> dict[str, bool]:
    qlib, _LGBModel, _build_dataset = _import_qlib()
    _init_qlib(qlib)
    config = _load_config()
    series = load_bars(
        bars_path,
        price_basis=config["price_basis"],
        timestamp_label=config["timestamp_label"],
    )
    development = build_development_samples(series)
    fold_samples = {fold_id: build_fold_samples(series, fold_id).samples for fold_id in (1, 2, 3)}
    baseline = fit_model_string(development.samples)

    perturbed_path = bars_path.with_name("perturbed_holdout.csv")
    _perturb_holdout_bars(bars_path, perturbed_path)
    perturbed = load_bars(
        perturbed_path,
        price_basis=config["price_basis"],
        timestamp_label=config["timestamp_label"],
    )
    perturbed_development = build_development_samples(perturbed)
    folds_unchanged = all(
        build_fold_samples(perturbed, fold_id).samples == fold_samples[fold_id] for fold_id in (1, 2, 3)
    )
    train_perturbed = tuple(replace(sample, label=sample.label + 1.0) for sample in development.samples)
    return {
        "holdout_excluded_from_fit_samples": all(
            sample.split == "train" and sample.close_utc + LABEL_HORIZON < HOLDOUT_START
            for sample in development.samples
        ),
        "holdout_bar_perturbation_samples_unchanged": perturbed_development.samples == development.samples
        and folds_unchanged,
        "holdout_bar_perturbation_model_unchanged": fit_model_string(perturbed_development.samples) == baseline,
        "train_label_perturbation_changed": fit_model_string(train_perturbed) != baseline,
    }


def _write_predictions(path: Path, rows: list[tuple]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "instrument",
                "feature_cutoff_utc",
                "split",
                "fold",
                "model_id",
                "score",
                "label",
            ]
        )
        writer.writerows(rows)


def run(output_dir: Path | None = None) -> dict:
    qlib, LGBModel, build_dataset = _import_qlib()
    config = _load_config()
    out = Path(output_dir) if output_dir is not None else OUTPUT_DIR
    out.mkdir(parents=True, exist_ok=True)
    bars_path = out / "synthetic_bars.csv"
    bar_hash = write_bars(bars_path, timestamp_label=config["timestamp_label"])
    series = load_bars(
        bars_path,
        price_basis=config["price_basis"],
        timestamp_label=config["timestamp_label"],
    )
    _init_qlib(qlib)

    prediction_rows: list[tuple] = []
    fold_metrics: dict[str, dict] = {}
    fold_kept: dict[str, dict] = {}
    fold_dropped: dict[str, dict] = {}
    for fold_id in (1, 2, 3):
        built = build_fold_samples(series, fold_id)
        if built.kept["train"] < MIN_KEPT or built.kept["valid"] < MIN_KEPT:
            raise RuntimeError(f"fold {fold_id} kept rows below minimum")
        dataset = build_dataset(built.samples)
        model = _make_model(LGBModel, config)
        model.fit(dataset, verbose_eval=0)
        valid_samples = [sample for sample in built.samples if sample.split == "valid"]
        lgb_scores = _predict_scores(model, dataset, valid_samples, "valid")
        fold_metrics[str(fold_id)] = _score_split(valid_samples, lgb_scores)
        fold_kept[str(fold_id)] = built.kept
        fold_dropped[str(fold_id)] = built.dropped
        for sample, score in zip(valid_samples, lgb_scores):
            cutoff = sample.close_utc.isoformat().replace("+00:00", "Z")
            prediction_rows.append(("XAUUSD", cutoff, "valid", str(fold_id), "qlib-lgbmodel", format(score, ".12g"), format(sample.label, ".12g")))

    development = build_development_samples(series)
    if development.kept["train"] < MIN_KEPT:
        raise RuntimeError("development kept rows below minimum")
    development_dataset = build_dataset(development.samples)
    final_model = _make_model(LGBModel, config)
    final_model.fit(development_dataset, verbose_eval=0)

    holdout = build_holdout_samples(series)
    if holdout.kept["holdout"] < MIN_KEPT:
        raise RuntimeError("holdout kept rows below minimum")
    holdout_dataset = build_dataset(holdout.samples, require_train=False)
    holdout_samples = list(holdout.samples)
    holdout_scores = _predict_scores(final_model, holdout_dataset, holdout_samples, "holdout")
    holdout_metrics = _score_split(holdout_samples, holdout_scores)
    for sample, score in zip(holdout_samples, holdout_scores):
        cutoff = sample.close_utc.isoformat().replace("+00:00", "Z")
        prediction_rows.append(("XAUUSD", cutoff, "holdout", "final", "qlib-lgbmodel", format(score, ".12g"), format(sample.label, ".12g")))

    _write_predictions(out / "predictions.csv", prediction_rows)
    manifest = {
        "task": "QLAB-004",
        "source": "SYNTHETIC_BARS",
        "seed": SEED,
        "bar_sha256": bar_hash,
        "config_sha256": _sha256(CONFIG_PATH),
        "price_basis": series.price_basis,
        "timestamp_label": series.timestamp_label,
        "features": list(FEATURE_NAMES),
        "fold_kept": fold_kept,
        "fold_dropped": fold_dropped,
        "development_kept": development.kept,
        "development_dropped": development.dropped,
        "holdout_kept": holdout.kept,
        "holdout_dropped": holdout.dropped,
        "fold_metrics": fold_metrics,
        "holdout_metrics": holdout_metrics,
        "note": "Fixture mechanics only. Not evidence of edge. Real data remains blocked.",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    summary = run()
    print(json.dumps({"fold_kept": summary["fold_kept"], "holdout_kept": summary["holdout_kept"], "holdout_metrics": summary["holdout_metrics"]}, indent=2))
