"""Run the QLAB-003 synthetic LightGBM fixture baseline."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

QUANTLIB = Path(__file__).resolve().parents[1]
REPO = QUANTLIB.parent
if str(QUANTLIB) not in sys.path:
    sys.path.insert(0, str(QUANTLIB))

from dataclasses import replace

from qlab003.features import FEATURE_NAMES, Sample, build_samples
from qlab003.generate import SEED, write_quotes
from qlab003.metrics import score_predictions
from xauusd_m5.aggregate import aggregate_m5
from xauusd_m5.qlib_dump import dump_qlib_dir
from xauusd_m5.quotes import load_quotes

CONFIG_PATH = QUANTLIB / "experiments" / "QLAB-003" / "config.json"
OUTPUT_DIR = QUANTLIB / "experiments" / "QLAB-003" / "outputs"


def _import_qlib():
    quantlib_str = str(QUANTLIB)
    removed = False
    if quantlib_str in sys.path:
        sys.path.remove(quantlib_str)
        removed = True
    try:
        import qlib
        from qlib.contrib.model.gbdt import LGBModel
        from qlib.data import D
    finally:
        if removed or quantlib_str not in sys.path:
            sys.path.insert(0, quantlib_str)
    from qlab003.qlib_dataset import build_dataset

    return qlib, LGBModel, D, build_dataset


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_model(LGBModel):
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    lgb_cfg = dict(config["lgb"])
    return LGBModel(
        loss=lgb_cfg.pop("loss"),
        early_stopping_rounds=lgb_cfg.pop("early_stopping_rounds"),
        num_boost_round=lgb_cfg.pop("num_boost_round"),
        **lgb_cfg,
    )


def _init_qlib_for_fit(qlib, provider_uri: Path) -> None:
    mlruns = (OUTPUT_DIR / "mlruns").resolve()
    mlruns.mkdir(parents=True, exist_ok=True)
    provider_uri.mkdir(parents=True, exist_ok=True)
    qlib.init(
        provider_uri=str(provider_uri),
        region="us",
        exp_manager={
            "class": "MLflowExpManager",
            "module_path": "qlib.workflow.expm",
            "kwargs": {
                "uri": mlruns.as_uri(),
                "default_exp_name": "QLAB-003",
            },
        },
    )


def fit_model_string(samples: tuple[Sample, ...]) -> str:
    """Fit LGBModel and return the booster text. Used by the training-only-fit test."""
    _qlib, LGBModel, _D, build_dataset = _import_qlib()
    model = _make_model(LGBModel)
    model.fit(build_dataset(samples), verbose_eval=0)
    return model.model.model_to_string()


def training_only_fit_probe(samples: tuple[Sample, ...]) -> dict[str, bool]:
    qlib, _LGBModel, _D, _build_dataset = _import_qlib()
    _init_qlib_for_fit(qlib, OUTPUT_DIR / "qlib")
    baseline = fit_model_string(samples)
    holdout_perturbed = tuple(
        replace(
            sample,
            features=tuple(value + 1.0 for value in sample.features),
            label=sample.label + 1.0,
        )
        if sample.split in {"valid", "test"}
        else sample
        for sample in samples
    )
    train_perturbed = tuple(
        replace(sample, label=sample.label + 1.0) if sample.split == "train" else sample
        for sample in samples
    )
    return {
        "holdout_perturbation_unchanged": fit_model_string(holdout_perturbed) == baseline,
        "train_label_perturbation_changed": fit_model_string(train_perturbed) != baseline,
    }


def run(output_dir: Path | None = None) -> dict:
    qlib, LGBModel, D, build_dataset = _import_qlib()
    out = Path(output_dir) if output_dir is not None else OUTPUT_DIR
    out.mkdir(parents=True, exist_ok=True)
    quotes_path = out / "synthetic_quotes.csv"
    quote_hash = write_quotes(quotes_path)
    batch = load_quotes(quotes_path)
    result = aggregate_m5(batch.quotes)
    dump_dir = dump_qlib_dir(result, out / "qlib")
    mlruns = (OUTPUT_DIR / "mlruns").resolve()
    mlruns.mkdir(parents=True, exist_ok=True)
    qlib.init(
        provider_uri=str(dump_dir),
        region="us",
        exp_manager={
            "class": "MLflowExpManager",
            "module_path": "qlib.workflow.expm",
            "kwargs": {
                "uri": mlruns.as_uri(),
                "default_exp_name": "QLAB-003",
            },
        },
    )
    loaded = D.features(
        ["XAUUSD"],
        ["$bid_close", "$ask_close", "$mid_close"],
        start_time="2024-01-02 00:05:00",
        end_time="2024-01-03 16:00:00",
        freq="5min",
    )
    if list(loaded.index.get_level_values("instrument").unique()) != ["XAUUSD"]:
        raise RuntimeError("Qlib load did not return one XAUUSD instrument")

    built = build_samples(result)
    dataset = build_dataset(built.samples)
    model = _make_model(LGBModel)
    model.fit(dataset, verbose_eval=0)

    pred_path = out / "predictions.csv"
    metrics: dict[str, dict] = {}
    with pred_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "instrument",
                "feature_cutoff_utc",
                "prediction_available_at_utc",
                "target_horizon",
                "split",
                "model_id",
                "score",
                "label",
            ]
        )
        for split in ("train", "valid", "test"):
            split_samples = [sample for sample in built.samples if sample.split == split]
            actual = [sample.label for sample in split_samples]
            lgb_pred = model.predict(dataset, segment=split)
            lgb_scores = []
            for sample in split_samples:
                key_aware = (sample.close_utc, "XAUUSD")
                key_naive = (sample.close_utc.replace(tzinfo=None), "XAUUSD")
                if key_aware in lgb_pred.index:
                    lgb_scores.append(float(lgb_pred.loc[key_aware]))
                else:
                    lgb_scores.append(float(lgb_pred.loc[key_naive]))
            baseline_scores = {
                "null": [0.0] * len(split_samples),
                "momentum_ret_3": [sample.ret_3 for sample in split_samples],
                "lightgbm": lgb_scores,
            }
            metrics[split] = {
                name: score_predictions(actual, scores) for name, scores in baseline_scores.items()
            }
            for sample, null_score, mom_score, lgb_score in zip(
                split_samples,
                baseline_scores["null"],
                baseline_scores["momentum_ret_3"],
                baseline_scores["lightgbm"],
            ):
                cutoff = sample.close_utc.isoformat().replace("+00:00", "Z")
                for model_id, score in (
                    ("null", null_score),
                    ("momentum_ret_3", mom_score),
                    ("qlib-lgbmodel", lgb_score),
                ):
                    writer.writerow(
                        [
                            "XAUUSD",
                            cutoff,
                            cutoff,
                            "15min",
                            split,
                            model_id,
                            format(score, ".12g"),
                            format(sample.label, ".12g"),
                        ]
                    )

    manifest = {
        "task": "QLAB-003",
        "source": "SYNTHETIC",
        "seed": SEED,
        "quote_sha256": quote_hash,
        "config_sha256": _sha256(CONFIG_PATH),
        "qlib_rows": int(len(loaded)),
        "kept": built.kept,
        "dropped": built.dropped,
        "features": list(FEATURE_NAMES),
        "metrics": metrics,
        "note": "Fixture mechanics only. Not evidence of edge.",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    summary = run()
    print(json.dumps({"kept": summary["kept"], "metrics": summary["metrics"]}, indent=2))
