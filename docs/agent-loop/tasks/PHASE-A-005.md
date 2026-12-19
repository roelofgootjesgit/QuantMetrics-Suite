# PHASE-A-005 — Manual budget stop glossary pilot

**task_id:** PHASE-A-005
**parent_task_id:** PHASE-A-002
**status:** READY_FOR_AUTOMATED_INTAKE
**execution_mode:** controlled_gate2_subscription_pilot
**linked_issue:** 163
**base_ref:** main
**expected_glossary_blob:** d053390abb400557d75c20c7945b49e5ba03d6ba
**expected_workplan_blob:** 5ebffaff378ec65e7627913d7b97f401f0a47790
**base_sha:** 0c5548e372a089cdafac26beb1e1ee14c4d7bdd6
**risk_class:** LOW for the documentation change only. Operational cost and cancellation risk remain open. One authorized run limits the number of starts, not the cost or cancellation time.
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
- Use the workplan's budget paragraph. Explain the daily usage check and the check after each run, included versus on-demand usage, and actual spend if shown. State the monthly cap divided by 30 is a planning reference, stop on unexpected on-demand usage or unavailable usage, and a single run may exceed the reference. Do not claim a hard per-run cap or guaranteed cancellation.
- Include no account amounts, credentials, or unsupported claims.
- The draft PR modifies only the existing regular glossary file, with no rename, deletion, symlink or mode change. Its diff adds only the requested section. Report task_id, base_sha, full implementation SHA, changed path, and tests NOT RUN because this is documentation-only.
- An independent reviewer checks the complete diff, GitHub changed-file metadata and file mode against the allowlist, the full head SHA and base ancestry. Check test-and-demo and agent-path-policy on that exact head. Reject extra paths, renames, deletions, symlinks, mode changes, unsupported claims or changes outside the requested section. Stop if the base is not an ancestor, the glossary blob differs from expected_glossary_blob, or evidence is missing.
**required_tests:**
- No code tests. Report NOT RUN for documentation-only changes; the owner checks GitHub CI on the exact PR head.
**deliverables:**
- One draft PR for the glossary change, with the exact implementation SHA and scope evidence in the PR body.
**review_required:** true
**review_evidence:** A reviewer distinct from the PR author records the exact head SHA, verdict, reviewer identity and evidence reference outside the PR head. Missing, edited, stale or conflicting evidence blocks activation and merge.
**owner_decisions:** Keep intake disabled through independent exact-head review and owner merge. Before activation the owner checks Cursor Usage & Billing for the account used by the configured credential and verifies its monthly cap and that on-demand is disabled. If on-demand cannot be confirmed disabled, do not start. The owner privately records the timestamp, daily reference, observed usage, credential availability, stop-job availability and acceptance of the residual cancellation/cost risk. Verify the stop job is available on main and the credential is configured without exposing its value. This does not prove a live cancellation. Check active Cursor runs and confirm none are still running. If a run already started on the local calendar day, review cumulative daily spend against the planning reference before authorizing this run; do not start if the reference has been exceeded, unexpected on-demand usage appears, or usage cannot be checked. Verify issue #163 has one canonical marker and no ready or stop label. Compare the pinned base with current main. After merge confirm base ancestry and compare the glossary and workplan at base_sha and current main. Both revisions must match expected_glossary_blob and expected_workplan_blob respectively. The workflow starts from base_sha; merging the manifest advances main without changing that startingRef. If either source changed, ancestry fails, evidence is unavailable, or the stop route cannot be confirmed available, do not start. A changed base requires a new separately reviewed manifest and key; never retry an existing lock. Only after these checks may the owner enable intake and apply the ready label once. Restore intake to disabled after the test. During the run stop via the owner-only route as soon as the owner observes the daily planning reference reached, unexpected on-demand usage, or unavailable usage information. Before activation, review the unexplained PHASE-A-002 follow-up reported on PR #164 and verify that no automatic follow-up is configured for the intended Cursor integration. If this cannot be verified, do not start. Once the PHASE-A-005 agent ID is known, privately record its run list. Immediately before and after the owner merges the resulting agent PR, check that exact agent's run list for unexpected follow-ups. If an unexpected run appears, verify its identity and stop that exact run through an authorized owner route or manually in Cursor if available. Record its ID, timestamp, status and stop outcome privately, then check usage. Do not retry or assume cancellation succeeded.
**max_repair_rounds:** 0
**idempotency_key:** PHASE-A-005|0c5548e372a089cdafac26beb1e1ee14c4d7bdd6
**budget:** One run using the existing subscription allowance only. The private daily planning reference is the configured monthly cap for the Cursor account used by the workflow credential, verified in Usage & Billing before activation, divided by 30 as described in the workplan. If the account or cap cannot be verified, do not start. Check usage and on-demand settings before, during and after the run. If a check fails before starting, do not start. During the run, stop via the owner-only route as soon as the owner observes the reference reached, unexpected on-demand usage, or unavailable usage information. A single run may exceed the reference before observation and cancellation is not guaranteed. Keep usage, billing amounts and credentials in the owner's private record. Public evidence may contain only timestamps, task/run references and redacted pass/block results. No automatic retry or additional paid usage is authorized.

## Owner and reviewer evidence

The owner records the action run, lock, exact agent and run IDs, usage before and after, and any visible cost evidence privately outside the repository. Do not publish unredacted usage, screenshots, billing details or credentials in PRs, issues or logs. The owner posts only redacted pass/block results, timestamps and task/run references to issue #163. The independent reviewer checks scope, exact head SHA and CI separately and records the review reference outside the PR head. The owner records the Gate 2 decision on #163 with the observed stop outcome and prior stop-test evidence. Issue #161 recorded STOP_AMBIGUOUS_NO_RETRY and the owner's later API check reported CANCELLED. This ordinary pilot does not establish automatic cancellation or close Gate 2. Use issue #155 for the earlier duplicate-start evidence. Merging this manifest alone does not authorize or start a run.
