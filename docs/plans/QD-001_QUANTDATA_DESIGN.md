# QD-001 — QuantData design and delivery plan

Status: PROPOSED — independent design review required. Issue #177.
Owner decision: QuantData is a module inside QuantMetrics-Suite, not a second Git repository or git submodule. Dukascopy first; local SSD plus private Cloudflare R2 as planned storage. No implementation, network access, ingestion, credentials, cost authorization or promotion in this PR.

## 1. Purpose and boundaries

A shared, reproducible historical-data service for QuantBuild and external Goldbump. QuantData owns acquisition, validation, versioned artifacts, manifests and read/export interfaces. QuantBuild owns decisions, QuantBridge execution, QuantLog events, QuantAnalytics analysis, QuantOS orchestration. Goldbump consumes an explicit versioned export; no direct coupling or replication of strategy logic. QuantData does not become a backtest engine or live market-data path. No new dependency on the execution modules. No modification of CI, AGENTS, live, broker, prop-firm rules or existing datasets.

## 2. Inventory on main

- `quantbuild/scripts/fetch_dukascopy_xauusd.py`: uses dukascopy_python, XAUUSD constant, BID OHLCV 5m/15m/1h, timezone canonicalizer and Snappy parquet; writes directly into legacy per-symbol/timeframe path. Default relative date range is unsuitable for reproducible snapshots; no persisted provenance in that script.
- `quantbuild/src/quantbuild/io/parquet_loader.py`: existing Dukascopy fetch and Parquet support; `ensure_data` returns cache with >100 rows before resolving research source. Thus a readable file or populated cache does not constitute validated provenance, complete coverage or safe research data. The module also contains live refresh; do not modify that path.
- `quantbuild/src/quantbuild/io/timezone_canon.py`: aware → UTC-naive storage, rejects naive without verified contract; explicitly does not attest vendor timezone/open-close semantics.
- `quantbuild/src/quantbuild/io/research_source_policy.py`: DATA-002 I3 spot XAUUSD policy excludes GC=F/yfinance and mixed/unknown source; I2 sidecar is independent.
- #133 DATA-002 remains open; #137 I2 persisted provenance and #139 I4 legacy quarantine are open at inventory time. #128 timestamp/causal audit is open. Do not mark any of those resolved by this design or alter their artifacts. Slice B and PROP-03 remain gated.
- `quantbuild/data/README_MARKET_CACHE.md`: existing cache path and DATA_PATH; leave existing inventory in place.
- Goldbump has an import validation core, but no real data transfer proven. Verify its exact CSV contract, supported timestamp and price-side fields and version before implementing the adapter.

Reuse the vendor library, established identity policy and timezone conversion behavior; do not clone the full legacy loader. QD-002 must inventory exact reusable interfaces and propose either a shared pure helper or local adapter with equivalent negative tests; no reverse dependency from QuantData to QuantBuild without separate review. Vendor adapter initially accepts explicit calendar ranges. Existing scripts remain unchanged. No legacy cache migration or trust upgrade by filename.

## 3. Layout and object lifecycle

Proposed module:
- `quantdata/src/quantdata/{sources,validation,storage,registry,cli}`
- `quantdata/tests/` synthetic fixtures, no provider calls by default.
- `quantdata/README.md`, dependency/config template, no real data/secrets in Git.

One configurable local root outside Git (local SSD; owner sets QUANTDATA_ROOT). No hard-coded workstation paths. Suggested logical keys (same relative paths on disk and remote):
```
raw/dukascopy/spot_xauusd/<kind>/<side>/year=YYYY/month=MM/<sha256>.<ext>
curated/dukascopy/spot_xauusd/<kind>/<side>/year=YYYY/month=MM/<sha256>.parquet
manifests/<snapshot_id>.json
reports/<run_id>.json
```
Raw means original acquired payload if preserved by the vendor adapter; if a library only exposes a decoded frame, label it a decoded source artifact, record the library/version and do not claim raw transport bytes. Curated Parquet uses compressed columnar storage (benchmark ZSTD vs existing Snappy). Start monthly partitions for OHLCV; evaluate daily vs monthly for future ticks based on measured object size, request volume, and query patterns. Do not create millions of small cloud objects. No full-history single CSV. CSV is a bounded compatibility export only.

