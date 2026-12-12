# QuantMetrics Suite Agent Work Loop — Shared Workplan

**Status:** Active implementation plan; approval is required before each gated stage.  
**Repository:** roelofgootjesgit/QuantMetrics-Suite  
**Snapshot date:** 2026-12-12  
**Purpose:** Align Roelof, GPT, Cursor, Claude, and GitHub on how bounded research and documentation tasks move from authorization to a reviewed draft PR.

## 1. Target outcome

Reduce manual copy-paste between GPT, Cursor, and Claude by using GitHub events and task files to carry work forward. The system should be able to research a bounded question, prepare changes, open a draft PR, run checks, and produce a review/triage result tied to the exact commit.

The system proves work through reproducible evidence. It does not claim that a trading idea has edge merely because a model or backtest says so.

## 2. Boundaries

- Agents may research and prepare scoped changes only after the owner authorizes a task.
- Cursor may open or update draft PRs. It may not merge, bypass rules, push to main, or broaden the task.
- Claude review is read-only against the exact PR head SHA. It may publish a review artifact/check, but not a formal GitHub approval or merge.
- GPT triage is read-only and checks that the current PR head, implementation result, review artifact, and CI evidence refer to the same full 40-character SHA.
- The owner retains task authorization, unresolved decisions, human approval where required, and merge authority.
- No live or paper orders, broker credentials, paid prop challenge, deployment, or changes to trading-risk behavior are part of this automation pilot.
- Agent-authored changes to workflow, policy, or agent-instruction files remain prohibited by the path policy.

## 3. Current state

- GitHub Actions path policy is implemented and is a required check on main protection. It uses trusted base-branch code, changed-path metadata, a hard denylist, and a base-tree task manifest for agent-signaled PRs.
- PR #146 is the owner-authored bootstrap PR for docs/agent-loop/tasks/PHASE-A-001.md. The owner reports both required checks green; a required approval is still the merge gate. Do not create a duplicate manifest PR.
- PR #142 is the open draft Phase A glossary task. Its body has the PHASE-A-001 task marker; its head SHA is 20c0162c36000fbab62766d6da9303d655dd2090. Its policy check must be rerun after the manifest is on main and the PR base is current.
- The PHASE-B-001 ChatGPT GitHub webhook automation is enabled as a notification-only task. It handles a newly opened, still-open draft PR whose title contains PHASE-B-001, reports URL, full head SHA, changed paths, and CI result, and suppresses duplicate notifications for the same PR head SHA. Ready-for-review and closed events are ignored.
- The path-policy check and the notification task do not start Cursor, run Claude review, or perform GPT triage. The full agent work loop is not enabled yet.

## 4. Work sequence and gates

### Gate 0 — Land the bootstrap manifest

1. Resolve PR #146's required approval.
2. Prefer an approval from a second authorized human.
3. If no such reviewer is available, a designated repository admin may use a PR-only ruleset bypass only after an independent review artifact approves the exact current head SHA and all required checks are green. Record the reason on the PR. Never use a direct-push bypass. If these conditions cannot be met, stop.
4. After the manifest lands on main, close the superseded manifest PR #145.

**Exit evidence:** manifest exists on main; merge SHA is recorded; approval/bypass rationale and required checks are visible in the PR.

### Gate 1 — Complete the Phase A manual dry-run

1. Update PR #142 against the latest main without changing the glossary content if possible.
2. Trigger the path-policy workflow with a normal PR event and confirm it reads the task manifest from the base tree.
3. Confirm the full policy result is green for the current PR head SHA and the only changed path is docs/agent-loop/pilot-glossary.md.
4. Exercise fixtures for duplicate-event handling, stale-SHA rejection, out-of-scope paths, owner stop label, malformed review verdict, and repair-round limit.
5. Keep PR #142 draft until the owner decides the dry-run evidence is sufficient.

**Exit evidence:** current head/base SHAs, changed paths, check links/results, and dry-run fixture outcomes are recorded. Any mismatch or missing evidence stops progression.

### Gate 2 — Enable only owner-authorized Cursor task intake

Do this in a separately reviewed change after Gates 0 and 1 pass.

- Start one run only when the owner applies agent:ready to the task's linked issue.
- Verify the event actor is the owner, the task manifest is on the trusted base, the manifest base SHA is an ancestor of the PR base, and the task is not already started.
- Use task_id + base_sha as the Cursor idempotency key.
- Pass only the declared allowed_paths, excluded actions, required tests, deliverables, and repair limit to Cursor.
- Cursor opens or updates a draft PR and reports the exact full implementation SHA, changed paths, test results, and CI link.
- Reject hard-deny paths regardless of task allowlist. Do not infer agent identity from PR author names.

