# QLAB-004 — preregistration

**Status: FROZEN before fixture implementation and any fitting.**  
Issue: [#195](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/195)  
Base: `918ee3056711f3822b96afcfeefba41d0aabf635`  
Prior baseline: merged QLAB-003 / PR #194  
Qlib pin: v0.9.8 `54355232463878d2eebb91fe0ee5fa7fa1f5976c`  
Eligibility: [`ELIGIBILITY.md`](ELIGIBILITY.md) — **BLOCKED** for real data

The fixture run tests bar-path mechanics only. It does not evaluate the historical hypothesis.

## Historical hypothesis, not evaluated while blocked

On unseen XAUUSD M5 closes, a fixed LightGBM regressor may improve 15-minute close-to-close log-return forecasts over a zero-return baseline and a simple `ret_3` momentum baseline.

That hypothesis stays unevaluated until the data gate is separately approved. Prediction metrics would still not be tradable edge.

## Data

### Fixture, authorized after design review

- Source identity: `SYNTHETIC_BARS`
- No Dukascopy, Yahoo, R2, or other real market files
- Deterministic generator seed: `195004`
- Instrument: `XAUUSD`
- Declared fixture price basis: `BID`
- Declared fixture timestamp label: `close`
- Bar contract: `timestamp_utc,open,high,low,close,volume`
- First M5 close: `2024-01-02T00:05:00Z`
- Calendar length: `480` M5 closes, step 5 minutes
- Last M5 close: `2024-01-03T16:00:00Z`
- Missing-window case: no bar with close `2024-01-02T12:00:00Z`
- Close generator: start close `1900.00`, seeded Gaussian step `0.05`, prices quantized to `0.01`
- OHLC invariants: `high >= max(open, close)`, `low <= min(open, close)`, all prices positive
- Record generator seed, bar SHA256, declared price basis, and `SYNTHETIC_BARS` in the run manifest

A second fixture mode exists only for tests: the same bars labeled by open time, which the loader must shift by `+5 minutes` to close time. Unknown price basis or unknown timestamp label fails closed.

### Historical candidate, not readable now

- Intended object: R2 `quantmetrics-data` / `research/xauusd/bars/opclw-v1/XAUUSD/5m.parquet`
- Local candidate path recorded in the eligibility audit
- Price basis: unknown until verified; do not assume midpoint
- Timestamp label: unknown until verified; shift open labels by 5 minutes only after verification
- Exact historical split timestamps stay unfrozen until an approved read reports the verified close calendar
- Historical protocol rules below are frozen now and must not be changed after seeing holdout results

## Features and label

Bar closes only. Features at close `t` use only closes `<= t`.

| Name | Definition |
|---|---|
| `ret_1` | `log(close(t) / close(t-5min))` |
| `ret_3` | `log(close(t) / close(t-15min))` |
| `ret_12` | `log(close(t) / close(t-60min))` |
| `vol_12` | sample standard deviation of the 12 one-bar close log returns ending at `t` |

Target: `log(close(t+15min) / close(t))` using exact calendar times, not the next available row.

If the verified historical price basis is BID, the target is the BID-close log return. No spread, quote count, fake ticks, or midpoint reconstruction.

## Missing values and leakage

- No forward-fill, interpolation, nearest-row substitution, or future-derived statistics
- Drop a row if any required lookback close, current close, or exact `t+15min` close is missing
- Drop a row if any close in `{t-60min, ..., t}` or `{t+5min, t+10min, t+15min}` is missing
- Duplicate timestamps, non-positive prices, or OHLC invariant breaks fail closed
- Future-bar perturbation must leave features at earlier `t` unchanged
- Report omissions by cause and split

## Fixture splits

Chronological by calendar close `t`, frozen before fitting. Index `i` is minutes from the first close, divided by 5. `n=480`.

Holdout is the final 20% by bar count: `i >= 384`, so `t >= 2024-01-03T08:05:00Z`.

Development is `t < 2024-01-03T08:05:00Z`. Three expanding walk-forward folds:

| Fold | Train | Validation |
|---|---|---|
| 1 | `t < 2024-01-02T16:05:00Z` | `2024-01-02T16:05:00Z <= t < 2024-01-02T21:25:00Z` |
| 2 | `t < 2024-01-02T21:25:00Z` | `2024-01-02T21:25:00Z <= t < 2024-01-03T02:45:00Z` |
| 3 | `t < 2024-01-03T02:45:00Z` | `2024-01-03T02:45:00Z <= t < 2024-01-03T08:05:00Z` |

Boundaries as bar counts of the 480-close calendar: 40% / 53.333% / 66.667% / 80%.

Purge: drop a development row if its label endpoint `t+15min` reaches the next partition. Holdout rows need an exact `t+15min` close inside the available calendar.

After the three development folds, fit once on all eligible development rows and evaluate the sealed holdout once. Holdout predictions, labels, and metrics must not change features, model, or splits.

Minimum kept rows after purge: 20 per evaluated fixture split. If a split is thinner, the fixture run fails rather than changing the protocol.

## Historical splits, rules only

After an approved read:

1. Convert verified labels to close time `t`
2. Lock the final 20% of the verified close-time span as sealed holdout
3. Use the first 80% as development with the same three expanding fold ratios
4. Freeze exact UTC boundaries and kept-row counts before any fit
5. Require at least 200 kept rows in each development validation fold and in the holdout; otherwise stop as `BLOCKED` rather than retune the protocol

Do not use M15/H1 to fabricate M5 bars.

## Model

Reuse the QLAB-003 configuration, actual `qlib.contrib.model.gbdt.LGBModel`:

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

CPU only. No hyperparameter search. No early stopping.

## Baselines and metrics

Evaluated on identical eligible rows, same units:

- Null: predicted return `0`
- Simple: last 15-minute close log return, `ret_3(t)`
- LightGBM: model score

Report MAE, RMSE, directional accuracy, coverage, kept/dropped counts, and paired absolute-error difference of LightGBM versus both baselines, by development fold and holdout.

Directional accuracy: `sign(0)=0`. A hit requires `sign(prediction) == sign(actual)`.

Dependence-aware uncertainty: if a split has at least 8 contiguous blocks of 16 kept rows, report block-bootstrap descriptive intervals with seed `195004` and 200 resamples. Otherwise report descriptive metrics only. No significance claim.

No strategy PnL, FTMO metrics, trades, spread estimation, or simulated fills.

## Verdict rules

- Fixture completion can be `PASS` for mechanics only
- Historical `GO_RESEARCH` only if later held-out evidence clearly warrants the next research step
- `REVISE` or `REJECT` if later historical results are worse or inconclusive
- `BLOCKED` while the data gate or quality checks fail

Negative findings are valid completion. No promotion to trading.