Files and manifests immutable. Stage to a temporary file, validate schema and checksum, then commit under content-addressed paths using atomic local publication; manifest published last. A failed/interrupted run exposes no partial snapshot; retries reuse verified existing content, never overwrite different content under same identity. QD-003 must specify concurrency/no-clobber semantics and test concurrent publishers. A manifest is a versioned immutable mapping of partition objects, not a mutable latest pointer. Consume by explicit snapshot ID and time window; never infer authoritative data from directory listing alone. Snapshot ID derived from canonical stable manifest payload excluding volatile run timestamps and the ID itself. Keep timestamped execution records separate. No silent updates, auto fallback or deletion. Repairs produce new snapshots.

## 4. Data contract and eligibility

Phase 1: XAUUSD spot from Dukascopy, BID bars 5m/15m/1h where verified. Use explicit half-open UTC range [start,end); distinguish requested range from actual coverage. Proposed curated timestamp type UTC-aware; legacy UTC-naive only in adapter after contract verification. Bar open and close semantics, session/calendar, price scaling, volume units, vendor revision behavior and source terms must be recorded with evidence. A timezone conversion does not prove event timing. Do not infer volume represents centralized traded gold volume.

Minimum columns: timestamp (bar open instant only once verified), open, high, low, close, volume with explicit units and null policy. Separate event/bar close time or deterministic derived close with verified semantics; availability time unknown unless actually established. Never make a feature visible before close and justified availability boundary. Tick/ASK/bid-ask/spread data is subsequent separate contract; no synthetic spread declared observed. BID-only is not execution evidence. OHLCV cannot substantiate intrabar order or realized fills.

Manifest versioned schema: source_requested, source_actual, provider instrument ID, canonical instrument=spot_xauusd, symbol, single_source=true, data_kind, price_side, timeframe, requested range, actual first/last timestamp, acquisition UTC, schema and adapter versions, timestamp/price/volume contract ID and evidence hash, validation status, gap report, row counts, partition keys, byte sizes, SHA-256, transformation lineage and parent raw/decoded objects. Record explicit unknowns. Record backend location in operational metadata, not content identity. No credentials in metadata/errors.

Fail closed: unknown/mixed origin, GC=F/yfinance, wrong symbol/side, ambiguous timezone, missing or malformed numeric fields, NaN/infinite prices, nonpositive prices, invalid OHLC intervals, negative volume, conflicting duplicates, unexpected ordering or timestamps, unverified contract, incomplete coverage and checksum mismatch. Exact duplicate handling only when explicitly defined and counted; otherwise reject. Gaps are measured against a versioned trading-calendar assumption, not fabricated candles; unknown or unexplained gaps block the requested eligible range. Legitimate closures are reported separately. Data that lacks source-semantic proof can be retained as quarantined/unverified only, not eligible for research/exports. Synthetic fixtures clearly labeled and cannot be promoted. QD-002 may validate structurally using fixtures; real vendor attestation requires a separately approved bounded probe. No data licensing assumption: verify terms and private research/storage rights before actual download or remote replication; no redistribution.

## 5. Storage and large-file performance

Local-first processing with Parquet predicate/column pushdown and bounded batches; no loading all history into RAM. Local SSD cache stores selected verified partitions by checksum. R2 Standard private bucket is remote archive/replica, not a mounted random-access filesystem. Planned bucket name quantmetrics-data; account and credentials reported created by owner, not independently verified. Endpoint and secrets injected through environment or secret manager only; use bucket-scoped credentials, no public access, no delete capability where practical, no keys in Git, chat, logs, tests, URLs or CI output. QD-004 must confirm endpoint, credential scope, billing configuration and credential redaction. Default LOCAL_ONLY; no remote reads/writes unless explicitly opted in. Use S3-compatible client with bounded retry/backoff, streaming downloads and checksum verification; do not treat ETag as SHA-256. Remote publication must enforce no overwrite and manifest-last with verified object hashes; if conditions cannot be guaranteed, stop. Cached data is used offline only if entire requested snapshot slice is verified; missing or corrupted data fails explicitly. No silent redownload on a local-only run.

