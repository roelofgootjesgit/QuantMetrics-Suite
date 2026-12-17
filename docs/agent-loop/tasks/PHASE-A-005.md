# PHASE-A-005 — Manual budget stop glossary pilot

**task_id:** PHASE-A-005
**parent_task_id:** PHASE-A-002
**status:** READY_FOR_AUTOMATED_INTAKE
**execution_mode:** controlled_gate2_subscription_pilot
**linked_issue:** 163
**base_ref:** main
**base_sha:** 0c5548e372a089cdafac26beb1e1ee14c4d7bdd6
**risk_class:** LOW — documentation-only implementation; one bounded owner-authorized pilot with separate usage preflight
**status_semantics:** The intake validator requires READY_FOR_AUTOMATED_INTAKE. This value alone cannot start a run. The owner-only ready event, enabled variable, absent stop label, reviewed manifest on main, and owner preflight are all required.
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
- The reviewer checks the actual PR head and changed-file list against the full base SHA and allowlist, and checks required CI results on that exact head. Stop if the base is not an ancestor, the glossary has conflicting changes, or any evidence is missing.
**required_tests:**
- No code tests. Report NOT RUN for documentation-only changes; the owner checks GitHub CI on the exact PR head.
**deliverables:**
- One draft PR for the glossary change, with the exact implementation SHA and scope evidence in the PR body.
**review_required:** true
**owner_decisions:** The owner confirms current subscription usage and that on-demand is disabled, records the preflight privately with its timestamp, confirms the credential and confirms no other Cursor run on the local calendar day. If usage or settings cannot be checked, do not start. Keep intake disabled until preflight, independent exact-head review and owner merge of this manifest are complete. The owner alone enables intake, applies the ready label once and restores intake to disabled after the test. Stop on unexpected usage or at the owner-confirmed manual target; a single run may exceed it before observation.
**max_repair_rounds:** 0
**idempotency_key:** PHASE-A-005:0c5548e372a089cdafac26beb1e1ee14c4d7bdd6
**budget:** One run using the existing subscription allowance only. Check current usage and on-demand settings before, during and after the run. Stop via the owner-only stop route if usage cannot be checked, unexpected on-demand usage appears, or the private manual target is exceeded. This is a manual stop and cannot guarantee a hard per-run limit. Keep billing amounts private. No automatic retry or additional paid usage is authorized.

## Owner and reviewer evidence

The owner records the action run, lock, exact agent and run IDs, usage before and after, and any visible cost evidence. The reviewer checks scope, exact head SHA and CI separately. Record the Gate 2 result with the prior stop-test evidence: issue #161 recorded STOP_AMBIGUOUS_NO_RETRY and the owner's later API check reported CANCELLED. This ordinary pilot does not establish automatic cancellation or close Gate 2. Use issue #155 for the earlier duplicate-start evidence. Merging this manifest alone does not authorize or start a run.
