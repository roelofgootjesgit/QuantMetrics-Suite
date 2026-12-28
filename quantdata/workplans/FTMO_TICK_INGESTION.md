# QuantData → QuantLab: FTMO tick ingestion and research workplan

**Status:** W2 IMPLEMENTED on fixtures after W1 design APPROVE on `fd5f03e8a96df8c7d8b2e805ab1072c3f2a0ee54`. W3 real-data conversion remains blocked. No merge.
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
| W1 | Freeze data contract, proposed CLI, schema/partitioning, tests, memory/disk target, actual data authorization limits | APPROVE on `fd5f03e8a96df8c7d8b2e805ab1072c3f2a0ee54` after two design repair rounds |
| W2 | Minimal offline streaming importer + optional dependency config, offline fixtures and tests | Implemented; fixture tests green; real Downloads CSVs not opened |
| W3 | Local FTMO conversion, measured wall time, rows/s, peak RSS, disk, hashes and row reconciliation | BLOCKED: rights `UNKNOWN`; read-only full-file preflight not separately authorized |
| W4 | Causal bars + FTMO M1 overlap quality report; terminal reproduction recipe | PARKED: tick-only slice; `--bars` denied |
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

**Next action:** W3 remains blocked until rights evidence and a separately authorized read-only preflight exist. W5 implementation review can follow on the W2 head. No merge.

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
| Offset rule | Explicit source-clock table in §9.2.1. Do **not** use `America/New_York + 7h`, `zoneinfo`, `Europe/Prague`, `Europe/Athens`, fixed `GMT+2`, or naive UTC. |
| DST fail-closed | Any source timestamp inside a frozen reject window is a run abort. No guessed fold. |
| Quote fields | `BID`/`ASK` decimal text. Blank-as-no-update is **sample-inferred** from this export, not from MqlTick docs. Disposition table in §9.2.2. |
| Flags | Integer bitmask preserved exactly; sample values 6 and 4 match BID\|ASK and ASK. Flag/blank mismatches follow §9.2.2. |
| Last/volume | Preserve null when blank; never fabricate broker volume |
| Raw identity | Preserve original date/time text, source row ordinal, flags, and exact input SHA-256 |
| Canonical time | Store both source-naive timestamp and UTC; never strip timezone after conversion |
| Rights | `UNKNOWN` until official terms or owner-held permission evidence is recorded. Blocks W3, not W2 fixtures. |

`--source-timezone` is required and must equal `ftmo_mt5_gmt2_us_dst_v1`. Any other value is denied. There is no implicit default.

### 9.2.1 Explicit timezone table

All bounds are naive FTMO source-clock times. UTC = source minus the listed offset. No `tzdata` dependency.

This contract covers only the evidenced export window. Any source timestamp outside `[2025-12-29 00:00:00.000, 2026-12-25 00:00:00.000)` abort `TIMESTAMP_OUT_OF_CONTRACT`. The unbounded GMT+2 tails are forbidden.

| Source interval | Offset | Disposition |
|---|---|---|
| `[2025-12-29 00:00:00.000, 2026-03-08 07:00:00.000)` | GMT+2 | accept mapping |
| `[2026-03-08 07:00:00.000, 2026-03-08 11:00:00.000)` | none | abort `TIMESTAMP_TRANSITION_WINDOW` |
| `[2026-03-08 11:00:00.000, 2026-11-01 08:00:00.000)` | GMT+3 | accept mapping |
| `[2026-11-01 08:00:00.000, 2026-11-01 10:00:00.000)` | none | abort `TIMESTAMP_TRANSITION_WINDOW` |
| `[2026-11-01 10:00:00.000, 2026-12-25 00:00:00.000)` | GMT+2 | accept mapping |
| outside `[2025-12-29 00:00:00.000, 2026-12-25 00:00:00.000)` | none | abort `TIMESTAMP_OUT_OF_CONTRACT` |

Rationale: FTMO states GMT+2 until 8 Mar 2026 and GMT+3 from that Sunday; 26 Mar 2026 confirms GMT+3 across the European change; 22 Oct 2026 states GMT+3 until 2 Nov 2026 and GMT+2 thereafter, with the platform clock moving from 10:00 back to 09:00 on 1 Nov. The March notice gives a 07:00 GMT+2 to 11:00 GMT+3 unavailability window, not a one-hour skip. NY+7 would fold 08:00–09:00 on 1 Nov and is therefore not equivalent. The reject windows cover both the official unavailability/fold text and the NY+7 conflict. Fixture clocks:

- `2026-03-08 06:59:59.999` → `2026-03-08 04:59:59.999Z`
- `2026-03-08 07:00:00.000` → abort
- `2026-03-08 11:00:00.000` → `2026-03-08 08:00:00.000Z`
- `2026-11-01 07:59:59.999` → `2026-11-01 04:59:59.999Z`
- `2026-11-01 08:00:00.000` → abort
- `2026-11-01 09:30:00.000` → abort
- `2026-11-01 10:00:00.000` → `2026-11-01 08:00:00.000Z`
- `2025-12-28 23:59:59.999` → abort `TIMESTAMP_OUT_OF_CONTRACT`
- `2026-12-25 00:00:00.000` → abort `TIMESTAMP_OUT_OF_CONTRACT`

### 9.2.2 Flag and blank disposition

Known mask bits: `2|4|8|16|32|64`. Blank BID/ASK meaning is sample-inferred.