Owner wants to target R2 Standard free allocation (historically 10 GB-month, requests separately metered; QD-004 verify current terms and billing). Proposed conservative pilot cap: 8 GB decimal of project object bytes including staged copies/raw/curated/manifests, account-wide usage checked separately. No promise of zero cost: free tier is metered at account level, operations/retries and other buckets count. QD-004 must define operator-confirmed request budget, upload preflight including projected bytes, multipart overhead, retention, reserve, concurrent writers, and STOP if accounting uncertain. First test one small synthetic file in dedicated prefix; only with owner-approved access and cost envelope. No bulk download, sync, paid datasets or recurring schedule by default. Local-only remains fully supported.

Benchmark proposal (QD-004): deterministic fixture replay plus separate approved real sample; 1-day/1-month/1-year windows as available. Compare cold remote, warm local, local-only, CSV baseline, and Parquet row/column filtering. Record exact dataset ID, hardware, software, file count, rows read, bytes stored/transferred, request counts, wall time median/p95 over >=5 trials, peak RSS, checksum/row equality. Compare Snappy and ZSTD; no guaranteed speed before measurements. Document throughput, projected capacity and request costs from measured inputs; owner accepts expansion separately. No unapproved extra services.

## 6. Sprint plan and promotion gates

| Task | Deliverable | Acceptance gate |
|---|---|---|
| QD-001 | This design/inventory | Independent Claude design review bound to exact head; owner merge authorization |
| QD-002 | Local-only source/validation adapter + bounded isolated fixture import CLI | Negative schema, range, origin, price/side, DST/naive, incomplete coverage, duplicate, error/retry tests; no network calls or live paths; source-contract unknown never eligible; draft PR and independent review |
| QD-003 | Immutable Parquet store + manifest registry + verified window reader | Atomic/failed/concurrent publish, checksum mismatch, idempotency, exact window boundaries, repeatable ID, partial cache and quarantine tests; no real cloud calls; independent review |
| QD-004 | Optional R2 backend, cache, measured performance and budget guards | Mock tests; owner-approved bounded real synthetic R2 probe separately, read back hash/bytes, no credentials logged; benchmark evidence; no bulk ingestion; independent review |
| QD-005 | QuantBuild read-only research adapter and Goldbump versioned export | Depends on DATA-002 and timestamp/causal gates relevant to use; reconcile provenance schema with #137/#139; adapter tests, exact rows, UTC semantics, no leakage, no fallback, no live module change; independent review |
| QD-006 (proposed, separate issue) | Real Dukascopy pilot then staged historical coverage | Owner-approved exact UTC range and budget after terms/vendor-contract review; real evidence report, gaps and bytes; expand only after gate; no model promotion |

Implementation tasks require one scoped issue/spec and draft PR each; no parallel mutation of legacy files or implicit CI path-policy change. If a necessary new module or path is blocked by repository automation, stop for owner approval and separate governance task rather than bypass. Tests in fixtures do not establish data suitability. Real provider probes and R2 probes are separate from CI; live/strategy execution is out of scope. Use GPT design → Claude independent review → Cursor implementation → exact-head independent review → owner merge. Review failures stop after at most two bounded repair rounds per policy; no automatic paid runs, credential/billing changes, or unattended retries. All evidence linked to task, commit SHA, dataset snapshot ID, config hash and run ID. No trading edge is claimed.

## 7. Review questions

Claude: challenge whether immutable publication and source identity can be guaranteed on each backend; flag any data-contract/PIT loopholes, collision/partial-write risk, duplicate legacy implementation, missing denial tests, project path-policy or DATA-002 dependencies, unsafe cloud budget assumptions, and inappropriate Goldbump/QuantBuild boundaries. Return APPROVE / REQUEST CHANGES / BLOCKED bound to the exact PR head with concrete blockers and acceptance checks. This is a design review only.
