# QLAB-004 — R2 XAUUSD M5 bar-based LightGBM research

Status: **eligibility BLOCKED. Synthetic fixture baseline ran. No real Parquet read and no historical training.**

Issue: [#195](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/195)

- [`ELIGIBILITY.md`](ELIGIBILITY.md) — manifest, provenance, rights, price basis, timestamps
- [`PREREGISTRATION.md`](PREREGISTRATION.md) — frozen fixture protocol and historical rules
- [`DESIGN.md`](DESIGN.md) — offline bar path; quote adapter unchanged
- [`REVIEW-DESIGN.md`](REVIEW-DESIGN.md) — independent design review APPROVE on `e3bf85d7ff7744eb1fa429e56aa9fd956662387b`
- [`RESULTS.md`](RESULTS.md) — fixture commands, coverage, and mechanics metrics
- [`config.json`](config.json) — frozen fixture generator, splits, and model configuration
- Code: [`../../qlab004/`](../../qlab004/)

## Commands

```powershell
python quantlib/qlab004/run_baseline.py
py -3.12 -m unittest quantlib.tests.test_qlab004_baseline quantlib.tests.test_qlab003_baseline quantlib.tests.test_xauusd_m5_adapter -v
python -m unittest quantlib.tests.test_qlab004_qlib_smoke quantlib.tests.test_qlab003_qlib_smoke quantlib.tests.test_xauusd_m5_qlib_smoke -v
```

Real training starts only after a separate data-gate approval. Synthetic fixture metrics are mechanics only. On the sealed fixture holdout, LightGBM MAE was worse than the zero-return baseline.
