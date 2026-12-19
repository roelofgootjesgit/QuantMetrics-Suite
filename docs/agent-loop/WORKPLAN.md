# QuantMetrics Suite Agent Work Loop — Shared Workplan

**Status:** Active implementation plan; approval is required before each gated stage.  
**Repository:** roelofgootjesgit/QuantMetrics-Suite  
**Normative spec:** PR #141, `docs/plans/AGENT_WORK_LOOP_AUTOMATION_SPEC_PLAN_DRAFT.md`, merged to `main` via squash commit `cf91b07801345790543bbcfacf5d784960ed5ede` (reviewed head `c4cdb2b1f6a18367048e698dcef874f9c4f69c84`). This workplan sequences that spec; it does not relax it. If the two conflict, the spec wins and this workplan must be corrected. The SPEC is now on `main`; Gate 2 still requires the owner decisions below.  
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
- Agent-authored changes to workflow, policy, or agent-instruction files remain prohibited by the path policy. The consumed Gate 2 exceptions in §2.1.1 and §2.1.2 do not authorize further workflow changes. The owner-directed solo-route proposal adds an ownership file and updates this workplan and the normative spec through a separate PR.
- No bot, agent, or GitHub App (including Cursor, Claude, and ChatGPT integrations) may be a ruleset bypass actor, hold admin rights, or receive broker, live-gate, or repository-admin secrets.

### 2.1 Security boundaries for later agent workflows

These apply to every workflow added in Gates 2–4 and must be checked in the separate review of each such workflow PR (spec §3–§4, §7):

- **Triggers:** agent runs must not use `pull_request_target`, `issue_comment`, or `workflow_run` in the pilot. Public users must not be able to start a run by commenting or labeling. The existing `agent-path-policy` workflow is the only permitted `pull_request_target` workflow, because it runs trusted base-branch code, reads only changed-path metadata and the base-tree manifest, and never checks out or executes PR-head code.
- **Untrusted code:** a job that checks out PR-head code must run on `pull_request` (no secrets for forks) or equivalent isolation, must not execute that code with a write token or secrets in scope, and must assert `git rev-parse HEAD` equals the expected full SHA.
- **Tokens:** every workflow declares an explicit least-privilege `permissions:` block; repository-default token permissions are never assumed. The Claude review job has no `contents: write`. Use separate tokens per job.
- **Secrets:** add only the single model credential a job needs. Never expose secrets to fork PRs, untrusted issue/PR text, or logs. No OpenAI API key or unattended GPT workflow in the public repository during the pilot.
- **Actors:** match bot actors by exact verified identity, never by wildcard or PR author name. Ignore events emitted by the automation itself unless that exact transition is expected.
- **Concurrency:** per-PR concurrency with cancellation of obsolete review jobs; persist and check idempotency keys before starting work.

### 2.1.1 One-time online workflow bootstrap (consumed by PR #150)

The current checker rejects every `.github/**` path. Preserve that default for all agent-authored PRs. A single owner-authorized bootstrap PR may use the narrow PR-only bypass in §5. This is a one-PR merge-path exception, not an allowlist exception: the trusted-base path checker and its denylist remain unchanged, consistent with the SPEC's hard-deny requirements.

