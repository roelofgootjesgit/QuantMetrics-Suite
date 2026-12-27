"""Qlib LightGBM end-to-end smoke for QLAB-003. Skips if Qlib is unavailable."""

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
        "from qlab003.run_baseline import run\n"
        f"print(json.dumps(run(r'{output_dir}')))\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout.strip().splitlines()[-1])


class Qlab003QlibSmokeTests(unittest.TestCase):
    def test_qlib_lgbmodel_fixture_baseline(self) -> None:
        if _QLIB is None:
            self.skipTest("qlib is not installed in this interpreter")
        with tempfile.TemporaryDirectory() as tmp:
            first = _run_once(Path(tmp) / "run1")
            second = _run_once(Path(tmp) / "run2")
            self.assertEqual(first["kept"], {"train": 257, "valid": 93, "test": 93})
            self.assertEqual(first["kept"], second["kept"])
            self.assertEqual(first["quote_sha256"], second["quote_sha256"])
            for split in ("train", "valid", "test"):
                for model_id in ("null", "momentum_ret_3", "lightgbm"):
                    self.assertEqual(first["metrics"][split][model_id]["n"], float(first["kept"][split]))
                    self.assertAlmostEqual(
                        first["metrics"][split][model_id]["mae"],
                        second["metrics"][split][model_id]["mae"],
                        places=10,
                    )
            pred1 = (Path(tmp) / "run1" / "predictions.csv").read_text(encoding="utf-8")
            pred2 = (Path(tmp) / "run2" / "predictions.csv").read_text(encoding="utf-8")
            self.assertEqual(pred1, pred2)
            self.assertIn("qlib-lgbmodel", pred1)


if __name__ == "__main__":
    unittest.main()
