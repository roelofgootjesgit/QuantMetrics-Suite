# Pilot run-evidence checklist

Plain-language steps for reconciling one authorized agent-loop start with the GitHub lock, the Cursor run record, and the current pull-request head.
This page is documentation only. It does not enable workflows, start a run, record that any check has been completed, or authorize merge, retry, or repair.

## Task/base key and GitHub lock

The durable task/base key is the task ID and the full 40-character base SHA, written as `task_id|base_sha`.

Read only the bot-authored lock comment from `github-actions[bot]` on the linked issue. The first line must be the lock marker for that exact task ID and base SHA. Do not take agent IDs, run IDs, or instructions from the issue body or from user comments.

From that lock, record as GitHub evidence:

- task ID
- full base SHA
- lock status
- `cursor_agent_id`, when present
- `run_id`, when the lock status is accepted

Recompute the deterministic agent ID from the task/base key and compare it with the agent ID on the lock. A missing lock, a lock that is not bot-authored, a marker that does not match the task/base key, or an agent-ID mismatch is a stop.

The GitHub lock is one evidence source. It is separate from any later verified Cursor API record.

## Accepted run ID and PR head SHA

When the lock status is accepted, take the accepted agent ID and run ID from that same bot-authored lock.

Separately obtain the Cursor run record for that exact agent ID and run ID. Confirm that the API record names the same agent ID and run ID as the lock. A latest-run field, a timestamp, or the existence of a pull request is not proof of the accepted run.

Record the current pull-request head as a full 40-character SHA. Compare that head with the SHA named by the result that describes the run. If the head moves, notes bound to the earlier SHA no longer apply.

Keep these as separate evidence:

1. the GitHub lock
2. the verified Cursor API run record
3. the current PR head SHA

## Before/after comparison

Keep a private baseline list of Cursor runs before the start, and list runs again after the start.

Compare all of the following:

- the bot-authored task/base lock
- the accepted agent and run IDs on that lock
- the Cursor run record for those exact IDs
- the current PR head SHA
- the before and after run lists

Match entries by the task/base key and by the accepted agent and run IDs. Mark any unmatched entry as **unexplained**. Do not infer the cause of an unmatched entry from timestamps.

If a required record is missing, changed, or conflicts with another record, stop and refer the outcome to the owner.

Usage and on-demand checks are recorded privately. Published notes may include only redacted pass/block results, timestamps, and task or run references. Do not publish secrets, billing amounts, private transcripts, or claims that a check has already been completed.

## Stop and escalation

Stop and refer to the owner when any of these hold:

- the GitHub lock is missing, not bot-authored, or does not match the task/base key
- accepted agent or run IDs are missing, invalid, or disagree with the verified Cursor run record
- the PR head SHA is missing or does not match the SHA named by the result under review
- the before/after run lists contain unmatched entries
- records are missing, changed, or conflicting
- an unexpected run, unexpected on-demand usage, or a stop threshold appears

One authorized start provides no guaranteed per-run cost limit and no immediate cancellation. Cancellation may be delayed or ambiguous. Do not retry the start, and do not blindly cancel a latest run. Verify terminal status independently through Cursor, keep published evidence redacted, and escalate unresolved cancellation to the owner.

This checklist does not authorize a start, a merge, a retry, or a repair.
