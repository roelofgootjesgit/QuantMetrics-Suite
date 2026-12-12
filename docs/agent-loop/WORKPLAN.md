# QuantMetrics Suite Agent Work Loop — Shared Workplan

**Status:** Active implementation plan; approval is required before each gated stage.  
**Repository:** roelofgootjesgit/QuantMetrics-Suite  
**Normative spec:** PR #141, `docs/plans/AGENT_WORK_LOOP_AUTOMATION_SPEC_PLAN_DRAFT.md` at `b71d2c4d3f194c13603889b135be27b2cc71bdd6` (still an open draft). This workplan sequences that spec; it does not relax it. If the two conflict, the spec wins and this workplan must be corrected. Landing the spec on main is a precondition for Gate 2.  
**Snapshot date:** 2026-12-12 (all PR states and SHAs below are a snapshot; re-verify before acting)  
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
- No bot, agent, or GitHub App (including Cursor, Claude, and ChatGPT integrations) may be a ruleset bypass actor, hold admin rights, or receive broker, live-gate, or repository-admin secrets.

### 2.1 Security boundaries for later agent workflows

These apply to every workflow added in Gates 2–4 and must be checked in the separate review of each such workflow PR (spec §3–§4, §7):

- **Triggers:** agent runs must not use `pull_request_target`, `issue_comment`, or `workflow_run` in the pilot. Public users must not be able to start a run by commenting or labeling. The existing `agent-path-policy` workflow is the only permitted `pull_request_target` workflow, because it runs trusted base-branch code, reads only changed-path metadata and the base-tree manifest, and never checks out or executes PR-head code.
- **Untrusted code:** a job that checks out PR-head code must run on `pull_request` (no secrets for forks) or equivalent isolation, must not execute that code with a write token or secrets in scope, and must assert `git rev-parse HEAD` equals the expected full SHA.
- **Tokens:** every workflow declares an explicit least-privilege `permissions:` block; repository-default token permissions are never assumed. The Claude review job has no `contents: write`. Use separate tokens per job.
- **Secrets:** add only the single model credential a job needs. Never expose secrets to fork PRs, untrusted issue/PR text, or logs. No OpenAI API key or unattended GPT workflow in the public repository during the pilot.
- **Actors:** match bot actors by exact verified identity, never by wildcard or PR author name. Ignore events emitted by the automation itself unless that exact transition is expected.
- **Concurrency:** per-PR concurrency with cancellation of obsolete review jobs; persist and check idempotency keys before starting work.

### 2.2 Where evidence lives

- Cursor results (`RESULT-<task_id>`) and Claude reviews are stored **outside the code PR head**: as a PR comment or a retained Actions artifact/check. They are never committed to the PR branch, because that would change the head SHA under review.
- Each result or review names the full 40-character SHA it describes and carries a machine-readable marker, e.g. `<!-- agent-loop:review task=<id> sha=<sha> verdict=<verdict> reviewer=claude -->`.
- Triage checks the expected author, the task/SHA marker, and that the comment has not been edited since creation. A missing, malformed, edited, or SHA-mismatched result or review is BLOCK.
- A copy of each review may also be kept outside the repository by the owner; the PR comment/artifact remains the evidence of record.

## 3. Current state

