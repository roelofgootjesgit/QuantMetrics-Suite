# QLAB-002 — XAUUSD M5 research input

Status: **fixture adapter implemented. Real Dukascopy data remains blocked.**

Issue: [#191](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/191)  
Draft PR: [#192](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/192)

- [`AUDIT-001.md`](AUDIT-001.md) — QuantData, local Dukascopy metadata, rights, bid/ask
- [`DESIGN-ADAPTER.md`](DESIGN-ADAPTER.md) — smallest quote-to-M5 adapter for one Qlib instrument
- [`REVIEW-DESIGN.md`](REVIEW-DESIGN.md) — independent design review APPROVE on `f9c8803fbdc4bb974cc03a3e2330a014c9526b71`

## Fixture commands

From the repository root, Python 3.12:

```powershell
py -3.12 -m unittest quantlib.tests.test_xauusd_m5_adapter -v
```

Qlib load smoke, using an existing Qlib 0.9.8 interpreter:

```powershell
python -m unittest quantlib.tests.test_xauusd_m5_qlib_smoke -v
```

QD-003 is parked and was not resumed. No download was performed. Local market-data files were not opened or modified.
