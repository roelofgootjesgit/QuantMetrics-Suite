# QLAB-003 — fixture LightGBM baseline

Status: **synthetic fixture baseline ran. Real Dukascopy data remains blocked.**

Issue: [#193](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/193)  
Draft PR: [#194](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/194)

- [`PREREGISTRATION.md`](PREREGISTRATION.md) — frozen hypothesis, data, features, splits, model, metrics
- [`DESIGN.md`](DESIGN.md) — fixture path through the merged QLAB-002 adapter and Qlib `LGBModel`
- [`REVIEW-DESIGN.md`](REVIEW-DESIGN.md) — independent design review APPROVE on `046b63a620e7860bae2b114a0a2c820f350d0f86`
- [`RESULTS.md`](RESULTS.md) — fixture commands, coverage and mechanics metrics
- [`config.json`](config.json) — frozen generator and model configuration
- Code: [`../../qlab003/`](../../qlab003/)

## Commands

```powershell
python quantlib/qlab003/run_baseline.py
py -3.12 -m unittest quantlib.tests.test_qlab003_baseline quantlib.tests.test_xauusd_m5_adapter -v
python -m unittest quantlib.tests.test_qlab003_qlib_smoke quantlib.tests.test_xauusd_m5_qlib_smoke -v
```

This is a synthetic mechanics rehearsal. No edge claim. No real market files were read.