**Exit evidence:** a controlled test shows that only an owner-authorized task starts, duplicate events do not duplicate runs, and scope violations fail closed.

### Gate 3 — Add exact-SHA Claude review

Do this in a separately reviewed workflow change after Gate 2 is verified.

- Check out pull_request.head.sha explicitly and assert git rev-parse HEAD equals that SHA before review.
- Keep the review job read-only for repository contents. Publish a structured review artifact/check tied to the exact SHA; do not submit a formal approval or merge.
- Use task_id + head_sha as the review idempotency key.
- Treat missing, stale, malformed, conflicting, or edited review evidence as BLOCK.

**Exit evidence:** a test demonstrates exact-SHA checkout, stale-review rejection, minimal permissions, and no review-head mutation.

### Gate 4 — Add GPT triage and bounded repair proposals

GPT triage remains owner-invoked and read-only for the pilot.

- Compare the current PR head, Cursor result, Claude review, and CI evidence by full SHA.
- CI failure, missing evidence, scope expansion, stale SHA, or BLOCK stops triage.
- REQUEST CHANGES may produce a proposed repair task; only the owner may authorize it.
- APPROVE means OWNER_DECISION, never automatic merge.
- Allow at most two repair rounds; a third repair is blocked.

**Exit evidence:** a written triage record contains task ID, current/result/review SHAs, CI result, scope result, repair count, decision, and owner gate.

### Gate 5 — Begin quantitative research tasks

Only after the Phase A dry-run is accepted, start PROP-01-RULEBOOK-AUDIT as the second task.

- Keep it documentation/specification only.
- Use dated official FTMO sources and record product/account dimensions and unresolved questions.
- Compare exact rule semantics with the simulator; do not infer missing rules or implement simulator changes in this round.
- Do not use gross-only results as evidence of strategy edge.
- Any later strategy experiment must be preregistered, reproducible, cost-aware, regime-stratified, and evaluated against drawdown and operational constraints before promotion.

## 5. Approval and notification model

- GitHub required checks report whether the code and path-policy gates pass. They do not approve or merge a PR.
- A PR authored by the owner requires another authorized human's approval, unless the repository admin uses the narrow PR-only exception described at Gate 0.
- The PHASE-B-001 webhook is an alert, not an approval mechanism or build trigger. It notifies only for the specified new draft-PR event and suppresses repeated alerts for the same head SHA.
- ChatGPT mobile push delivery depends on task notifications being enabled in ChatGPT and iOS. The task result remains available in ChatGPT if push delivery is off.
- No bot, agent, or webhook may satisfy the human approval requirement or merge automatically.

## 6. Shared handoff record

Every task and resulting PR must make these fields easy to find:

- task_id and idempotency key
- authorized owner event and timestamp
- full base SHA and full implementation/head SHA
- allowed and excluded paths/actions
- changed paths from GitHub metadata
- test commands and results, including NOT RUN with a reason
- required-check names, links, and results
- exact-SHA review artifact and verdict
- GPT triage decision and repair count
- unresolved owner decisions and final owner merge decision

## 7. Stop conditions

Stop the run and request owner input if the task is ambiguous, asks for a prohibited action, exceeds its allowed paths, has an unresolved owner decision, lacks a full SHA, has stale or conflicting evidence, has failed/missing/timed-out required checks, or exceeds its repair limit. A stop affects only that task run; it must not disable the persistent GitHub webhook or unrelated future task triggers.

## 8. Decisions to record before enabling the next stage

- Who can provide the required second-person human approval when the PR author is the owner?
- If that reviewer is unavailable, who is the designated admin and what exact PR-only bypass record will be required?
- What test harness and durable evidence location will be used for the Phase A fixtures?
- Which owner-authorized GitHub event and verified Cursor app identity will start the first automated build task?
- What budget and timeout limits apply to Cursor runs and external research calls?

## 9. Definition of done for the pilot

The pilot is complete when the manifest is on main, the Phase A policy check and dry-run fixtures pass, one owner-authorized Cursor task produces a scoped draft PR, Claude reviews the exact current head SHA, GPT produces a matching read-only triage record, duplicate/stale/unsafe cases stop correctly, and the owner makes the final merge decision. No automatic merge or trading execution is enabled.
