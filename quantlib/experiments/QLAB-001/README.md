# QLAB-001 — Sprint 1 evidence

Classification: **BLOCKED**

Canonical report: [`quantlib/RESULTS-001.md`](../../RESULTS-001.md)

Issue: [#188](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/188)

Pinned Qlib: v0.9.8 / `54355232463878d2eebb91fe0ee5fa7fa1f5976c`

Stop cause: `pip install -e .\quantlib\qlib` failed with exit code 1 because Microsoft Visual C++ 14.0 or greater is required to compile `qlib.data._libs.rolling`.

Logs:

- `logs/01-build-deps.clean.txt`
- `logs/02-qlib-install.clean.txt`
- `logs/pip-freeze.txt`

Dataset download and official LightGBM `qrun` were not started.
