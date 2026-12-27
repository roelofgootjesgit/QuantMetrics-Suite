# QLAB-001 / RESULTS-001 — official Qlib LightGBM reproduction

**Classification: PASS**

GitHub issue: [#188](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/188)  
Draft PR: [#189](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/189)  
Canonical task ID: `QLAB-001`  
Date: 2026-12-27  
Worktree: `C:\Users\Gebruiker\quantmetrics-suite-quantlib-001`  
Branch: `research/quantlib-001-qlib-poc`  
Base: `origin/main` @ `90d83804b8bb488134694a5e8449cc5205cb75a9`

This sprint only tests isolated Qlib setup. It is not an XAUUSD result and not an edge claim.

## Outcome

One official Qlib LightGBM Alpha158 workflow completed with `qrun` exit code **0**. Training, signal analysis, and portfolio backtest artifacts were written under the isolated experiment directory.

The first attempt was **BLOCKED** because the Microsoft C++ compiler was missing. After owner approval, the existing Visual Studio Build Tools 2026 installation was extended with the MSVC compiler and Windows SDK. The pinned Qlib v0.9.8 source install then succeeded.

## Environment

| Item | Value |
|---|---|
| OS | Windows 10.0.19045 |
| Isolated interpreter | `quantlib\.venv\Scripts\python.exe` |
| Python | 3.12.0 |
| Qlib | 0.9.8 from submodule `quantlib/qlib` |
| Submodule HEAD | `54355232463878d2eebb91fe0ee5fa7fa1f5976c` (`v0.9.8`) |
| LightGBM | 4.7.0 |
| pandas | 2.3.3 |
| numpy | 2.5.5 |
| mlflow | 3.12.2 |
| Compiler | MSVC 19.50.35729, toolset `14.50.35717` |
| Windows SDK | 10.0.26100.0 |
| `pip check` | exit 0; no broken requirements |
| `import qlib` | success; `qlib.__version__ == 0.9.8` |

Full freeze: `quantlib/experiments/QLAB-001/logs/pip-freeze-after-qlib.txt`

## Compiler installation

Existing installation: Visual Studio Build Tools 2026, `C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools`. Before modification, `VC\Tools\MSVC` and the Windows SDK were absent.

Disk gate before compiler install: **14.11 GB** free. Estimated peak use 8 GB, required remaining 4 GB. Gate result: proceed.

First modify attempt failed with exit **87** because `setup.exe` does not accept `--wait`. Nothing was installed.

Successful modify, exit **0**:

```text
setup.exe modify
  --installPath "C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools"
  --add Microsoft.VisualStudio.Component.VC.Tools.x86.x64
  --add Microsoft.VisualStudio.Component.Windows11SDK.26100
  --add Microsoft.VisualStudio.Component.Windows10SDK
  --add Microsoft.VisualStudio.ComponentGroup.NativeDesktop.Core
  --add Microsoft.VisualStudio.Component.VC.CoreBuildTools
  --passive --norestart
```

No Visual Studio IDE and no extra recommended workload components such as CMake, vcpkg, or ATL/MFC were requested.

Compiler verification after `VsDevCmd.bat -arch=amd64`:

```text
C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Tools\MSVC\14.50.35717\bin\Hostx64\x64\cl.exe
Microsoft (R) C/C++ Optimizing Compiler Version 19.50.35729 for x64
```

Free space after compiler install: **8.56 GB**. Later free-space readings rose to about 50 GB; that change was observed, not caused by this sprint.

## Qlib install

Command, after activating the VS compiler environment:

```powershell
quantlib\.venv\Scripts\python.exe -m pip install -e .\quantlib\qlib
```

Exit code **0**. Editable install points at the pinned submodule. PyPI `pyqlib` 0.9.7 was not used.

## Dataset

Official procedure:

```powershell
quantlib\.venv\Scripts\python.exe quantlib\qlib\scripts\get_data.py qlib_data --target_dir C:\Users\Gebruiker\quantmetrics-suite-quantlib-001\quantlib\data\cn_data --region cn
```

| Item | Value |
|---|---|
| Exit code | 0 |
| Isolated path | `quantlib/data/cn_data` |
| Downloaded file | `20261227111422_qlib_data_cn_1d_latest.zip` |
| Source resolved by Qlib | `qlib_data_cn_1d_latest.zip` from the official GetData endpoint |
| Documented URL | `https://github.com/SunsetWolf/qlib_dataset/releases/download/v2/qlib_data_cn_1d_latest.zip` |
| Size | 196,549,189 bytes |
| SHA256 | `8A323FEC32E1BD0C1662C1FC753AD033F190523E450936E63C9509796EA32E41` |
| Extracted size | 458.77 MB including zip |
| Calendar | 1999-11-10 to 2020-09-25 |
| Feature instruments | 3875 |
| Provenance | Qlib warning: example data collected from Yahoo Finance; quality is not guaranteed |

The dataset is local and untracked.

## Experiment

Official config: `quantlib/qlib/examples/benchmarks/LightGBM/workflow_config_lightgbm_Alpha158.yaml`

The only change, required to isolate data inside QuantLab, is `provider_uri`. All research parameters remain official. Local copy:

`quantlib/experiments/QLAB-001/workflow_config_lightgbm_Alpha158.yaml`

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

Command, run from `quantlib/experiments/QLAB-001` so `mlruns` stays isolated:

```powershell
quantlib\.venv\Scripts\qrun.exe workflow_config_lightgbm_Alpha158.yaml --experiment_name QLAB-001 --uri_folder mlruns
```

| Item | Value |
|---|---|
| Exit code | **0** |
| Elapsed | 630.4 s |
| Experiment ID | `965082049735920965` |
| Recorder ID | `9b286b151f2741bda30da02ca4e71961` |
| LightGBM early stopping | best iteration 18; train l2 0.982182; valid l2 0.993497 |

## Results

Signal analysis:

| Metric | Value |
|---|---|
| IC | 0.04680587323833807 |
| ICIR | 0.3815683918932705 |
| Rank IC | 0.049049290457489736 |
| Rank ICIR | 0.406748756941287 |

Portfolio analysis, 1-day:

| Series | mean | std | annualized_return | information_ratio | max_drawdown |
|---|---|---|---|---|---|
| benchmark return | 0.000477 | 0.012295 | 0.113561 | 0.598699 | -0.370479 |
| excess return without cost | 0.000530 | 0.005718 | 0.126029 | 1.428574 | -0.072310 |
| excess return with cost | 0.000339 | 0.005717 | 0.080654 | 0.914486 | -0.086083 |

Indicators: `ffr=1.0`, `pa=0.0`, `pos=0.0`.

These figures reproduce the official CSI300 example on the official sample dataset. They are not a tradable-edge claim.

## Commands and exit codes

| Step | Exit |
|---|---|
| VS modify attempt 1 (`--wait`) | 87 |
| VS modify attempt 2 | 0 |
| `cl` verification | 0 |
| `pip install -e .\quantlib\qlib` | 0 |
| `pip check` | 0 |
| `import qlib` | 0 |
| dataset download | 0 |
| official LightGBM `qrun` | 0 |

## Disk usage

| Path | Size |
|---|---|
| `quantlib/.venv` | 957.28 MB |
| `quantlib/data` | 458.77 MB |
| `quantlib/qlib` | 11.36 MB |
| experiment `mlruns` | 16.56 MB |
| C: free after qrun | 45.37 GB |

## Warnings recorded, run still completed

- Optional CatBoost, XGBoost, and PyTorch models were skipped because those packages are not installed. The official LightGBM config does not require them.
- Qlib logged that `<PRED>` looked like a placeholder during one fill step. Signal record `pred.pkl` was still saved, and the backtest completed.
- Gym emitted a NumPy 2 compatibility warning. The LightGBM workflow does not use Gym.
- Backtest logged `Mean of empty slice` runtime warnings and a calendar-load warning near the dataset end. `qrun` still finished with exit 0 and wrote portfolio artifacts.
- MLflow warned that the filesystem `mlruns` backend is deprecated.

## Artifacts

Local, untracked:

- `quantlib/experiments/QLAB-001/mlruns/965082049735920965/9b286b151f2741bda30da02ca4e71961/artifacts/pred.pkl`
- `.../artifacts/sig_analysis/ic.pkl`
- `.../artifacts/portfolio_analysis/port_analysis_1day.pkl`
- `.../artifacts/portfolio_analysis/report_normal_1day.pkl`

Committed evidence is under `quantlib/experiments/QLAB-001/` and this file.

## Limitations

- CSI300 cross-sectional example, not XAUUSD.
- Sample data from Yahoo Finance via the official Qlib downloader.
- Backtest uses `deal_price: close`, not executable bid/ask.
- Windows is not Qlib's recommended platform.
- Results can differ across library builds and data snapshots.
- Independent review of the final SHA is still required before merge discussion.

## Out of scope, not done

XAUUSD adapter, RD-Agent, TRA, paid APIs, live/demo trading, changes to existing QuantMetrics modules, root requirements, CI, or the Qlib gitlink.
