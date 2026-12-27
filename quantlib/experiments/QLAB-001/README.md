# QLAB-001 — Sprint 1 evidence

Classification: **BLOCKED — OWNER DECISION REQUIRED**

The official LightGBM `qrun` completed with exit code 0. Dataset usage rights remain undemonstrated.

Canonical report: [`quantlib/RESULTS-001.md`](../../RESULTS-001.md)  
License findings: [`LICENSE-DATA.md`](LICENSE-DATA.md)

Issue: [#188](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/188)  
Draft PR: [#189](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/189)

Pinned Qlib: v0.9.8 / `54355232463878d2eebb91fe0ee5fa7fa1f5976c`

## Config

Documented working directory: `quantlib/experiments/QLAB-001`

Local `provider_uri`: `../../data/cn_data`

On 2026-12-27 that relative path resolved from this directory to `quantlib/data/cn_data`. The only difference versus the official upstream yaml is `provider_uri`.

The original successful run used the absolute path `C:/Users/Gebruiker/quantmetrics-suite-quantlib-001/quantlib/data/cn_data`. That run was not repeated after the path change.

## Logs

| Log | Meaning |
|---|---|
| `logs/02-qlib-install.clean.txt` | Failed first install attempt, exit 1, missing MSVC |
| `logs/05-qlib-install.txt` | Later successful Qlib install |
| `logs/08-postrun-verification.txt` | Post-run checks dated 2026-12-27 |

Local untracked outputs: `quantlib/data/`, `mlruns/`, `quantlib/.venv/`.
