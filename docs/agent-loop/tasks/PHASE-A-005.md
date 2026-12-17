# PHASE-A-005 — Manual budget stop glossary pilot

**task_id:** PHASE-A-005
**parent_task_id:** PHASE-A-002
**status:** READY_FOR_AUTOMATED_INTAKE
**execution_mode:** controlled_gate2_subscription_pilot
**linked_issue:** 163
**base_ref:** main
**expected_glossary_blob:** d053390abb400557d75c20c7945b49e5ba03d6ba
**base_sha:** 0c5548e372a089cdafac26beb1e1ee14c4d7bdd6
**risk_class:** LOW — documentation-only implementation; one bounded owner-authorized pilot with separate usage preflight
**status_semantics:** READY_FOR_AUTOMATED_INTAKE is a parser requirement, not an activation control. The workflow checks the owner event, enabled variable, ready label and absence of the stop label. Owner preflight and review are procedural controls and must precede the owner ready event.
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
- The draft PR modifies only the existing regular glossary file, with no rename, deletion, symlink or mode change. Its diff adds only the requested section. Report task_id, base_sha, full implementation SHA, changed path, and tests NOT RUN because this is documentation-only.
- An independent reviewer checks the complete diff, GitHub changed-file metadata and file mode against the allowlist, the full head SHA and base ancestry. Check test-and-demo and agent-path-policy on that exact head. Reject extra paths, renames, deletions, symlinks, mode changes, unsupported claims or changes outside the requested section. Stop if the base is not an ancestor, the glossary blob differs from expected_glossary_blob, or evidence is missing.
**required_tests:**
- No code tests. Report NOT RUN for documentation-only changes; the owner checks GitHub CI on the exact PR head.
**deliverables:**
- One draft PR for the glossary change, with the exact implementation SHA and scope evidence in the PR body.
**review_required:** true
**review_evidence:** A reviewer distinct from the PR author records the exact head SHA, verdict, reviewer identity and evidence reference outside the PR head. Missing, edited, stale or conflicting evidence blocks activation and merge.
**owner_decisions:** Keep intake disabled through independent exact-head review and owner merge. Before activation the owner privately records timestamped usage, on-demand disabled, credential availability, stop-job availability and the residual cancellation/cost risk accepted by the owner. Check active Cursor runs and confirm no other run on the local calendar day. Verify issue #163 has one canonical marker and no ready or stop label. Compare the pinned base with current main. After merge the only allowed difference is this manifest, and the glossary must match expected_glossary_blob on both revisions. The workflow starts from base_sha, not the moving main ref. If main drifts, evidence is unavailable, the stop route cannot be confirmed available, or any check fails, do not start. A changed base requires a new separately reviewed manifest and key; never retry an existing lock. Only after these checks may the owner enable intake and apply the ready label once. Restore intake to disabled after the test. During the run stop via the owner-only route as soon as the owner observes the daily planning reference reached, unexpected on-demand usage, or unavailable usage information.
**max_repair_rounds:** 0
**idempotency_key:** PHASE-A-005|0c5548e372a089cdafac26beb1e1ee14c4d7bdd6
**budget:** One run using the existing subscription allowance only. The private daily planning reference is the verified monthly cap divided by 30 as described in the workplan. Check usage and on-demand settings before, during and after the run. If a check fails before starting, do not start. During the run, stop via the owner-only route as soon as the owner observes the reference reached, unexpected on-demand usage, or unavailable usage information. A single run may exceed the reference before observation and cancellation is not guaranteed. Keep usage, billing amounts and credentials in the owner's private record. Public evidence may contain only timestamps, task/run references and redacted pass/block results. No automatic retry or additional paid usage is authorized.

## Owner and reviewer evidence

The owner records the action run, lock, exact agent and run IDs, usage before and after, and any visible cost evidence. The reviewer checks scope, exact head SHA and CI separately. Record the Gate 2 result with the prior stop-test evidence: issue #161 recorded STOP_AMBIGUOUS_NO_RETRY and the owner's later API check reported CANCELLED. This ordinary pilot does not establish automatic cancellation or close Gate 2. Use issue #155 for the earlier duplicate-start evidence. Merging this manifest alone does not authorize or start a run.
