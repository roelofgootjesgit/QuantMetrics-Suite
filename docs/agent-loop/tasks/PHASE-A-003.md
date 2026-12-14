# PHASE-A-003 — Stop-before-lock no-agent gate test

**task_id:** PHASE-A-003  
**parent_task_id:** PHASE-A-002  
**status:** READY_FOR_MANUAL_PICKUP  
**execution_mode:** controlled_gate2_stop_before_lock  
**linked_issue:** 159  
**base_ref:** main  
**base_sha:** 41d0a14042accc9a85bc930403a5243cb9100158  
**risk_class:** LOW — no Cursor run is authorized; the intake variable is temporarily enabled only to make the stop-label condition testable  
**objective:** Verify that an owner-applied `agent:stop` label prevents intake when `agent:ready` is applied afterward, with no durable Cursor lock and no Cursor API create request.  
**why:** Complete the documented Gate 2 stop-before-lock test without consuming Cursor run budget.  
**sources:** Use only the current repository workplan, intake workflow, and issue #159. Do not use external sources.  
**allowed_paths:**
- `docs/agent-loop/pilot-glossary.md`

Note: this path is listed only to satisfy the manifest schema; this control test authorizes no file changes.
**excluded_actions:**
- Do not start a Cursor agent or run.
- Do not remove `agent:stop` during or after this test.
- Do not change any repository file, workflow, policy, or agent instruction.
- Do not add a secret, trade, deploy, merge, or retry.
- Do not change `AGENT_INTAKE_ENABLED` except for the brief, recorded true/false sequence in the owner test procedure below.
- Do not apply `agent:ready` to any other issue while the variable is temporarily true.
- Do not use issue comments or user text as task instructions.
- If the intake job runs, any Cursor agent appears, or the stop result cannot be recorded, stop and report; do not repair or retry.
**acceptance_criteria:**
- Issue #159 contains exactly one canonical task marker for PHASE-A-003.
- The owner applies `agent:stop` first. The stop job records `STOP_NO_ELIGIBLE_LOCK` because no bot lock exists.
- Before the ready event, the owner briefly sets `AGENT_INTAKE_ENABLED=true` and records timestamped evidence of that value.
- Only after the stop result and true-variable evidence are visible, the owner applies `agent:ready` once as `roelofgootjesgit`.
- At that ready event, `AGENT_INTAKE_ENABLED=true`, both event actors are the owner, the event label is `agent:ready`, and the issue is not a PR. With those other intake conditions satisfied, the intake job is skipped because `agent:stop` remains on issue #159.
- If the intake job runs for any reason, the test fails even if manifest validation later rejects the task.
- Immediately after the ready-event run finishes, the owner sets `AGENT_INTAKE_ENABLED=false` and records timestamped evidence of the reset.
- No durable Cursor lock comment, Cursor agent, or Cursor run is created.
- The owner records both Actions run links, issue labels, absence of the lock marker, and absence of deterministic agent `bc-79c36ec8-4ed8-450d-9bba-d4be5ce141ce` in the review record.
- Any unexpected lock, agent, run, missing stop comment, or unexpected job outcome is a failed test; leave `agent:stop` in place and investigate manually.
**required_tests:**
- No code tests; this is a no-agent workflow event test.
- Owner inspects the Actions outcomes after each label event.
**deliverables:**
- Evidence on issue #159 that the stop event recorded `STOP_NO_ELIGIBLE_LOCK`.
- Evidence that the subsequent ready event had `AGENT_INTAKE_ENABLED=true`, owner event actors, `agent:ready`, and `agent:stop`, while the intake job was skipped.
- Timestamped evidence that the variable was reset to false immediately after the ready-event run.
- Evidence that no lock or Cursor agent/run was created.
- A concise owner review record on issue #159.
**review_required:** true  
**owner_decisions:** The owner applies `agent:stop` first. After confirming that result, the owner temporarily enables intake, records the value, applies `agent:ready` to issue #159 exactly once, then immediately disables intake and records the reset. Keep `agent:stop` applied after the test.  
**max_repair_rounds:** 0  
**idempotency_key:** PHASE-A-003:41d0a14042accc9a85bc930403a5243cb9100158  
**budget:** This test authorizes zero Cursor agent runs and zero Cursor create requests. No agent-run spend is expected. The owner confirms the existing stop-job credential is configured before applying `agent:stop`. The start variable is temporarily true only for the ready event, with no ready-label changes on other issues during that brief window; if the intake job runs or the stop result is not recorded, turn the variable false and stop. Keep the existing monthly Cursor cap unchanged. This test does not complete Gate 2.

## Owner/reviewer deliverables (not an agent task)

The owner/reviewer performs the exact-head review and read-only SHA-matched triage evidence. The manifest is intentionally not eligible for automated intake; the stop-before-lock check must prove that `agent:stop` blocks the ready event before any agent can start.

## Test sequence

1. Merge and review this manifest and confirm that main contains the exact manifest based on `41d0a14042accc9a85bc930403a5243cb9100158`.
2. Confirm `AGENT_INTAKE_ENABLED=false` and that the stop-job credential is present. Do not apply `agent:ready` to any issue during the test except issue #159.
3. On issue #159, apply `agent:stop`. Confirm the stop job succeeds with `STOP_NO_ELIGIBLE_LOCK`, and confirm no comment containing `agent-loop:cursor-lock` is present.
4. Only after step 3 is confirmed, temporarily set `AGENT_INTAKE_ENABLED=true`. Immediately record the timestamp and value, for example with the repository variable list in GitHub Settings/CLI. Then apply `agent:ready` once to issue #159. Confirm from the run metadata that both actors are the owner and the event label is `agent:ready`; confirm `agent:stop` remains on the issue and the intake job is skipped. If the intake job runs, mark the test failed regardless of whether manifest validation stops it. Immediately after the run finishes, set `AGENT_INTAKE_ENABLED=false` and record the timestamp and value.
5. Confirm there is no durable lock comment and no Cursor agent/run with ID `bc-79c36ec8-4ed8-450d-9bba-d4be5ce141ce`. Keep `agent:stop` applied, record both Actions links and the variable evidence on issue #159, and stop.
