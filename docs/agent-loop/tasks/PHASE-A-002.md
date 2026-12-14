# PHASE-A-002 — Durable-lock glossary smoke task

**task_id:** PHASE-A-002  
**parent_task_id:** null  
**status:** READY_FOR_AUTOMATED_INTAKE  
**execution_mode:** controlled_gate2_smoke  
**linked_issue:** 155  
**base_ref:** main  
**base_sha:** 6acecfc6ac7be6ec429155d3c798dfe6c1285e16  
**risk_class:** LOW — documentation only  
**objective:** Add one concise glossary definition for a durable task lock to the existing pilot glossary.  
**why:** Validate one bounded, docs-only Cursor intake and exact-SHA review cycle after the owner completes the Gate 2 preflight.  
**sources:** Use only the current repository workplan and intake workflow; no external sources.  
**allowed_paths:**
- `docs/agent-loop/pilot-glossary.md`
**excluded_actions:**
- Do not change any other path.
- Do not edit workflows, policies, agent instructions, or configuration.
- Do not add secrets, tokens, permissions, triggers, or labels.
- Do not change trading logic, account-risk rules, prop-firm rules, or data sources.
- Do not merge or push to main.
- Do not retry or repair this task; stop and report any ambiguity or out-of-scope request.
**acceptance_criteria:**
- The PR changes exactly `docs/agent-loop/pilot-glossary.md`.
- Add one short section titled “Durable task lock”.
- Explain that the lock is written before a Cursor create request, identifies the task and base SHA, and prevents an ambiguous start from being retried automatically.
- Use only behavior documented in the current repository; introduce no external claims.
- The result reports the full implementation SHA, changed path, CI outcome, and tests as NOT RUN (documentation-only).
**required_tests:**
- No code tests; record NOT RUN because this is documentation-only.
**deliverables:**
- One draft PR changing only the allowed glossary file.
- A result comment or artifact with task_id, base_sha, implementation SHA, changed paths, CI status, and tests NOT RUN.
- Exact-head review and read-only SHA-matched triage evidence outside the code PR head.
**review_required:** true
**owner_decisions:** none for this bounded documentation change.
**max_repair_rounds:** 0
**idempotency_key:** PHASE-A-002:6acecfc6ac7be6ec429155d3c798dfe6c1285e16
**budget:** One run per local calendar day. The per-task manual spend target is the account's monthly on-demand cap divided by 30; keep its exact amount in Cursor billing settings, not this public manifest. Check Usage & Billing before, during, and after the run. At the target, if spend cannot be checked, or if unexpected on-demand usage appears, apply `agent:stop` and start no more runs that day. Keep the existing fixed monthly on-demand cap unchanged; it limits monthly overage, not the spend of one run.

## Start gate

Do not apply `agent:ready` until the owner has confirmed the budget and stop procedure, verified the on-demand cap and the required Cursor credential and intake variable through their settings, and decided to start this exact task.