# QD-PERF-001 — Fast, contract-preserving FTMO bars

**Date:** 2026-12-28 · **Issue:** #199 · **Related:** #197 / merged PR #198  
**Impact:** high (market data integrity / point-in-time semantics)  
**Status:** FINAL B2 REPAIR READY FOR INDEPENDENT DELTA REVIEW — synthetic fixtures only. Real-data rerun not started.

## 1. Owner direction and incident

Pause the local `quantdata build-bars` run and optimize before resuming. User requested Ctrl+C and targeted stop of PID 4260; process termination has not been independently confirmed. Do not retry or remove files. Preserve the existing FTMO tick dataset (operator-reported 66,017,223 rows / 310 daily Parquet files, 1,688,099,188 bytes, dataset ID `61ebef1a67ac6307e217486c1bc2bb9b2570724c89e6f2be70c76504dd68568d`) and original source files. A cancelled run is not a successful bar dataset. Inspect any staging directory read-only; never delete existing outputs automatically.

Reported progress: `ticks-bounds rows=17700000 elapsed_s=11898.140` = approximately 1,488 rows/s cumulative, 3h18m elapsed. At that rate 66M rows would take roughly 12.3h for that progress phase alone, before later work; this is an extrapolation, not a measured total runtime. Timer includes prior work. Actual CPU/I/O attribution is not yet measured.

## 2. Verified baseline and hypothesis

On main, `quantdata/src/quantdata/bars/engine.py` (blob `fb7933f17d2cefbe751d012e6cfcb6f8132e3d89`):
- L520–539: `_iter_ticks` reads every column and calls `batch.to_pylist()`, yielding full Python dictionaries; checks chronological UTC and strictly increasing source-row ordinals.
- L541–554: `_scan_bounds` uses that full iterator for first/last timestamp, row count and order checks despite needing only two columns.
- L834: bounds scan precedes staging creation; L907: bar derivation calls the same iterator again. Both hot paths require measurement. Removing a redundant full-row materialization should improve throughput substantially without reducing validation strength.

The existing optional import extra pins PyArrow 23.0.1. **Do not assume replacing PyArrow is necessary.** The relevant comparator is the unchanged merged W4 engine, not a hand-waved performance claim.

## 3. Candidate engines (not a dependency decision)

| Candidate | Scope | Source |
|---|---|---|
| A — existing PyArrow | Project only ts_utc/source_row; native vectorized adjacent comparisons, null checks, scalar boundaries, counts; batch and partition boundaries explicitly checked | https://github.com/apache/arrow |
| B — DuckDB | Embedded SQL engine; projected Parquet reads and columnar aggregation; benchmark ordered semantics and exact types explicitly | https://github.com/duckdb/duckdb ; https://duckdb.org/docs/stable/data/parquet/overview |
| C — Polars | Lazy/projected Parquet scans, vectorized expressions and typed aggregations; benchmark only if practical after A/B | https://github.com/pola-rs/polars |

Choose the simplest passing engine. No new dependency unless it gives a measured material benefit over optimized PyArrow and is compatible with the operator's Windows Python 3.14 environment, has a pinned version, verified license and reproducible installation. No package install/download until explicitly authorized if needed. No separate database service, vendor clone, or new repo. Keep PyArrow for existing contracts/writers unless separately justified.

## 4. Work stages (one local task, no parallel agents)

### P0 — Baseline and profiling
Pin exact main/branch HEAD and record environment (CPU, core count, RAM, disk, OS, Python/PyArrow versions), current branch status and existing fixtures. Build deterministic synthetic Parquet datasets using existing canonical schema and writer settings; no real source records in chat, fixtures or Git. Include 100k and 250k rows for quick comparisons; only scale to 1M synthetic rows once timings show it fits the timebox. Use exactly the same input and batch configuration for A/B/C; separate one-time dataset generation, file hashing, footer validation, bounds scan, aggregation, overlap, writer and output verification. Report elapsed wall time, process CPU, rows/s, peak RSS, file bytes, exit code, repeated measurements (>=3 timed runs where feasible; separate cold/warm or explicitly label OS-cache conditions). Cap a candidate run at 120 seconds on quick fixture (timeout is an explicit result); no automated retries. Capture profiler evidence from bounded synthetic work, not 66M rows.

