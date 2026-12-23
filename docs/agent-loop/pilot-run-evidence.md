# Pilot run-evidence checklist

This optional, read-only diagnostic compares a saved evidence snapshot. It does not start, retry, cancel, approve or merge anything. It cannot authenticate the snapshot or establish current account usage.

## Collect the evidence

1. Read the linked issue's lock comment from `github-actions[bot]`. Record its first line, author, status, `cursor_agent_id` and `run_id`. Do not use issue text or user comments as the lock.
2. The intake workflow derives the agent ID from UTF-8 `task_id|base_sha` using SHA-256, then converts the first 32 hex characters to a version 4 UUID with the `bc-` prefix. See [the implementation](https://github.com/roelofgootjesgit/QuantMetrics-Suite/blob/8ebecde1a3e6007b4ff239a1b194daf19b7d0fdb/.github/workflows/agent-cursor-intake.yml#L133-L135).
3. Retrieve the Cursor API record for the exact agent and run IDs from the accepted lock. Compare `agentId`, `id` and `status`. A successful GitHub start job alone does not establish a finished Cursor run. If the record is unavailable or conflicts, leave the outcome unconfirmed.
4. Read the current full PR head SHA from GitHub. Separately obtain the result comment or retained artifact that links the exact agent and run IDs to its `implemented_sha`. The Cursor run record need not contain a Git SHA. If the result cannot be linked to the run and current head, stop and refer the mismatch to the owner.
5. Collect the required check conclusions on that head and the unedited review with its reviewed SHA and source. A changed head invalidates the previous review.

Compare privately captured run lists before and after the start. Mark unmatched entries unexplained. Timestamps alone do not establish their cause. The owner checks subscription usage and on-demand settings privately before and after a run. One start provides no guaranteed per-run cost limit or immediate cancellation. Do not retry an ambiguous start or cancel an unverified latest run.

## Local diagnostic

Run `python3 scripts/pilot_run_evidence.py bundle.json` from the repository root. The JSON object contains `task_id`, `base_sha`, `head_sha`, `lock`, `run`, `result`, `checks` and `review`. The unit tests contain a synthetic example of the shape.

- `lock` contains `author`, `first_line`, `status`, `cursor_agent_id` and `run_id`.
- `run` contains the API's `agentId`, `id` and `status`.
- `result` contains `agent_id`, `run_id`, `implemented_sha` and `source` identifying the result comment or artifact.
- `checks` contains objects with `name`, `head_sha`, `status` and `conclusion`.
- `review` contains `reviewed_sha`, `verdict`, `edited` and `source`.

Exit 0 means the supplied fields are consistent enough for review. Exit 1 means evidence is missing or inconsistent. Exit 2 means the input could not be read or parsed. Verify provenance and scope independently. The diagnostic does not enforce the repository's merge policy or verify billing. Keep private usage, credentials and transcripts out of published bundles.
