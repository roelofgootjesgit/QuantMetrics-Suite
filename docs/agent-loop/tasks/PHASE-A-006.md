# PHASE-A-006 — Controlled run-evidence pilot

**status:** PROPOSED_OWNER_REVIEW  
**task_id:** PHASE-A-006  
**parent_task_id:** PHASE-A-005  
**linked_issue:** 171  
**base_ref:** main  
**base_sha:** e39ae490760e01645a2f1551749229a5c455a5e3  
**risk_class:** LOW for documentation only. Operational cost and duplicate-start risks remain open.  
**idempotency_key:** PHASE-A-006|e39ae490760e01645a2f1551749229a5c455a5e3  
**max_repair_rounds:** 0
**max_starts:** 1

**status_semantics:** This proposal is rejected by the current intake parser. Merging it does not authorize or start a run. A separate owner-authorized and independently reviewed change must promote the exact manifest to `READY_FOR_AUTOMATED_INTAKE` before intake can be considered. Promotion alone does not authorize a start.

**proposal_evidence:** [Owner redesign decision recorded by ChatGPT](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/171#issuecomment-7875672674). This decision covers preparation of the neutral proposal only. Issue #171 remains a proposal and carries no ready label.

**objective:** Add a standalone pilot run-evidence checklist to `docs/agent-loop/pilot-run-evidence.md`.

**why:** Make a single authorized start easier to reconcile with the GitHub lock and Cursor run list, and make unexplained entries visible.

**sources:** Only these files at `base_sha`. The workflow is read-only context.
- `docs/agent-loop/WORKPLAN.md` — `5ebffaff378ec65e7627913d7b97f401f0a47790`
- `docs/agent-loop/pilot-glossary.md` — `d053390abb400557d75c20c7945b49e5ba03d6ba`
- `docs/agent-loop/tasks/PHASE-A-005.md` — `d7172c60bf9f796c9884edb1cf749b1fab8ffaad`
- `.github/workflows/agent-cursor-intake.yml` — `99331aa7d90af28bfde7268b945e97765b7bbd92`

**allowed_paths:**
- `docs/agent-loop/pilot-run-evidence.md`

**excluded_actions:**
- Do not modify any other file, workflow, policy, configuration, task manifest or agent instructions.
- Do not use external sources, credentials, broker access, trading or deployment.
- Do not merge, push to main, start another task, retry or repair this task.

**acceptance_criteria:**
- Create one Markdown document with sections for the task/base key and GitHub lock, accepted run ID and PR head SHA, before/after comparison, and stop/escalation.
- Describe how to compare the accepted ID and lock with the current PR head. Stop on missing or conflicting evidence. Mark unmatched run entries as unexplained and refer them to the owner without inferring cause from timestamps.
- State that usage and on-demand checks are recorded privately. One start provides no guaranteed per-run cost limit or immediate cancellation.
- Include no secrets, billing amounts, private transcripts or claims of completed checks.
- Open one draft PR changing only the allowed file. Report task ID, full base and head SHAs, changed path and tests. Do not mark the PR ready or merge it.

**required_tests:**
- Documentation only. Report code tests NOT RUN with a reason. Check `test-and-demo` and `agent-path-policy` on the exact PR head.

**deliverables:**
- One draft PR for the document, plus the exact-head result and CI evidence.

**review_required:** true  
**review_evidence:** Independent review of the complete diff, changed-file metadata and mode, base ancestry and checks, bound to the exact head SHA. GPT triage is read-only.

**owner_decisions:**
- The owner authorized redesign of this proposal only. Independent review and the owner's merge decision remain required. No run is authorized by this file or its merge.
- Before promotion, record the owner's explicit task authorization against the exact proposal and scope. Use a separate reviewed PR for the status change. Do not auto-promote or treat a proposal review as authorization.
- Before any start, verify that the pinned base is an ancestor of current main, the source blobs still match, and the target file is absent at both revisions. Stop if evidence is missing or changed. The workflow starts from `base_sha`, so a new base requires a new owner decision and key.
- Privately verify the subscription, on-demand disabled, daily usage against the monthly cap divided by 30, no active runs, the stop route and disabled automatic follow-ups. Establish the baseline run list. Investigate the unexplained PHASE-A-005 entries or obtain explicit owner acceptance of the residual risk before starting. Defer if usage or the remaining allowance cannot be checked.
- The owner alone may authorize one start after preflight. Enable intake only for the owner action, apply `agent:ready` once to issue #171, then disable intake and verify the setting. The durable lock identifies the task/base pair. The workflow does not enforce the private preflight or a per-run cost cap.
- Record the accepted ID and the before/after run lists privately. Stop on missing, conflicting or unexpected entries. The owner-only `agent:stop` route attempts cancellation and may be delayed or ambiguous. Never retry an ambiguous start. Keep published evidence redacted.
