# QLAB-002 — bounded XAUUSD M5 adapter design

**Status: DESIGN ONLY. No adapter code in this revision.**

Issue: [#191](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/191)  
Audit: [`AUDIT-001.md`](AUDIT-001.md)  
Recorded design source: issue #191 GPT design slice, 2026-12-27  
Base: `d95f2b2727581dae5cf52db60042376bb8f40629`

This is the smallest adapter that can later give Qlib one XAUUSD instrument on M5. It is not a downloader, not a Parquet store, and not a backtest engine.

## Goal

Read approved local quote files, keep the source immutable, emit causal M5 features plus a separate paired bid/ask quote stream, and prove that Qlib can load one instrument from fixture output.

## Boundaries

- Isolated code under `quantlib/` after design review.
- Reuse `quantdata.validation.timestamps.parse_aware_utc` and `quantdata.validation.decimals.parse_decimal` if the review accepts that import. Do not change QD-002 eligibility flags.
- Do not resume QD-003 or write a new Parquet registry.
- Do not use CSI300 Alpha158 processors, TopkDropout, or an equity benchmark.
- Do not train in the adapter smoke.
- Do not touch real market files until rights and local-path approval exist.
- No new dependencies without approval.
- Mid is a feature only. Executable prices stay bid and ask.

## Input contract

Local read-only UTF-8 quotes:

```text
timestamp_utc,bid,ask
```

Additional vendor fields may be recorded in the source manifest. They are not required for the first fixture adapter.

Rules:

- timestamps must be timezone-aware; convert to UTC with the existing parser
- naive timestamps fail closed
- bid and ask must be finite and positive
- `ask >= bid`; crossed quotes fail closed
- exact duplicate rows: keep one, record the count
- conflicting quotes at the same timestamp fail closed unless a source-stable sequence is proven
- no synthetic missing quotes
- source bytes stay unchanged; record SHA256 of the exact input bytes

The current local caches are BID OHLC bars. They do not satisfy this quote contract. A later owner-approved export must provide paired bid/ask, or the task stays blocked for real data.

## M5 derivation

- Interval: `[t-5min, t)`, labeled by close/availability `t`
- A quote at exactly `t` belongs to the next candle
- Features at `t` use only rows with timestamp `< t`
- Record first/last tick time, tick count, spread, bid OHLC, ask OHLC
- Empty windows are missing; never forward-fill across gaps or sessions
- Raw paired quotes remain a separate immutable stream outside Git

## Qlib input

One instrument, for example `XAUUSD`, M5 time index.

Minimum first smoke, fixtures only:

- dump a Qlib-readable calendar and feature table for that one instrument
- load it in the pinned Qlib v0.9.8 environment
- export timestamped predictions with instrument, feature cutoff, prediction availability time, and score
- no training required for the adapter smoke

Qlib dump helpers in the pinned tree may be reused after the submodule is initialized. This design does not add a second data platform.

## Fixture tests required after authorization

Offline, no network, no QD-003:

- naive timestamp denied
- nonfinite, negative, or crossed quotes denied
- conflicting duplicate denied
- boundary quote assigned only to the next candle
- missing candle stays missing
- DST-aware timestamps normalize to UTC
- truncation causality: appending future quotes leaves earlier features unchanged
- bid and ask remain the source values
- rollup is deterministic
- source file bytes are unchanged

## Implementation slice after review

Smallest code after APPROVE of this design:

1. `quantlib` quote reader and validator
2. M5 aggregator
3. fixture files
4. tests listed above
5. Qlib fixture load/export smoke

Real Dukascopy files stay unused until the rights blocker in the audit is resolved.

## Out of scope

Download, QD-003, new backtester, LightGBM training, TRA, RD-Agent, live/demo trading, CI changes, and any claim of edge.
