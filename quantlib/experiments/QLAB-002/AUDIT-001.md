# QLAB-002 — source, rights, and local-data audit

**Status: BLOCKED for real-data use. Design may proceed. Implementation waits on design review.**

Issue: [#191](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/191)  
Date: 2026-12-27  
Worktree: `C:\Users\Gebruiker\quantmetrics-suite-qlab-002`  
Branch: `research/qlab-002-xauusd-m5-adapter`  
Base: `origin/main` @ `d95f2b2727581dae5cf52db60042376bb8f40629`  
Importance: 3 (PIT / data adapter)

This audit is read-only. No Dukascopy download, no parquet/tick contents were opened, no credentials were read, and QD-003 was not resumed.

## Verdict

| Question | Result |
|---|---|
| Existing QuantData reusable? | Yes, for aware UTC parsing and Decimal checks only. QD-002 cannot certify vendor ticks, ASK, or a license. |
| Local Dukascopy files present in this suite checkout? | No. `quantbuild/data/market_cache/XAUUSD` is absent in this worktree and in the other suite checkouts inspected. |
| Local XAUUSD caches elsewhere on this machine? | Yes, BID OHLC parquet caches in older trees. Metadata only. |
| Paired bid/ask tick files found? | No. |
| Usage rights for QuantLab research on those files? | Not demonstrated. Real-data use is blocked. |
| Data quality / bid-ask of real files verified? | Not verified. Contents were not read because rights are unclear. |
| QD-003 | Parked. PR [#186](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/186) remains open. Not resumed. |

## QuantData (QD-002)

Read: `quantdata/README.md`, `quantdata/src/quantdata/contract.py`, `quantdata/src/quantdata/validation/timestamps.py`, `quantdata/src/quantdata/validation/engine.py`, `quantdata/src/quantdata/report.py`.

Facts:

- Contract is fixture-only: Dukascopy / `spot_xauusd` / `XAUUSD` / **BID** / `5m` `15m` `1h`.
- CSV header is `timestamp,open,high,low,close,volume`. There is no ASK column.
- `source_actual` is always `fixture`.
- `availability_time_verified` and `research_eligible` stay false even when structural validation passes.
- Aware timestamps are converted to UTC. That conversion is not vendor timezone attestation.
- Naive timestamps are denied.
- Prices use `Decimal` from original text.
- Duplicate timestamps fail closed.
- Synthetic calendar only; `vendor_sessions_claimed=false`.

Reusable after design review: `parse_aware_utc`, `parse_decimal`, fail-closed duplicate/invalid handling.  
Not reusable as a real-data certifier, tick reader, or bid/ask source.

The existing fixture `quantdata/tests/fixtures/xauusd_bid_5m_minimal.csv` is synthetic BID bars. It is not Dukascopy evidence.

## QD-003

Issue [#183](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/183) and PR [#186](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/186) remain the parked Parquet-store work. QLAB-002 does not rebuild that store and does not resume QD-003.

## Official Dukascopy source

Checked 2026-12-27:

- Export page: https://www.dukascopy.com/api/data/get/historical-data-export  
  Finding: the page offers historical quotes with bid and ask prices and volumes. Export availability is not a license.
- Terms: https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/  
  Findings quoted from the checked page:
  - use of the website is “solely for your own non-commercial use and benefit”
  - download is licensed “ONLY for your own personal, non-commercial use”
  - “The WEBSITE and the information contained therein may not be used to construct a database of any kind.”
  - automated collection without prior express written consent is forbidden
  - no separate historical-data license was found on the export page

No written Dukascopy permission for QuantLab research, derived M5 features, or a Qlib dataset was found. Owner approval cannot create those rights.

Because rights are unclear, this audit did not download data and did not open local market-file contents.

## Local availability, metadata only

Suite checkouts inspected:

| Path | Present |
|---|---|
| `C:\Users\Gebruiker\quantmetrics-suite-qlab-002\quantbuild\data\market_cache\XAUUSD` | no |
| `C:\Users\Gebruiker\quantmetrics-suite\quantbuild\data\market_cache\XAUUSD` | no |
| `C:\Users\Gebruiker\quantmetrics-suite-quantlib-001\quantbuild\data\market_cache\XAUUSD` | no |

Other local trees, filenames/sizes/mtimes only:

| Path | Size bytes | Last write UTC | Notes from path/docs, not from file contents |
|---|---|---|---|
| `C:\Users\Gebruiker\opclw_xauusd\data\market_cache\XAUUSD\5m.parquet` | 4,692,236 | 2026-02-15 | M5 cache exists outside the suite |
| `C:\Users\Gebruiker\opclw_xauusd\data\market_cache\XAUUSD\15m.parquet` | 1,874,346 | 2026-02-15 | |
| `C:\Users\Gebruiker\opclw_xauusd\data\market_cache\XAUUSD\1h.parquet` | 509,913 | 2026-02-15 | |
| `C:\Users\Gebruiker\quantbuildv1\data\market_cache\XAUUSD\15m.parquet` | 4,600,749 | 2026-04-23 | no `5m.parquet` in that cache folder |
| `C:\Users\Gebruiker\quantbuildv1\data\market_cache\XAUUSD\1h.parquet` | 1,336,449 | 2026-04-23 | |
| `C:\Users\Gebruiker\quantbuildv1\data\source_smoke_dukascopy\XAUUSD\5m.parquet` | 38,925 | 2026-03-25 | smoke file, not a research snapshot |
| `C:\Users\Gebruiker\Quantbuild_v2_multistrategy\data\raw\dukascopy\xauusd\M15\xauusd_m15_2024-06-01_2024-12-01.parquet` | 490,673 | 2026-04-01 | sidecar report names Dukascopy, XAU/USD, M15, **bid** |
| `C:\Users\Gebruiker\Edgelab_backup\Edgelab\data\market_cache\XAUUSD\5m.parquet` | 155,111 | 2025-12-03 | sidecar metadata lists 5m coverage 2025-11-03 to 2025-12-03; source not attested in that sidecar |

`quantbuild/scripts/fetch_dukascopy_xauusd.py` requests `OFFER_SIDE_BID` and writes OHLC parquet. That is BID bars, not paired bid/ask quotes.

No local `bi5` tick files and no local files with both bid and ask columns were found in the inspected trees.

MT5/Eightcap history files exist on this machine. They are a different broker source and are out of scope for this Dukascopy contract.

## Bid/ask and quality

The recorded adapter design requires paired bid and ask. Current reusable project data does not provide that:

- QD-002 fixtures: synthetic BID bars
- existing Dukascopy fetch path: BID OHLC
- inspected local caches: parquet bars, no demonstrated ASK series
- official export page: bid and ask are available from Dukascopy, but this audit did not download them

Quality checks required by the design (crossed quotes, gaps, UTC meaning, precision, coverage) cannot be run on real files until rights and an approved local path exist.

## Evaluator gap, read-only

- ADR-001 [#108](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/108) remains PROPOSED. No new backtest engine.
- M0.5 [#127](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/127) remains unresolved. Timestamp/causal audit is still open.
- Smallest later gap: a causal evaluator that fills at the next executable bid/ask after the decision, with spread counted once. Until that exists, only statistical predictions may be reported.

## Blockers

1. **BLOCKED — OWNER DECISION REQUIRED:** Dukascopy usage rights for local QuantLab research are not demonstrated.
2. **BLOCKED:** no approved local paired bid/ask source is available inside the suite checkout.
3. **Gate:** adapter implementation waits on high-impact design review of [`DESIGN-ADAPTER.md`](DESIGN-ADAPTER.md).

Safe next work: review the design, then implement the adapter on synthetic fixtures only.