1. The bootstrap PR changes exactly `.github/workflows/agent-cursor-intake.yml`. The Pull Request Files API must show one entry for that exact path and no `previous_filename`. Any additional path, deletion, or rename to or from the path blocks the exception.
2. The PR contains exactly one commit. GitHub must report the PR author and commit author as `roelofgootjesgit`; the committer must be `roelofgootjesgit`, or `web-flow` with GitHub's commit verification set to `verified: true`. For every workflow run associated with the PR head SHA, both `actor.login` and `triggering_actor.login` must be `roelofgootjesgit`. The PR's push history must contain no commit or push by an agent identity such as `cursoragent` or `cursor[bot]`; if this history cannot be checked, stop. These GitHub identity fields are supplementary signals and are not sufficient by themselves: the independent review of the exact diff and the owner's rationale remain the decisive controls. Record the full head SHA and workflow blob SHA in the review marker and bypass rationale.
3. The `agent-path-policy` run must complete as a failure whose job log reports exactly one hard-deny violation, for `.github/workflows/agent-cursor-intake.yml`, with no other error or violation. Link that job in the bypass rationale. A skipped, missing, pending, or differently failing policy run blocks the exception. `test-and-demo` and every other required check must pass on the same full head SHA.
4. An independent reviewer must APPROVE the exact full current head SHA and inspect the workflow blob SHA. The review marker includes both values, for example `<!-- agent-loop:review task=GATE2-BOOTSTRAP sha=<full-head-sha> blob=<full-blob-sha> verdict=APPROVE reviewer=<reviewer> -->`. The owner posts the bypass rationale before using the existing PR-only admin bypass; include links to the exact-head review, the `agent-path-policy` job, and the green required checks. If the head or blob changes, repeat the review and checks.
5. The workflow listens only for `issues.labeled`. Its job-level `if:` must require all three conditions: `vars.AGENT_INTAKE_ENABLED == 'true'`, `github.actor == 'roelofgootjesgit'`, and `github.event.label.name == 'agent:ready'`; an unset or differently valued variable leaves it off. Declare least-privilege `permissions:` explicitly: `contents: read`, plus `issues: write` solely for the durable idempotency lock comment; no `contents: write` and no other write permissions. Do not configure a `CURSOR_API_KEY` secret as part of the bootstrap PR. The owner adds that credential only during the separate, recorded activation sequence, after review and checks; the workflow must fail closed before any API call if the credential is missing. Activation is an explicit owner action, with the enable variable set last and the task label applied only after activation is ready. All other `.github/**` paths remain denied, and the saved PHASE-B-001 notification contract is unchanged.

This one-time exception was consumed by PR #150, merged to `main` as `2313637e637255b55e67b66729a9838b5cc37345`; it cannot authorize another workflow PR. It is not a general path-policy exception. No Cursor run was started as part of the workplan-policy PR or bootstrap PR.


### 2.1.2 Second, one-file stop-route exception (design authorization only)

PR #150 consumed the one-time bootstrap exception. A second and final narrow merge-path exception is authorized only for an owner-authored PR that changes the existing `.github/workflows/agent-cursor-intake.yml` to add an owner-only `agent:stop` job and the start/stop handshake below. This is a separate exception; it does not authorize edits to any other `.github/**` path, relax the path checker, or permit agent-authored workflow changes. This workplan-only authorization must be independently reviewed and merged before that workflow PR is opened.

The later workflow PR must follow §2.1.1 items 1–4 (one exact file, one owner-authored commit, required policy failure evidence, green remaining checks, independent exact-head and blob review, and owner rationale), with these stop-route specifics: The Pull Request Files API must show that exact file with status `modified`, no rename, and the PR base blob must be `fc772d62643831c6b50e502d61969a30a88ae7ca`. The independent review marker must use task ID `GATE2-STOP`, not `GATE2-BOOTSTRAP`.

1. **Start/stop race handshake.** The start job remains gated by `AGENT_INTAKE_ENABLED == 'true'`. Immediately before its Cursor create call it reads current issue labels from GitHub; if `agent:stop` is present, it records `STOPPED_BEFORE_START` and makes no Cursor call. After a successful create response it durably writes `ACCEPTED` including both validated IDs before checking labels again. It then reads current issue labels a second time; if `agent:stop` is present, the start job itself cancels that exact run and records the outcome. The stop job uses a separate concurrency group (`cursor-stop-issue-N`) so it cannot be queued behind or cancel-replaced by the start job. If it sees a STARTING lock without a run ID, it first performs the bounded lookup in point 2. If the agent is not found (404), either timestamp is outside the defined interval, or the evidence is otherwise inconclusive, it records `STOP_REQUESTED_WHILE_STARTING` and does not retry; the start job's post-acceptance label check must close that race. If both the stop job and start job cancel the same run, a `409 run_not_cancellable` is an expected duplicate-cancel outcome and is recorded without retry. Limit changes to the existing start job to four logical points only: (a) current-label lookup immediately before create, (b) persist `ACCEPTED` and both IDs before the second lookup, (c) self-cancel the exact accepted run if stop is now present, and (d) persist that self-cancel outcome. All other start-job behavior must remain identical to workflow blob `fc772d62643831c6b50e502d61969a30a88ae7ca`; no test hooks, artificial delays, or unrelated refactors are allowed. Evidence for the four orderings: (1) stop before lock and (4) stop after accepted-lock are live-tested only on a docs-only task after owner activation; (2) stop between lock and create and (3) stop between create and accepted-lock are demonstrated by a code walkthrough with line numbers in the independent review of the exact workflow head. No timing hooks are added. Any inconclusive state is a stop, never a new agent start.

