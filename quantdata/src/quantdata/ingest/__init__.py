"""FTMO MT5 tick ingestion. Optional PyArrow extra; QD-002 remains fixture-only."""

from quantdata.ingest.engine import ingest_ftmo

__all__ = ["ingest_ftmo"]
