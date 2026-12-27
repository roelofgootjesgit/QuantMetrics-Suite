# QuantData → QuantLab: FTMO tick ingestion and research workplan

**Status:** PROPOSED — design review pending. No implementation, package install, actual data processing or merge authorized by this document alone.
**Issue:** [#197](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/197) · **Base:** `468bf05917221d014e61a3dbf8fdb4f254881b5c` · **Date:** 2026-12-27 · **Importance:** 3 (ingestion / point-in-time).
This is the single working plan for #197. Update the checklist and evidence in this file on the same task branch/PR. Root AGENTS.md, existing task contracts and safety rules take precedence. No separate orchestration project, parallel agent or governance sprint.

## 1. Objective and current state

Make the existing local FTMO MT5 XAUUSD export usable with a normal terminal command, independently of Cursor/LLMs. The import must be bounded in RAM, reproducible, traceable and loss-accounted. This is data preparation, not a trading hypothesis, model evaluation or claim of edge.

| Item | Status / evidence |
|---|---|
| FTMO tick export | Owner reports local file ~2.89 GB; issue #197 identifies `XAUUSD_202512290105_202612242044.csv`. Actual header, size, row count, hash, contract and time semantics not verified here. |
| FTMO M1 export | Owner reports local `XAUUSD_M1_202609140846_202612242044.csv`; overlap/price basis not verified. |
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
| W0 | Single workplan and branch tied to #197 | DRAFT (this document) |
| W1 | Freeze data contract, proposed CLI, schema/partitioning, tests, memory/disk target, actual data authorization limits | Pending targeted independent design APPROVE on exact SHA; no code or install beforehand |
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

**Next action:** one focused independent design review of W1 on the current draft PR SHA, not a full architecture review. Cursor opens the same branch/PR and only proceeds after applicable approval. No code implemented yet, no test execution, no real data processing, no new dependency, no merge. If a necessary fact cannot be verified, state the single missing fact and continue only the permitted narrow scope.

Record after each slice: base/head SHA, changed files, commands/results, CI links, measured RAM/disk/time, data eligibility/limitations, reviewer verdict and exact SHA, owner decision, and next single action. Update this workplan/checklist instead of creating parallel plans.
