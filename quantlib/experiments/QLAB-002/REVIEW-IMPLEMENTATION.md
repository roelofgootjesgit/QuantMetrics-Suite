# QLAB-002 — targeted independent Level-3 implementation review

**Verdict: REQUEST CHANGES**  
**Reviewed SHA:** `62023d067be85ca61a2bc47a215f1f12603b7231`  
**Reviewer:** independent Claude implementation review  
**Date:** 2026-12-27  
**PR:** [#192](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/192)

Scope was limited to causality, bid/ask integrity, data leakage, missing candles, and Qlib compatibility. The approved design on `f9c8803fbdc4bb974cc03a3e2330a014c9526b71` was not reopened.

| Axis | Result |
|---|---|
| Causality | PASS |
| Bid/ask integrity | PASS |
| Data leakage | PASS |
| Missing candles | FAIL |
| Qlib compatibility | PASS |

## Material blocker

**B1.** Complete empty M5 windows after the last quoted complete window are omitted from the calendar and from `missing_closes_utc`.

In `quantlib/xauusd_m5/aggregate.py`, the calendar ends at the last complete window that contains quotes. A later quote can prove that intervening empty windows are already complete. Example, confirmed on the reviewed SHA with synthetic quotes only: quotes at `00:01`, `00:04`, and `00:22` emit one bar at `00:05`, an empty missing list, and a calendar of only `00:05`. The `00:10`, `00:15`, and `00:20` windows are complete and empty, and should remain on the calendar as missing/NaN.

This does not fabricate prices and does not leak future quotes. It does break the approved missing-candle contract.

Minimal repair, not applied in this documentation revision: end the calendar at the last window known to be complete from `last_ts`, keep the unfinished tail unemitted, and add a regression test.

## Backlog (non-blocking)

- Qlib smoke currently uses a gap-free fixture.
- Qlib float32 bins are a research feature store; executable prices stay on the Decimal quote stream.
- A first window that starts mid-interval is not separately flagged.
- `incomplete_tail` is true whenever the last quote sits inside its window.
- Fixture prediction `model_id` / `data_id` are hard-coded.

This review is not merge approval and does not clear real Dukascopy data.
