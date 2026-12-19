# PHASE-A-006 — Controlled run-evidence pilot

**status:** READY_FOR_AUTOMATED_INTAKE  
**task_id:** PHASE-A-006  
**parent_task_id:** PHASE-A-005  
**linked_issue:** 171  
**base_ref:** main  
**base_sha:** e39ae490760e01645a2f1551749229a5c455a5e3  
**risk_class:** LOW for documentation only; operational usage and duplicate-start risks remain open.  
**idempotency_key:** PHASE-A-006|e39ae490760e01645a2f1551749229a5c455a5e3  
**max_repair_rounds:** 0

**execution_mode:** controlled_gate2_subscription_pilot  
**status_semantics:** This status is a parser requirement only. The owner must complete preflight, approve the manifest and apply the linked issue label after merge. No run is authorized by this file or its merge.

**objective:** Add a short, standalone pilot run-evidence checklist to `docs/agent-loop/pilot-run-evidence.md`.

**why:** Make a single authorized start easier to reconcile with the GitHub lock and Cursor run list, and make unexplained extra entries visible.

**sources:** Only these files at `base_sha`.
- `docs/agent-loop/WORKPLAN.md`
- `docs/agent-loop/pilot-glossary.md`
- `docs/agent-loop/tasks/PHASE-A-005.md`

**allowed_paths:**
- `docs/agent-loop/pilot-run-evidence.md`

**excluded_actions:**
- Do not modify any other file, workflow, policy, configuration, task manifest or agent instructions.
- Do not use external sources, credentials, broker access, trading or deployment.
- Do not merge, push to main, start another task, retry or repair this task.

**acceptance_criteria:**
- Create one short Markdown document describing how to correlate the authorized task/base key, GitHub lock, accepted run ID and current PR head SHA.
- Describe a before/after comparison of the agent's run list. Mark unmatched entries as unexplained and refer them to the owner. Never infer a cause from timestamps alone.
- State that usage and on-demand checks are recorded privately, and that one start does not guarantee a per-run cost limit or immediate cancellation.
- Include no secrets, billing amounts, private transcripts or claims of completed checks.
- The draft PR changes only the allowed file. Report task ID, full base and head SHAs, changed path and tests. Do not mark the PR ready or merge it.

**required_tests:**
- Documentation only. Report code tests NOT RUN with a reason. Check `test-and-demo` and `agent-path-policy` on the exact PR head.

**deliverables:**
- One draft PR for the document, plus the exact-head result and CI evidence.

**review_required:** true  
**review_evidence:** Independent review of the complete diff, changed-file metadata and mode, base ancestry and checks, bound to the exact head SHA. GPT triage is read-only.

**owner_decisions:**
- The owner requested preparation of this pilot linked to issue #171. Independent review and the owner's merge decision remain required. This manifest and its merge grant no execution authority.
- Before any start, verify the existing subscription, on-demand disabled, daily usage within the private planning reference, no active runs, the stop route and the intended integration's follow-up settings. Record the unresolved extra entries from PHASE-A-005 and the residual risk.
- After the reviewed manifest is on main, verify base ancestry and that the target file is absent. Only the owner may enable intake and apply `agent:ready` once. Disable intake after the test.
- Record the accepted ID and run-list snapshots privately before and after the start. If unexpected entries appear, stop further starts and investigate. Do not retry. Keep any published evidence redacted.