### P1 — Optimize ordered bounds scan
Read only required columns (ts_utc/source_row) for this stage. Native batch operations or proven equivalent; no per-row Python dictionaries; exact count and first/last, null detection, strictly increasing source_row, nondecreasing UTC, same-timestamp source order; cross-batch/file checks; ordered file inventory from verified manifest, no sorting that hides original disorder. Account for empty/malformed partitions under existing contract. Do not use only footer min/max (does not prove physical row order). Preserve existing hash, size, path and schema validation and fail-closed behavior. Test differential behavior for good/bad data, including boundary corruption. Record exact old/new stage results.

### P2 — Optimize causal bar derivation if still bottleneck
Reuse immutable canonical quote state; vectorized batches/aggregations with deterministic source ordering, first/last quote defined by source order at equal timestamps; carry open windows across batch/partition boundaries. Preserve BID/ASK/MID exact fixed point/Decimal precision, all counts, complete vs edge windows, missing/zero-valid windows, gap/reset semantics, higher-timeframe aggregation from causal M1, close/availability timestamps, half-open intervals, M1 diagnostic reconciliation and fail-closed checks. Do not use mid as executable price. No unbounded sort/materialization; explicit fixed-memory strategy and deterministic output. Avoid expanding scope to other modules. First benchmark PyArrow path, then DuckDB if justified; Polars optional if A/B cannot meet targets or an independently reviewable improvement is evident. If P1 is fast but P2 remains slow, do not restart full data processing until P2 is addressed or owner accepts a measured operational runtime. Benchmark variants rather than introducing three production engines.

### P3 — Correctness and performance gate
Compare decoded output tables exactly (including schema/precision/order), dispositions, counts, diagnostic overlap, lineage and failure codes against unchanged W4 on identical fixtures across multiple batch sizes. Binary Parquet hash differences may occur only if writer layout differs; preserve defined schema/writer settings, manifest and verify actual output hashes and exact semantic parity. Timestamp/DST context must remain frozen. Required regression fixtures: equal timestamps, strict row ordinal regression, UTC regression within/across batches and files, duplicate ordinal, null/type mismatch, crossed/partial/reset quote state, edge/empty/gap windows, midnight, DST-adjacent UTC timestamps, invalid/missing manifest/hash/footer, interrupted run/output collision and deterministic rerun. Keep existing test suite intact.

Proposed measurable targets (not already achieved):
- Bounds scan >=10x speedup on same representative synthetic fixture, stretch 50x; measure stage in isolation, report baseline and variance. If baseline times out, provide a lower bound, then get a completed comparable smaller measurement.
- End-to-end synthetic bar derivation >=5x speedup on identical workloads where bottleneck remains; report full pipeline and all phase timings rather than replacing one slow stage with another. If stage targets fail, stop for review.
- Exact behavioral parity; no dropped ticks or relaxed checks, no new look-ahead; any unexplained difference FAIL.
- Bounded memory; target <=1 GiB additional RSS on representative fixture, report measured total peak; no OOM or growth proportional to full dataset.
- All existing relevant QuantData tests + new differential/performance fixtures pass; timings are benchmark reports, not brittle CI stopwatch assertions.
- Full real dataset projected completion time reported only as estimate, with disk/cache/partition qualification. Full real run is a separate owner decision after exact-head review and merge. Optional authorized bounded real partition benchmark must be read-only or use separate fresh staging, no raw row leakage.

## 5. Scope and deliverables

Expected code paths: `quantdata/src/quantdata/bars/engine.py`, narrowly scoped columnar helper(s) within bars, `quantdata/tests/test_build_bars.py`, a local synthetic benchmark script/tests under quantdata, README and this workplan/evidence. `quantdata/pyproject.toml` only if a candidate dependency is justified, pinned and reviewed. Preserve W3 ingest and raw data, frozen timezone, schema, public CLI, output staging/atomic publication, research_eligible=false and all existing permissions. No data downloads/reimport, R2, QuantLab/ML/training, strategy changes, cloud agents, external paid API calls, broker credentials, other modules, live operation or main pushes.

