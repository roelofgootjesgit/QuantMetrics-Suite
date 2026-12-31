# quantdata (QD-002)

Local-only fixture adapter and structural validator for modeled Dukascopy spot XAUUSD BID bars.

This package is **not** a downloader, research dataset publisher, or execution path. QD-002 reads synthetic UTF-8 CSV fixtures, validates an explicit contract, and writes a JSON report to stdout only.

## Source-contract limitations

- Modeled identity only: Dukascopy / `spot_xauusd` / `XAUUSD` / `BID` / `5m` `15m` `1h`.
- `source_actual` is always `fixture`. Declared provider instrument identity is fixture provenance, not evidence of vendor acquisition.
- All inputs in this sprint are synthetic. `availability_time_verified=false` and `research_eligible=false` even when structural validation passes.
- Aware timestamps are converted to UTC before ordering, grid, and duplicate checks. Conversion is **not** vendor timezone attestation.
- Naive fixture timestamps are denied in v1.
- Volume units are recorded as `unknown`.
- The expected bar grid comes from an explicit synthetic calendar (`kind=synthetic_expected_utc_grid`, `vendor_sessions_claimed=false`). It is not inferred from Dukascopy sessions.
- No fallback to GC=F, yfinance, mixed, or unknown origins.
- No Parquet publication, manifest registry, export, HTTP, R2, broker, or live action.

## Install and test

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

## FTMO tick ingest (#197, W2)

Optional extra: `pip install -e "./quantdata[import]"` pins `pyarrow==23.0.1` and `duckdb==1.4.5`. DuckDB is MIT-licensed (`https://github.com/duckdb/duckdb/blob/main/LICENSE`). `quantdata validate` still works without PyArrow or DuckDB.

```bash
PYTHONPATH=quantdata/src python -m quantdata ingest-ftmo \
  --ticks <local-ticks.csv> \
  --output <new-local-dir> \
  --source-timezone ftmo_mt5_gmt2_us_dst_v1
```

W2 accepts offline fixtures only. `--bars` is denied until W4. Real Downloads CSVs stay unread until a later authorized preflight/W3. Output is staged, non-overwriting, and `research_eligible=false`.

## FTMO read-only preflight (#197, W3a)

```bash
PYTHONPATH=quantdata/src python -m quantdata preflight-ftmo \
  --ticks <local-ticks.csv> \
  --bars <local-m1.csv> \
  --source-timezone ftmo_mt5_gmt2_us_dst_v1 \
  --ticks-sha256 <64-hex> \
  --bars-sha256 <64-hex>
```

The command scans both local files read-only, hashes the same byte stream, and writes one JSON report to stdout. Progress goes to stderr without paths or row payloads. It does not call `ingest-ftmo`, write Parquet, or authorize conversion. `technical_status=PASS` is technical only: `rights_status=UNKNOWN`, `research_eligible=false`, `conversion_authorized=false`. Implementation tests use offline fixtures only; the real Downloads scan waits for independent implementation review.

## FTMO causal bars (#197, W4)

```bash
PYTHONPATH=quantdata/src python -m quantdata build-bars \
  --ticks-dataset <local-ftmo-v1-dir> \
  --expected-dataset-id <64-hex> \
  --ticks-sha256 <64-hex> \
  --broker-m1 <local-m1.csv> \
  --broker-m1-sha256 <64-hex> \
  --output <new-local-bars-dir> \
  --source-timezone ftmo_mt5_gmt2_us_dst_v1
```

The command reads an immutable verified tick dataset, builds causal UTC M1/M5/M15/H1 BID/ASK/MID bars, and writes a new sibling output directory. Broker M1 overlap is diagnostic only: price basis and spread units stay unconfirmed. Implementation tests use offline fixtures only. Real derivation remains separately gated. Generated outputs keep `research_eligible=false`.

## FTMO bar performance (#199, QD-PERF-001)

`build-bars` validates tick order with a projected PyArrow scan and aggregates causal M1 bars in DuckDB `1.4.5`, one UTC-day partition at a time. Higher timeframes reuse `HigherWindow`. DuckDB uses `memory_limit=2GB` and a staging `temp_directory`. The existing PyArrow writer, bar schema, and dataset identity stay in place. First/last quotes are ordered by `source_row`. Null timestamps, ordinals, or quote-state flags abort as `INPUT_INTEGRITY`. Memory, disk, engine, and interruption failures use `MEMORY_EXHAUSTED`, `DISK_IO_ERROR`, `ENGINE_ERROR`, and `RUN_INTERRUPTED`.

```bash
PYTHONPATH=quantdata/src python quantdata/scripts/bench_bar_performance.py
```

The benchmark uses 100,000 and 250,000 synthetic ticks only. Each measurement runs in a separate process, three times, with a 120-second cap. Timeouts are reported explicitly. It does not open real FTMO files.

## Decimal representation

OHLC and volume use `decimal.Decimal` parsed from CSV text so binary floating-point rounding cannot change bound checks. The input hash remains the SHA-256 of the original stored bytes, not a re-serialized table.
