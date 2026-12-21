# quantdata (QD-002 / QD-003)

Local-only fixture adapter, structural validator, and immutable synthetic fixture store for modeled Dukascopy spot XAUUSD BID bars.

This package is **not** a downloader, research dataset publisher, or execution path. QD-002 reads synthetic UTF-8 CSV fixtures, validates an explicit contract, and writes a JSON report to stdout only. QD-003 may publish those synthetic fixtures into an explicit local quarantine store.

## Source-contract limitations

- Modeled identity only: Dukascopy / `spot_xauusd` / `XAUUSD` / `BID` / `5m` `15m` `1h`.
- `source_actual` is always `fixture`. Declared provider instrument identity is fixture provenance, not evidence of vendor acquisition.
- All inputs in this sprint are synthetic. `availability_time_verified=false` and `research_eligible=false` even when structural validation passes.
- Aware timestamps are converted to UTC before ordering, grid, and duplicate checks. Conversion is **not** vendor timezone attestation.
- Naive fixture timestamps are denied in v1.
- Volume units are recorded as `unknown`.
- The expected bar grid comes from an explicit synthetic calendar (`kind=synthetic_expected_utc_grid`, `vendor_sessions_claimed=false`). It is not inferred from Dukascopy sessions.
- No fallback to GC=F, yfinance, mixed, or unknown origins.
- QD-003 stores only the permanent `fixtures/` quarantine namespace. It does not write `raw/`, `curated/` or `manifests/` vendor namespaces, and it does not offer CSV export, HTTP, R2, broker, or live action.
- QD-003 does not attest vendor semantics, point-in-time eligibility, durability on untested filesystems, or trading edge.

## QD-002 install and test

From the repository root:

```bash
python -m pip install -e ./quantdata
python -m pytest quantdata/tests -q
```

The fixture suite is offline. It does not call Dukascopy, yfinance, R2, or a broker.

## Fixture validation command

```bash
PYTHONPATH=quantdata/src python -m quantdata validate \
  --input quantdata/tests/fixtures/xauusd_bid_5m_minimal.csv \
  --calendar quantdata/tests/fixtures/calendar_synthetic_utc_v1.json \
  --source dukascopy \
  --source-contract fixture_dukascopy_bid_v1 \
  --symbol XAUUSD \
  --price-side BID \
  --timeframe 5m \
  --start 2024-01-02T00:00:00Z \
  --end 2024-01-02T01:00:00Z
```

Required options: local `--input`, explicit `--calendar`, `--source`, `--source-contract`, `--symbol`, `--price-side`, `--timeframe`, inclusive `--start`, exclusive `--end`. There is no implicit current date.

CSV contract: UTF-8, exact header `timestamp,open,high,low,close,volume`. Timestamps must be ISO-8601 with offset. Prices and volume are parsed as finite `decimal.Decimal` values from the original text. The report records SHA-256 of the exact stored input bytes.

Bounds: 8 MiB input, 10,000 rows, 31-day half-open request window. Invalid or partial input exits nonzero and does not emit a success result. The CLI does not write report files.

Calendar JSON must declare `calendar_id`, `kind=synthetic_expected_utc_grid`, `vendor_sessions_claimed=false`, and a `closures` list of half-open aware intervals. Closed slots are reported separately. Missing expected bars deny the whole input. Candles are never fabricated.

## Decimal representation

OHLC and volume use `decimal.Decimal` parsed from CSV text so binary floating-point rounding cannot change bound checks. The input hash remains the SHA-256 of the original stored bytes, not a re-serialized table.

QD-003 publication additionally requires every OHLC/volume value to be exactly representable as `decimal128(38,12)` and rejects negative zero. QD-002 `validate` behavior is unchanged.

## QD-003 declared environment and dependency lock

QD-003 tests count as evidence only on Linux x86_64 with glibc ≥ 2.28, CPython 3.13.x, a fresh `python3.13 -m venv` without `--system-site-packages`, the pip bundled by that venv (pip ≥ 22.1; never upgraded), and a local POSIX filesystem that passes the capability test. If that interpreter or platform is unavailable, stop; do not install Python or change the environment.

The two lock files are written verbatim outside the checkout to `$QD003_LOCK/` and are never committed:

