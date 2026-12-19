# Agent-loop pilot glossary

Plain-language terms for the Phase A manual Cursor → Claude → GPT review loop.
This page is documentation only; it does not enable workflows or triggers.

## Task ID

A stable string that names one bounded piece of work (for example `PHASE-A-001`).
Every result, review, and triage note for that work must repeat the same Task ID so humans can match them.

## PR head SHA

The full 40-character Git commit hash of the pull request branch tip at the moment of a result or review.
Reviews and triage must bind to this exact value. If the tip moves, the old review no longer applies to the new tip.

## Required check

A named CI or policy check that must pass on the reviewed SHA before the owner may treat the pilot step as complete.
For this docs-only pilot, required checks are whatever the repository already runs on the PR tip; no new workflow is introduced here.

## Stop condition

A hard halt: do not continue, repair, or merge when any of these hold — a changed path is outside the task allow-list; the result SHA, review SHA, and current PR head SHA do not match; repair rounds exceed the task limit; or the owner has not approved merge.
After a stop, report the mismatch and wait for an owner decision.

## Durable task lock

An issue comment the start job writes before a Cursor create request.
It identifies the task and the full base SHA.
An ambiguous start is not retried automatically: the lock remains, and intake is not repeated when that task and base SHA are already locked.

## Manual budget stop

The owner's manual usage halt for the controlled agent loop. Review Cursor Usage & Billing daily and after every run, recording included versus on-demand usage and actual spend if shown. The verified account-level monthly cap divided by 30 is a daily planning reference; keep the amount in billing settings, not this glossary. Stop starting runs for the day if that reference is exceeded, unexpected on-demand usage appears, or usage cannot be checked. This is monitoring, not a hard per-run cap: a single run may exceed the reference before review.