- **Path policy (PHASE-B-001, PR #143, merged as `bf872ecdd06ada34b165400ee5a8ec6831798ac0`):** `agent-path-policy` is a required check on `protect-main`, together with `test-and-demo` (strict, branch must be up to date). It uses trusted base-branch code, changed-path metadata, a hard denylist, and a base-tree task manifest for agent-signaled PRs.
- **Ruleset `protect-main` (id 27493350):** requires 1 approving review, last-push approval, dismissal of stale reviews, and resolved threads. One bypass actor is configured: the Repository admin role (`RepositoryRole` id 5) with `bypass_mode: pull_request`. There is no `always`/direct-push bypass and no bot or app bypass actor. See §5 for when this bypass may be used.
- **Manifest (PHASE-A-001):** PR #146 merged as `b8322699da9e3c58ef6e7bdfbaabc7be483be5e6` via the admin PR-only bypass. A Claude APPROVE was posted on its exact head `d4665c096a3796601d8f001dbc42b8193c93f72a`, and both required checks were green. That APPROVE was **not independent**, because the same Claude session opened #146, and it does not satisfy the independent-review condition. The file content was byte-identical to owner commit `3617487769d259cf1a0cc51174e393a5ea832d4b`. No separate bypass-rationale comment was recorded on #146; add one retroactively. Superseded manifest PRs #145 and #147 are closed without merging.
- **Phase A glossary (PHASE-A-001):** PR #142 merged as `8b762a39ac384d366dbc30968e15d209f6ba6a1f` from head `084878876046863e13acbd3430aeac5fab7fa06d` (main merged into the branch; glossary content unchanged from `20c0162c36000fbab62766d6da9303d655dd2090`). `agent-path-policy` and `test-and-demo` were green on `0848788…`, and the policy read the manifest from the base tree. **Deviation:** the Claude APPROVE was bound to `20c0162…`, not to the merged head `0848788…`, so the exact-head condition of the bypass rule was not met. Record this on #142 and do not repeat it.
- **Notification task:** a ChatGPT GitHub webhook task is enabled as notification-only. It currently matches newly opened, still-open draft PRs whose title contains `PHASE-B-001`, reports URL, full head SHA, changed paths, and CI result, and suppresses duplicates per head SHA; ready-for-review and closed events are ignored. **ID collision:** `PHASE-B-001` is already the task ID of the merged path-policy PR #143, so the matcher will either never fire or fire on a PR that reuses that ID. Give the notification task its own ID (`NOTIFY-001`) and match on the `<!-- agent-loop:task task_id=... -->` body marker instead of a title substring. This is an owner action in ChatGPT; until it is done, do not rely on the notification.
- The path-policy check and the notification task do not start Cursor, run Claude review, or perform GPT triage. The full agent work loop is not enabled yet.

## 4. Work sequence and gates

### Gate 0 — Land the bootstrap manifest (done, with a recording gap)

1. Done: manifest landed via #146 (`b8322699…`) using the admin PR-only bypass; #145 and #147 closed.
2. Open: add the bypass rationale comment to #146 recording what actually happened. #146 was an owner-authored bootstrap PR; no second human reviewer was available; the exact-head Claude review was from the session that opened #146 and therefore not independent; the content matched owner commit `3617487769d259cf1a0cc51174e393a5ea832d4b`; both required checks were green; the owner used the PR-only Repository admin bypass. The independent-review precondition in this workplan was not met. This use of the bypass was not compliant with the current Gate 0 rule.

**Exit evidence:** manifest exists on main; merge SHA is recorded; approval/bypass rationale and required checks are visible in the PR. Gate 0 is complete once item 2 is recorded.

### Gate 1 — Complete the Phase A manual dry-run (partly done)

1. Done: #142 was updated against main (`b8322699…`), the policy read the base-tree manifest, `agent-path-policy` was green on head `0848788…`, and the only changed path was `docs/agent-loop/pilot-glossary.md` (recorded in the #142 "Gate 1" comment). #142 is merged.
2. Open: record the exact-head deviation described in §3 on #142.
3. Before running fixtures, decide the test harness and durable evidence location (§8, question 3).
4. Open: exercise the path-policy fixtures that exist now: out-of-scope path, hard-deny path (`.github/**`, agent-instruction files), and stale/absent manifest base SHA.
5. Open: exercise the remaining fixtures (stale review SHA, malformed or edited review verdict, owner stop label, repair-round limit) as documented manual/paper checks against the §2.2 rules. Their automated versions are exit evidence for Gates 3 and 4, not Gate 1.

**Exit evidence:** head/base SHAs, changed paths, check links/results, the recorded deviation, and fixture outcomes (automated or manual, labelled as such) are stored at the location chosen in step 3. Any mismatch or missing evidence stops progression.

### Gate 2 — Enable only owner-authorized Cursor task intake

Do this in a separately reviewed change after Gates 0 and 1 pass and the spec (#141) is on main. The workflow must meet §2.1.

- Start one run only when the owner applies agent:ready to the task's linked issue.
- Verify the event actor is the owner, the task manifest is on the trusted base, the manifest base SHA is an ancestor of the PR base, and the task is not already started.
- Use task_id + base_sha as the Cursor idempotency key.
- Pass only the declared allowed_paths, excluded actions, required tests, deliverables, and repair limit to Cursor.
- Cursor opens or updates a draft PR and reports the exact full implementation SHA, changed paths, test results, and CI link in a result comment or artifact outside the PR head (§2.2).
- Cursor's token cannot push to main, bypass rules, merge, read secrets, or administer the repository.
- Reject hard-deny paths regardless of task allowlist. Do not infer agent identity from PR author names.

**Exit evidence:** a controlled test shows that only an owner-authorized task starts, duplicate PR events do not duplicate Cursor intake runs (idempotency key `task_id` + `base_sha`), and scope violations fail closed.

### Gate 3 — Add exact-SHA Claude review

Do this in a separately reviewed workflow change after Gate 2 is verified. The workflow must meet §2.1; in particular it must not use `pull_request_target` or a comment trigger.

- Check out pull_request.head.sha explicitly and assert git rev-parse HEAD equals that SHA before review.
- Keep the review job read-only for repository contents (no `contents: write`), with only the model credential as a secret. Publish a structured review comment/check tied to the exact SHA, outside the PR head (§2.2); do not submit a formal approval or merge.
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
- A PR authored by the owner requires another authorized human's approval. If none is available, the repository admin may use the configured PR-only bypass (§3) only when all of these hold: an independent review artifact approves the **exact current head SHA** (a review of an earlier commit, including before a merge-from-main, does not count); all required checks are green on that SHA; and a bypass-rationale comment is posted on the PR before merging. Never use a direct-push bypass. If any condition fails, stop. This applies to this workplan PR too.
- Changing the bypass list (adding actors or changing `bypass_mode` to `always`) is itself an owner decision that must be recorded; no bot, agent, or app may be added.
- The notification webhook (to be renamed `NOTIFY-001`, see §3) is an alert, not an approval mechanism or build trigger. It notifies only for the specified new draft-PR event and suppresses repeated alerts for the same head SHA.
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
- exact-SHA review artifact and verdict, stored outside the PR head (§2.2)
- GPT triage decision and repair count
- unresolved owner decisions and final owner merge decision

## 7. Stop conditions

Stop the run and request owner input if the task is ambiguous, asks for a prohibited action, exceeds its allowed paths, has an unresolved owner decision, lacks a full SHA, has stale, conflicting, malformed, or edited evidence, has failed/missing/timed-out required checks, or exceeds its repair limit. A stop affects only that task run; it must not disable the persistent GitHub webhook or unrelated future task triggers.

## 8. Decisions to record before enabling the next stage

- Decided: when no second human reviewer is available, the repository admin (owner) uses the PR-only bypass under the §5 conditions. Open: name any second human reviewer if one becomes available.
- Open: who renames the notification task to `NOTIFY-001` and switches it to the body marker, and when?
- What test harness and durable evidence location will be used for the Phase A fixtures? (Needed before Gate 1, step 4.)
- Which owner-authorized GitHub event and verified Cursor app identity will start the first automated build task?
- What budget and timeout limits apply to Cursor runs and external research calls?

## 9. Definition of done for the pilot

The pilot is complete when the manifest is on main, the Phase A policy check and dry-run fixtures pass, one owner-authorized Cursor task produces a scoped draft PR, Claude reviews the exact current head SHA, GPT produces a matching read-only triage record, duplicate/stale/unsafe cases stop correctly, and the owner makes the final merge decision. No automatic merge or trading execution is enabled.
