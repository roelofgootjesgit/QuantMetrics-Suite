# QuantLib — isolated Qlib research

Status: QLAB-001 official LightGBM workflow ran once. Review repair round 1 is recorded in [`RESULTS-001.md`](RESULTS-001.md). Dataset usage rights are **BLOCKED — OWNER DECISION REQUIRED**. No XAUUSD result, trading signal, or production integration is claimed.

This directory links the upstream [Microsoft Qlib](https://github.com/microsoft/qlib) repository as a Git submodule at `quantlib/qlib`. The chosen reference is the published v0.9.8 release, commit `54355232463878d2eebb91fe0ee5fa7fa1f5976c`. The gitlink fixes the exact commit; do not track a moving branch automatically.

## Objective

Evaluate whether existing Qlib research tools can support regime-adaptive research on XAUUSD without rebuilding QuantMetrics. Keep Qlib and its environment separate from existing QuantMetrics modules, dependencies, and execution.

## Checkout

```bash
git submodule update --init -- quantlib/qlib
git -C quantlib/qlib rev-parse HEAD
```

Expected HEAD: `54355232463878d2eebb91fe0ee5fa7fa1f5976c`. Fetching source does not install or run it. Follow the [quick start for this release](https://github.com/microsoft/qlib/blob/v0.9.8/docs/introduction/quick.rst) only in a dedicated environment after dependency and data approval. Do not opt in to loading executable artifacts from unverified sources. See the [release notes](https://github.com/microsoft/qlib/releases/tag/v0.9.8).

## QLAB-001 installation recipe

This is the recorded Windows recipe from 2026-12-27. It is not evidence that a second clean environment has already reproduced the run. Full results, hashes, and warnings are in [`RESULTS-001.md`](RESULTS-001.md).

1. Initialize the pinned submodule as above.
2. Create a Python 3.12 venv at `quantlib/.venv`. The recorded interpreter was Python 3.12.0.
3. Activate the MSVC x64 environment from Visual Studio Build Tools, then verify `cl`.
4. Install build dependencies: `numpy`, `cython`, `setuptools`, `setuptools-scm`, `wheel`.
5. Install the pinned source tree: `python -m pip install -e .\quantlib\qlib`.
6. Download the official CN dataset only after owner approval and after usage rights are resolved: `python quantlib\qlib\scripts\get_data.py qlib_data --target_dir quantlib\data\cn_data --region cn`.
7. From `quantlib/experiments/QLAB-001`, run `qrun workflow_config_lightgbm_Alpha158.yaml --experiment_name QLAB-001 --uri_folder mlruns`.

The local config uses `provider_uri: ../../data/cn_data`. Qlib resolves that relative path from the process working directory. The original successful run used an absolute dataset path.

The preserved pip freeze is historical evidence. Its editable Qlib line contains a machine-specific path and cannot be used as a portable lockfile.

The upstream GetData object `qlib_data_cn_1d_latest.zip` can change. Keep the hashed original zip if a later comparison is required.

Dataset license findings: [`experiments/QLAB-001/LICENSE-DATA.md`](experiments/QLAB-001/LICENSE-DATA.md).

## Research sequence (proposed; later steps not authorized)

1. Reproduce the official LightGBM example with its matching example dataset. Record exact versions, commands, split, costs and output. This only tests setup, not XAUUSD edge. QLAB-001 executed this workflow once. The published 20-run benchmark numbers were not exactly reproduced.
2. Design a single-instrument XAUUSD adapter using approved, timestamped market data and preserve bid/ask for the independent execution evaluator. Avoid cross-sectional stock portfolio assumptions. Register an empirical research plan before running; use existing QuantMetrics evaluator rather than building a new engine.
3. Compare a fixed baseline, simple regime filter and TRA or adaptive model on chronological walk-forward data with a sealed holdout. Measure net results, drawdown, turnover and rule violations under an independently verified FTMO rulebook. Log all attempted variants, including failures.
4. Evaluate RD-Agent only after the experiment is reproducible and owner approval covers separate budget and execution. Treat proposed code and model artifacts as untrusted until reviewed.

## Boundaries

No changes to existing QuantMetrics runtime, requirements, data or CI. No automated intake, real broker access, credentials, paid data/API runs, deployment, or live trading. No automatic submodule upgrades. Follow root AGENTS.md; any future integration or research needs its own review and approval path.
