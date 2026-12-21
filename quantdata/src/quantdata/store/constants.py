"""Pinned QD-003 store constants. Fixture quarantine only."""

from __future__ import annotations

STORE_EVIDENCE_VERSION = "qd003-fixture-store-v1"
SCHEMA_VERSION = 1
SCHEMA_ID = "qd003-ohlcv-bar-v1"
PYARROW_REQUIRED_VERSION = "26.0.1"
WRITER_RECIPE_ID = "qd003-parquet-2.6-zstd3-v1"

WRITER_RECIPE = {
    "compression": "zstd",
    "compression_level": 3,
    "data_page_version": "1.0",
    "row_group_size": 10000,
    "store_schema": True,
    "use_dictionary": False,
    "version": "2.6",
    "write_page_index": False,
    "write_statistics": True,
}

MAX_PARQUET_OBJECT_BYTES = 16 * 1024 * 1024
MAX_PARQUET_TOTAL_BYTES = 48 * 1024 * 1024
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
MAX_PARTITIONS = 3
DECIMAL_PRECISION = 38
DECIMAL_SCALE = 12

QUARANTINE_PREFIX = "fixtures"
TIMESTAMP_CONTRACT_ID = "qd003-aware-utc-us-v1"
PRICE_CONTRACT_ID = "qd003-decimal128-38-12-v1"
VOLUME_CONTRACT_ID = "qd003-volume-unknown-units-v1"
AVAILABILITY_CONTRACT_ID = "qd003-availability-unverified-v1"
SOURCE_TERMS = "unverified"

ELIGIBILITY_REASON_CODES = (
    "FIXTURE_SYNTHETIC",
    "VENDOR_CONTRACT_UNVERIFIED",
    "AVAILABILITY_TIME_UNVERIFIED",
)