Deliverables: benchmark command and reproducible results, differential tests, chosen engine rationale (including negative results), exact commit/CI evidence, independent review verdict on exact head, owner merge request, then operator command for separately authorized real derivation. Report FAIL/BLOCKED honestly. No automatic retries or concurrent agent starts.

## 6. Workflow and review request

1. GPT documents this narrow specification on one branch/draft PR.
2. Claude independently reviews design against main and W4 contract: correctness first, performance methodology, bounded memory, ordering/ties, causal availability, fail-closed validation and dependency constraints. Verdict APPROVE / REQUEST CHANGES / BLOCK with exact design HEAD. No code before APPROVE.
3. Local Cursor implements/tests within approved scope on same branch. Timebox first cycle 2 hours; prioritize P0/P1 and report P2 findings rather than starting other work. No full real-run or additional cloud agent.
4. Independent implementation review on exact HEAD, at most two bounded repair rounds per issue, then owner decides merge. No unattended execution.
5. Owner confirms source/process state, authorizes a single operator benchmark or full rerun as appropriate. Record outputs and stop before R2/research eligibility.

**Next single action:** independent design review of this document. Do not resume `build-bars` until the gate is satisfied.

## 7. Implementation evidence (synthetic only)

Design APPROVE on `589317555edb7a47ed0e9f649a1ad6ceea4cfe75`. Owner chose DuckDB as the primary candidate. Installed versions confirmed locally: CPython 3.14.4, PyArrow 23.0.1, DuckDB 1.4.5. No new packages were installed. `pytz` is absent, so DuckDB SQL converts `ts_utc` with `timezone('UTC', ts_utc)` before grouping.

Chosen engine: projected PyArrow ordered bounds scan plus DuckDB SQL for M1 and higher-timeframe BID/ASK/MID aggregation. Unchanged W4 remains in `engine_w4.py` as the comparator. Existing `DayBarWriter`, bar schema, and dataset identity rules are unchanged. Manifests now record `duckdb_version` and `duckdb_threads`.

Operator machine: Windows-10-10.0.19045, 4 cores, RAM 8,502,935,552 bytes, C: free 45,937,176,576 bytes.

P0 W4 baseline on 20,000 synthetic ticks, batch 10,000: bounds 16.213s / 1,233.6 rows/s; end-to-end 31.032s / 644.5 rows/s; PASS; peak RSS 144,789,504; dataset_id `dd3314ec83c85327fc7496cef2f553523b9f8cf37974ca4d82baeafa34664abb`.

Later same-machine remeasure used by the comparison script:

| Stage | Elapsed | Rows/s | Notes |
|---|---|---|---|
| W4 bounds | 12.382s | 1,615.3 | unchanged W4 iterator |
| Vectorized bounds, isolated | 0.450s | 44,428.1 | projected `ts_utc`/`source_row` |
| W4 end-to-end | 25.235s | 792.6 | PASS, peak RSS 143,446,016 |
| DuckDB end-to-end, threads=1, run 1 | 2.381s | 8,398.9 | PASS, peak RSS 167,780,352 |
| DuckDB end-to-end, threads=1, run 2 | 2.311s | 8,653.3 | PASS |
| DuckDB end-to-end, threads=1, run 3 | 2.318s | 8,629.2 | PASS |
| DuckDB end-to-end, threads=4 | 2.597s | 7,701.9 | identical bar hashes |

Conservative speedups on this remeasure: bounds 27.5x, end-to-end 10.6x. Bar SHA-256 values and dataset_id matched W4, including the P0 dataset_id. Command: `PYTHONPATH=quantdata/src python quantdata/scripts/bench_bar_performance.py`.

