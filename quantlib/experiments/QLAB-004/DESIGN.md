# QLAB-004 — bar-path LightGBM design

**Status: DESIGN ONLY. No training in this revision.**  
Issue: [#195](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/195)  
Preregistration: [`PREREGISTRATION.md`](PREREGISTRATION.md)  
Eligibility: [`ELIGIBILITY.md`](ELIGIBILITY.md) — real data **BLOCKED**

This is the smallest bar-based path: declared M5 closes → causal price-only features/labels → Qlib `LGBModel` plus two baselines. It is not a backtester and not a strategy.

## Reuse

- Keep the QLAB-002 quote adapter contract unchanged
- Reuse QLAB-003 metric definitions, LightGBM parameters, and the thin Qlib handler pattern
- Parameterize QLAB-003 feature math for close prices; do not feed bars through the quote adapter
- Use the already installed Qlib 0.9.8 `LGBModel`
- No new downloader, storage engine, backtest engine, or dependency

## Why a bar path

The candidate historical files are OHLCV bars. They are not paired bid/ask quotes. Inventing ticks, spread, or quote count would violate the issue. The existing quote adapter therefore stays the QLAB-002/003 path. QLAB-004 adds a separate offline bar loader.

## Components after design approval

1. Deterministic synthetic M5 bar generator writing a local ignored CSV
2. Fail-closed bar loader: declared price basis and timestamp label required; open labels shift by 5 minutes; unknown values rejected
3. Causal close-only features and 15-minute labels with exact-time lookup
4. Chronological development folds, purge, sealed holdout, and holdout exclusion from fitting
5. Thin Qlib `DataHandler` / `DatasetH` over the prepared frames
6. `LGBModel` fit on the current train/valid fold only; later one development fit and one holdout evaluation
7. Null and momentum baselines on the same eligible rows
8. Local ignored predictions and metrics; no raw data or model pickles in Git

Historical Parquet reading stays unimplemented until the data gate is separately approved.

## Fail-closed loader rules

- Required columns: `timestamp_utc,open,high,low,close,volume`
- Price basis must be one of `BID`, `ASK`, `MID` and must be declared by the caller
- Timestamp label must be `open` or `close`
- Naive timestamps rejected
- Duplicate timestamps rejected
- Non-finite or non-positive OHLC rejected
- OHLC invariant breaks rejected
- Missing complete windows stay missing; no fill

## Tests required after approval

- price basis and timestamp-label enforcement
- open-label shift to close time
- missing bars, gaps, and duplicates
- exact 15-minute horizon
- purge and split/holdout boundaries
- future-bar perturbation leaves earlier features unchanged
- training-only fit
- holdout exclusion from fitting
- aligned null / momentum / LightGBM rows
- deterministic repeated fixture smoke
- existing QLAB-002 and QLAB-003 regressions

## Out of scope

Real Parquet reads, R2 access, downloads, new dependencies, QD-003, ADR-001, a new backtester, trading, TRA, RD-Agent, CI/root dependency changes, and any edge claim.
