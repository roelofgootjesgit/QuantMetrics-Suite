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
**max_starts:** 1

**execution_mode:** controlled_gate2_subscription_pilot  
**status_semantics:** This status is a parser requirement only. At the pinned base, `agent-cursor-intake.yml` accepts an `issues.labeled` event only when `AGENT_INTAKE_ENABLED` is true, the actor and triggering actor are `roelofgootjesgit`, the label is `agent:ready`, and `agent:stop` is absent. Merging this file does not create that event. The parser requires this value to run the task. Keeping it permits a reviewed manifest to be used without a further status-only commit. It does not enforce preflight. Keep intake disabled until owner preflight and authorization are complete. No event is emitted by merging the manifest.

**objective:** Add a short, standalone pilot run-evidence checklist to `docs/agent-loop/pilot-run-evidence.md`.

**why:** Make a single authorized start easier to reconcile with the GitHub lock and Cursor run list, and make unexplained extra entries visible.

**proposal_evidence:** Issue #171 records the proposed scope. The owner requested preparation of the subscription-only pilot in the project conversation. The issue is a proposal, and a separate owner decision is required before starting.

**sources:** Only these files at `base_sha`. GitHub returned the following blob SHAs for the pinned base.
- `docs/agent-loop/WORKPLAN.md` — `5ebffaff378ec65e7627913d7b97f401f0a47790`
- `docs/agent-loop/pilot-glossary.md` — `d053390abb400557d75c20c7945b49e5ba03d6ba`
- `docs/agent-loop/tasks/PHASE-A-005.md` — `d7172c60bf9f796c9884edb1cf749b1fab8ffaad`
- `.github/workflows/agent-cursor-intake.yml` — `99331aa7d90af28bfde7268b945e97765b7bbd92` (read-only context)

**allowed_paths:**
- `docs/agent-loop/pilot-run-evidence.md`

**excluded_actions:**
- Do not modify any other file, workflow, policy, configuration, task manifest or agent instructions.
- Do not use external sources, credentials, broker access, trading or deployment.
- Do not merge, push to main, start another task, retry or repair this task.

**acceptance_criteria:**
- Create one Markdown document with sections for task/base key and GitHub lock, accepted run ID and PR head SHA, before/after comparison, and stop/escalation. Describe which evidence to compare.
- Describe a before/after comparison of the agent's run list. Mark unmatched entries as unexplained and refer them to the owner. Stop on missing or conflicting lock, run ID or head evidence and never infer a cause from timestamps alone.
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
- Before any start, the owner verifies the existing subscription, on-demand disabled, no active runs, the stop route and the intended integration's follow-up settings. Compare cumulative daily usage with the private planning reference of monthly cap divided by 30. Defer the start if the reference is reached, on-demand usage is unexpected or usage cannot be checked. Consider the uncertain cost of another run before authorizing it. If the remaining allowance cannot reasonably cover it, defer for owner review. The reference is not a hard cap. Record the unresolved extra entries from PHASE-A-005 and the residual risk privately.
- Authorize at most one start. The owner can request the `agent:stop` label on issue #171; the owner-only stop job attempts cancellation of the recorded run. Cancellation may be delayed or ambiguous. Inspect the result and never retry an ambiguous start.
- After the reviewed manifest is on main, verify that `base_sha` is an ancestor of current main and that the target file is absent. Main need not equal `base_sha`. The workflow starts from `base_sha`; the manifest key uses `task_id|base_sha` and the durable lock identifies the same pair in its marker. Verify the lock on issue #171 before any start. Only after the owner authorizes the single start, enable intake immediately before applying `agent:ready` once. Restore intake to disabled immediately after the event and verify the setting. The durable lock prevents another create for the same task and base; an ambiguous outcome requires inspection and no retry. If review requests changes after the run, use a separately owner-authorized task.
- Record the accepted ID and run-list snapshots privately before and after the start. If unexpected entries appear, stop further starts and investigate. Do not retry. Keep any published evidence redacted.
