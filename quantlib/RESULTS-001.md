# QLAB-001 / RESULTS-001 — official Qlib LightGBM reproduction

**Classification: BLOCKED — OWNER DECISION REQUIRED**

The official LightGBM workflow completed with `qrun` exit code 0. Review repair round 1 leaves B2 blocked because dataset usage rights are not demonstrated.

GitHub issue: [#188](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/188)  
Draft PR: [#189](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/189)  
Canonical task ID: `QLAB-001`  
Original run date: 2026-12-27  
Review repair date: 2026-12-27  
Worktree: `C:\Users\Gebruiker\quantmetrics-suite-quantlib-001`  
Branch: `research/quantlib-001-qlib-poc`  
Base: `origin/main` @ `90d83804b8bb488134694a5e8449cc5205cb75a9`  
Reviewed head before this repair: `936722bd7b092bd83a481b8be08915757beb1917`

This sprint only tests isolated Qlib setup. It is not an XAUUSD result and not an edge claim.

## Review repair status

| Finding | Status |
|---|---|
| B1 Reproducibility | Documented in this repair. Portable `provider_uri` is now `../../data/cn_data`. |
| B2 Dataset license | **BLOCKED — OWNER DECISION REQUIRED**. See [`experiments/QLAB-001/LICENSE-DATA.md`](experiments/QLAB-001/LICENSE-DATA.md). |
| B3 Evidence | Post-run verification log added. Original zip was still present and was re-hashed. |

No independent clean-environment reproduction has taken place.

## Outcome of the original run

One official Qlib LightGBM Alpha158 workflow completed with `qrun` exit code **0**. Training, signal analysis, and portfolio backtest artifacts were written under the isolated experiment directory.

The first install attempt was **BLOCKED** because the Microsoft C++ compiler was missing. After owner approval, the existing Visual Studio Build Tools 2026 installation was extended with the MSVC compiler and Windows SDK. The pinned Qlib v0.9.8 source install then succeeded.

The original successful `qrun` used the machine-bound absolute dataset path:

```text
C:/Users/Gebruiker/quantmetrics-suite-quantlib-001/quantlib/data/cn_data
```

This repair changes the committed config to the portable relative path `../../data/cn_data`. The original run was not repeated.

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

Historical freeze files:

- `quantlib/experiments/QLAB-001/logs/pip-freeze.txt` — after build dependencies, before Qlib
- `quantlib/experiments/QLAB-001/logs/pip-freeze-after-qlib.txt` — after the successful Qlib install

The editable freeze line is machine-bound:

```text
-e git+https://github.com/microsoft/qlib.git@54355232463878d2eebb91fe0ee5fa7fa1f5976c#egg=pyqlib&subdirectory=..\..\..\..\..\..\quantmetrics-suite-quantlib-001\quantlib\qlib
```

That line records this machine's install path. It is historical evidence. It cannot be used as a portable lockfile. Reinstall from the pinned submodule with `pip install -e .\quantlib\qlib`.

## Full installation recipe

Documented working directory for `qrun`: `quantlib/experiments/QLAB-001`.  
Other commands below are from the repository root unless noted.

This recipe records what was done on 2026-12-27. It is not a claim that a second machine has already reproduced the run.

1. Check out the task branch and initialize the pinned submodule:

```powershell
git submodule update --init -- quantlib/qlib
git -C quantlib/qlib rev-parse HEAD
```

Expected HEAD: `54355232463878d2eebb91fe0ee5fa7fa1f5976c`.

2. Create an isolated Python 3.12 virtual environment. The recorded venv command was:

```powershell
C:\Users\Gebruiker\AppData\Local\Programs\Python\Python312\python.exe -m venv C:\Users\Gebruiker\quantmetrics-suite-quantlib-001\quantlib\.venv
```

A portable equivalent is:

```powershell
py -3.12 -m venv quantlib\.venv
```

3. Install build dependencies into that venv:

```powershell
quantlib\.venv\Scripts\python.exe -m pip install "numpy>=1.24.0" cython setuptools setuptools-scm wheel
```

Evidence: `logs/01-build-deps.clean.txt`.

4. Enter the MSVC x64 environment. On this machine:

```powershell
cmd /k "C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\Common7\Tools\VsDevCmd.bat -arch=amd64"
```

Verify the compiler:

```powershell
cl
```

Evidence: `logs/04-cl-verify.txt`. Expected compiler on the original machine: `Microsoft (R) C/C++ Optimizing Compiler Version 19.50.35729 for x64`.

5. Install the pinned Qlib source tree from the activated compiler environment:

```powershell
quantlib\.venv\Scripts\python.exe -m pip install -e .\quantlib\qlib
quantlib\.venv\Scripts\python.exe -m pip check
quantlib\.venv\Scripts\python.exe -c "import qlib; print(qlib.__version__); print(qlib.__file__)"
```

The first install attempt failed with exit 1 because MSVC was missing. That failed attempt is `logs/02-qlib-install.clean.txt`. The later successful install is `logs/05-qlib-install.txt`.

6. Download the official CN dataset into the isolated data directory. Do this only with owner approval and only after usage rights are resolved:

```powershell
quantlib\.venv\Scripts\python.exe quantlib\qlib\scripts\get_data.py qlib_data --target_dir quantlib\data\cn_data --region cn
```

The original download used the absolute target dir `C:\Users\Gebruiker\quantmetrics-suite-quantlib-001\quantlib\data\cn_data`. Evidence: `logs/06-dataset-download.txt`.

7. Run the official LightGBM workflow from the documented working directory:

```powershell
cd quantlib\experiments\QLAB-001
..\..\.venv\Scripts\qrun.exe workflow_config_lightgbm_Alpha158.yaml --experiment_name QLAB-001 --uri_folder mlruns
```

Qlib resolves a local `provider_uri` with `Path(uri).expanduser().resolve()`, so the relative path is interpreted from the process working directory.

## Path resolution check on 2026-12-27

From `quantlib/experiments/QLAB-001`:

| Input | Result |
|---|---|
| `provider_uri` | `../../data/cn_data` |
| Resolved path | `C:\Users\Gebruiker\quantmetrics-suite-quantlib-001\quantlib\data\cn_data` |
| `calendars/day.txt` | present |

`git diff --no-index` against `quantlib/qlib/examples/benchmarks/LightGBM/workflow_config_lightgbm_Alpha158.yaml` showed only `provider_uri` differs. Official value: `~/.qlib/qlib_data/cn_data`. Local value: `../../data/cn_data`.

This path check did not rerun training.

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

### Owner confirmation requested

The MSVC/SDK install described above was executed on 2026-12-27 after owner approval in the Sprint 1 resume instruction. This repair asks the owner to confirm that the previously executed MSVC x64/x86 and Windows SDK install is accepted as the recorded system change.

**Owner confirmation status on 2026-12-27: requested, not yet received.**

## Dataset

Official procedure, original absolute target:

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

The upstream object named `latest` can change. GetData first looks for a versioned zip and falls back to `*_latest.zip` when the versioned file is absent. A later download of `qlib_data_cn_1d_latest.zip` can therefore differ from the zip hashed above. The preserved original zip remains the historical artifact for this run.

Qlib's Yahoo collector README states that official benchmarks use dataset `v1`, and that `v1` and `v2` can differ. This sprint used the current GetData default, which resolved to the `v2` `latest` zip.

License and usage-rights findings: [`experiments/QLAB-001/LICENSE-DATA.md`](experiments/QLAB-001/LICENSE-DATA.md). B2 is **BLOCKED — OWNER DECISION REQUIRED**.

## Experiment

Official config: `quantlib/qlib/examples/benchmarks/LightGBM/workflow_config_lightgbm_Alpha158.yaml`

The only intended research-parameter isolation change is `provider_uri`. After this repair the local copy uses:

```text
provider_uri: "../../data/cn_data"
```

Local copy:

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
| Dataset path used by that run | absolute path `C:/Users/Gebruiker/quantmetrics-suite-quantlib-001/quantlib/data/cn_data` |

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

The official workflow ran to completion. These figures are not a tradable-edge claim.

## Comparison with the official Qlib benchmark

Source: `quantlib/qlib/examples/benchmarks/README.md` at pin `54355232463878d2eebb91fe0ee5fa7fa1f5976c`. The published CSI300 Alpha158 table reports the mean and standard deviation of 20 runs.

Official LightGBM Alpha158 CSI300 row:

| Metric | Official 20-run mean |
|---|---|
| IC | 0.0448 |
| ICIR | 0.3660 |
| Rank IC | 0.0469 |
| Rank ICIR | 0.3877 |
| Annualized Return | 0.0901 |
| Information Ratio | 1.0164 |
| Max Drawdown | -0.1038 |

This sprint's single run:

| Metric | This run |
|---|---|
| IC | 0.04680587323833807 |
| ICIR | 0.3815683918932705 |
| Rank IC | 0.049049290457489736 |
| Rank ICIR | 0.406748756941287 |
| excess return with cost, annualized_return | 0.080654 |
| excess return with cost, information_ratio | 0.914486 |
| excess return with cost, max_drawdown | -0.086083 |

The workflow was executed. The published benchmark numbers were not exactly reproduced. Differences that remain documented, not resolved, include: one run versus a 20-run mean; Windows versus the environment used for the published table; GetData default `v2` `latest` data versus the collector note that benchmarks use `v1`; and the three backtest warnings below.

## Commands and exit codes

| Step | Exit |
|---|---|
| VS modify attempt 1 (`--wait`) | 87 |
| VS modify attempt 2 | 0 |
| `cl` verification | 0 |
| first `pip install -e .\quantlib\qlib` | 1 |
| later `pip install -e .\quantlib\qlib` | 0 |
| `pip check` | 0 |
| `import qlib` | 0 |
| dataset download | 0 |
| official LightGBM `qrun` | 0 |
| post-run verification on 2026-12-27 | 0 |

## Disk usage

| Path | Size |
|---|---|
| `quantlib/.venv` | 957.28 MB |
| `quantlib/data` | 458.77 MB |
| `quantlib/qlib` | 11.36 MB |
| experiment `mlruns` | 16.56 MB |
| C: free after qrun | 45.37 GB |

## Warnings recorded, run still completed

Backtest warnings from `logs/07-qrun.clean.txt`:

1. `$close field data contains nan.`
2. `factor.day.bin file not exists or factor contains nan. Order using adjusted_price.`
3. `trade unit 100 is not supported in adjusted_price mode.`

Other recorded warnings:

- Optional CatBoost, XGBoost, and PyTorch models were skipped because those packages are not installed. The official LightGBM config does not require them.
- Qlib logged that `<PRED>` looked like a placeholder during one fill step. Signal record `pred.pkl` was still saved, and the backtest completed.
- Gym emitted a NumPy 2 compatibility warning. The LightGBM workflow does not use Gym.
- Backtest logged `Mean of empty slice` runtime warnings and a calendar-load warning near the dataset end. `qrun` still finished with exit 0 and wrote portfolio artifacts.
- `common_infra` was not set for `SimulatorExecutor`.
- MLflow warned that the filesystem `mlruns` backend is deprecated.

## Post-run verification

Log: `quantlib/experiments/QLAB-001/logs/08-postrun-verification.txt`  
Execution date: **2026-12-27**

The original zip was still present. SHA256 and size matched the values recorded after the original download. No replacement zip was downloaded.

## Artifacts

Local, untracked:

- `quantlib/experiments/QLAB-001/mlruns/965082049735920965/9b286b151f2741bda30da02ca4e71961/artifacts/pred.pkl`
- `.../artifacts/sig_analysis/ic.pkl`
- `.../artifacts/portfolio_analysis/port_analysis_1day.pkl`
- `.../artifacts/portfolio_analysis/report_normal_1day.pkl`
- `quantlib/data/cn_data/20261227111422_qlib_data_cn_1d_latest.zip`

Committed evidence is under `quantlib/experiments/QLAB-001/` and this file.

## Limitations

- CSI300 cross-sectional example, not XAUUSD.
- Sample data from Yahoo Finance via the official Qlib downloader. Usage rights are not demonstrated. B2 is blocked.
- Backtest uses `deal_price: close`, not executable bid/ask.
- Windows is not Qlib's recommended platform.
- Results can differ across library builds and data snapshots.
- The original successful run used an absolute dataset path.
- No independent clean-environment reproduction has taken place.
- Independent review of the final SHA is still required before merge discussion.

## Out of scope, not done

XAUUSD adapter, RD-Agent, TRA, paid APIs, live/demo trading, changes to existing QuantMetrics modules, root requirements, CI, or the Qlib gitlink. No new training, dataset download, or dependency install was performed in review repair round 1.
