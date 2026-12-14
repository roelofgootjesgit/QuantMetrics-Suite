# PHASE-A-002 — Durable-lock glossary smoke task

**task_id:** PHASE-A-002  
**parent_task_id:** null  
**status:** READY_FOR_AUTOMATED_INTAKE  
**execution_mode:** controlled_gate2_smoke  
**linked_issue:** 155  
**base_ref:** main  
**base_sha:** d8e5c7158a2152f5e72a9acc86951711726932ba  
**risk_class:** LOW — documentation only  
**objective:** Add one concise glossary definition for a durable task lock to the existing pilot glossary.  
**why:** Validate one bounded, docs-only Cursor intake and exact-SHA review cycle after the owner completes the Gate 2 preflight.  
**sources:** Use only the current repository workplan and intake workflow; no external sources. The manifest text supplied in the task prompt is authoritative if the repository copy at `base_sha` is older; do not read or modify files under `docs/agent-loop/tasks/`.  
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
- The draft PR changes exactly `docs/agent-loop/pilot-glossary.md`.
- Add one short section titled “Durable task lock”.
- Explain that the lock is written before a Cursor create request, identifies the task and base SHA, and prevents an ambiguous start from being retried automatically.
- Use only behavior documented in the current repository; introduce no external claims.
- The draft PR body reports task_id, base_sha, the full implementation SHA, changed path, and tests marked NOT RUN (documentation-only). Do not claim a CI result; the owner checks GitHub CI after the PR is opened.
**required_tests:**
- No code tests; record NOT RUN because this is documentation-only.
**deliverables:**
- One draft PR changing only the allowed glossary file.
- In the draft PR body, report task_id, base_sha, full implementation SHA, changed paths, and tests NOT RUN.
**review_required:** true  
**owner_decisions:** none for this bounded documentation change.  
**max_repair_rounds:** 0  
**idempotency_key:** PHASE-A-002:d8e5c7158a2152f5e72a9acc86951711726932ba  
**budget:** One run per local calendar day. The per-task manual spend target is the account's monthly on-demand cap divided by 30; keep its exact amount in Cursor billing settings, not this public manifest. Check Usage & Billing before, during, and after the run. At the target, if spend cannot be checked, or if unexpected on-demand usage appears, apply `agent:stop` and start no more runs that day. Keep the existing fixed monthly on-demand cap unchanged; it limits monthly overage, not the spend of one run.

## Owner/reviewer deliverables (not the Cursor agent)

The owner/reviewer performs the exact-head review and read-only SHA-matched triage evidence outside the agent's draft PR. The agent must not represent these as its own deliverables.

## Start gate and controlled test sequence

Do not apply `agent:ready` until the owner has confirmed the budget and stop procedure, verified the on-demand cap and the required Cursor credential and intake variable through their settings, and decided to start this exact task.

For this first controlled Gate 2 experiment only, the owner may temporarily set `AGENT_INTAKE_ENABLED=true` after the preflight, then apply `agent:ready` once for the ordinary start. After confirming the accepted run and its draft PR, remove and reapply `agent:ready` exactly once while the durable lock exists, to verify no second agent is created. Expected proof: the Actions run says the durable lock already exists and intake is not repeated; no second lock comment appears; and Cursor shows no second agent. Then set `AGENT_INTAKE_ENABLED=false`. This is a controlled test, not Gate 2 completion.

Do not use this manifest for stop testing: stop-after-accepted would cancel the same run needed for the ordinary smoke test. Use separate docs-only manifests, separate issues, and fresh base SHAs for each live stop test: stop-before-lock (the stop label exists before ready, so intake is skipped and the stop job reports no eligible lock), stop-before-create (stop arrives after ready but before the start job's pre-create check), and stop-after-accepted. The first two should create no agent; stop-after-accepted creates a real run. Schedule any test that could create a run on a different local calendar day from the smoke run, and do not initiate more than one agent run per local calendar day. Record and review each task independently before activation.