`requirements-qd003-base.txt`
```
iniconfig==2.3.1 --hash=sha256:9121e2c1fdb355232495be3194c8dfe87ccc2d5dee45947b78e68f499790d7a7
packaging==26.4 --hash=sha256:81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2
pluggy==1.7.0 --hash=sha256:7dd7b0d8832ba3cb632c306926ded123429211b83641b35dc5c41ad2d34f9bec
pygments==2.21.0 --hash=sha256:2363c69b61c4a97c838da3b130dcd6468f4848992b21a82f2a63ec34377137d9
pytest==9.2.0 --hash=sha256:07acdcf88ec174f907dc01af70bf52d49b014bbab03faeeade31c96b18c2e588
setuptools==84.2.1 --hash=sha256:ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2
```

`requirements-qd003-store.txt`
```
pyarrow==26.0.1 --hash=sha256:f71221bbc7707e3fad920d0478db9350791d4714ec445299ee0d56559fbc156c
```

Each hash is the SHA-256 of the single wheel PyPI publishes for that version and this environment (`*-py3-none-any.whl`; `pyarrow-26.0.1-cp313-cp313-manylinux_2_28_x86_64.whl`).

### Installation procedure

Run from the repository root:

0. `python3.13 -m venv "$VENV" && . "$VENV/bin/activate" && export PIP_CONFIG_FILE=/dev/null`
1. Base, network: `python -m pip install --isolated --no-deps --only-binary=:all: --require-hashes --index-url https://pypi.org/simple -r "$QD003_LOCK/requirements-qd003-base.txt"`
2. Store, network (PyArrow environment only): the same command with `-r "$QD003_LOCK/requirements-qd003-store.txt"`
3. Local package, offline: `python -m pip install --isolated --no-index --no-deps --no-build-isolation --check-build-dependencies -e "./quantdata[store]"`
4. Verify and record: `python --version`, `python -m pip --version`; `python -m pip freeze --all` lists exactly the lock entries plus `pip` and the editable `quantdata` and nothing else; `python -m pip check` passes; `python -c "import pyarrow; assert pyarrow.__version__ == '26.0.1'"`

The no-PyArrow environment is a separate fresh venv: steps 0, 1 and 4, with step 3 as `python -m pip install --isolated --no-index --no-deps --no-build-isolation --check-build-dependencies -e "./quantdata"` and step 4 asserting that `import pyarrow` fails and that `pyarrow` is absent from the freeze.

`pyarrow==26.0.1` is an optional extra `store`. `import quantdata`, `quantdata.cli` and `quantdata validate` work without PyArrow. Store commands fail closed with `STORE_DEPENDENCY_MISSING` or `STORE_DEPENDENCY_VERSION` when PyArrow is missing or not exactly `26.0.1`.

## QD-003 local store

The store root is an explicit existing local directory outside every git checkout. There is no default root. Publication uses anchored directory-handle operations, exclusive staging, file fsync, atomic no-clobber hard link, parent fsync, and manifest-last commit. Existing objects are reused only when the stored bytes are identical. Conflicting bytes fail closed. Interrupted staging may leave orphan temporary files; committed objects are never deleted automatically.

Canonical keys:

```
fixtures/inputs/csv/<input_sha>.csv
fixtures/inputs/calendar/<calendar_sha>.json
fixtures/curated/dukascopy/spot_xauusd/ohlcv_bar/BID/<timeframe>/year=YYYY/month=MM/<sha>.parquet
fixtures/manifests/<snapshot_id>.json
```

Supported target: local Linux/POSIX filesystem only after the capability test succeeds in the actual target directory. No portability claim is made for other platforms or filesystems.

```bash
PYTHONPATH=quantdata/src python -m quantdata publish-fixture \
  --root /absolute/path/outside/git \
  --input quantdata/tests/fixtures/xauusd_bid_5m_minimal.csv \
  --calendar quantdata/tests/fixtures/calendar_synthetic_utc_v1.json \
  --source dukascopy \
  --source-contract fixture_dukascopy_bid_v1 \
  --symbol XAUUSD \
  --price-side BID \
  --timeframe 5m \
  --start 2024-01-02T00:00:00Z \
  --end 2024-01-02T01:00:00Z
```

```bash
PYTHONPATH=quantdata/src python -m quantdata inspect-fixture \
  --root /absolute/path/outside/git \
  --snapshot-id <64 lowercase hex> \
  --start 2024-01-02T00:00:00Z \
  --end 2024-01-02T01:00:00Z
```

`inspect-fixture` writes stdout metadata and row count only. The diagnostic API `read_fixture_window` may return synthetic bounded typed rows with permanent quarantine metadata. `read_research_window` denies every v1 snapshot.

## Test commands

PyArrow environment:

```bash
python -m pytest quantdata/tests -q
```

No-PyArrow environment:

```bash
python -m pytest quantdata/tests -q -m "not store"
```

Root CI is not evidence that these module tests ran.
