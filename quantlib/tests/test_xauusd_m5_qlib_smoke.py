"""Qlib load smoke for the fixture dump. Skips if Qlib is unavailable."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

QUANTLIB = Path(__file__).resolve().parents[1]

# quantlib/qlib is the upstream submodule checkout. If quantlib/ is on sys.path,
# `import qlib` can resolve to that folder instead of the installed package.
_QUANTLIB_STR = str(QUANTLIB)
_removed_quantlib = False
if _QUANTLIB_STR in sys.path:
    sys.path.remove(_QUANTLIB_STR)
    _removed_quantlib = True
try:
    import qlib as _QLIB
    from qlib.data import D as _QLIB_DATA
except ImportError:
    _QLIB = None
    _QLIB_DATA = None
if _removed_quantlib or _QUANTLIB_STR not in sys.path:
    sys.path.insert(0, _QUANTLIB_STR)

from xauusd_m5.aggregate import aggregate_m5
from xauusd_m5.qlib_dump import dump_qlib_dir
from xauusd_m5.quotes import load_quotes

FIXTURE = QUANTLIB / "experiments" / "QLAB-002" / "fixtures" / "xauusd_quotes_m5_minimal.csv"


class XauusdM5QlibSmokeTests(unittest.TestCase):
    def test_qlib_loads_one_instrument_fixture_dump(self) -> None:
        if _QLIB is None or _QLIB_DATA is None:
            self.skipTest("qlib is not installed in this interpreter")

        result = aggregate_m5(load_quotes(FIXTURE).quotes)
        with tempfile.TemporaryDirectory() as tmp:
            dump_dir = dump_qlib_dir(result, Path(tmp) / "qlib")
            _QLIB.init(provider_uri=str(dump_dir), region="us")
            frame = _QLIB_DATA.features(
                ["XAUUSD"],
                ["$bid_close", "$ask_close"],
                start_time="2024-01-02 00:05:00",
                end_time="2024-01-02 00:15:00",
                freq="5min",
            )
            instruments = list(frame.index.get_level_values("instrument").unique())
            self.assertEqual(instruments, ["XAUUSD"])
            self.assertEqual(len(frame), 3)
            self.assertAlmostEqual(float(frame["$bid_close"].iloc[0]), 1900.00, places=5)
            self.assertAlmostEqual(float(frame["$ask_close"].iloc[0]), 1900.25, places=5)


if __name__ == "__main__":
    unittest.main()
