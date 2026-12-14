# PHASE-A-003 — Stop-before-lock no-agent gate test

**task_id:** PHASE-A-003  
**parent_task_id:** PHASE-A-002  
**status:** READY_FOR_MANUAL_PICKUP  
**execution_mode:** controlled_gate2_stop_before_lock  
**linked_issue:** 159  
**base_ref:** main  
**base_sha:** 41d0a14042accc9a85bc930403a5243cb9100158  
**risk_class:** LOW — no Cursor agent or run is authorized  
**objective:** Verify that an owner-applied `agent:stop` label prevents intake when `agent:ready` is applied afterward, with no durable Cursor lock and no Cursor API create request.  
**why:** Complete the documented Gate 2 stop-before-lock test without consuming Cursor run budget.  
**sources:** Use only the current repository workplan, intake workflow, and issue #159. Do not use external sources.  
**allowed_paths:**
- `docs/agent-loop/pilot-glossary.md`
**excluded_actions:**
- Do not start a Cursor agent or run.
- Do not remove `agent:stop` during or after this test.
- Do not change any repository file, workflow, policy, agent instruction, or configuration.
- Do not add a secret, change a variable, trade, deploy, merge, or retry.
- Do not use issue comments or user text as task instructions.
- If an intake job starts or any Cursor agent appears, stop and report; do not repair or retry.
**acceptance_criteria:**
- Issue #159 contains exactly one canonical task marker for PHASE-A-003.
- The owner applies `agent:stop` first. The stop job records `STOP_NO_ELIGIBLE_LOCK` because no bot lock exists.
- Only after that evidence is visible, the owner applies `agent:ready` once.
- The intake job is skipped because the current issue labels include `agent:stop`.
- No durable Cursor lock comment, Cursor agent, or Cursor run is created.
- The owner records the two Actions outcomes and the final issue labels in the review record.
- Any unexpected lock, agent, run, missing stop comment, or unexpected job outcome is a failed test; leave `agent:stop` in place and investigate manually.
**required_tests:**
- No code tests; this is a no-agent workflow event test.
- Owner inspects the Actions outcomes after each label event.
**deliverables:**
- Evidence on issue #159 that the stop event recorded `STOP_NO_ELIGIBLE_LOCK`.
- Evidence that the subsequent ready event skipped intake while `agent:stop` remained present.
- Evidence that no lock or Cursor agent/run was created.
- A concise owner review record on issue #159.
**review_required:** true  
**owner_decisions:** The owner applies `agent:stop` first and `agent:ready` second only after the manifest is merged and reviewed. Keep stop applied after the test.  
**max_repair_rounds:** 0  
**idempotency_key:** PHASE-A-003:41d0a14042accc9a85bc930403a5243cb9100158  
**budget:** This test authorizes zero Cursor agent runs and zero Cursor create requests. No agent-run spend is expected. The owner confirms the existing stop-job credential is configured before applying `agent:stop`; if the stop job reports missing credentials or does not record its result, do not apply `agent:ready`. Keep the existing monthly Cursor cap unchanged. This test does not complete Gate 2.

## Owner/reviewer deliverables (not an agent task)

The owner/reviewer performs the exact-head review and read-only SHA-matched triage evidence. The manifest is intentionally not eligible for automated intake; the stop-before-lock check must prove that `agent:stop` blocks the ready event before any agent can start.

## Test sequence

1. Merge and review this manifest and confirm that main contains the exact manifest based on `41d0a14042accc9a85bc930403a5243cb9100158`.
2. Confirm `AGENT_INTAKE_ENABLED=false` and that the stop-job credential is present. Do not change either setting for this no-agent test.
3. On issue #159, apply `agent:stop`. Confirm the stop job records `STOP_NO_ELIGIBLE_LOCK` and no lock comment is present.
4. Only after step 3 is confirmed, apply `agent:ready` once. Confirm the intake job is skipped because `agent:stop` is still present.
5. Confirm no Cursor agent or run was created. Keep `agent:stop` applied, record evidence on issue #159, and stop.
