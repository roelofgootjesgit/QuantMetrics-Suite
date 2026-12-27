"""QLAB-002 fixture adapter: paired XAUUSD quotes to causal M5 and one-instrument Qlib input."""

from xauusd_m5.aggregate import aggregate_m5
from xauusd_m5.qlib_dump import dump_qlib_dir, export_predictions
from xauusd_m5.quotes import load_quotes

__all__ = ["aggregate_m5", "dump_qlib_dir", "export_predictions", "load_quotes"]
