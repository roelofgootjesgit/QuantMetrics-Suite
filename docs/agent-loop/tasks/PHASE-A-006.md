# PHASE-A-006 — Controlled run-evidence pilot

**status:** PROPOSED_OWNER_REVIEW  
**task_id:** PHASE-A-006  
**parent_task_id:** PHASE-A-005  
**linked_issue:** 171  
**base_ref:** main  
**base_sha:** e39ae490760e01645a2f1551749229a5c455a5e3  
**risk_class:** MEDIUM for operation, LOW for this documentation change. Cost, ambiguous cancellation and duplicate-start risks remain subject to owner review.  
**idempotency_key:** PHASE-A-006|e39ae490760e01645a2f1551749229a5c455a5e3  
**max_repair_rounds:** 0
**max_starts:** 1

**status_semantics:** The pinned intake parser requires `READY_FOR_AUTOMATED_INTAKE` and rejects `PROPOSED_OWNER_REVIEW` (workflow lines 94–95). This proposal describes a future task. Merging it does not authorize or start a run. A separately owner-authorized and independently reviewed status-change PR is required for promotion. Promotion alone never authorizes a start.

**proposal_evidence:** [Owner redesign decision recorded by ChatGPT](https://github.com/roelofgootjesgit/QuantMetrics-Suite/issues/171#issuecomment-7875672674). This decision covers preparation of the neutral proposal only. Issue #171 remains a proposal and carries no ready label.

**objective:** Proposed future task only. Add a standalone pilot run-evidence checklist to `docs/agent-loop/pilot-run-evidence.md`. This proposal does not create that file.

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
- Describe how to compare the bot-authored task/base lock, its accepted agent and run IDs, the Cursor run record and the current PR head. Treat the GitHub lock and verified API records as separate evidence. On missing, changed or conflicting records stop and refer to the owner. Mark unmatched entries as unexplained without inferring cause from timestamps.
- State that usage and on-demand checks are recorded privately. One start provides no guaranteed per-run cost limit or immediate cancellation.
- Include no secrets, billing amounts, private transcripts or claims of completed checks.
- Open one draft PR changing only the allowed file. Report task ID, full base and head SHAs, changed path and tests. Do not mark the PR ready or merge it. There are zero repair rounds for this task. If review requests changes or the run fails, stop and refer the outcome to the owner for a redesign decision.

**required_tests:**
- Documentation only. Report code tests NOT RUN with a reason. Check `test-and-demo` and `agent-path-policy` on the exact PR head.

**deliverables:**
- One draft PR for the document, plus the exact-head result and CI evidence.

**review_required:** true  
**review_evidence:** Independent review of the complete diff, changed-file metadata and mode, base ancestry and checks, bound to the exact head SHA. GPT triage is read-only.

**owner_decisions:**
- The owner authorized redesign of this proposal only. Independent review and the owner's merge decision remain required. No run is authorized by this file or its merge.
- Before promotion, record the owner's separate task authorization on issue #171 against the exact proposal SHA, task ID, base SHA and allowed path. Use a separate independently reviewed PR for the status change. Do not auto-promote or treat a proposal review as task or start authorization.
- Before any start, verify that the pinned base is an ancestor of current main, the source blobs match at both revisions, and the target file is absent at both revisions. The target was absent at the pinned base; current main remains to be checked. Stop if evidence is missing or changed. The workflow starts from `base_sha`, so a new base requires a new owner decision and key.
- Privately verify the subscription, on-demand disabled, current usage and remaining allowance, daily spend against the monthly cap divided by 30, no active runs, the stop route and disabled automatic follow-ups. The daily reference is not a per-run cap. Defer if usage or remaining allowance cannot be checked, if the daily reference is exceeded, or if remaining allowance is insufficient. Where per-run cost cannot be bounded, the owner must explicitly accept the residual risk before any start. Establish the baseline run list and reconcile prior anomalies. The extra PHASE-A-002 run was reported in [the #164 review](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/164#issuecomment-7830040769); its cause was unverified. Check PHASE-A-005 entries against the private baseline without assuming an anomaly.
- After promotion and private preflight, the owner alone may record a distinct one-start decision on issue #171 for the exact task/base key. Only then enable intake, apply `agent:ready` once to issue #171, disable intake and verify the setting. The durable lock identifies the task/base pair. The workflow does not enforce the private preflight, separate owner decision or a per-run cost cap. No label or setting is changed by this proposal.
- Record accepted IDs and before/after run lists privately. Before starting, the owner records who will monitor usage and run status during execution and the check cadence. If an unexpected run, conflicting evidence, unexpected on-demand usage or a stop threshold occurs, disable intake and verify it is off, notify the owner immediately and use the owner-only `agent:stop` route only after verifying all eligible locks and matching runs. Cancellation may be delayed or ambiguous. Verify terminal status and usage through Cursor independently, escalate unresolved cancellation to the owner and never retry or blindly cancel a latest run. Keep published evidence redacted.