| BID | ASK | Flags | Disposition |
|---|---|---|---|
| present finite >0 | present finite >0 | bit 2 and bit 4 set | accept; both sides update |
| blank | present finite >0 | bit 2 unset, bit 4 set | accept; ask updates, bid unchanged |
| present finite >0 | blank | bit 2 set, bit 4 unset | accept; bid updates, ask unchanged |
| present | present | either side bit unset | reject row `FLAG_QUOTE_MISMATCH` |
| blank | present | bit 2 set | reject row `FLAG_QUOTE_MISMATCH` |
| present | blank | bit 4 set | reject row `FLAG_QUOTE_MISMATCH` |
| blank | blank | any | reject row `QUOTE_BOTH_BLANK` |
| non-finite or `<=0` when present | any | any | reject row `QUOTE_NON_POSITIVE` |
| any | any | `flags==0` | reject row `FLAGS_EMPTY` |
| any | any | bits outside known mask | reject row `FLAGS_UNKNOWN_BITS` |
| LAST/VOLUME blank | | corresponding bit 8/16 must be unset; mismatch rejects `FLAG_QUOTE_MISMATCH` |
| LAST/VOLUME present | | must be finite; LAST `>0` if present; VOLUME `>=0` if present |

A rejected row is counted, written nowhere as an accepted tick, and does **not** update `bid_state`/`ask_state`. It also does not by itself reset state.

Evaluation order for a parseable row, first match wins: `FLAGS_EMPTY`, `FLAGS_UNKNOWN_BITS`, `QUOTE_BOTH_BLANK`, `QUOTE_NON_POSITIVE`, `FLAG_QUOTE_MISMATCH`, then crossed-state check.

Malformed text is not a parseable quote row:

| Condition | Action | Reason |
|---|---|---|
| wrong column count | reject row | `ROW_TRUNCATED` / `ROW_EXTRA_COLUMNS` |
| non-numeric BID/ASK/LAST/VOLUME/FLAGS | reject row | `FIELD_MALFORMED` |
| decimal does not fit frozen precision/scale, including extra fractional digits | reject row | `FIELD_MALFORMED`; never round |
| unparsable DATE/TIME | abort run | `TIMESTAMP_INVALID` |

### 9.2.3 Causal gap reset

This rule is an implementation assumption, not an FTMO session calendar.

- Compare each accepted row with the previous accepted row using `ts_utc`.
- If there is no previous accepted row, state starts empty.
- If `ts_utc - previous_accepted_ts_utc > 900` seconds, reset `bid_state` and `ask_state` to empty **before** applying the current row and **before** the crossed-state check.
- A gap of exactly 900 seconds does **not** reset.
- Rejected rows are ignored for gap measurement.
- Equal timestamps never reset.
- After reset, `quote_state_valid` stays false until both sides have been updated again and `ask_state >= bid_state`.
- The first accepted row after a reset cannot be rejected as crossed against stale pre-gap state.

### 9.2.4 Abort versus reject

| Condition | Action | Reason | State effect | Success manifest | Exit |
|---|---|---|---|---|---|
| missing/wrong header, non-UTF8, unreadable input | abort run | `HEADER_INVALID` / `INPUT_NOT_UTF8` / `INPUT_UNREADABLE` | none | no | 2 |
| output path exists | abort run | `OUTPUT_EXISTS` | none | no | 2 |
| PyArrow missing or not `23.0.1` | abort run | `IMPORT_DEPENDENCY_MISSING` | none | no | 2 |
| `--source-timezone` missing or not the frozen contract | abort run | `TIMEZONE_CONTRACT_DENIED` | none | no | 2 |
| `--bars` supplied during W2 tick-only slice | abort run | `BARS_NOT_IN_SLICE` | none | no | 2 |
| source timestamp in §9.2.1 reject window or unparsable time | abort run | `TIMESTAMP_TRANSITION_WINDOW` / `TIMESTAMP_INVALID` | none | no | 2 |
| accepted or rejected parseable timestamp earlier than previous parseable timestamp | abort run | `TIMESTAMP_DISORDER` | none | no | 2 |
| malformed row in §9.2.2 | reject row | `ROW_TRUNCATED` / `ROW_EXTRA_COLUMNS` / `FIELD_MALFORMED` | no state update | allowed | 0 if no abort |
| row disposition reject in §9.2.2 | reject row | row reason | no state update | allowed | 0 if no abort |
| after applying updates, both states present and `ask_state < bid_state` | reject row | `QUOTE_CROSSED` | no state update | allowed | 0 if no abort |
| zero accepted rows after a complete read | abort run | `NO_ACCEPTED_ROWS` | none | no | 2 |
| interruption / unexpected exception | abort run | `RUN_INTERRUPTED` | none | no | 2 |

A run with only row-level rejects may publish a success manifest if at least one row is accepted and hashes plus `accepted + rejected = source_rows` reconcile. Any abort leaves no success manifest and removes the staging directory.

W3 conversion remains blocked until all of the following are true: design APPROVE, W2 fixture PASS, a separately authorized **read-only preflight** records full-file tick SHA-256 and checks DST/session continuity against §9.2.1, and rights are no longer `UNKNOWN`. If tick continuity contradicts the frozen offset table, stop; do not convert. Preflight is not W3 conversion and writes no research dataset.

### 9.3 CLI

```text
quantdata ingest-ftmo --ticks <local-file> --output <new-local-dir> --source-timezone ftmo_mt5_gmt2_us_dst_v1 [--bars <local-M1-file>] [--block-size-bytes <int>]
```

- `--ticks`, `--output`, `--source-timezone` are required.
- W2 is tick-only. `--bars` is denied with `BARS_NOT_IN_SLICE` until W4 is implemented in this same PR.
- `--block-size-bytes` default `8388608` (8 MiB). Reject values `<65536` or `>67108864` so fixtures can force multi-batch reads.
- Existing QD-002 `validate` CLI, bounds, stdout-only reports and tests stay unchanged.
- `ingest-ftmo` writes files; `validate` still writes none.
- Output directory must not exist. Stage under `<output>.staging-<pid>` and rename only after hashes, row reconciliation and manifest succeed. Interrupted or failed runs leave no success manifest. On abort, delete the staging directory created by this process. Do not delete a pre-existing unrelated staging directory.
- Missing PyArrow, or PyArrow version other than `23.0.1`, fails closed with a bounded reason code and nonzero exit.
- `import quantdata` and `quantdata validate` must work when PyArrow is absent.

