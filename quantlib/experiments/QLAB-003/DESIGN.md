# QLAB-003 — fixture LightGBM baseline design

**Status: DESIGN ONLY. No training in this revision.**  
Issue: [#193](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/193)  
Preregistration: [`PREREGISTRATION.md`](PREREGISTRATION.md)

This is the smallest end-to-end fixture path: synthetic quotes → existing QLAB-002 adapter → causal features/labels → Qlib `LGBModel` plus two baselines. It is not a backtester and not a strategy.

## Reuse

- Quote load, causal M5 aggregation, and one-instrument Qlib dump stay in `quantlib/xauusd_m5/`
- Do not change the approved adapter contract
- Use the already installed Qlib 0.9.8 `LGBModel`; do not substitute another booster
- Inspected API: `LGBModel.fit(DatasetH)` reads `train`/`valid` via `dataset.prepare(..., col_set=["feature","label"], data_key=DK_L)`; `predict` reads `feature` with `DK_I`

## Components after design approval

1. Deterministic synthetic quote generator writing a local ignored CSV
2. Adapter aggregation and Qlib dump, then `qlib.init` / `D.features` load smoke
3. Causal feature/label builder with exact-time lookup and gap rejection
4. Chronological split and purge exactly as preregistered
5. Thin Qlib `DataHandler` / `DatasetH` over the prepared frames, no cross-sectional processors
6. `LGBModel` fit on train/valid only; predict train/valid/test
7. Null and momentum baselines on the same eligible rows
8. Prediction CSV and metrics JSON written to a local ignored output directory

## Why a thin handler

Stock Alpha158 / CSZScoreNorm / TopkDropout assume a cross-section. One XAUUSD instrument cannot use those processors. The handler only exposes already-built causal features and labels to the pinned `LGBModel`.

## Decimal versus Qlib bins

Adapter bars keep Decimal bid/ask/mid. Feature and label math uses those Decimal mids. Qlib float32 bins are used only to prove the dump still loads. Executable prices are not taken from float32 bins.

## Tests required after approval

- split and label purging
- future-quote perturbation leaves earlier features unchanged
- missing window and boundary semantics
- training-only fit
- aligned null / simple / LightGBM evaluation
- deterministic repeated generation and prediction tolerance
- Qlib load and end-to-end fit/predict smoke
- existing adapter regressions

## Out of scope

Real data, downloads, new dependencies, QD-003, ADR-001, a new backtester, trading, TRA, RD-Agent, CI/root dependency changes, and any edge claim.
