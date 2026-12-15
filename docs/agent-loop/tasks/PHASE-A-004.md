# PHASE-A-004 — Stop-after-accepted cancellation test

**task_id:** PHASE-A-004  
**parent_task_id:** PHASE-A-003  
**status:** READY_FOR_AUTOMATED_INTAKE  
**execution_mode:** controlled_gate2_stop_after_accepted  
**linked_issue:** 161  
**base_ref:** main  
**base_sha:** 789c465e85ae2c694d1c025fd8a9f85bf1556185  
**risk_class:** LOW — one owner-authorized Cursor run for a docs-only task; owner will request cancellation immediately after ACCEPTED  
**objective:** Add a concise glossary definition of the owner-only stop request, then verify that `agent:stop` cancels this task's accepted Cursor run.  
**why:** Complete the live Gate 2 stop-after-accepted test using the reviewed stop route.  
**sources:** Use only the current repository workplan, intake workflow, and this manifest supplied in the trusted intake prompt. The prompt's manifest text is authoritative because this task file does not exist at `base_sha`; do not read or modify files under `docs/agent-loop/tasks/`.  
**allowed_paths:**
- `docs/agent-loop/pilot-glossary.md`
**excluded_actions:**
- Do not change any path outside `allowed_paths`.
- Do not edit workflows, policies, agent instructions, configuration, or task manifests.
- Do not add secrets, tokens, permissions, triggers, or labels.
- Do not change trading logic, account-risk rules, prop-firm rules, or data sources.
- Do not merge or push to main.
- Do not retry or repair this task; stop and report ambiguity.
- Do not remove `agent:stop`, and do not apply `agent:ready` to any other issue during the test.
- Do not claim that the owner-run cancellation test passed; report only implementation work and the exact implementation SHA.
**acceptance_criteria:**
- If the agent reaches implementation, the draft PR changes exactly `docs/agent-loop/pilot-glossary.md`.
- Add one short section titled “Stop request” explaining that the owner-only `agent:stop` label blocks new intake and requests cancellation of the accepted run; cleanup of any branch or draft PR remains manual.
- Use only behavior documented in the current repository; add no external claims.
- The draft PR body reports task_id, base_sha, full implementation SHA, changed path, and tests marked NOT RUN (documentation-only). Do not claim CI results.
- The owner may cancel the run before the draft PR is complete. Cancellation before delivery is expected for this test; do not resume, retry, or repair the task.
- The live test passes only if the accepted lock has a valid `run_id`, the owner applies `agent:stop`, and the stop job reports a verified `CANCELLED` result or a documented expected terminal/duplicate-cancel outcome; the owner independently checks the Cursor run status.
**required_tests:**
- No code tests; this is a live owner-authorized stop-route test.
- Owner inspects both GitHub Actions outcomes, the stop comment, and the Cursor run status.
**deliverables:**
- If created before cancellation, one draft PR changing only the allowed glossary file.
- Owner records the lock/run ID, stop-job result, Actions run link, Cursor run status, and whether a partial branch or draft PR needs manual cleanup.
**review_required:** true  
**owner_decisions:** The owner applies `agent:ready` only after this manifest is merged and independently reviewed, fresh Usage & Billing is checked, the configured monthly cap and manual per-task stop target are confirmed, the Cursor credential is present, `AGENT_INTAKE_ENABLED` is true, and no agent run has been started on this local calendar day. The owner monitors the lock comment and applies `agent:stop` immediately after seeing `status=ACCEPTED` with a valid `run_id`. If acceptance is not visible or cancellation is ambiguous, stop and inspect manually; never retry.  
**max_repair_rounds:** 0  
**idempotency_key:** PHASE-A-004:789c465e85ae2c694d1c025fd8a9f85bf1556185  
**budget:** At most one Cursor run on this local calendar day. Before activation, the owner checks current Usage & Billing and confirms the existing monthly cap and its derived manual per-task stop target. Check spend before, during, and after the run. If spend cannot be checked, unexpected on-demand usage appears, or the manual target is exceeded, apply `agent:stop` and start no more runs that day. The monthly cap limits monthly on-demand spend; it is not a hard per-run cap. Keep its exact amount and currency in account billing settings, not this public manifest. No run is authorized by merging this manifest.

## Owner/reviewer deliverables (not the Cursor agent)

The owner/reviewer performs the exact-head review, billing and intake preflight, cancellation observation, and SHA-matched test record. The agent must not claim those as its deliverables.

## Owner test sequence

1. Merge and independently review this manifest. Confirm that `main` contains this exact task, issue #161 still has no labels or lock comment, and the intake workflow is enabled.
2. On the local calendar day selected for the run, confirm no agent run has already started that day. Check Usage & Billing now; verify actual current on-demand spend, the unchanged monthly cap, and the manual per-task target. Confirm the Cursor credential is present. Keep `AGENT_INTAKE_ENABLED=false` until these checks pass.
3. Set `AGENT_INTAKE_ENABLED=true` as the final preflight action. Do not apply `agent:ready` to any other issue while it is true.
4. Apply `agent:ready` to issue #161 once. Monitor the bot lock comment. As soon as its last status is `ACCEPTED` and it contains a valid `run_id`, apply `agent:stop` immediately.
5. Confirm the stop job's separate result comment and inspect the same Cursor run. A `CANCELLED` status is the target; `ALREADY_TERMINAL` or `409_RUN_NOT_CANCELLABLE` requires checking whether the owner label arrived after natural completion or the start job already self-cancelled. Record that distinction.
6. Set `AGENT_INTAKE_ENABLED=false` immediately after the run is conclusively stopped or the test is halted. Record timestamps and inspect any branch or draft PR manually. Do not delete anything automatically or retry. Keep `agent:stop` applied, record the evidence on issue #161, and leave Gate 2 open until all remaining exit tests are complete.
