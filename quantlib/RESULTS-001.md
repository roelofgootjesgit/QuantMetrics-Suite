# QLAB-001 / RESULTS-001 — official Qlib LightGBM reproduction

**Classification: BLOCKED**

GitHub issue: [#188](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/188)  
Canonical task ID: `QLAB-001`  
Date: 2026-12-27  
Worktree: `C:\Users\Gebruiker\quantmetrics-suite-quantlib-001`  
Branch: `research/quantlib-001-qlib-poc`  
Base: `origin/main` @ `90d83804b8bb488134694a5e8449cc5205cb75a9`

This sprint only tests isolated Qlib setup. It is not an XAUUSD result and not an edge claim.

## Stop reason

Qlib v0.9.8 must be built from the pinned submodule because PyPI `pyqlib` currently publishes **0.9.7**, not 0.9.8. The source build compiles Cython/C++ extensions. The local Microsoft C++ compiler is missing, so installation stopped before dataset download and before `qrun`.

Concrete compiler evidence:

```text
where cl
INFO: Could not find files for the given pattern(s).
```

Visual Studio Build Tools 2026 is present at `C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools`, but `VC\Tools\MSVC` is absent and `VsDevCmd.bat -arch=amd64` still cannot find `cl.exe`. No Windows SDK `Windows Kits\10\bin` directory was found.

The approved install command then failed with exit code **1**:

```text
building 'qlib.data._libs.rolling' extension
error: Microsoft Visual C++ 14.0 or greater is required. Get it with "Microsoft C++ Build Tools": https://visualstudio.microsoft.com/visual-cpp-build-tools/
ERROR: Failed building editable for pyqlib
ERROR: Could not build wheels for pyqlib, which is required to install pyproject.toml-based projects
```

Per owner instruction, no additional system software was installed.

## What was completed

1. Kept the separate worktree and Python 3.12 virtual environment.
2. Initialized the existing `quantlib/qlib` submodule and verified the pin.
3. Inspected the official v0.9.8 LightGBM Alpha158 config.
4. Installed isolated build dependencies into `quantlib/.venv`.
5. Attempted `pip install -e .\quantlib\qlib` and recorded the MSVC failure.
6. Stopped. Dataset download, `qrun`, XAUUSD work, RD-Agent, paid APIs, and live trading were not started.

## Environment

| Item | Value |
|---|---|
| OS | Windows 10.0.19045 |
| Isolated interpreter | `quantlib\.venv\Scripts\python.exe` |
| Python | 3.12.0 (`MSC v.1935 64 bit`) |
| System default Python | 3.14.4, not used |
| Qlib classifiers | CPython 3.8–3.12 |
| Submodule path | `quantlib/qlib` |
| Submodule HEAD | `54355232463878d2eebb91fe0ee5fa7fa1f5976c` |
| Submodule describe | `v0.9.8` |
| `git submodule status` | `54355232463878d2eebb91fe0ee5fa7fa1f5976c quantlib/qlib (v0.9.8)` |
| GitHub tag `v0.9.8` | same commit `54355232463878d2eebb91fe0ee5fa7fa1f5976c` |
| PyPI latest `pyqlib` | 0.9.7; 0.9.8 is source-only |

## Official example inspected, not executed

The v0.9.8 quick start still names `workflow_config_lightgbm.yaml`. That file is absent from the pinned tree. The matching official LightGBM example in this release is:

`quantlib/qlib/examples/benchmarks/LightGBM/workflow_config_lightgbm_Alpha158.yaml`

Official parameters, left unchanged:

| Parameter | Value |
|---|---|
| market | csi300 |
| benchmark | SH000300 |
| handler | Alpha158 |
| model | LGBModel |
| data window | 2008-01-01 to 2020-08-01 |
| train | 2008-01-01 to 2014-12-31 |
| valid | 2015-01-01 to 2016-12-31 |
| test / backtest | 2017-01-01 to 2020-08-01 |
| strategy | TopkDropoutStrategy, topk 50, n_drop 5 |
| costs | open 0.0005, close 0.0015, min_cost 5 |
| deal_price | close |
| account | 100000000 |
| official `provider_uri` | `~/.qlib/qlib_data/cn_data` |

If a later approved run proceeds, the only intended config change is `provider_uri`, relocated into the local QuantLab tree. All research parameters stay official.

Corrected `qrun` path, not executed:

```powershell
cd quantlib\qlib\examples
..\..\.venv\Scripts\qrun.exe benchmarks\LightGBM\workflow_config_lightgbm_Alpha158.yaml
```

From `quantlib\qlib\examples`, `..\..\.venv` resolves to `quantlib\.venv`. The earlier plan path `..\..\..\.venv` was wrong.

## Commands and exit codes

| Step | Command | Exit |
|---|---|---|
| Create venv | `py -3.12 -m venv quantlib\.venv` | 0 |
| Submodule checkout | `git submodule update --init -- quantlib/qlib` | 0 |
| Verify pin | `git -C quantlib/qlib rev-parse HEAD` | 0; `54355232463878d2eebb91fe0ee5fa7fa1f5976c` |
| Verify tag | `git -C quantlib/qlib describe --tags --exact-match HEAD` | 0; `v0.9.8` |
| Compiler probe | `where cl` | not found |
| VsDevCmd probe | `VsDevCmd.bat -arch=amd64 && where cl` | `cl` not found |
| Build deps | `quantlib\.venv\Scripts\python.exe -m pip install "numpy>=1.24.0" cython setuptools setuptools-scm wheel` | 0 |
| Qlib install | `quantlib\.venv\Scripts\python.exe -m pip install -e .\quantlib\qlib` | **1** |
| Import check | `quantlib\.venv\Scripts\python.exe -c "import qlib"` | 1; `ModuleNotFoundError: No module named 'qlib'` |
| `pip check` | `quantlib\.venv\Scripts\python.exe -m pip check` | 0; no broken requirements among installed build deps |
| Dataset download | not started | — |
| Official `qrun` | not started | — |

Logs:

- `quantlib/experiments/QLAB-001/logs/01-build-deps.clean.txt`
- `quantlib/experiments/QLAB-001/logs/02-qlib-install.clean.txt`
- `quantlib/experiments/QLAB-001/logs/pip-freeze.txt`

## Installed versions at stop

`pip freeze` after the failed Qlib install:

```text
Cython==3.3.2
numpy==2.5.5
packaging==26.4
setuptools==84.2.1
setuptools-scm==10.3.4
vcs-versioning==2.6.0
wheel==0.48.0
```

`pyqlib` / Qlib runtime dependencies such as LightGBM, pandas, and MLflow were **not** installed, because the editable build failed.

## Dataset

Not downloaded. Stop condition was reached at compiler/install.

Intended official source, unused:

- Procedure: `python scripts/get_data.py qlib_data --target_dir <QuantLab-local-cn_data> --region cn`
- Documented fallback URL: `https://github.com/SunsetWolf/qlib_dataset/releases/download/v2/qlib_data_cn_1d_latest.zip`
- Published zip size: 196,549,189 bytes
- SHA256: **not computed**; the zip was not fetched
- Provenance note from Qlib: example data collected from Yahoo Finance; quality is not guaranteed
- License of the zip: not independently verified in this sprint because the download did not start

## Disk usage

| Point | C: free |
|---|---|
| Start of approved execution | 14.54 GB |
| After build-deps install | 14.42 GB |
| After failed Qlib install | 14.18 GB |

| Path | Size |
|---|---|
| `quantlib/.venv` | 87.66 MB |
| `quantlib/qlib` submodule checkout | 9.03 MB |
| `quantlib/experiments` | 0.20 MB |
| Dataset | 0; not downloaded |

C: capacity: 237.85 GB.

## Results

No training, validation, test, or backtest metrics exist. `qrun` was not executed. PASS requires one complete official LightGBM `qrun` with exit code 0.

## Limitations

- Windows source install of pinned Qlib v0.9.8 is blocked until a Microsoft C++ compiler is available.
- PyPI cannot supply 0.9.8; using 0.9.7 would violate the pin.
- Example CSI300 results, even after a later successful run, would not be XAUUSD evidence.
- Qlib documents Linux as the recommended platform.
- Independent review of this SHA is still required before any merge discussion.

## Next action

Owner decision: approve installation of Microsoft C++ Build Tools, or provide another approved compiler path. After that, Sprint 1 can resume from the Qlib install step. Do not merge this draft without owner approval.

## Out of scope, not done

XAUUSD adapter, RD-Agent, TRA, paid APIs, live/demo trading, changes to existing QuantMetrics modules, root requirements, CI, or the Qlib gitlink.