### 9.4 Dependency and runtime

- Reuse the already installed interpreter `CPython 3.14.4` and `pyarrow 23.0.1`. No package install in this sprint.
- Declare optional extra in `quantdata/pyproject.toml` only: `import = ["pyarrow==23.0.1"]`. Keep `dependencies = []`.
- Do not change root `requirements-dev.txt`, CI, or the parked QD-003 `pyarrow==26.0.1` store pin.
- Lazy-import PyArrow inside ingest modules only.
- Streaming reader: `pyarrow.csv.open_csv` with explicit **string** schema, UTF-8, TAB, bounded block size. Parse decimals and timestamps per row so one bad value cannot fail a whole block. Forbidden: `read_all()`, whole-file pandas, accumulating all rows/partitions, unbounded sort.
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
| `bid_updated` | bool | true only when BID is present and bit 2 is set |
| `ask_updated` | bool | true only when ASK is present and bit 4 is set |
| `bid_state` | decimal128(12, 5) | causal carried bid after §9.2.3 |
| `ask_state` | decimal128(12, 5) | causal carried ask after §9.2.3 |
| `quote_state_valid` | bool | both states present and `ask_state >= bid_state` |
| `mid_state` | decimal128(13, 6) | non-executable mid, null unless valid; exact half-increment allowed |
| `spread_state` | decimal128(12, 5) | null unless valid |
| `state_reset` | bool | true when §9.2.3 reset before this row |

Derived state lives only as columns on accepted tick rows. Rejected rows are counted in the quality report and omitted from tick Parquet. Equal timestamps keep source order.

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

Quality report records accepted/rejected counts by reason, gap-reset count, DST/out-of-contract/disorder abort reason if any, crossed/invalid quotes, M1 comparison only if W4 ran, wall time, rows/s, peak RSS, peak disk.

### 9.8 Tests for W2

Offline fixtures only. Existing `quantdata/tests` QD-002 suite must remain green.

New tests:

- exact tick header, UTF-8, TAB, CRLF
- sparse BID/ASK blanks with flags 6 and 4
- every §9.2.2 mismatch and malformed row is rejected and does not update state
- equal timestamps preserve `source_row` order
- out-of-order timestamp aborts with no success manifest
- §9.2.1 fixture clocks, including abort windows and out-of-contract bounds
- crossed quote rejects the row and leaves previous state unchanged
- zero accepted rows abort with no success manifest
- batch-size invariance of accepted ticks using `--block-size-bytes 65536` on a fixture larger than one block
- gap of 900 seconds does not reset; 901 seconds resets
- source hash and `accepted + rejected = source_rows`
- existing output directory denied
- interrupted staging leaves no success manifest and removes this process staging dir
- `--bars` denied in W2
- missing/wrong PyArrow fails closed; `validate` still works without importing ingest
- no network, no R2, no writes outside the requested output/staging paths

W2 must not open the real Downloads CSVs. Representative fixture: at least 3 CSV blocks at 64 KiB, covering one UTC date boundary and one gap reset. Disk budget for W2 fixtures: `< 50 MiB` output.

### 9.9 Resource targets and authorization limits

- Representative fixture peak extra RSS target `<= 1 GiB`. Report actual process RSS; no unsupported performance claim.
- Real 2.89 GB run is W3, not W2.
- W2 authorization: implement importer, optional extra declaration, fixtures and tests only.
- W3 authorization still required separately after time continuity and rights are no longer unknown.
- Forbidden in #197: dependency install, market-data download, paid API, R2 upload, training, backtest, broker/credentials, merge, extra PRs, QD-002 contract changes, QD-003 revival, CI/root requirement changes.

### 9.10 W1 completion record

- Branch: `research/qd-197-ftmo-tick-import`
- Design base: `94aa0700da0a3644097c42d74a9c3f92dabb2744`
- First W1 head: `06e78a0da12496d0ea9493715cc02cafb2e5fbc9`
- First review: REQUEST CHANGES on `06e78a0`; blockers were timezone equivalence, flag/blank mismatches, undefined gap reset, and abort/reject conflicts
- Repair 1 head: `ea913210a5756c30f628becec0031e32b557fa11`
- Second review: REQUEST CHANGES on `ea91321`; remaining blockers were unbounded timezone tails and missing malformed-row disposition
- Repair round: 2 of 2
- Changed files in W1: `quantdata/workplans/FTMO_TICK_INGESTION.md`
- Commands: bounded header/tail reads; `python -c "import pyarrow"` → `23.0.1`, Zstd available; no importer tests yet
- Final design review: APPROVE on `fd5f03e8a96df8c7d8b2e805ab1072c3f2a0ee54`
- Real data processed: no
- Next: W2 implementation

## 10. W2 implementation record

- Design approval SHA: `fd5f03e8a96df8c7d8b2e805ab1072c3f2a0ee54`
- Slice: tick-only streaming importer in `quantdata/`
- CLI: `quantdata ingest-ftmo --ticks --output --source-timezone ftmo_mt5_gmt2_us_dst_v1`
- Dependency: existing `pyarrow==23.0.1`; optional extra declared; no install
- Real Downloads CSVs opened: no
- First W2 head: `41e70c7b09371329f2e60f901f70dde339cbd6c2`
- First implementation review: REQUEST CHANGES on `41e70c7` (precision abort/staging leak, non-reproducible dataset_id, missing RSS/manifest evidence, missing required tests)
- Repair 1 head: `2152b54a45654dad540a6fd0b99e772908622dda`
- Second implementation review: REQUEST CHANGES on `2152b54` (tests only)
- Repair round: 2 of 2
- Tests: `python -m pytest quantdata/tests -q` → 69 passed
- W3 blockers: FTMO local-storage/research rights remain `UNKNOWN`; full-file SHA-256/DST continuity preflight is not authorized
- Next: final implementation re-review on the repair-2 head


