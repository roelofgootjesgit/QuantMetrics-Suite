"""Qlib LightGBM end-to-end smoke for QLAB-004. Skips if Qlib is unavailable."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

QUANTLIB = Path(__file__).resolve().parents[1]
_QUANTLIB_STR = str(QUANTLIB)
_removed_quantlib = False
if _QUANTLIB_STR in sys.path:
    sys.path.remove(_QUANTLIB_STR)
    _removed_quantlib = True
try:
    import qlib as _QLIB
except ImportError:
    _QLIB = None
if _removed_quantlib or _QUANTLIB_STR not in sys.path:
    sys.path.insert(0, _QUANTLIB_STR)


def _run_once(output_dir: Path) -> dict:
    script = (
        "import json, sys\n"
        f"sys.path.insert(0, r'{QUANTLIB}')\n"
        "from qlab004.run_baseline import run\n"
        f"print(json.dumps(run(r'{output_dir}')))\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout.strip().splitlines()[-1])


class Qlab004QlibSmokeTests(unittest.TestCase):
    def test_qlib_lgbmodel_fixture_baseline(self) -> None:
        if _QLIB is None:
            self.skipTest("qlib is not installed in this interpreter")
        with tempfile.TemporaryDirectory() as tmp:
            first = _run_once(Path(tmp) / "run1")
            second = _run_once(Path(tmp) / "run2")
            self.assertEqual(first["source"], "SYNTHETIC_BARS")
            self.assertEqual(first["fold_kept"], second["fold_kept"])
            self.assertEqual(first["holdout_kept"], second["holdout_kept"])
            self.assertEqual(first["bar_sha256"], second["bar_sha256"])
            for fold_id in ("1", "2", "3"):
                for model_id in ("null", "momentum_ret_3", "lightgbm"):
                    self.assertEqual(
                        first["fold_metrics"][fold_id][model_id]["n"],
                        float(first["fold_kept"][fold_id]["valid"]),
                    )
                    self.assertAlmostEqual(
                        first["fold_metrics"][fold_id][model_id]["mae"],
                        second["fold_metrics"][fold_id][model_id]["mae"],
                        places=10,
                    )
            for model_id in ("null", "momentum_ret_3", "lightgbm"):
                self.assertEqual(
                    first["holdout_metrics"][model_id]["n"],
                    float(first["holdout_kept"]["holdout"]),
                )
            pred1 = (Path(tmp) / "run1" / "predictions.csv").read_text(encoding="utf-8")
            pred2 = (Path(tmp) / "run2" / "predictions.csv").read_text(encoding="utf-8")
            self.assertEqual(pred1, pred2)
            self.assertIn("qlib-lgbmodel", pred1)
            self.assertIn(",holdout,final,qlib-lgbmodel,", pred1)

    def test_training_only_fit_and_holdout_exclusion(self) -> None:
        if _QLIB is None:
            self.skipTest("qlib is not installed in this interpreter")
        script = (
            "import json, sys, tempfile\n"
            "from pathlib import Path\n"
            f"sys.path.insert(0, r'{QUANTLIB}')\n"
            "from qlab004.generate import write_bars\n"
            "from qlab004.bars import load_bars\n"
            "from qlab004.features import build_development_samples, build_holdout_samples\n"
            "from qlab004.run_baseline import training_only_fit_probe\n"
            "path = Path(tempfile.mkdtemp()) / 'bars.csv'\n"
            "write_bars(path)\n"
            "series = load_bars(path, price_basis='BID', timestamp_label='close')\n"
            "dev = build_development_samples(series).samples\n"
            "holdout = build_holdout_samples(series).samples\n"
            "print(json.dumps(training_only_fit_probe(dev, holdout)))\n"
        )
        completed = subprocess.run(
            [sys.executable, "-c", script],
            check=True,
            capture_output=True,
            text=True,
        )
        result = json.loads(completed.stdout.strip().splitlines()[-1])
        self.assertTrue(result["holdout_excluded_from_fit_samples"])
        self.assertTrue(result["holdout_perturbation_unchanged"])
        self.assertTrue(result["train_label_perturbation_changed"])


if __name__ == "__main__":
    unittest.main()
