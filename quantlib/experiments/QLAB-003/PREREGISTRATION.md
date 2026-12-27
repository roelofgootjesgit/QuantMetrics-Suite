# QLAB-003 — preregistration

**Status: FROZEN before implementation and training.**  
Issue: [#193](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/193)  
Base: `f07669e7666707e02c82eb9f0ebcf8e943fe735e`  
Adapter: merged QLAB-002 / PR #192  
Qlib pin: v0.9.8 `54355232463878d2eebb91fe0ee5fa7fa1f5976c`

This fixture run tests mechanics only. It does not test a market hypothesis and is not evidence of edge.

## Hypothesis for later real-data work

A fixed LightGBM regressor may improve out-of-sample short-horizon midpoint return forecasts over simple fixed baselines. That hypothesis is **not** evaluated here.

## Data

- Source identity: `SYNTHETIC`
- No Dukascopy, Yahoo, R2, or other real market files
- Deterministic generator seed: `193003`
- Instrument: `XAUUSD`
- Quote contract: `timestamp_utc,bid,ask` through the existing QLAB-002 adapter
- First M5 close: `2024-01-02T00:05:00Z`
- Calendar length: `480` M5 closes, step 5 minutes
- Last M5 close: `2024-01-03T16:00:00Z`
- Quotes per complete window: three timestamps at close-minus 4, 3 and 1 minutes
- One extra quote at exactly `2024-01-03T16:00:00Z` so the last window is complete
- Missing-window case: no quotes in `[2024-01-02T11:55:00Z, 2024-01-02T12:00:00Z)`, close label `2024-01-02T12:00:00Z`
- Mid generator: start mid `1900.00`, seeded Gaussian step, spread always `0.20`
- Record generator seed, quote SHA256, and `SYNTHETIC` in the run manifest

## Features and label

M5 interval `[t-5min, t)`, labeled by close `t`. Features at `t` use only adapter bars with close `<= t`, which themselves use quotes strictly before `t`.

Fixed features, all known at `t`:

| Name | Definition |
|---|---|
| `ret_1` | `log(mid(t) / mid(t-5min))` |
| `ret_3` | `log(mid(t) / mid(t-15min))` |
| `ret_12` | `log(mid(t) / mid(t-60min))` |
| `vol_12` | sample standard deviation of the 12 one-bar mid log returns ending at `t` |
| `spread` | `ask_close(t) - bid_close(t)` |
| `quote_count` | adapter `tick_count(t)` |

Target: `log(mid(t+15min) / mid(t))` using exact calendar times, not the next available row.

Mid is a prediction target and feature input only. Executable prices remain bid and ask.

## Missing values and leakage

- No forward-fill, interpolation, or next-row substitution
- Drop a row if any required lookback close, current close, or exact `t+15min` close is missing
- Drop a row if any close in `{t-60min, ..., t}` or `{t+5min, t+10min, t+15min}` is missing
- No feature or split statistic is fit on future rows or on the test split
- Future-quote perturbation must leave features at earlier `t` unchanged

## Splits

Chronological by calendar close `t`, frozen before fitting:

| Split | Feature time `t` |
|---|---|
| train | `t < 2024-01-03T00:05:00Z` |
| valid | `2024-01-03T00:05:00Z <= t < 2024-01-03T08:05:00Z` |
| test | `t >= 2024-01-03T08:05:00Z` |

Purge:

- train rows whose label endpoint `t+15min >= 2024-01-03T00:05:00Z`
- valid rows whose label endpoint `t+15min >= 2024-01-03T08:05:00Z`
- test rows whose exact `t+15min` close is absent

No random split. No fit on test. No test-guided tuning.

## Model

One configuration, actual `qlib.contrib.model.gbdt.LGBModel`:

- `loss=mse`
- `early_stopping_rounds=None`
- `num_boost_round=50`
- `learning_rate=0.05`
- `num_leaves=15`
- `min_data_in_leaf=20`
- `feature_fraction=1.0`
- `bagging_fraction=1.0`
- `lambda_l2=1.0`
- `seed=193003`
- `bagging_seed=193003`
- `feature_fraction_seed=193003`
- `data_random_seed=193003`
- `deterministic=true`
- `num_threads=1`
- `force_col_wise=true`

CPU only. No hyperparameter search.

## Baselines and metrics

Evaluated on identical eligible rows, same units:

- Null: predicted return `0`
- Simple: last 15-minute mid log return, `ret_3(t)`
- LightGBM: model score

Report MAE, RMSE, directional accuracy, prediction coverage, and per-split kept/dropped rows.

Directional accuracy: `sign(0)=0`. A hit requires `sign(prediction) == sign(actual)`. Zero is its own class.

No trading return, FTMO, profitability, or synthetic performance threshold. Correctness and reproducibility are the pass criteria.

## Later real-data research

Remains blocked. Future approved work must separately preregister walk-forward and a sealed holdout, then compare the same baselines after spread, fees, slippage and latency with an approved independent evaluator. If that evaluator is not ready, trading metrics stay blocked.