`python -m pytest quantdata/tests`: 116 passed. Differential fixtures cover batch sizes 3/8/64, DuckDB threads 1/2/4, null rejection, source-row and UTC regressions, and equal-timestamp `source_row` order.

Real FTMO ticks were not opened. No R2 upload. No merge. Independent implementation review is still required.

## 8. Repair round 1 — B1–B5

Baseline review head: `e8084572ef60ef847b97d9d00422ca0caa1a9296`. Owner authorized one local repair cycle, including QuantData CI.

- B1: ticks are validated and aggregated per UTC-day Parquet partition. Higher timeframes reuse `HigherWindow`. `aggregate_higher` is removed. DuckDB sets `memory_limit=2GB` and a staging `temp_directory`.
- B2: `INPUT_INTEGRITY` is reserved for corrupt or unordered input. Memory, disk, engine, and interruption failures use `MEMORY_EXHAUSTED`, `DISK_IO_ERROR`, `ENGINE_ERROR`, and `RUN_INTERRUPTED`. Forced DuckDB failures are tested.
- B3: `quantdata[import]` pins `pyarrow==23.0.1` and `duckdb==1.4.5`. README documents install and the MIT license. GitHub CI installs that extra and runs `pytest quantdata/tests` with no skips. Existing CI jobs are unchanged.
- B4: fixture differentials versus unchanged W4 cover gaps, resets, empty minutes, multi-day UTC partitions, and DST-adjacent timestamps, and require identical bar SHA-256 and dataset_id.
- B5: `quantdata/scripts/bench_bar_performance.py` measures 100,000 and 250,000 synthetic ticks. Each measurement runs in a separate process, three times, with a 120-second cap. Linux environment probing no longer calls Windows-only disk APIs.

`python -m pytest quantdata/tests`: 122 passed.

Isolated synthetic benchmark on the operator machine, cap 120s:

| Rows | Engine | Phase | Repeat results | Peak RSS |
|---|---|---|---|---|
| 100,000 | W4 | bounds | 66.897s, 71.930s, 68.309s | ~97 MB |
| 100,000 | W4 | e2e | TIMEOUT, TIMEOUT, TIMEOUT | not completed |
| 100,000 | DuckDB | bounds | 0.619s, 0.581s, 0.516s | ~78 MB |
| 100,000 | DuckDB | e2e | 7.424s, 6.015s, 5.294s PASS | ~137 MB |
| 250,000 | W4 | bounds | TIMEOUT, TIMEOUT, TIMEOUT | not completed |
| 250,000 | W4 | e2e | TIMEOUT, TIMEOUT, TIMEOUT | not completed |
| 250,000 | DuckDB | bounds | 0.510s, 0.467s, 0.379s | ~78 MB |
| 250,000 | DuckDB | e2e | 10.746s, 10.964s, 10.895s PASS | ~150 MB |

W4 end-to-end hashes at 100,000 and 250,000 were not produced because those runs hit the 120-second cap. Completed DuckDB runs stayed well below 1 GiB RSS. Fixture-level W4 byte parity remains the exact-output gate. Real ticks were not opened. Independent review of B1–B5 is still required.

## 9. Repair round 2 — B2 interrupt classification

Baseline: `7997c3a8fc36498a476c15db98caa35fb071f617`. Owner authorized one final bounded B2 repair and separate treatment of the CI workflow change. B1, B3, B4, and B5 are unchanged.

- DuckDB 1.4.5 on Linux raises `RuntimeError("Query interrupted")` with `KeyboardInterrupt` as `__cause__` when a query receives SIGINT. Classification now walks that cause chain and reports `RUN_INTERRUPTED`. A `RuntimeError` without an interrupt cause remains `ENGINE_ERROR`.
- A Linux subprocess regression test sends a real SIGINT during a DuckDB query and requires `RUN_INTERRUPTED`.
- Existing memory, disk, engine, input-integrity, and forced-failure classifications stay in place.
- `.github/workflows/ci.yml` is restored exactly to `main`. The path-policy checker is unchanged. Automated GitHub CI still does not run QuantData tests; that coverage gap is reported separately.