## 11. W3a — owner-authorized read-only terminal preflight (2026-12-27)

**Supersedes only stale W3 authorization wording in §§5, 8, 10.** W1 design and W2 implementation approval on `896801a3d5a4210531e4822e58235bfa93073366` remain historical evidence; do not reopen them. Owner approved one real read-only scan in [PR comment](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/198#issuecomment-8129562354) and subsequently explicitly approved the limited missing terminal function in ChatGPT ("ok deal go"). PowerShell-reported byte sizes and SHA-256 for both source files are available to the operator; bounded headers/samples match the registered field layout. Full-file preflight is **NOT_RUN**. Rights for local conversion/research remain UNKNOWN.

### 11.1 Narrow design amendment (pending targeted independent design review)

Objective: a reusable local-only terminal invocation on the same #197 branch/PR, without an AI agent reading data. Existing `ingest-ftmo` necessarily writes output, so do not call it from the preflight or emulate preflight via a temporary Parquet conversion. No changes to W1 timezone, quote, flag or gap rules, W2 writer, QD-002, pinned dependencies, CI, other modules, live gates or research eligibility.

Proposed CLI, with operator-supplied expected raw SHA-256 (case-insensitive 64 hex; no new dataset-specific constants):

```text
quantdata preflight-ftmo --ticks <local-tick-file> --bars <local-M1-file> --source-timezone ftmo_mt5_gmt2_us_dst_v1 --ticks-sha256 <64-hex> --bars-sha256 <64-hex>
```

- Stdout: one machine-readable JSON report, stderr: throttled progress (bytes/rows, elapsed); exit / aggregate `technical_status` strictly as frozen in the table below; no report may imply PASS on partial read. Operator may capture stdout locally. No output argument, staging, writer, network or filesystem writes by the command. No paths/rows/credentials in progress; bounded diagnostic counters and row ordinals only. No raw tick payload in Git/chat.
- Scan both local regular files in binary/read-only mode, strict UTF-8/no BOM/TAB/CRLF and exact headers (§9.2); no whole-file buffers or unbounded line reads. **Frozen physical-line limit: 65,536 bytes including CRLF, for every physical line including the header.** Use bounded binary reads (e.g. `readline(65_537)`) or equivalently capped incremental framing; if more than 65,536 bytes are returned or the capped frame exceeds that bound, abort immediately with `PHYSICAL_LINE_TOO_LONG`, aggregate `ABORT`, exit 2. Do not accumulate, drain, decode or parse an oversized row; do not emit its content. A 65,536-byte line is size-admissible but must still satisfy all other contract checks. Hash exact bytes of the same stream being validated in bounded chunks (or a reviewed equivalent ensuring hash corresponds to scanned bytes); compare expected SHA-256 and size/read byte count, record before/after file metadata and abort on detected mutation. Clearly mark hash/count/coverage incomplete after an early abort. Do not silently normalize source before hashing.
- Reuse `quantdata.ingest.rows.classify_row`, `QuoteState`, `map_source_to_utc`, existing constants/contract and reason codes. Read-only scan may use stdlib streaming; no need to import PyArrow just for structural checks. Do not duplicate source timezone or quote rules. Enforce exact tick millisecond and M1 second timestamp text as specified in §9.2 before parsing; verify chronology in both source clock and mapped UTC over all parseable rows (including rejected rows). Abort on frozen DST reject windows, out-of-range timestamp or disorder. Preserve order at equal timestamps; count equal timestamps and adjacent exact duplicate rows separately (not a global dedup claim; no rows removed).
- Tick scan: report source/accepted/rejected counts by existing reason, reconcile counts, valid/partial quote state, gap resets and stale-state observations. Report bounded gap statistics (counts, maximum duration, counts over 900s) on chronological source/UTC series and nearest observed timestamps on each side of the two frozen transition windows, plus coverage; no fabricated exchange/session calendar and no blanket weekend rejection. For each required transition, `COVERED` requires observations on both sides of the frozen rejected interval in that same file, and no observations within it; otherwise `NOT_COVERED` (or abort for an observation in a reject window). Required transitions are fixed for the registered pair: ticks require March and November 2026; M1 requires November 2026 only. M1 March is `NOT_APPLICABLE` because the registered M1 export interval starts 2026-09-14, after March; this is a declared scope exception, not successful coverage or an inference from observed rows. Do not shrink required scope based on missing/truncated observations. Any required `NOT_COVERED` fails the completed preflight. Unknown/non-registered coverage scope cannot silently be exempted; this amendment applies to the registered export pair. Row-level rejects are explicit quality findings, not a change to W2 dispositions. For preflight technical status, complete with row-level contract violations => FAIL requiring owner/reviewer disposition before conversion; no automatic repair.
- M1: independently check exact nine-column header, minute-aligned source timestamps and UTC, strictly increasing timestamps (equal-time duplicates count as M1 structural failures; a strictly earlier timestamp aborts as disorder), finite positive OHLC with low <= open/close <= high, nonnegative integer TICKVOL/VOL/SPREAD, count structurally invalid rows by reason. Report gaps, coverage, source identity/hash and temporal intersection with ticks; price basis UNKNOWN. No bar generation, cross-feed price comparison, or claim of matching prices (W4).

**Frozen aggregate status and exit (precedence top to bottom; both files are required):**

| Condition | `technical_status` | Exit |
|---|---|---:|
| Either required scan aborts or is incomplete, including invalid CLI/expected digest syntax, input/header/encoding errors, oversized physical line, source/UTC disorder, timestamp invalid/outside contract/in reject window, detected mutation or interruption | ABORT | 2 |
| Both scans complete, but either expected SHA-256 mismatches or byte counts do not reconcile | FAIL | 1 |
| Both scans complete, but any tick row is rejected, any M1 row is structurally invalid (including equal-time duplicates), either file contains zero valid rows, or row counts do not reconcile | FAIL | 1 |
| Both scans complete, but any required DST transition in either file is `NOT_COVERED` | FAIL | 1 |
| Both scans complete, expected SHA-256 matches each file, byte/row counts reconcile, both have valid rows, zero tick rejects and zero M1 structural failures, all required transitions `COVERED`, and no other contract violation | PASS | 0 |

An abort overrides an otherwise completed FAIL/PASS; a FAIL in either file overrides a PASS in the other. The M1 March `NOT_APPLICABLE` exemption above is the only registered transition exemption and does not satisfy a required transition. Equal tick timestamps and adjacent exact tick duplicates remain diagnostics, not automatic failures under the existing W2 rules. Report all observed completed-scan failure reasons, not just the first failing predicate; a technical non-PASS blocks progression. No conversion/research permission follows any status.

- Include per-file SHA-256/size, full-scan completion, first/last local & UTC stamps, checked counts, ordered/rejected status, gap/DST evidence, elapsed/throughput and measured process peak RSS (null with explicit reason if unavailable), aggregate `technical_status`, `rights_status: UNKNOWN`, `research_eligible: false`, `conversion_authorized: false`. PASS is technical only. No sample-derived claim of actual feed availability or rights.

Affected paths limited to `quantdata/src/quantdata/cli.py`, new `quantdata/src/quantdata/ingest/preflight.py` (plus narrowly scoped shared read-only helpers only if necessary), new/extended `quantdata/tests/test_preflight_ftmo.py`, `quantdata/README.md`, and this workplan. Preserve existing CLI and importer tests unchanged unless an actual direct regression is evidenced. Existing W2 functions must remain behaviorally unchanged.

### 11.2 Exit criteria and handoff

Offline fixtures only for implementation: both supplied schemas, sparse updates, equal-time/order/adjacent duplicate behavior, row-level reason reconciliation, exact timestamp text/UTC mapping, both DST reject windows and bounds, malformed M1 values, M1 alignment/duplicate times, missing/empty file/header, invalid encoding/newline, hash mismatch/mutation/interruption, completed tick or M1 structural FAIL (including duplicate M1 timestamp), each required transition NOT_COVERED => FAIL, registered M1 March NOT_APPLICABLE alone not a failure, aggregate ABORT-over-FAIL-over-PASS precedence and exact exit mapping, physical line at 65,536 bytes (size admissible) and 65,537 bytes (ABORT/2; including header), multi-block invariance and resource evidence; assert no writes/network/writer invocation; stdout JSON and stderr progress/exit contract. Run existing QD-002+W2 suite and new tests using existing approved environment, no install; report actual results and resource measurements. A fixture PASS never substitutes for the authorized local scan.

**Gate:** targeted external design review of §11 only on the exact new documentation head before implementation (ingestion/PIT, root AGENTS.md); afterward one local Cursor implementation on this same branch/PR, no automatic dispatch/cloud or parallel run. Targeted independent review of changed code and relevant CI on exact head before operator runs one authorized real read-only scan. No W1/W2 re-review absent direct regression; no extension of original repair budget without owner decision. Once the operator reports the full scan result, stop for separate rights/conversion decision. W3b conversion, W4 bars, W5 merge, R2 and QuantLab remain blocked/parked as previously defined.

**W3a design repair 1:** targeted REQUEST CHANGES on `799efd204b2d8c8bed4df3c3d2b7670329c467ef` ([review evidence](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/198#issuecomment-8130035141)); freeze aggregate status/exit and the 65,536-byte physical-line bound. No W1/W2 or code changes. Re-review these two blockers only on the next exact head.

### 11.3 Implementation status

Design APPROVE on `d4f1a6dc4619a47fedf6ab1623a7eb922918e5e7`. Local implementation adds `quantdata preflight-ftmo` and fixture tests only. Implementation head `9fe9ceb407c42ff7b8f759fd64d5977eeb7da7b8` received external REQUEST CHANGES for B1 partial abort diagnostics and B2 fixture coverage/measurements. Owner authorized one bounded B1/B2 repair.

Repair 1 evidence, synthetic fixtures only, Windows/CPython 3.14.4:
- Command: `python -m pytest quantdata/tests -q` then counted rerun `python -m pytest quantdata/tests --tb=short` → **90 passed in 9.59s** (84 previous + 6 B1/B2 tests).
- Representative PASS fixture: 5 tick rows / 262 bytes and 3 M1 rows / 248 bytes; `technical_status=PASS`, exit 0; elapsed **0.026 s**; peak RSS **49,463,296 bytes**.
- B1 tests cover known tick disorder ordinal 2 and M1 disorder ordinal 2, with file kind, bytes/counts, first/last timestamps, `ordered=false`, incomplete hash and unscanned file `started=false`.
- B2 tests cover interruption, contract-window bounds/out-of-contract, tick reject followed by M1 disorder ABORT/2, and invalid UTF-8 bytes.

Full real-file scan remains **NOT_RUN** pending targeted independent re-review of B1/B2. W3b conversion, W4, R2, training and merge remain blocked. PASS would still be technical only.


## 12. W4 — causal bars from verified local tick Parquet (2026-12-28)

**Owner decision:** approved starting narrow W4 ("ja") after W3b output verification. W3a and W3b technical PASS, exact approved code head `3140fedc24942e00bf4fb96023a371683ef71953`: [full preflight](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/198#issuecomment-8132121551), [tick conversion](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/198#issuecomment-8142432533), [output verification](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/198#issuecomment-8142516066). Operator-reported dataset ID `61ebef1a67ac6307e217486c1bc2bb9b2570724c89e6f2be70c76504dd68568d`: 310 daily Parquet files, 66,017,223 footer rows, 1,688,099,188 Parquet bytes, zero rejects, matching source and SHA256SUMS. No rerun or mutation of W3. Permission for this source is owner-reported, purpose-limited to QuantMetrics, revocable; original correspondence not independently authenticated. Implementation/fixture work approved; real derivation and publication remain separately gated.

### 12.1 Bounded operational addendum to approved §§4.3, 9.6–9.7 (targeted design review)

Objective: deterministic streaming conversion of existing canonical tick Parquet into usable causal M1/M5/M15/H1 research bars, with independent broker M1 overlap diagnostics. Reuse permanently in PowerShell; no agent in the data loop. Only `quantdata/`, same branch/PR, existing PyArrow 23.0.1. No new dependencies, second engine, network, R2, QuantLab/strategy work, source repair or changes to W1/W2/W3a. Existing tick dataset is immutable. New CLI (proposed freeze):

```text
quantdata build-bars --ticks-dataset <local-ftmo-v1-dir> --expected-dataset-id <64-hex> --ticks-sha256 <64-hex> --broker-m1 <original-M1-CSV> --broker-m1-sha256 <64-hex> --output <new-local-bars-dir> --source-timezone ftmo_mt5_gmt2_us_dst_v1
```

- Input contract: read the existing manifest, SHA256SUMS and tick partition inventory; verify manifest/output hashes, file lengths, actual footer row counts and dataset ID using W2 canonical identity; require correct source/schema/time contract, zero rejected rows for this W4 slice and exact source-row reconciliation. Validate chronological UTC sequence and source-row ordinals across ordered partitions/batches, retaining equal timestamps in source order. Fail closed on mismatch. The mandatory operator-supplied `--expected-dataset-id`, `--ticks-sha256`, and `--broker-m1-sha256` are case-insensitive 64-hex values. Require both the recomputed W2 tick-only dataset ID and `manifest.dataset_id` to match `--expected-dataset-id`, and `manifest.source_sha256` to match `--ticks-sha256`; independently hash broker M1 against `--broker-m1-sha256`. These external identity pins are mandatory even for an internally consistent dataset; do not infer them from the input directory. Mismatch aborts before output publication. For the actual registered run, use IDs and hashes from W3a/W3b evidence;  M1 file independently verify exact header/structure/source clock via W3a read-only helpers or equivalent reuse, without repeating the 66M-row CSV preflight. Use bounded batches, one open candle per timeframe, bounded writers and progress to stderr; JSON result/exit to stdout. No unbounded sort/materialization or full-file pandas. Reuse approved PyArrow only.
- **Bar semantics (do not change §9.6):** fixed UTC grid aligned on whole minutes/hour, half-open [open, close); explicit `ts_open_utc`, `ts_close_utc`, `available_at_utc=ts_close_utc` (assumed research availability; not observed feed latency). Conservative coverage-edge rule: only windows whose open >= first observed source tick UTC and close <= last observed source tick UTC; leading/trailing partially observed windows omitted and counts reported. No synthetic bar for missing window; no cross-gap fill. Use causal paired quote-state rows only where `quote_state_valid`; aggregate BID, ASK, MID separately, exact Decimal precision from tick schema; open/close in source order, high/low extrema; mid non-executable. Bar tick_count counts all source rows in its emitted window (including any incomplete quote-state observations, counted separately); report excluded rows/edge windows, gap-reset diagnostics and zero-valid windows separately with reconciled counters. Reject crossed/invalid canonical state inconsistencies, never reconstruct missing quote states.
- **Higher frames:** on UTC grid, OHLC exclusively from emitted completed M1 (first/max/min/last for each side). In addition to emitted M1 bars, stream bounded per-minute row-count summaries for every nonempty M1 window, including zero-valid M1 windows that emit no bar. Higher-frame `tick_count` sums **all source rows within that completed higher window**, including rows in zero-valid M1 windows; `zero_valid_m1_tick_count` records the subset from omitted zero-valid minutes. Do not invent OHLC or carry state for those minutes. Emit a higher bar only if the completed window contains at least one emitted valid M1. Record observed M1 count vs nominal 5/15/60, gaps and valid-state diagnostics. Omit leading/trailing incomplete higher windows under the same coverage rule; empty or wholly zero-valid higher windows omitted. No data available before each bar close. For M1 and independently each higher timeframe, reconcile total canonical source rows = sum of `tick_count` in emitted bars + source rows in completed but wholly zero-valid omitted windows + source rows in excluded edge windows. Zero-valid rows within an emitted higher bar are counted in its tick_count, not counted again in omitted-window total. Count source rows (including partial state) exactly once per timeframe, without requiring every nominal minute to exist. Example: one M5 with three ASK-only rows in a zero-valid M1 and seven rows in an emitted M1 has tick_count=10, zero_valid_m1_tick_count=3, observed_m1_count=1; OHLC comes from the seven-row minute only.
- **Broker M1 overlap:** UTC-map exact broker minute labels using frozen mapping and exact timestamp match to generated M1 openings; check broker input SHA, no assumption broker OHLC is BID. Compare OHLC against each BID/ASK/MID candidate separately using exact Decimal equality and absolute differences, unmatched/edge/missing counts; report candidate match rates with denominators and discrepancy classes, `BASIS_UNCONFIRMED` regardless of best numeric candidate. Compare tick-count vs TICKVOL separately; broker VOL not synthetic volume. Broker spread field is an integer of unconfirmed units; compare candidate closing spread (ask minus bid in price units) numerically only if units and convention are attested, otherwise report raw broker spread and candidate spread diagnostics separately, `SPREAD_UNIT_UNCONFIRMED`, no fabricated conversion or match-rate. Report price basis/units/time-label assumptions and uncertainty. Compare on observed overlapping complete windows only, no forward-fill/nearest join.
- **Outputs:** new sibling version directory e.g. `ftmo/bars-v1`, no modification of existing immutable `ftmo/v1`. Layout `bars/1m/`, `bars/5m/`, `bars/15m/`, `bars/1h/` with UTC-day Parquet partitions; one row per window with explicit UTC timestamps, typed bid/ask/mid OHLC, tick counts, coverage/gap fields; no implicit side. Exact decimal scale for MID permits half-ticks. Separate comparison report and quality report, dataset_manifest.json and SHA256SUMS, actual per-file bytes/rows/hashes and parent dataset ID + parent manifest hash + M1 raw hash, dataset identity = SHA-256 of canonical UTF-8 JSON (same W2 sorted-relative-path/hash encoding) over **bar Parquet partition files only**, across the four timeframe directories. Explicitly exclude comparison report, quality_report.json, manifest, SHA256SUMS and volatile fields from identity; all reports and manifest still get hashes in appropriate inventory/SHA256SUMS. For the same verified inputs and transform contract, output bar bytes/identity must be invariant to input batch size: deterministic ordered partitions/rows, fixed output row-group boundaries independent of read batches, pinned writer encoding/compression/settings and no volatile Parquet metadata. Record configuration/parent lineage separately. Record source/derived coverage, edge exclusions, missing intervals and timing/RSS/disk. Reconcile all counts; existing output denied, stage safely and publish atomically only on clean completion, no success manifest on abort, no deletion of unrelated paths. Data rights remain scope-limited; generated `research_eligible=false`, `availability_time_verified=false`; do not edit W3 manifest or grant cloud/training eligibility.

**Frozen outcome/status contract:** JSON contains `ok`, `technical_status` (PASS or ABORT), bounded reason codes, and on PASS the comparison status plus output identity. Exit 0 only after complete atomic publication; exit 2 on any abort, no newly published output and no success manifest. Existing output/input remains untouched. Cleanup only staging created by this invocation. An abort overrides any otherwise successful diagnostic.

| Case | Outcome / reason | Exit | Newly published output |
|---|---|---:|---|
| Input identity/hash/schema/ordering/count/integrity mismatch, invalid CLI or output collision | ABORT / INPUT_INTEGRITY or applicable specific reason | 2 | No |
| Invalid, duplicate or unordered broker M1 row, invalid timestamp/encoding or broker SHA mismatch | ABORT / BROKER_M1_INVALID or applicable specific reason | 2 | No |
| Any requested timeframe has zero emitted bars | ABORT / NO_BARS (name affected timeframe) | 2 | No |
| Valid sources, bars in all requested frames, no exact M1 overlap | PASS / OVERLAP_NONE; matched=0 and rates null, basis unconfirmed | 0 | Yes |
| Valid sources, bars in all frames, nonzero overlap including low/zero OHLC match rate | PASS / OVERLAP_REPORTED, actual match counts/rates and BASIS_UNCONFIRMED; no arbitrary threshold or research eligibility | 0 | Yes |
| Interrupted or unexpected failure | ABORT / RUN_INTERRUPTED or applicable specific reason | 2 | No |

No overlap or low match rate is a diagnostic, not validation of broker price basis; all completed runs retain research_eligible=false and availability_time_verified=false. A completed publication is local only, not permission for R2/training.

- Acceptance fixture tests: exact boundary ticks, equal timestamps and cross-batch/date partition order, sparse/gap/reset/partial quote state, leading/trailing windows, missing M1 minutes no fill, higher aggregation OHLC/count equivalence with hand-calculated fixture, Decimal half-ticks/spread, source lineage/integrity errors including an internally consistent but wrong dataset ID and correct ID with wrong expected source SHA, exact UTC M1 alignment including DST/overlap/unknown basis and spread-unit uncertainty, each outcome-table case (exit, status/reason and presence/absence of newly published output), zero-valid M1 with three omitted quote-state rows contributing to a higher bar count, source-row reconciliation independently per timeframe, output collision/interruption, batch invariance including identical bar dataset ID on two different read batch sizes, bounded memory+progress and no network/source writes. Verify all output checksums and footer counts on fixture; existing 90 tests remain unchanged/green. Measure representative multi-batch fixture rows/seconds/peak RSS; no real source open by agents. Actual source processing requires separate post-review operator authorization.

Affected paths limited to `quantdata/src/quantdata/cli.py`, new W4 modules under `quantdata/src/quantdata/`, W4 tests, README and this workplan. Preserve W2 `ingest-ftmo` tick-only behavior, W3a semantics and old fixture CLI. No additional issue/PR or parallel cloud run. One focused review of §12 new operational choices only, no reopening approved §9.6/W1/W2/W3. One local implementation after targeted APPROVE, actual tests and exact-head independent review, then separate operator-only real derivation decision. Existing repair-budget rules still apply; no automatic extra repair/merge. R2, QuantLab, research eligibility and live trading remain separately gated.

**W4 design repair 1 (2026-12-28):** owner-relayed targeted REQUEST CHANGES on `f8901a1f8381fafadcdda8f5f6b48befa2bfb3a8`: B1 external identity pins, B2 deterministic bar-only dataset identity, B3 full higher-frame tick counts and per-timeframe reconciliation, B4 explicit exit/outcome mapping. Only these blockers addressed; nonblocking observations recorded for later (explicit output-inside-input guard/test, coverage/gap field naming/types, spread-unit clarification, state-derived O/C comparison note). Existing immutability and quote-state constraints unchanged. No code/tests/real data run. Targeted re-review required on the exact new documentation head.

### 12.2 Implementation status

Design APPROVE on `8eac83594e1faf991abb631428af84701b0571e8`. Local fixture implementation adds `quantdata build-bars` only. Real derivation remains **NOT_RUN**.

Fixture evidence, Windows/CPython 3.14.4, PyArrow 23.0.1:
- Command: `python -m pytest quantdata/tests -q` then counted rerun `python -m pytest quantdata/tests --tb=short` → **99 passed in 14.96s** (90 previous + 9 W4 tests).
- Representative multi-batch hour fixture: 62 source ticks, batch size 8; `technical_status=PASS`, exit 0; 60 M1 bars and 1 H1 bar; elapsed **0.296 s**; peak RSS **112,402,432 bytes**; peak disk **36,011 bytes**.
- Output-inside-input, identity-pin mismatch, broker invalid/hash mismatch, NO_BARS, collision and interruption all abort without published output.

W1/W2/W3 modules unchanged. R2, training, research eligibility and merge remain blocked.

**W4 implementation repair 1 (2026-12-28):** owner-authorized B1–B4 only after REQUEST CHANGES on `df85553df2e8d0e0f4954c6144802fa96d558f2b`. Staging ownership is recorded only after successful mkdir; a pre-existing staging directory and `keep.txt` remain on OUTPUT_EXISTS. Comparison reports bounded OHLC absolute differences, discrepancy classes, edge vs missing counts, and separate raw broker spread plus candidate closing-spread diagnostics with `SPREAD_UNIT_UNCONFIRMED`. Quality reports missing/edge/zero-valid window counts, derived coverage and gap-reset diagnostics. Malformed TICKVOL aborts `BROKER_M1_INVALID`; malformed SHA256SUMS or a missing manifest checksum aborts `INPUT_INTEGRITY`; NO_BARS names the affected timeframe. Fixture tests cover hand-calculated higher-frame OHLC, edge counts, low/zero match-rate PASS, spread diagnostics and footer row counts. Nonblocking backlog remains parked. Real derivation remains **NOT_RUN**.

Repair 1 fixture evidence, Windows/CPython 3.14.4, PyArrow 23.0.1:
- Command: `python -m pytest quantdata/tests -q` then counted rerun `python -m pytest quantdata/tests --tb=short` → **103 passed in 15.88s** (99 previous + 4 W4 repair tests).
- Representative multi-batch hour fixture: 62 source ticks, batch size 8; `technical_status=PASS`, exit 0; 60 M1 bars and 1 H1 bar; elapsed **0.294 s**; peak RSS **112,308,224 bytes**; peak disk **38,453 bytes**.
- Foreign staging `keep.txt` preserved; malformed TICKVOL/SHA256SUMS/missing manifest checksum and NO_BARS abort with exit 2 and no new output.

**W4 implementation repair 2 (2026-12-28):** remaining B3 integrity mapping and M15 OHLC coverage only, baseline `a430d1b9199f4a15ad1a1cea3abca18c12ed4fbb`. Invalid dataset metadata inside `_verify_tick_dataset` now aborts `INPUT_INTEGRITY`: non-UTF-8 or UTF-16 `SHA256SUMS`/manifest, JSON-list manifest root, non-integer `rejected`/`accepted`, and invalid or overlong checksum paths. Existing specific reason codes are unchanged. Unexpected non-integrity exceptions are not remapped inside verification. `abs_diff_max` is documented as the maximum, across overlapping windows, of the sum of absolute open/high/low/close differences for that candidate side. Real derivation remains **NOT_RUN**.

Repair 2 fixture evidence, Windows/CPython 3.14.4, PyArrow 23.0.1:
- Command: `python -m pytest quantdata/tests -q` then counted rerun `python -m pytest quantdata/tests --tb=short` → **111 passed in 16.94s** (103 previous + 8 Repair 2 tests).
- Required regression tests, each PASS: `test_non_utf8_sha256sums_aborts_input_integrity`, `test_utf16_sha256sums_aborts_input_integrity`, `test_non_utf8_manifest_aborts_input_integrity`, `test_manifest_json_list_root_aborts_input_integrity`, `test_manifest_rejected_non_int_aborts_input_integrity`, `test_manifest_accepted_null_aborts_input_integrity`, `test_invalid_or_too_long_sha256sums_path_aborts_input_integrity`, `test_hand_calculated_m15_ohlc`. Targeted rerun: **8 passed in 3.06s**.
- Each integrity abort asserts `INPUT_INTEGRITY`, exit 2, no published output, and unchanged preserved files including `keep.txt`.
- Hand-calculated M15 UTC 01:00–01:15: bid 2000.10/2000.24/2000.10/2000.24, ask 2000.20/2000.34/2000.20/2000.34, `observed_m1_count=15`, four emitted M15 bars.

**W4 implementation repair 3 (2026-12-28):** owner-authorized one-time exception for the remaining B3 defect only, baseline `1009c9cb39f89b7d1b29ea1f83103c26cbf0ab07`. `_read_json` now maps `json.loads()` `ValueError`, including integer digit-limit failures, to `INPUT_INTEGRITY`. Unexpected programming-failure handling elsewhere is unchanged. Real derivation remains **NOT_RUN**.

Repair 3 fixture evidence, Windows/CPython 3.14.4, PyArrow 23.0.1:
- Command: `python -m pytest quantdata/tests -q` then counted rerun `python -m pytest quantdata/tests --tb=short` → **112 passed in 16.78s** (111 previous + 1 Repair 3 test).
- `test_manifest_5000_digit_integer_aborts_input_integrity`: PASS. A synthetic manifest with a 5000-digit integer aborts `INPUT_INTEGRITY`, exit 2, publishes no output, and leaves existing files including `keep.txt` unchanged. Targeted rerun: **1 passed in 1.85s**.
