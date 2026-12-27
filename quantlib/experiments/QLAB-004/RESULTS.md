# QLAB-004 — fixture bar-path results

**Status: synthetic mechanics PASS. Historical experiment BLOCKED. Not evidence of edge.**  
Date: 2026-12-27  
Design review SHA: `e3bf85d7ff7744eb1fa429e56aa9fd956662387b`  
Source: `SYNTHETIC_BARS`  
Seed: `195004`  
Bar SHA256: `278f7dbf8ecdad0cde3eb9aa61c3a4725a1e8e57a9159be0f5ba32211bf87856`  
Config SHA256: `462ee4f3a6e4a4eccfaeb196b60329e74b5d56a6b90e643f9dc1c1cd59d5c78f`  
Declared fixture price basis: `BID`  
Declared fixture timestamp label: `close`

No real Parquet was opened. No R2 object was read. Historical LightGBM training was not run.

## Commands

Existing Qlib 0.9.8 interpreter:

```powershell
python quantlib/qlab004/run_baseline.py
python -m unittest quantlib.tests.test_qlab004_qlib_smoke quantlib.tests.test_qlab003_qlib_smoke quantlib.tests.test_xauusd_m5_qlib_smoke -v
```

Python 3.12 without Qlib:

```powershell
py -3.12 -m unittest quantlib.tests.test_qlab004_baseline quantlib.tests.test_qlab003_baseline quantlib.tests.test_xauusd_m5_adapter -v
```

Local outputs stay in ignored `outputs/`. After repair round 1:

- `py -3.12 -m unittest quantlib.tests.test_qlab004_baseline quantlib.tests.test_qlab003_baseline quantlib.tests.test_xauusd_m5_adapter -v` — 30 tests, OK
- Qlib 0.9.8: `python -m unittest quantlib.tests.test_qlab004_qlib_smoke -v` — 2 tests, OK
- `python quantlib/qlab004/run_baseline.py` — completed on synthetic bars

CI does not run these quantlib tests.

## Coverage and omissions

| Split | Kept | Dropped |
|---|---|---|
| fold 1 train / valid | 161 / 61 | 31 / 3 |
| fold 2 train / valid | 225 / 61 | 31 / 3 |
| fold 3 train / valid | 289 / 61 | 31 / 3 |
| final development fit | 353 | 31 |
| sealed holdout | 93 | 3 |

Development drop causes: `missing_feature_window=25`, `missing_label_window=3`, `purge=3`, `holdout_excluded=96`.  
Each fold also records `holdout_excluded=96` and `purge=6`.  
Holdout drop cause: `missing_label_window=3`.

The missing close `2024-01-02T12:00:00Z` stayed missing. Every development and fold-3 kept row has `t+15min < 2024-01-03T08:05:00Z`. Holdout-bar perturbation left development and fold samples unchanged.

Block-bootstrap intervals were not reported: each evaluated fixture split has fewer than 128 kept rows.

## Fold validation metrics

These numbers only show that the three predictors ran on the same fixture rows. Positive paired difference means LightGBM absolute error was worse than the baseline.

| Fold | Model | MAE | RMSE | Directional accuracy |
|---|---|---|---|---|
| 1 | null | 3.5550e-05 | 4.1620e-05 | 0.0492 |
| 1 | momentum `ret_3` | 4.2453e-05 | 5.0638e-05 | 0.5246 |
| 1 | LightGBM | 4.2206e-05 | 5.3000e-05 | 0.4262 |
| 2 | null | 3.8749e-05 | 4.8628e-05 | 0.0328 |
| 2 | momentum `ret_3` | 5.9115e-05 | 7.3308e-05 | 0.4590 |
| 2 | LightGBM | 3.8394e-05 | 5.1421e-05 | 0.5738 |
| 3 | null | 3.4431e-05 | 4.0456e-05 | 0.0328 |
| 3 | momentum `ret_3` | 4.5563e-05 | 5.5627e-05 | 0.4754 |
| 3 | LightGBM | 3.4040e-05 | 4.1067e-05 | 0.5082 |

| Fold | LightGBM minus null | LightGBM minus momentum |
|---|---|---|
| 1 | +6.6554e-06 | -2.4728e-07 |
| 2 | -3.5481e-07 | -2.0722e-05 |
| 3 | -3.9167e-07 | -1.1523e-05 |

## Sealed holdout metrics

| Model | MAE | RMSE | Directional accuracy |
|---|---|---|---|
| null | 3.5768e-05 | 4.5448e-05 | 0.0323 |
| momentum `ret_3` | 5.1049e-05 | 6.5902e-05 | 0.4516 |
| Qlib LightGBM | 4.1813e-05 | 5.1919e-05 | 0.3978 |

Paired absolute-error difference on holdout:

- LightGBM minus null: `+6.0447e-06` (LightGBM worse)
- LightGBM minus momentum: `-9.2363e-06` (LightGBM better)

Null directional accuracy is near 0 because `sign(0)=0` and almost no holdout label was exactly zero.

## Negative / blocked findings

- Historical hypothesis was not evaluated
- On this synthetic holdout, LightGBM did not beat the zero-return baseline on MAE
- Fold 1 LightGBM MAE was also worse than null
- Real-data eligibility remains **BLOCKED**
- Fixture metrics are not a market result and not tradable edge

## Limitations

- Synthetic bars only
- Fixture BID/close labels are declared, not vendor-attested
- No costs, execution, bid/ask fills, or FTMO evaluation
- Candidate R2/local M5 files remain unread
- Session-level omission reporting is deferred until a real calendar is approved
