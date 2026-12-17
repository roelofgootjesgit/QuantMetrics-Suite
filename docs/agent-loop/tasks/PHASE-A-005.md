# PHASE-A-005 — Manual budget stop glossary pilot

**task_id:** PHASE-A-005
**parent_task_id:** PHASE-A-002
**status:** READY_FOR_AUTOMATED_INTAKE
**execution_mode:** controlled_gate2_subscription_pilot
**linked_issue:** 163
**base_ref:** main
**base_sha:** 0c5548e372a089cdafac26beb1e1ee14c4d7bdd6
**risk_class:** LOW — documentation-only implementation; one bounded owner-authorized pilot with separate usage preflight
**objective:** Add a short “Manual budget stop” definition to the pilot glossary.
**why:** Clarify the existing manual usage stop for the controlled agent loop and collect evidence from one new pilot.
**sources:** Use only the current repository workplan and pilot glossary. Do not use external sources.
**allowed_paths:**
- `docs/agent-loop/pilot-glossary.md`
**excluded_actions:**
- Do not change any other path, including workflows, policies, agent instructions, configuration, or task manifests.
- Do not add credentials, permissions, labels, or triggers.
- Do not change trading, risk, execution, or data behavior.
- Do not merge or push to main.
- Do not retry or repair this task; stop and report ambiguity.
**acceptance_criteria:**
- Add one concise “Manual budget stop” section to the glossary.
- Describe the workplan's manual usage check, stop on unexpected on-demand usage or unavailable usage information, and the possibility that a single run exceeds a planning target.
- Include no account amounts, credentials, or unsupported claims.
- The draft PR changes exactly the allowed file and reports task_id, base_sha, full implementation SHA, changed path, and tests NOT RUN because this is documentation-only.
**required_tests:**
- No code tests. Report NOT RUN for documentation-only changes; the owner checks GitHub CI on the exact PR head.
**deliverables:**
- One draft PR for the glossary change, with the exact implementation SHA and scope evidence in the PR body.
**review_required:** true
**owner_decisions:** The owner confirms current usage, the subscription and on-demand settings, the existing manual stop target, credential availability and no other run on the local calendar day. Start only if no additional on-demand charges are enabled or expected. Keep intake disabled until preflight and independent exact-head review of this manifest are complete. The owner alone applies the ready label once and restores intake to disabled after the test.
**max_repair_rounds:** 0
**idempotency_key:** PHASE-A-005:0c5548e372a089cdafac26beb1e1ee14c4d7bdd6
**budget:** One run using the existing subscription allowance only. Check usage before and after the run. Stop if usage cannot be checked, unexpected on-demand usage appears, or the owner-confirmed manual target is exceeded. Keep billing amounts private. No automatic retry or additional paid usage is authorized.

## Owner and reviewer evidence

The owner records the action run, lock, exact agent and run IDs, usage before and after, and any visible cost evidence. The reviewer checks scope, exact head SHA and CI separately. Record the Gate 2 result with the prior stop-test evidence. Merging this manifest alone does not authorize or start a run.
