# QuantData → QuantLab: FTMO tick ingestion and research workplan

**Status:** W1 FROZEN — targeted independent design review pending on the exact head SHA. No implementation, package install, actual data processing or merge authorized until that review returns APPROVE.
**Issue:** [#197](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/197) · **Draft PR:** [#198](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/198) · **Base:** `468bf05917221d014e61a3dbf8fdb4f254881b5c` · **Date:** 2026-12-27 · **Importance:** 3 (ingestion / point-in-time).
This is the single working plan for #197. Update the checklist and evidence in this file on the same task branch/PR. Root AGENTS.md, existing task contracts and safety rules take precedence. No separate orchestration project, parallel agent or governance sprint.

## 1. Objective and current state

Make the existing local FTMO MT5 XAUUSD export usable with a normal terminal command, independently of Cursor/LLMs. The import must be bounded in RAM, reproducible, traceable and loss-accounted. This is data preparation, not a trading hypothesis, model evaluation or claim of edge.

| Item | Status / evidence |
|---|---|
| FTMO tick export | Bounded header/sample only. Path `%USERPROFILE%\Downloads\XAUUSD_202512290105_202612242044.csv`. Size `2956710504` bytes. UTF-8, no BOM, tab delimiter, CRLF. Header fields, tab-separated: `<DATE>`, `<TIME>`, `<BID>`, `<ASK>`, `<LAST>`, `<VOLUME>`, `<FLAGS>`. First sample `2025.12.29 01:05:00.990`; last sample `2026.12.24 20:44:56.254`. Full row count, SHA-256, DST continuity and quote-state census remain W3. |
| FTMO M1 export | Bounded header/sample only. Path `%USERPROFILE%\Downloads\XAUUSD_M1_202609140846_202612242044.csv`. Size `6191068` bytes. Same encoding/delimiter. Header fields, tab-separated: `<DATE>`, `<TIME>`, `<OPEN>`, `<HIGH>`, `<LOW>`, `<CLOSE>`, `<TICKVOL>`, `<VOL>`, `<SPREAD>`. First sample `2026.09.14 08:46:00`; last sample `2026.12.24 20:44:00`. Price basis of OHLC is **not** attested. Overlap comparison stays W4. |
| Databento gold trades | Owner reports local converted outputs under `QuantLabData/research/gold-futures/databento/v1`, source GLBX.MDP3 trades, GC.FUT + XAU.OPT; original ZIP SHA256 `b85ed0346ce83e498fc3a7507f7fa1c13310c16865b2a543bea93e6871fb93e4`. No R2 upload confirmed. Keep futures, spreads and options separate; not XAUUSD and not executable bid/ask. |
| Legacy R2 opclw-v1 | Remains unverified; do not relabel or use as verified spot XAUUSD. |
| QuantData QD-002 | Existing synthetic BID CSV validator; preserve CLI/8 MiB / 10k-row / 31-day bounds, tests and false eligibility flags. |
| Qlib | Pinned v0.9.8; #192/#194/#196 merged fixture adapter, baseline and walk-forward/holdout mechanics. Historical run not completed. |
| Real research | #195 remains gated; no current live/backtest/edge result. |

## 2. Domain ownership (non-negotiable)

| Domain | Owns | Does NOT own in this sprint |
|---|---|---|
| **QuantData** | Source adapters; immutable input hash; timestamp, schema and quote validation; bounded conversion; causal derived bars; local file manifests and quality counts. | Strategies, model training, signal decisions, rule engines, executions, broker/API connection. |
| **QuantLib / QuantLab (quantlib/)** | Qlib feature/label construction, models, prediction-only evaluation, experiment artifacts; consumes versioned approved data. | Raw ingestion, hidden re-download, vendor normalization or rewriting QuantData data. |
| **QuantResearch** | Research preregistration, hypothesis/experiment lineage, dataset/config references; coordinate later research decision. | A second ingestion engine or model runtime. |
| **QuantBuild** | Decision engine/strategy behavior in existing approved architecture. | Importing vendor CSV or creating a new backtest engine. |
| **QuantBridge** | Existing execution boundary, broker-specific work subject to live safety gates. | Research file conversion or execution in this task. |
| **QuantLog** | Immutable decision/execution events under existing contracts. | Dataset raw storage or duplicate data manifest. |
| **QuantAnalytics** | Diagnostics/attribution from approved event/test evidence. | Training or raw data conversion. |
| **QuantMetrics OS** | Existing orchestration where approved. | Automatic agent launches, new workflow/cloud starts. |
| **R2** | Optional private object storage for approved versioned data/results. | Truth of vendor metadata, computing, a new database or an automatic publishing pipeline. |

Architecture descriptions are intended boundaries, not claims that current code fully implements them. Verify imports before changing. **All #197 code/tests/docs stay in `quantdata/`; only handoff description references other domains.** Do not revive QD-003 #183, change QD-002 contracts, modify Qlib adapter or future research, root requirements, CI, protected files, ADR-001, M0.5 or live gates. No broker access, credentials, data download, R2 write, paid AI/API or installation without applicable authorization.

## 3. Fixed data flow

```mermaid
flowchart TD
    A["FTMO MT5 local raw CSV (immutable)"] --> B["QuantData: source contract + streaming validation"]
    B --> C["UTC tick Parquet (bid/ask + flags)"]
    C --> D["Causal M1/M5/M15/H1 Parquet"]
    E["Existing FTMO M1 export"] --> F["QuantData: overlap reconciliation"]
    D --> F
    C --> G["Manifest + quality + SHA256SUMS"]
    F --> G
    G --> H["Owner data eligibility decision"]
    H --> I["Existing QuantLab adapter/model research (separate task)"]
    J["Databento GC trades (separate dataset)"] --> K["Future research-only cross-market feature join"]
    K -.-> I
```

Local first; private R2 only later under applicable authorization and source terms. No raw files or large generated artifacts in Git. No executable price derived from midpoint. Never pretend that GC trades or bar OHLC are paired quotes.

## 4. Implementation contract for #197

**Reuse Apache Arrow's released Python package, PyArrow (Apache-2.0).** [Repository](https://github.com/apache/arrow) · [CSV reader](https://arrow.apache.org/docs/python/csv.html) · [Parquet](https://arrow.apache.org/docs/python/parquet.html). Do not clone/vendor Arrow or use AI to read multi-GB rows. Check existing interpreter/dependency pin and proposed wheel compatibility; isolate optional import extra in `quantdata/pyproject.toml`, preserve fixture-only install. Pin exact approved version before installing. No unapproved dependency install. Use incremental `pyarrow.csv.open_csv`, explicit schema/format and bounded block size; bounded Parquet writers/row groups with Zstandard. No `read_all()`, whole-file pandas dataframe, accumulating rows/partitions in memory, or unbounded full-file sort. Use process-level RSS and disk budget, stream hash with bounded buffers. Stop on disorder unless reviewed bounded remediation exists.

### 4.1 Source contract and time
- One source registration for this exact export: provider/account-feed identity (non-secret), symbol, export convention, price/volume units, timezone including historic DST and exact MT5 headers/encoding/delimiter; applicable private research/local storage basis (existing terms or permission). No repeated rights reviews per unchanged dataset; owner confirmation does not create third-party rights. Capture evidence once; conflicting/unknown facts remain unknown.
- Only inspect bounded headers/samples when permitted; do not infer schema/time from filename. Review must specify actual field names, timestamp precision/offset, flags and event semantics. Naive source time requires attested timezone/offset mapping; ambiguous or nonexistent timestamps fail closed. Store original timestamp and canonical UTC, never blindly strip or shift timezone. Preserve millisecond or better precision actually present.
- Preserve input order for equal timestamps (source row ordinal); no dedup based solely on timestamp. Validate finite positive quotes and non-crossed resulting state; account for blank quote updates only according to actual documented flags/contract. No fabricated quotes, no state crossing unexplained gaps/sessions, no silent data repair. Distinguish raw observed update from derived causal state. Never claim actual real-time availability if unavailable; distinguish event/time label and assumed research availability.

### 4.2 Output
Proposed CLI (freeze in design): `quantdata ingest-ftmo --ticks <local-file> --bars <local-M1-file> --output <new-local-dir> --source-timezone <attested-zone>`. Single local command after approval. Explicit source ID and split semantics; no implicit defaults for source timezone/side. Reject existing output unless explicit separate safe version; stage incomplete results and never emit success/eligibility if interrupted.

Proposed local output (layout final in review):
```text
QuantLabData/research/xauusd/ftmo/<dataset-version>/
  ticks/                       # partitioned by UTC day/month; bid/ask + flags
  bars/1m/                     # explicit price bases
  bars/5m/
  bars/15m/
  bars/1h/
  dataset_manifest.json
  quality_report.json
  SHA256SUMS
```
Keep exact source bytes untouched. Record source/output per-file lengths, byte SHA256, schema, version and dependency versions, export evidence, actual coverage, bar/grid conventions, quality/rejection counts, commands and input-to-output reconciliation. Dataset ID derived from canonical sorted relative paths and file hashes, with documented UTF-8 convention, excluding self-referential/volatile manifest fields. Manifest hash separate. Default `research_eligible=false` pending separate eligibility decision. A technical PASS is not research permission.

### 4.3 Derived bars
Use half-open windows [open, close), quote at close belongs to next window; store open label and explicit close/availability. Only completed windows; missing intervals remain missing. BID, ASK, MID separately from validated paired state/updates with defined convention. MID is non-executable. Carry partial candle state across batch boundaries; no forward-fill, no fabricated volume; record actual tick count separately from broker volume. Derive and reconcile M1 against owner FTMO bar export on overlapping exact UTC windows with confirmed basis (do not assume broker uses BID). Report timestamp/precision/OHLC match rates and discrepancy classes; no inventing comparisons if semantics or coverage unknown. Generate higher bars causally from the approved same source and document gaps. If needed, deliver tick conversion first as a narrow reviewed slice; no separate PR for scope drift.

## 5. Sprint checklist — one task branch and one PR

| Step | Deliverable | Gate / status |
|---|---|---|
| W0 | Single workplan and branch tied to #197 | DONE on `94aa0700da0a3644097c42d74a9c3f92dabb2744` |
| W1 | Freeze data contract, proposed CLI, schema/partitioning, tests, memory/disk target, actual data authorization limits | FROZEN in §9; pending targeted independent design APPROVE on exact SHA; no code or install beforehand |
| W2 | Minimal offline streaming importer + optional dependency config, offline fixtures and tests | After W1, use existing env/pin or stop if unavailable; no actual data read until cleared |
| W3 | Local FTMO conversion, measured wall time, rows/s, peak RSS, disk, hashes and row reconciliation | Only once source time/provenance/rights and actual local processing separately approved under #197 |
| W4 | Causal bars + FTMO M1 overlap quality report; terminal reproduction recipe | Scoped within same PR, or park if tick-only slice is necessary |
| W5 | Targeted independent implementation/evidence review, relevant CI, owner's merge decision | Exact-head APPROVE; max two blocker repairs; optional follow-ups backlog |
| W6 | Handoff dataset version + manifest + quality to QuantLab; authorize historical #195 scope on this FTMO source | Separate research decision after eligibility; no training in #197 |

One local active task after WIP check. 2h initial implementation timebox after W1 (as in #197), report actual time and any measured resource constraint; no automatic retries or new cloud agents.

## 6. Tests and evidence (acceptance before merge)

- Offline fixture suite: actual encoding/delimiter, explicit schema; sparse updates/flags; valid/malformed/crossed/nonfinite quotes; equal timestamp order; out-of-order/DST/ambiguous timestamps; batch/date/session boundaries; incomplete/missing bars; source hashes/row reconciliation; output collision/interruption; repeatability across block sizes. Existing QD-002 tests remain green.
- Validate one representative multi-batch fixture before full run. Proposed peak extra RAM target <=1 GiB for representative workload; measure actual process RSS, peak disk, throughput and wall time, no unsupported performance claim.
- Full real local run only when W3 is approved: output integrity, exact source counts and coverage; accepted/rejected/filtered rows separately reconciled; M1 overlap where contract permits; report gaps/invalid records. No full data in LLM context, no logs with account secrets. CI may not run importer-specific tests; record real local commands/results separately.
- Independent review limited to changed behavior: source/causality, quote integrity, batch invariance, failures, measurement/manifest. Review evidence on exact SHA; no repeat of settled design, max two bounded blocker repairs.
- Done = applicable scope accepted, tests/CI green with evidence, precise review verdict, owner merge approval; else BLOCKED/IN REVIEW. Technical preparation can complete on fixtures if real data authorization unavailable; no false real PASS.

## 7. After #197: roadmap, not current work

1. Register verified FTMO local dataset under the same hash/version convention; optionally copy to approved private R2 without modifying raw bytes. Keep Databento GC dataset separately identified.
2. Resume QLAB-004 #195 **on separately approved FTMO price bars**, one instrument, causal features, fixed zero/momentum/LightGBM, purged chronological walk-forward/sealed holdout. Reuse existing QuantLab baseline and adapters where appropriate; no synthetic rerun unless needed for a concrete regression. No profit claim.
3. Separately preregister GC-to-XAUUSD orderflow hypothesis. Time-align using only available GC trades before each feature cutoff, test contract rolls and session gaps, preserve actual price units and trade-side semantics; no lookahead from volume-based roll selection. Options/spreads remain separate. Compare against same XAUUSD-only baseline and untouched holdout. No executable PnL until approved independent evaluator and bid/ask semantics.
4. Only after a defensible baseline: TRA/simple regime filter, DDG-DA, RD-Agent within an explicit budget, FinRL optional. No simultaneous implementation.

## 8. Handoff and current checkpoint

**Next action:** one focused independent design review of W1 on the current draft PR SHA, not a full architecture review. Cursor continues on the same branch/PR and only implements after APPROVE. No code implemented yet, no test execution, no real data processing, no new dependency, no merge. If a necessary fact cannot be verified, state the single missing fact and continue only the permitted narrow scope.

Record after each slice: base/head SHA, changed files, commands/results, CI links, measured RAM/disk/time, data eligibility/limitations, reviewer verdict and exact SHA, owner decision, and next single action. Update this workplan/checklist instead of creating parallel plans.

## 9. W1 frozen design

This section freezes the #197 implementation contract. Review verdict must be APPROVE / REQUEST CHANGES / BLOCK on the exact head SHA that contains this freeze. Implementation starts only after APPROVE.

### 9.1 Evidence captured for this freeze

Bounded local inspection, not a conversion:

- Tick header/sample and M1 header/sample as recorded in §1.
- Tick sample rows include paired quotes with `FLAGS=6` and ask-only updates with blank `BID` and `FLAGS=4`. `LAST` and `VOLUME` are blank in the inspected sample.
- File sizes above. Tick SHA-256 and full-file quality counts are deferred to W3 so W1 does not ingest the multi-GB file into the agent.

Official time evidence, fetched 2026-12-27:

- FTMO FAQ [account specifications](https://ftmo.com/en/faq/what-are-the-account-specifications/): MetaTrader 4 / MetaTrader 5 server time = `GMT+2 +DST`.
- FTMO [Trading Update 5 Mar 2026](https://ftmo.com/en/blog/trading-updates/trading-update-5-mar-2026/): until 8 Mar 2026 platform time `GMT+2`; from Sunday 8 Mar 2026 `GMT+3`. US DST start.
- FTMO [Trading Update 26 Mar 2026](https://ftmo.com/en/blog/trading-updates/trading-update-26-mar-2026/): platform time remains `GMT+3` across the European DST change on 29 Mar 2026.
- FTMO [Trading Update 22 Oct 2026](https://ftmo.com/en/blog/trading-updates/trading-update-22-oct-2026/): `GMT+3` until 2 Nov 2026 and `GMT+2` thereafter. US DST end on 1 Nov 2026; platform clocks move back at 10:00 to 09:00.

MetaQuotes tick-flag evidence:

- [MqlTick](https://www.mql5.com/en/docs/constants/structures/mqltick) documents `flags` as the changed-field mask.
- MQL5 book table: `TICK_FLAG_BID=2`, `TICK_FLAG_ASK=4`, `TICK_FLAG_LAST=8`, `TICK_FLAG_VOLUME=16`, `TICK_FLAG_BUY=32`, `TICK_FLAG_SELL=64`.

Still unknown, therefore not used as conversion authority:

- Full tick-file SHA-256, row count, disorder, crossed quotes, and whether any timestamp falls in a DST gap/fold.
- FTMO terms page fetch did not yield usable local-storage/research rights text. Rights remain `UNKNOWN`. Owner possession is not third-party rights.
- M1 OHLC price basis.
- Account/server identity beyond “owner-provided FTMO MT5 export”. No credentials are read.

### 9.2 Source contract

| Field | Frozen value |
|---|---|
| `source_id` | `ftmo_mt5_xauusd_ticks_v1` |
| Provider | FTMO MT5 export, local files only |
| Symbol | `XAUUSD` as labeled by the export filenames and owner; instrument is spot/CFD XAUUSD, not `GC=F` |
| Tick encoding | UTF-8, no BOM, delimiter TAB, newline CRLF, exact header in §1 |
| M1 encoding | Same, exact M1 header in §1 |
| Timestamp fields | `DATE`=`YYYY.MM.DD`, `TIME`=`HH:MM:SS.mmm` on ticks and `HH:MM:SS` on M1; naive; millisecond precision where present |
| Source timezone contract | `ftmo_mt5_gmt2_us_dst_v1` |
| Offset rule | `GMT+2` when US standard time; `GMT+3` when US daylight time. Equivalent mapping: `America/New_York` local time plus 7 hours. Do **not** use `Europe/Prague`, `Europe/Athens`, fixed `GMT+2`, or naive UTC. |
| DST fail-closed | Nonexistent or ambiguous naive timestamps are rejected. No guessed fold. |
| Quote fields | `BID`/`ASK` decimal text; blank means that side did not update on this row |
| Flags | Integer bitmask preserved exactly; sample values 6 and 4 match BID\|ASK and ASK |
| Last/volume | Preserve null when blank; never fabricate broker volume |
| Raw identity | Preserve original date/time text, source row ordinal, flags, and exact input SHA-256 |
| Canonical time | Store both source-naive timestamp and UTC; never strip timezone after conversion |
| Rights | `UNKNOWN` until official terms or owner-held permission evidence is recorded. Blocks W3, not W2 fixtures. |

`--source-timezone` is required and must equal `ftmo_mt5_gmt2_us_dst_v1`. Any other value is denied. There is no implicit default.

W3 remains blocked until all of the following are true: design APPROVE, W2 fixture PASS, full-file tick SHA-256 recorded, tick-file DST/session continuity checked against the frozen offset rule, and rights no longer `UNKNOWN`. If tick continuity contradicts the official offset rule, stop; do not convert.

### 9.3 CLI

```text
quantdata ingest-ftmo --ticks <local-file> --output <new-local-dir> --source-timezone ftmo_mt5_gmt2_us_dst_v1 [--bars <local-M1-file>] [--block-size-bytes <int>]
```

- `--ticks`, `--output`, `--source-timezone` are required.
- `--bars` is optional so the first implementation slice can land tick conversion first, as issue #197 allows. If `--bars` is present, W4 reconciliation runs in the same command after ticks succeed.
- `--block-size-bytes` default `8388608` (8 MiB). Reject values `<1048576` or `>67108864`.
- Existing QD-002 `validate` CLI, bounds, stdout-only reports and tests stay unchanged.
- `ingest-ftmo` writes files; `validate` still writes none.
- Output directory must not exist. Stage under `<output>.staging-<pid>` and rename only after hashes, row reconciliation and manifest succeed. Interrupted or failed runs leave no success manifest.
- Missing PyArrow, or PyArrow version other than `23.0.1`, fails closed with a bounded reason code and nonzero exit.
- `import quantdata` and `quantdata validate` must work when PyArrow is absent.

### 9.4 Dependency and runtime

- Reuse the already installed interpreter `CPython 3.14.4` and `pyarrow 23.0.1`. No package install in this sprint.
- Declare optional extra in `quantdata/pyproject.toml` only: `import = ["pyarrow==23.0.1"]`. Keep `dependencies = []`.
- Do not change root `requirements-dev.txt`, CI, or the parked QD-003 `pyarrow==26.0.1` store pin.
- Lazy-import PyArrow inside ingest modules only.
- Streaming reader: `pyarrow.csv.open_csv` with explicit schema, UTF-8, TAB, bounded block size. Forbidden: `read_all()`, whole-file pandas, accumulating all rows/partitions, unbounded sort.
- Hash inputs with 1 MiB buffers.
- Writer: Parquet, `compression="zstd"`, `compression_level=3`, bounded row groups. No pandas metadata.

If the existing `23.0.1` interpreter cannot import PyArrow or Zstd, stop. Do not install a substitute.

### 9.5 Tick schema and partitioning

Output root for a later approved real run: `%USERPROFILE%\QuantLabData\research\xauusd\ftmo\v1\`. Tests use temporary directories only. Raw files stay outside Git and unmodified.

Tick Parquet columns:

| Column | Type | Meaning |
|---|---|---|
| `source_row` | int64 | 1-based data row ordinal, header excluded |
| `source_date` | string | original `DATE` text |
| `source_time` | string | original `TIME` text |
| `ts_source_naive` | timestamp[ms] | parsed naive source clock, no timezone attached |
| `ts_utc` | timestamp[ms, tz=UTC] | canonical UTC after attested mapping |
| `bid` | decimal128(12, 5) | null if source blank |
| `ask` | decimal128(12, 5) | null if source blank |
| `last` | decimal128(12, 5) | null if source blank |
| `volume` | decimal128(18, 8) | null if source blank |
| `flags` | int32 | original mask |
| `bid_updated` | bool | `flags & 2 != 0` |
| `ask_updated` | bool | `flags & 4 != 0` |

Derived causal state, written beside raw ticks or as columns on the same rows:

- `bid_state`, `ask_state`: last accepted updated quote, carried only inside an uninterrupted accepted sequence.
- Reset state on session/gap boundaries. Do not carry Friday close into Monday open. Do not fill unexplained gaps.
- `quote_state_valid` false until both sides exist and `ask_state >= bid_state`.
- `mid_state = (bid_state + ask_state) / 2` only when `quote_state_valid`; MID is non-executable.
- `spread_state = ask_state - bid_state` only when valid.

Reject or separately count, never silently repair:

- malformed rows, non-UTF8, wrong header
- non-finite or non-positive updated quotes
- crossed valid state (`ask_state < bid_state`)
- naive timestamps that cannot be mapped
- `ts_source_naive` earlier than the previous accepted row
- equal timestamps kept in source order; equality is not a duplicate

Partition ticks by UTC date: `ticks/YYYY-MM-DD.parquet`. One open writer at a time plus the current batch. No month-or-larger in-memory accumulation.

### 9.6 Bars, if `--bars` or W4 is in the same run

- Windows are half-open `[open, close)` in UTC. Quote at exact close belongs to the next window.
- Label = window open. Availability time = window close.
- Emit a bar only for a completed window that contains at least one valid state observation. Missing windows stay missing. No fabricated bars.
- BID / ASK / MID OHLC from causal state, not from future ticks. Tick count is the number of source rows in the window. Broker `TICKVOL`/`VOL` from the M1 export are comparison fields only.
- Higher timeframes are causal aggregations of completed M1 bars from the same tick source.
- Carry only the open candle across batch boundaries.
- M1 overlap: compare generated series to the broker export only after UTC conversion of both sides. Report match rates and discrepancy classes for timestamp, OHLC and spread. Do not assume the broker M1 basis is BID. If basis remains unknown, report `BASIS_UNCONFIRMED` and still publish the numeric comparison.

If bars would delay the tick importer, land ticks first in this same PR and continue bars only if the 2h implementation timebox still allows.

### 9.7 Manifest, quality, hashes

Required files after a successful run:

- `dataset_manifest.json`
- `quality_report.json`
- `SHA256SUMS`

Manifest records source paths, byte lengths, SHA-256, schema, `source_id`, timezone contract, PyArrow/Python versions, coverage, partition list, row reconciliation, `research_eligible=false`, `availability_time_verified=false`, rights status, and command line with secrets omitted. Dataset ID = SHA-256 of canonical UTF-8 JSON of sorted relative output paths and file hashes, excluding the manifest itself and volatile run fields. Manifest hash is separate.

Quality report records accepted/rejected/filtered counts, gap list, DST rejects, crossed/invalid quotes, disorder stops, M1 comparison if requested, wall time, rows/s, peak RSS, peak disk.

### 9.8 Tests for W2

Offline fixtures only. Existing `quantdata/tests` QD-002 suite must remain green.

New tests:

- exact tick/M1 headers, UTF-8, TAB, CRLF
- sparse BID/ASK blanks with flags 6 and 4
- equal timestamps preserve `source_row` order
- out-of-order timestamp fails closed
- nonexistent/ambiguous DST local times fail closed
- GMT+2 vs GMT+3 mapping on fixed fixture clocks, including 2026-03-08 and 2026-11-01 boundaries
- crossed/non-positive/malformed quotes counted and rejected
- batch-size invariance of ticks and, if implemented, bars
- session/gap state reset
- incomplete last window omitted
- source hash and row reconciliation
- existing output directory denied
- interrupted staging leaves no success manifest
- missing/wrong PyArrow fails closed; `validate` still works without importing ingest
- no network, no R2, no writes outside the requested output/staging paths

W2 must not open the real Downloads CSVs.

### 9.9 Resource targets and authorization limits

- Representative fixture peak extra RSS target `<= 1 GiB`. Report actual process RSS; no unsupported performance claim.
- Real 2.89 GB run is W3, not W2.
- W2 authorization: implement importer, optional extra declaration, fixtures and tests only.
- W3 authorization still required separately after time continuity and rights are no longer unknown.
- Forbidden in #197: dependency install, market-data download, paid API, R2 upload, training, backtest, broker/credentials, merge, extra PRs, QD-002 contract changes, QD-003 revival, CI/root requirement changes.

### 9.10 W1 completion record

- Branch: `research/qd-197-ftmo-tick-import`
- Design base: `94aa0700da0a3644097c42d74a9c3f92dabb2744`
- Changed files in W1: `quantdata/workplans/FTMO_TICK_INGESTION.md`
- Commands: bounded header/tail reads; `python -c "import pyarrow"` → `23.0.1`, Zstd available; no importer tests yet
- Real data processed: no
- Next: independent design review on the W1 head SHA
