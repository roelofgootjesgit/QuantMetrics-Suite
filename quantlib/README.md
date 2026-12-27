# QuantLib — isolated Qlib research

Status: setup only; no experimental result, trading signal, or production integration is claimed.

This directory links the upstream [Microsoft Qlib](https://github.com/microsoft/qlib) repository as a Git submodule at `quantlib/qlib`. The chosen reference is the published v0.9.8 release, commit `54355232463878d2eebb91fe0ee5fa7fa1f5976c`. The gitlink fixes the exact commit; do not track a moving branch automatically.

## Objective

Evaluate whether existing Qlib research tools can support regime-adaptive research on XAUUSD without rebuilding QuantMetrics. Keep Qlib and its environment separate from existing QuantMetrics modules, dependencies, and execution.

## Checkout (manual, after owner approval)

```bash
git submodule update --init -- quantlib/qlib
git -C quantlib/qlib rev-parse HEAD
```

Expected HEAD: `54355232463878d2eebb91fe0ee5fa7fa1f5976c`. Fetching source does not install or run it. Follow the [quick start for this release](https://github.com/microsoft/qlib/blob/v0.9.8/docs/introduction/quick.rst) only in a dedicated environment after dependency/data approval. Do not opt in to loading executable artifacts from unverified sources. See the [release notes](https://github.com/microsoft/qlib/releases/tag/v0.9.8).

## QLAB-002

Issue [#191](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/191). Merged in PR [#192](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/192) at `f07669e7666707e02c82eb9f0ebcf8e943fe735e`.

The fixture XAUUSD M5 adapter lives in [`xauusd_m5/`](xauusd_m5/). Audit, approved design, and fixture commands: [`experiments/QLAB-002/`](experiments/QLAB-002/).

Real Dukascopy use remains blocked: usage rights are unresolved, and no paired local bid/ask quote files were approved. Fixture work does not authorize real market data or a new backtest engine.

## QLAB-003

Issue [#193](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/193). Merged in PR [#194](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/194) at `918ee3056711f3822b96afcfeefba41d0aabf635`. Fixture-only single-instrument LightGBM baseline: [`experiments/QLAB-003/`](experiments/QLAB-003/). The fixture run tests mechanics only. Real-data research remains blocked.

## QLAB-004

Issue [#195](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/195). Bar-based LightGBM research: [`experiments/QLAB-004/`](experiments/QLAB-004/). Eligibility is **BLOCKED** for real Parquet read and training. A synthetic fixture bar-path ran for mechanics only. Real training waits on a separate data-gate approval.

## Research sequence (proposed; not authorized execution)

1. Reproduce the official LightGBM example with its matching example dataset. Record exact versions, commands, split, costs and output. This only tests setup, not XAUUSD edge.
2. Design a single-instrument XAUUSD adapter using approved, timestamped market data and preserve bid/ask for the independent execution evaluator. Avoid cross-sectional stock portfolio assumptions. Register an empirical research plan before running; use existing QuantMetrics evaluator rather than building a new engine.
3. Compare a fixed baseline, simple regime filter and TRA or adaptive model on chronological walk-forward data with a sealed holdout. Measure net results, drawdown, turnover and rule violations under an independently verified FTMO rulebook. Log all attempted variants, including failures.
4. Evaluate RD-Agent only after the experiment is reproducible and owner approval covers separate budget and execution. Treat proposed code and model artifacts as untrusted until reviewed.

## Boundaries

No changes to existing QuantMetrics runtime, requirements, data or CI. No automated intake, real broker access, credentials, paid data/API runs, deployment, or live trading. No automatic submodule upgrades. This addition contains a source pointer and this setup note only. Follow root AGENTS.md; any future integration/research needs its own review and approval path.