2. **Ambiguous create outcome.** A lost or timed-out create response may mean Cursor created the agent despite no run ID being recorded. There are two eligible lookup paths. For a known run, use a lock with status `ACCEPTED` and a strictly validated `run_id`; this includes an `ACCEPTED` lock whose self-cancel outcome was ambiguous. For an ambiguous create, inspect only locks with status `STARTING`, `AMBIGUOUS_CURL_FAILURE_NO_RETRY`, `AGENT_ID_CONFLICT_NO_RETRY`, `HTTP_409_NO_RETRY`, `INVALID_SUCCESS_BODY_NO_RETRY`, `UNEXPECTED_AGENT_ID_NO_RETRY`, `AMBIGUOUS_RESPONSE_NO_RETRY`, or `HTTP_5xx_NO_RETRY` (the start job's `HTTP_${code}_NO_RETRY` for any 500–599 response). Other 4xx HTTP statuses are not eligible for this fallback. For a lock created at time `T`, the eligible interval is `[T, T + 12 minutes]`: the 10-minute start-job timeout plus a fixed 2-minute margin. The stop job may make one bounded GET for the exact deterministic agent ID in the bot-authored lock and inspect its `latestRunId`, then one GET for that run. It may cancel only if the returned agent ID matches, the run's `agentId` matches, and **both** `agent.createdAt` and `run.createdAt` fall inside that interval. Otherwise it records an ambiguous/manual-action result and makes no cancel call. `AGENT_ID_CONFLICT_NO_RETRY` means the deterministic agent may predate this lock; if so, its `agent.createdAt` is outside the interval and the case is recorded for manual handling, with no cancel call. Never blindly cancel an agent's latest run: the API documents `latestRunId` as agent-level state, so a later follow-up could be unrelated. No retry is allowed. Validate these response fields and interval against the actual API response before Gate 2 exit.

3. **Stop trigger and permissions.** The stop job listens only to `issues.labeled` and requires exact label `agent:stop`, `github.actor == 'roelofgootjesgit'`, `github.triggering_actor == 'roelofgootjesgit'`, and that the issue is not a pull request. It must not depend on `AGENT_INTAKE_ENABLED`; stopping remains available when new intake is disabled. Give the job only `issues: write`; no checkout, `contents`, or `actions` permission. It depends on `CURSOR_API_KEY`; if absent, record `STOP_FAILED_NO_CREDENTIAL` without an API call. When disabling intake, first set the variable false; remove the credential only after confirming no runs remain active.

4. **Lock validation and writes.** Read only bot-authored lock comments (`github-actions[bot]`); do not use issue body or user comments as IDs or instructions. Validate the first-line marker, recompute the deterministic agent ID from the marker's task/base key, and strictly validate run IDs before constructing URLs. Pass data through environment variables, not interpolated shell source. Process at most five matching locks individually across both paths: known-run locks are `ACCEPTED` with a validated `run_id`; ambiguous-create locks are exactly `STARTING`, `AMBIGUOUS_CURL_FAILURE_NO_RETRY`, `AGENT_ID_CONFLICT_NO_RETRY`, `HTTP_409_NO_RETRY`, `INVALID_SUCCESS_BODY_NO_RETRY`, `UNEXPECTED_AGENT_ID_NO_RETRY`, `AMBIGUOUS_RESPONSE_NO_RETRY`, and any `HTTP_5xx_NO_RETRY` (500–599). The ambiguous-create path uses the same eligibility interval and timestamp checks as point 2. The start job remains the sole writer of the durable start lock; the stop job writes a separate bot comment marked `agent-loop:cursor-stop` to avoid lost updates. Treat comments as potentially editable by repository writers and document the residual risk.

5. **Cancellation and scope.** For a known run, GET it once and verify `agentId`; if terminal (`FINISHED`, `ERROR`, `CANCELLED`, `EXPIRED`), record `ALREADY_TERMINAL`. Otherwise issue one cancel POST with a 30-second request timeout and a five-minute job timeout. Accept success only for a 2xx response whose JSON body has `id` equal to the requested `runId`, then make one GET and require status `CANCELLED`. A `409 run_not_cancellable` is recorded without retry; timeouts, a mismatched body, a failed verification GET, or other unexpected responses become `STOP_AMBIGUOUS_NO_RETRY`. Whether cancellation succeeds during `CREATING` is an explicit Gate 2 exit test, not an assumed fact. Archiving is optional and cannot replace cancellation. The stop job never closes issues, deletes branches, or removes PRs; any branch or draft PR left by a stopped run is handled manually.

This exception authorizes review of that narrowly scoped owner PR; it does not itself approve or merge it, activate intake, add a secret, or satisfy Gate 2 exit evidence.

### 2.2 Where evidence lives

- Cursor results (`RESULT-<task_id>`) and Claude reviews are stored **outside the code PR head**: as a PR comment or a retained Actions artifact/check. They are never committed to the PR branch, because that would change the head SHA under review.
- Each result or review names the full 40-character SHA it describes and carries a machine-readable marker, e.g. `<!-- agent-loop:review task=<id> sha=<sha> verdict=<verdict> reviewer=claude -->`.
- Triage checks the expected author, the task/SHA marker, and that the comment has not been edited since creation. A missing, malformed, edited, or SHA-mismatched result or review is BLOCK.
- A copy of each review may also be kept outside the repository by the owner; the PR comment/artifact remains the evidence of record.

## 3. Current state

- **Path policy (PHASE-B-001, PR #143, merged as `bf872ecdd06ada34b165400ee5a8ec6831798ac0`):** `agent-path-policy` is a required check on `protect-main`, together with `test-and-demo` (strict, branch must be up to date). It uses trusted base-branch code, changed-path metadata, a hard denylist, and a base-tree task manifest for agent-signaled PRs.
- **Ruleset `protect-main` (id 27493350):** requires 1 approving review, last-push approval, dismissal of stale reviews, and resolved threads. Live setting: `require_extra_approval_for_unattributed_changes: true`. One bypass actor is configured: the Repository admin role (`RepositoryRole` id 5) with `bypass_mode: pull_request`. There is no `always`/direct-push bypass and no bot or app bypass actor. See §5 for when this bypass may be used.
- **Manifest (PHASE-A-001):** PR #146 merged as `b8322699da9e3c58ef6e7bdfbaabc7be483be5e6` via the admin PR-only bypass. A Claude APPROVE was posted on its exact head `d4665c096a3796601d8f001dbc42b8193c93f72a`, and both required checks were green. That APPROVE was **not independent**, because the same Claude session opened #146, and it does not satisfy the independent-review condition. The file content was byte-identical to owner commit `3617487769d259cf1a0cc51174e393a5ea832d4b`. The bypass rationale is now recorded retrospectively on #146: https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/146#issuecomment-7653537881. That note does not make the merge compliant: the independent-review prerequisite was not met before #146 merged. Superseded manifest PRs #145 and #147 are closed without merging.
- **Phase A glossary (PHASE-A-001):** PR #142 merged as `8b762a39ac384d366dbc30968e15d209f6ba6a1f` from head `084878876046863e13acbd3430aeac5fab7fa06d` (main merged into the branch; glossary content unchanged from `20c0162c36000fbab62766d6da9303d655dd2090`). `agent-path-policy` and `test-and-demo` were green on `0848788…`, and the policy read the manifest from the base tree. The only changed path was `docs/agent-loop/pilot-glossary.md`. **Deviations, recorded on #142** (https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/142#issuecomment-7653537692): the Claude APPROVE was bound to `20c0162c36000fbab62766d6da9303d655dd2090` and does not cover the final head `084878876046863e13acbd3430aeac5fab7fa06d`; the PR body's `base_sha` (`dd083a70cedb2dcf3ebc0e095b99ef3e953b3651`) differed from the actual base `b8322699da9e3c58ef6e7bdfbaabc7be483be5e6`. The old review and the body `base_sha` are not evidence for the final head or base.
- **Notification task:** a ChatGPT GitHub webhook task is enabled as notification-only. Its saved contract stays as-is. Only a GitHub PR `opened` action may start this notification path. After that event, the task re-reads the current PR state and notifies only if the PR remains open and draft. It ignores `ready_for_review`, `closed`, `reopened`, `synchronize`, and all other actions. The PR title must contain `PHASE-B-001`. It deduplicates by PR head SHA. The notice reports the PR URL, full head SHA, changed paths, and CI result.
- The path-policy check and the notification task do not start Cursor, run Claude review, or perform GPT triage. The full agent work loop is not enabled yet.

## 4. Work sequence and gates

### Gate 0 — Land the bootstrap manifest (recording complete; independent-review prerequisite was not met)

1. Done: manifest landed via #146 (`b8322699da9e3c58ef6e7bdfbaabc7be483be5e6`) using the admin PR-only bypass; #145 and #147 closed.
2. Done, retrospectively: the bypass rationale is recorded on #146 (https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/146#issuecomment-7653537881). #146 was an owner-authored bootstrap PR; no second human reviewer was available; the exact-head Claude review was from the session that opened #146 and therefore not independent; the content matched owner commit `3617487769d259cf1a0cc51174e393a5ea832d4b`; both required checks were green; the owner used the PR-only Repository admin bypass. The independent-review precondition in this workplan was not met before #146 merged. The retrospective comment records that fact and does not make the merge compliant with the current Gate 0 rule.

**Exit evidence:** the manifest is on main, the merge SHA is recorded, and the retrospective bypass rationale plus the required-check result are visible on #146. That completes the recording evidence. It does not satisfy the independent-review prerequisite, which was not met before merge.

### Gate 1 — Complete the Phase A manual dry-run (recorded evidence complete)

1. Done: #142 was updated against main (`b8322699da9e3c58ef6e7bdfbaabc7be483be5e6`), the policy read the base-tree manifest, `agent-path-policy` and `test-and-demo` were green on head `084878876046863e13acbd3430aeac5fab7fa06d`, and the only changed path was `docs/agent-loop/pilot-glossary.md`. #142 merged as `8b762a39ac384d366dbc30968e15d209f6ba6a1f`.
2. Done: both #142 deviations are recorded at https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/142#issuecomment-7653537692. The Claude APPROVE was bound to `20c0162c36000fbab62766d6da9303d655dd2090` and does not cover final head `084878876046863e13acbd3430aeac5fab7fa06d`. The PR body's `base_sha` (`dd083a70cedb2dcf3ebc0e095b99ef3e953b3651`) differed from the actual base `b8322699da9e3c58ef6e7bdfbaabc7be483be5e6`.
3. Done: the harness is the existing pytest suite `tests/ci/test_agent_pr_path_policy.py`. Durable evidence is the run links and the manual fixture record in this PR conversation: https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/148#issuecomment-7653587312. Historical per-PR deviations stay on #142 and #146.
4. Done in CI, on workplan head `43ee0622cc56202c39b1dfcf1f2860cf777851e3`: `test-and-demo` run [48985569337](https://github.com/roelofgootjesgit/QuantMetrics-Suite/actions/runs/48985569337) succeeded, including its `Run tests` step; `agent-path-policy` run [48985566015](https://github.com/roelofgootjesgit/QuantMetrics-Suite/actions/runs/48985566015) succeeded for this PR's changed-path check. Automated cases in that suite, which passed in that `test-and-demo` run: out-of-allowlist path (`test_outside_allowed_paths_rejected`); hard denylist, including that it cannot be overridden, unmarked `.github/**` changes, and renames from denied paths (`test_hard_denylist_paths`, `test_denylist_overrides_allowlist`, `test_unmarked_github_path_fails`, `test_rename_from_denied_path_fails`); a stale non-ancestor manifest `base_sha` fails closed and a valid ancestor passes (`test_stale_non_ancestor_base_fails`, `test_manifest_ancestor_flow`).
5. Recorded as manual/paper only. These cases were not executed in CI: missing manifest on the trusted base (fail closed; the workflow exits before the checker); missing or malformed full-length manifest `base_sha` (fail closed in manifest parsing); a review SHA different from the current PR head (BLOCK; illustrated by #142, where approval `20c0162…` did not cover final head `0848788…`); missing, malformed, edited, or conflicting review evidence (BLOCK); owner `agent:stop` stops only the current task run and does not disable persistent triggers; a third repair round in a normal task is BLOCK. The two-round cap remains. Automated versions of the review-evidence and repair-round cases remain exit evidence for Gates 3 and 4, not Gate 1.

**Exit evidence:** the recorded head and base SHAs, changed path, check links, both #142 deviations, and fixture outcomes are in the #148 comment, labelled as CI/pytest or manual/paper. This is a docs-only/manual dry-run. No Cursor, Claude, or GPT workflow and no webhook trigger was enabled. Unautomated cases were not run in CI.

### Gate 2 — Enable only owner-authorized Cursor task intake

The owner selected the owner-only task-label trigger. The bootstrap PR #150 is merged, but Gate 2 remains blocked until the separately reviewed stop route in §2.1.2 is implemented and its race and cancellation behavior is verified. The stop job must remain usable while intake is disabled. The account-level monthly spend limit is configured; the owner verified it in Cursor Usage & Billing on 2026-12-12. Keep its numeric amount and currency in account billing settings, not this public workplan. Keep the approved amount and its daily planning target in Cursor billing settings, not this public workplan. Review Usage & Billing daily and after every run. Record the date, daily token total, included versus on-demand usage, and actual spend if Cursor displays it. Token totals are not money, so do not infer spend from token counts alone. Stop starting new runs for the day if the daily spending target is exceeded, unexpected on-demand usage appears, or usage cannot be checked; the owner reviews before resuming. Cursor does not provide a server-enforced per-run dollar/token cap, so one run may exceed the daily target before review. Run only one small, bounded task at a time. Do not automate retries or repair runs; each follow-up needs a fresh owner authorization. A runtime timeout is not a cost cap. Do not enable a start trigger until the path-policy route, exact Cursor actor, and controlled idempotency/scope tests are verified; the account-cap condition is already satisfied. The SPEC stop condition for exceeding a task's run/API-cost budget (line 88) and its budget-exhaustion workflow stop (line 131) are not technically enforced per run here; the monthly on-demand limit and daily review are temporary owner-selected monitoring, not evidence that those requirements are met. Before Gate 2 exit, document and verify a per-task budget with a manual stop, or amend the SPEC through a separately reviewed change. GitHub evidence identifies Cursor comments as `cursor[bot]` (app actor ID `206951365`); verify that identity against the approved start path.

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
- **Solo documentation route, proposed and inactive.** Only a modification to the existing regular file `docs/agent-loop/pilot-glossary.md` can qualify. The owner checks the exact final diff for clarifications of approved material only, with no change to policy, risk, trading, security or operating instructions. Renames, deletions, mode changes, symlinks, mixed changes and unverified provenance are excluded. Do not treat the glossary as an agent instruction source. GPT and Claude reports are advisory and must match the current head; the owner alone decides whether to merge.
- **Activation blocked pending a trusted required guard.** CODEOWNERS alone cannot enforce file mode, content or reliable author provenance. Keep the existing approval requirement until a separately owner-authored and independently reviewed change supplies a trusted, required check for the solo route. It must fail closed on missing metadata, verify the exact changed path, modified status and regular file mode at both base and head, reject renames and mixed changes, and use trusted base code without executing PR code. All other changes retain the protected approval route. Verify actual app permissions and ensure no agent can merge or bypass. The owner still checks content and provenance on the exact final head.
- **Verification and protected changes.** With the general approval count still at 1, verify CODEOWNERS parsing, the guard and protected/mixed, rename, delete, symlink, mode-change and stale-head cases. Only after independent exact-head review and recorded successful tests may the owner enable code-owner review, lower general approvals to 0 and disable last-push approval. Retain PR-only changes, required checks, stale dismissal and resolved threads. Recheck both eligible and protected PRs immediately and restore the old settings on failure. Protected owner-authored PRs still require a different authorized human or the existing PR-only admin bypass with independent exact-head APPROVE, green checks and a prior rationale. No direct-push or bot bypass. Record activation evidence in the PR and decision log.
- Changing the bypass list (adding actors or changing `bypass_mode` to `always`) is itself an owner decision that must be recorded; no bot, agent, or app may be added.
- The notification webhook (§3) is an alert, not an approval mechanism or build trigger. It keeps the saved PHASE-B-001 contract: only a PR `opened` action may start the path; after the event it re-reads the current PR state and notifies only if the PR remains open and draft; it ignores `ready_for_review`, `closed`, `reopened`, `synchronize`, and all other actions; the title contains `PHASE-B-001`; and it deduplicates by PR head SHA.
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

- Decided: when no second human reviewer is available, the repository admin uses the PR-only bypass under the existing §5 conditions. A second authorized reviewer remains an option. The owner requested a proposed solo-documentation route; it stays inactive until the separately reviewed guard and GitHub settings are verified.
- Decided for Gate 2: only an `issues.labeled` event on the task's linked issue may start intake, and only for the exact `agent:ready` label when the event actor is `roelofgootjesgit`. GitHub has shown the Cursor app actor as `cursor[bot]` (ID `206951365`); confirm that exact identity against the supported Cloud Agents start path before enabling.
- Owner decision for the stop-route exception: this is the final authorized workflow-path exception. After it is used, no further workflow repair route is authorized by this workplan; if the workflow is defective, the owner disables new intake by setting `AGENT_INTAKE_ENABLED` false. The stop job remains available to stop active runs; the Cursor credential is retained until no active runs remain.
- Decided for the pilot: use the verified account-level monthly usage cap divided by 30 as the daily spending reference. Keep the amount in Cursor billing settings, not this public workplan. Review Usage & Billing daily and after every run; log tokens, included/on-demand usage, and actual spend if shown. Token totals alone do not measure money. If actual daily spend exceeds the reference, unexpected on-demand usage appears, or usage cannot be checked, stop starting runs for the day until the owner reviews it. This is monitoring, not a per-run spend cap; a single run may exceed the daily reference. Owner-confirmed: the account-level monthly cap is configured and was verified in Cursor Usage & Billing on 2026-12-12; its amount and currency remain in account settings and are not recorded in this public workplan. Run one small bounded task at a time; no automatic retries or repairs, and every follow-up needs fresh owner authorization. The 60-minute timeout remains a runtime stop only. No external research sources are authorized for the Phase A task.

## 9. Definition of done for the pilot

The pilot is complete when the manifest is on main, the Phase A policy check and dry-run fixtures pass, one owner-authorized Cursor task produces a scoped draft PR, Claude reviews the exact current head SHA, GPT produces a matching read-only triage record, duplicate/stale/unsafe cases stop correctly, and the owner makes the final merge decision. No automatic merge or trading execution is enabled.
