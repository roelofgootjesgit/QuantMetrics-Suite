# QLAB-004 — dataset eligibility preflight

**Verdict: BLOCKED for real Parquet read, download, and training.**  
Issue: [#195](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/195)  
Date: 2026-12-27  
Worktree: `C:\Users\Gebruiker\quantmetrics-suite-qlab-002`  
Branch: `research/qlab-004-r2-bar-baseline`  
Base: `origin/main` @ `918ee3056711f3822b96afcfeefba41d0aabf635`

This preflight is read-only. Real Parquet contents were not opened. No R2 object was listed, downloaded, or written. No credentials were read or printed. QD-003 was not resumed.

## Verdict table

| Question | Result |
|---|---|
| R2 bucket/prefix independently inspected? | No. No owner-provisioned R2 access path was available in this session. |
| Local candidate manifest found? | Yes. `C:\Users\Gebruiker\quantmetrics-suite\quantresearch\data\qlab_xauusd_bars\dataset_manifest.json` |
| Local candidate M5 file found? | Yes. Size matches the manifest. Contents were not opened. |
| Vendor provenance confirmed for these exact bytes? | No. Manifest says `likely_vendor: Dukascopy` and lists unconfirmed items. |
| Third-party usage rights for QuantLab research demonstrated? | No. Owner confirmation of private storage/research is recorded and is not third-party rights. |
| Price basis stored in the files? | No. Manifest: `price_side_stored_in_files: null`. BID is inferred, not stored. |
| Timestamp timezone and open/close meaning verified from the files? | No. Index is timezone-naive. Open-label is inferred from a loader convention. |
| Real training authorized? | No. Separate data-gate approval is still required even after eligibility is cleared. |

## Concrete missing item / owner decision

**BLOCKED — OWNER DECISION REQUIRED:** documented third-party usage rights for the exact source bytes and this QuantLab research use, plus confirmed vendor identity, price side, and timestamp meaning for those same bytes.

Until that decision exists, QLAB-004 stays fixture-only. Do not relabel the candidate files as Dukascopy, BID, midpoint, or UTC-close.

## R2 access

Requested location:

- Bucket: `quantmetrics-data`
- Prefix: `research/xauusd/bars/opclw-v1/`
- Manifest object: `dataset_manifest.json`
- Candidate object: `XAUUSD/5m.parquet`

This session had no R2/S3 environment variables, no AWS/rclone/wrangler/s3cmd client, no `~/.aws` credentials/config, and no `boto3` in the existing Qlib 0.9.8 venv. Installing a new client would be a new dependency and was not done. The R2 manifest hash and object metadata were therefore not independently verified.

## Local candidate inspected without opening Parquet

| Item | Value |
|---|---|
| Local manifest path | `C:\Users\Gebruiker\quantmetrics-suite\quantresearch\data\qlab_xauusd_bars\dataset_manifest.json` |
| Local manifest bytes | 10136 |
| Local manifest SHA-256 | `951a62f8a001f3f1659edb270e976827059139585c79fd664cb693618ddb4869` |
| Manifest `dataset_id` | `qlab_xauusd_bars_opclw_v1` |
| Manifest `created_utc` | `2026-12-27T12:50:26.711533+00:00` |
| Local M5 path | `...\qlab_xauusd_bars\XAUUSD\5m.parquet` |
| Local M5 bytes | 4692236, matching `files.5m.bytes` |
| Local M5 mtime UTC | `2026-02-15T21:17:11.0870457Z` |
| Manifest-declared M5 SHA-256 | `1c02f39c5d8eaa7ef36012c0bd82cd527c9707bee45d934492a68d75258576f4` |
| M5 SHA-256 recomputed in this preflight? | No. Hashing would read the Parquet bytes. |

The original cache file `C:\Users\Gebruiker\opclw_xauusd\data\market_cache\XAUUSD\5m.parquet` has the same size and mtime. Byte identity was not recomputed here.

M15 and H1 files exist beside the M5 candidate. They are out of scope.

## Manifest claims, not independently re-validated

These statements come from the local manifest text. They are not a substitute for an approved Parquet read.

- Instrument declared: `XAUUSD`
- Bar type declared: OHLCV candles
- Price side declared by loader: `BID`
- Price side stored in files: `null`
- Timestamp index: naive, interpreted by the manifest as UTC wall time with timezone stripped
- Bar label declared: left / bar open time
- M5 coverage declared: 141258 rows, `2024-02-16 21:15:00` to `2026-02-13 21:55:00`
- Schema declared: `open, high, low, close, volume`; no bid/ask columns; no tick columns
- Manifest usage restriction: bar-based exploratory research only; not bid/ask ticks, executable quotes, or spread-aware fills

## Provenance

Manifest origin points at `C:\Users\Gebruiker\opclw_xauusd` and lists Dukascopy as likely, with these unconfirmed items still present:

- Parquet files contain no vendor, instrument, or offer-side metadata
- No fetch log records the exact command, request window, or BID/ASK side for these files
- `opclw_xauusd` documentation still describes Yahoo `GC=F` as a default fetch path
- BID is inferred from `scripts/fetch_dukascopy_xauusd.py` (`OFFER_SIDE_BID`), not stored in the files

Read-only script inspection confirms that `fetch_dukascopy_xauusd.py` can write `5m.parquet` with `OFFER_SIDE_BID` and a timezone-stripped index. That script is not a fetch log for the candidate bytes. Yahoo remains a documented path in the same project.

QLAB-002 [`AUDIT-001.md`](../QLAB-002/AUDIT-001.md) already recorded that local XAUUSD caches exist outside the suite and that vendor identity was not attested from file contents.

## Rights

Issue #195 records that the owner confirmed permission for private storage/research. The same issue states that owner confirmation alone does not establish third-party rights.

QLAB-002 checked Dukascopy terms on 2026-12-27 and found personal non-commercial restrictions, a prohibition on constructing a database, and no written QuantLab research license. No later written third-party permission was found in this preflight.

The manifest `usage_restriction.allowed` field is an owner-side research note. It is not a vendor license.

## Price basis and timestamps

The candidate files, according to the manifest, store one OHLC series and no bid/ask pair. If a later approved read confirms BID closes, the prediction target must be the BID-close log return, not midpoint. Unknown price basis must stay unknown.

If a later approved read confirms left/open labels, each bar close is `open_label + 5 minutes`. That shift is forbidden until timestamp semantics are verified. QLAB-003 features and labels use close time `t`.

Naive timestamps cannot be treated as verified UTC solely because a loader stripped timezone.

## What stays forbidden now

- Reading real Parquet contents
- Downloading or listing R2 objects
- Training on the candidate M5 file
- Fabricating ticks, bid/ask, spread, or quote count from bars
- Changing QD-003 eligibility flags
- Treating this preflight as data-gate approval

## Allowed next work

Fixture design and implementation may proceed after independent design review. Historical metrics stay unreported until the data gate is separately approved and a later authorized read succeeds.
