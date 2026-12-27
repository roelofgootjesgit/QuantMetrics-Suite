# QLAB-002 — XAUUSD M5 research input

Status: **fixture adapter implemented. Level-3 implementation review: REQUEST CHANGES on missing trailing candles. Real Dukascopy data remains blocked.**

Issue: [#191](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/191)  
Draft PR: [#192](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/192)

- [`AUDIT-001.md`](AUDIT-001.md) — QuantData, local Dukascopy metadata, rights, bid/ask
- [`DESIGN-ADAPTER.md`](DESIGN-ADAPTER.md) — approved quote-to-M5 adapter design for one Qlib instrument
- [`REVIEW-DESIGN.md`](REVIEW-DESIGN.md) — independent design review APPROVE on `f9c8803fbdc4bb974cc03a3e2330a014c9526b71`
- [`REVIEW-IMPLEMENTATION.md`](REVIEW-IMPLEMENTATION.md) — independent Level-3 implementation review REQUEST CHANGES on `62023d067be85ca61a2bc47a215f1f12603b7231`
- Adapter code: [`../../xauusd_m5/`](../../xauusd_m5/)
- Fixture: [`fixtures/xauusd_quotes_m5_minimal.csv`](fixtures/xauusd_quotes_m5_minimal.csv)

The adapter reads immutable `timestamp_utc,bid,ask` quotes, aggregates causal M5 bars on `[t-5min, t)` labeled by close `t`, keeps missing complete windows as NaN on the Qlib calendar, and dumps one instrument `XAUUSD`. Mid is a feature only. Executable prices stay bid and ask.

## Fixture commands

From the repository root, Python 3.12:

```powershell
py -3.12 -m unittest quantlib.tests.test_xauusd_m5_adapter -v
```

Qlib load smoke, using an existing Qlib 0.9.8 interpreter:

```powershell
python -m unittest quantlib.tests.test_xauusd_m5_qlib_smoke -v
```

QD-003 is parked and was not resumed. No download was performed. Local market-data files were not opened or modified. Real-data use stays blocked until usage rights and an approved paired bid/ask path exist.
