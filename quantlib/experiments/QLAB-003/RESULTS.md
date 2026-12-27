# QLAB-003 — fixture baseline results

**Status: synthetic mechanics PASS. Not evidence of edge.**  
Date: 2026-12-27  
Design review SHA: `046b63a620e7860bae2b114a0a2c820f350d0f86`  
Source: `SYNTHETIC`  
Seed: `193003`  
Quote SHA256: `46d192db3a2c13e2a6b87b4169f215e29bfe118799dbd6131b5a4627efc682f4`  
Config SHA256: `7004a9fac0421e8143791440ea20656aba3c4373092830eeac6ddbec098b03cc`

## Commands

Existing Qlib 0.9.8 interpreter:

```powershell
python quantlib/qlab003/run_baseline.py
python -m unittest quantlib.tests.test_qlab003_qlib_smoke quantlib.tests.test_xauusd_m5_qlib_smoke -v
```

`test_training_only_fit` refits after perturbing validation/test rows and asserts the booster is unchanged, then perturbs train labels and asserts the booster changes.

Python 3.12 without Qlib:

```powershell
py -3.12 -m unittest quantlib.tests.test_qlab003_baseline quantlib.tests.test_xauusd_m5_adapter -v
```

Local outputs stay in ignored `outputs/`.

## Coverage

| Split | Kept | Dropped |
|---|---|---|
| train | 257 | 31 |
| valid | 93 | 3 |
| test | 93 | 3 |

Qlib loaded 480 calendar rows for one `XAUUSD` instrument.

## Test-split metrics

These numbers only show that the three predictors ran on the same 93 held-out fixture rows. They are not a market result.

| Model | MAE | RMSE | Directional accuracy |
|---|---|---|---|
| null | 5.7398e-05 | 7.1138e-05 | 0.0000 |
| momentum `ret_3` | 8.8901e-05 | 1.0711e-04 | 0.4624 |
| Qlib LightGBM | 5.8541e-05 | 7.2972e-05 | 0.5914 |

Null directional accuracy is 0 on this fixture because no held-out label was exactly zero, and `sign(0)=0`.

## Limitations

- Synthetic quotes only
- `spread` and `quote_count` are constant on this generator
- No costs, execution, or FTMO evaluation
- Real Dukascopy data remains blocked
