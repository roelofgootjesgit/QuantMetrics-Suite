# QuantMetrics agent work loop — SPEC/PLAN (draft)

**Status:** revised draft for independent design review; no automation is enabled.  
**Repository:** `roelofgootjesgit/QuantMetrics-Suite`  
**Scope:** staged task Markdown → Cursor → Claude review → GPT triage pilot.  
**Authority:** `AGENTS.md`, `.cursor/rules/propfirm-alpha.mdc`, repository ruleset and CI.

## 1. Objective and non-goals

Build a traceable workflow for one bounded task at a time. Every Cursor result, CI run, and Claude review must refer to the same full 40-character PR-head SHA. The workflow stops on missing evidence, stale reviews, scope violations, or unresolved owner decisions.

The pilot does not enable automatic merge, live trading, paid challenges, broker access, account actions, production deployment, or changes to QuantBuild strategy behavior and risk rules.

## 2. Current enforcement and prerequisites

The current `protect-main` ruleset requires one approving review and permits repository-admin bypass for pull requests only. A proposed solo-documentation route is described below. Keep the existing rules until the ownership file is on `main` and the owner has verified the replacement settings.

Before any agent workflow is enabled:

1. Verify the selected `protect-main` approval route. The standard route requires an independent human approval. For the narrowly scoped solo-documentation route, require code-owner review for owned files and keep required checks, PR-only changes and resolved threads. No agent may be a bypass actor or merge. Verify actual app permissions.
2. Keep the owner as the only actor who authorizes the merge. Verify the bot/app's actual merge permissions rather than relying on prompt text.
3. Update stale branch-protection statements in `AGENTS.md` and `.cursor/rules/propfirm-alpha.mdc` in a separate reviewed documentation change.
4. Set explicit least-privilege `permissions:` in each workflow. The current `.github/workflows/ci.yml` has no explicit permissions block; repository-default token permissions must not be assumed.
5. Verify the exact Cursor GitHub App identity and Cloud Agents API/SDK start method. Never use `allowed_bots: "*"`; allow only the verified actor if a bot trigger is required.

6. Add a hard-deny path policy for every agent-authored PR: reject any changed path under `.github/**` and any agent instruction/configuration path, including `AGENTS.md`, `AGENTS.*`, `.cursor/**`, `.claude/**`, `.codex/**`, `.windsurf/**`, and root agent instruction files such as `CLAUDE.md`, `CODEX.md`, and `GEMINI.md`. This denylist is independent of `allowed_paths`; an allowlist must never override it. Changes to the denylist or policy checker require a separate non-agent-authored, owner-reviewed PR.
7. Run the path-policy check using trusted workflow and checker code checked out from the PR base SHA. Compare the base-to-head changed paths, but never execute the checker or read its policy from the PR head. Read the owner-authorized task manifest from the base SHA as well; fail closed if the base checkout, task manifest, or comparison cannot be verified.
8. The owner authorizes every merge. A proposed solo route is limited to clarifying approved material in the existing regular file `docs/agent-loop/pilot-glossary.md`. Exclude renames, deletions, mode changes, symlinks, mixed changes, unverified provenance and changes to policy, risk, trading, security or operating instructions. The owner checks the exact final diff and advisory review/triage evidence. CODEOWNERS cannot enforce content or file mode. Do not lower the general approval count until a separate owner-authored, independently reviewed, trusted required check enforces the route, fails closed on missing metadata, and the owner has verified protected and eligible cases. Keep the existing rules until then. Other changes retain code-owner approval or, for an owner-authored protected PR, the existing PR-only bypass with independent exact-head APPROVE, green checks and a prior rationale. No direct-push or bot bypass. Agent non-merging is also a procedural rule until actual credentials and permissions are verified. This PR itself follows the protected route.

These repository settings and files are **not changed by this SPEC/PLAN**.

## 3. Actors and rights

| Actor | Pilot capability | Must not have |
|---|---|---|
| Owner | Create/label a task, answer `owner_decisions`, accept repair tasks, approve and merge | — |
| Cursor Cloud Agent | Work on a task branch and create/update a draft PR after an owner-authorized task trigger | Main push, ruleset bypass, secrets/admin access, broker credentials, live-gate keys |
| Claude review job | Read the exact PR head; publish one Markdown review comment and a SHA-bound check/status | `contents: write`, main push, merge, formal approval |
| GPT triage | Owner-invoked read-only PR/CI/review inspection; propose a bounded repair task | Repo token/API secret in public Actions, push, merge, automatically marking a repair READY |

Use separate workflow tokens. The Claude job may have only the permissions required to read the PR and publish a review comment/status; it must not have `contents: write`. Add no secrets except the exact model credential needed by the relevant job. Never expose secrets to fork PRs, untrusted issue text, or logs. Keep full action output disabled and do not pass broker or live-gate secrets.

## 4. Task intake and event idempotency

The task is a committed Markdown file with required fields: `task_id`, `parent_task_id`, `status`, `base_ref`, `base_sha`, `risk_class`, `objective`, `why`, `sources`, `allowed_paths`, `excluded_actions`, `acceptance_criteria`, `required_tests`, `deliverables`, `review_required`, `owner_decisions`, `max_repair_rounds`, and `idempotency_key`.

A task starts only when the owner applies the `agent:ready` label to its linked issue. The workflow must verify the event actor is the repository owner and that the immutable task file matches the issue's task ID and declared `base_sha`. The label transition is the visible, atomic source of readiness; a bare file push does not authorize execution.

Use deduplication keys:
- Cursor run: `task_id + base_sha`
- Claude review: `task_id + head_sha`
- GPT triage: `task_id + head_sha + review_comment_id`

Persist and check these keys before starting work. Use per-PR concurrency with cancellation of obsolete review jobs. Ignore events emitted by the same automation actor unless that exact transition is expected. Do not trigger on arbitrary `issue_comment` or `workflow_run` events in the pilot. Public users must not be able to start agent runs by commenting or labeling.

**Sole `pull_request_target` exception (pilot path-policy):** the metadata-only job in `.github/workflows/agent-path-policy.yml` (check/context name `agent-path-policy`) is the **only** allowed `pull_request_target` workflow for this pilot. It must (1) run from the base branch definition, (2) check out only `pull_request.base.sha` (full history for ancestor checks), (3) obtain changed-path metadata solely via the Pull Request Files API fields `filename` and, when present, `previous_filename` (so renames/removals of denied paths cannot bypass the check), with pagination verified against `changed_files`, (4) never check out, execute, source, or read PR-head contents/patches, (5) use explicit read-only `permissions` (`contents: read`, `pull-requests: read`; no `contents: write`, issues write, checks write, or secrets), and (6) apply the **hard denylist to every PR** (markers/labels cannot skip it; owner denylist edits use the PR-only admin bypass in §2.8). Agent signals (`<!-- agent-loop:task … -->`, `agent:task` label, and/or `head.ref` starting with `cursor/`) may only **tighten** policy by also enforcing `allowed_paths` from a base-tree task manifest whose `base_sha` is an **ancestor** of `pull_request.base.sha`—never via `user.login` / event actor (Phase A: Cursor commits may appear under the owner account). Hard denylist and allowlist policy come from the trusted base tree/manifest and cannot be overridden by the PR. Arbitrary `pull_request_target` or untrusted comment triggers remain prohibited for all other jobs (including Cursor, Claude, and GPT).

**Required ruleset gate (owner/admin; not changed by this PR):** before enabling any agent-run trigger, add `agent-path-policy` as a **required** status check on the active `protect-main` ruleset and verify that a PR missing or failing that check cannot merge. Until that ruleset update is applied and verified, treat path-policy as implemented-but-not-enforced for merge. The workflow-introduction PR itself is a documented **bootstrap exception**: the check cannot run from `main` until the workflow file is merged; that does not authorize enabling triggers.

## 5. Control flow and immutable evidence

1. **Owner task authorization:** task Markdown is committed through a reviewed change; owner labels the linked issue `agent:ready`.
2. **Cursor:** validate actor, task ID, base SHA, idempotency key, and allowed paths. Start one agent run on a task branch; open/update a draft PR. Do not commit the result report to the same code branch.
3. **Cursor result:** publish `RESULT-<task_id>.md` as Markdown in a PR comment (or a retained Actions artifact) outside the code PR head. Include `implemented_sha` equal to the exact code commit under review, full `base_sha`, changed files, commands/results, CI link, risks, and task ID. A file cannot contain the SHA of its own commit; if any result file is ever added to the PR, that SHA field must refer to the preceding implementation commit and triage must prove the result commit changed only the report. The pilot uses the comment/artifact form.
4. **CI:** existing checks run against the PR. Add a path-policy check before enabling Cursor so the PR diff is mechanically checked against `allowed_paths`. Failed, missing, or timed-out checks block triage.
5. **Claude checkout:** the review job must explicitly checkout `github.event.pull_request.head.sha`, not GitHub's default PR merge ref. Before review, assert `git rev-parse HEAD == github.event.pull_request.head.sha`; otherwise stop as `STALE_REVIEW`. Keep the base checkout and PR-head checkout separate, with the PR head in the review working directory.
6. **Claude review:** review read-only at that verified SHA. Publish a Markdown PR comment with an idempotency marker containing `task_id`, full `reviewed_sha`, verdict and review ID. Also publish a check/status tied to that SHA. Use only `APPROVE`, `REQUEST CHANGES`, or `BLOCK` as the structured verdict; malformed or conflicting verdicts are `BLOCK`. Claude does not submit a formal approval and cannot merge.
7. **GPT triage (pilot):** GPT is invoked by the owner in ChatGPT and reads the PR, result comment/artifact, current head, checks, and Claude review. No OpenAI API key or unattended GPT workflow is added to the public repository in this pilot. Triage continues only when result SHA, review SHA, and current PR head all match.
   - `REQUEST CHANGES`: GPT may draft a repair task; owner must review and set it READY.
   - `BLOCK`, stale SHA, missing evidence, or scope expansion: stop.
   - `APPROVE`: move to `OWNER_DECISION`; never merge automatically.
8. **Owner merge:** immediately before merge, verify the current head matches the review and triage evidence, required CI is green, threads are resolved, and the applicable approval route in §2 item 8 is satisfied. The owner makes the merge decision.

Comments are editable: triage must check the expected author, task/SHA marker, and that the comment has not been edited since creation; a malformed or changed artifact is `BLOCKED`. Do not use a result or review written into the code PR branch because that would change the head SHA being reviewed.

## 6. State machine and stop conditions

`DRAFT → READY → CURSOR_RUNNING → PR_OPEN → CI_AND_CLAUDE_REVIEW → GPT_TRIAGE → OWNER_DECISION`

Other states: `REPAIR_READY`, `STALE_REVIEW`, `BLOCKED`, `STOP_REDESIGN`.

Stop conditions:
- CI or review remains pending beyond the configured timeout (pilot default: 60 minutes).
- PR closes, source branch disappears, owner removes `agent:ready`, or owner adds `agent:stop`.
- Full SHA, actor, task file, result or review evidence is missing, malformed, edited, or mismatched.
- More than one conflicting review exists for a SHA.
- Any changed path is outside `allowed_paths`.
- A task needs an unresolved owner decision, exceeds its run/API-cost budget, or requests a forbidden action.
- After two repair rounds: Claude may review the final SHA, but no third repair task is created; transition to `STOP_REDESIGN`.

The repair limit is derived from task history using `parent_task_id`; a new child task cannot reset it. A repair round is a Cursor run launched because of `REQUEST CHANGES` or failed CI. A stale-SHA rerun caused only by a base update is recorded but not counted as a repair round; it still requires a new review.

## 7. Implementation phases

### Phase A — protocol dry-run, no event triggers

Create task/result/review templates and an operator guide. Run the workflow manually on one trivial, in-repo Markdown task with no external sources and exactly one allowed file. Exercise duplicate-event handling, stale-review rejection, out-of-scope diff rejection, owner stop label, malformed verdict handling, and repair-round cap with fixtures or a dry-run harness. Do not use PROP-01 here.

### Phase B — Cursor trigger

After SPEC acceptance and a separately reviewed workflow PR, enable only the owner-authorized task-label trigger. Verify the exact Cursor actor, API permissions, base SHA, deduplication, path-policy enforcement, and draft-PR behavior. No wildcards for bot actors.

### Phase C — Claude review

After a separate external and independent review of the workflow PR, enable read-only PR-head review with explicit checkout and SHA assertion. Review results must stay outside the code PR head. The Claude review job uses no `pull_request_target` and no untrusted comment trigger; the separate existing path-policy job remains the sole exception.

### Phase D — GPT triage

For the pilot, GPT remains owner-invoked via the ChatGPT GitHub connector and read-only. Any future unattended GPT trigger/API workflow requires its own reviewed design, separate credential/permission analysis, and owner acceptance.

### Phase E — acceptance and second task

Only after Phase A passes, use `PROP-01-RULEBOOK-AUDIT` as the second task. It is high-impact (propfirm rule semantics), requires its own external design review, official dated FTMO sources, and a final independent review. It does not authorize simulator code, empirical trading runs, paid challenges, or merge.

## 8. Task and review artifact fields

- **Task Markdown:** fields in §4; task author is the owner, or GPT proposes a draft for owner review.
- **Cursor result comment/artifact:** `task_id`, full `base_sha`, full `implemented_sha`, changed files, test commands/results or `NOT RUN` with reason, CI URL/status, residual risks.
- **Claude review comment/status:** `task_id`, full `reviewed_sha`, structured verdict, findings with severity and path/line evidence, scope checked, checks not performed, and review artifact ID.
- **GPT triage record:** `task_id`, current head SHA, result SHA, reviewed SHA, CI evidence, SHA-match result, decision, parent/repair count, and owner gate.

## 9. Acceptance criteria

1. Only a task file linked to an owner-labeled `agent:ready` issue can start one Cursor run; duplicate events create no duplicate run or PR.
2. Cursor results and Claude reviews are stored outside the code PR head and name the full 40-character SHA they describe.
3. The Claude job checks out and verifies `pull_request.head.sha`; it cannot silently review a merge commit or different SHA.
4. GPT blocks if result/review/current-head SHAs differ, if CI is missing/failed, or if the artifact author/marker is invalid.
5. The base-SHA path-policy checker rejects diffs outside `allowed_paths` and unconditionally rejects `.github/**` and agent configuration/instruction paths; the checker and policy come from the base branch.
6. A bot or agent cannot merge or bypass rules. Owner-authored PRs follow §2 item 8. Solo-documentation eligibility is limited to the explicit paths and non-normative changes; other PRs retain code-owner review or the documented PR-only exception.
7. `REQUEST CHANGES` produces only a proposed repair task; owner must set it READY. A third repair is always blocked.
8. `BLOCK`, timeout, stop label, closed PR, malformed verdict, conflicting reviews, and budget exhaustion stop the workflow.
9. The dry-run task is an in-repository trivial docs change with no external sources; PROP-01 is second.
10. No broker credentials, live gates, unattended orders, paid challenge, production deploy, automatic merge, or API secret in the public repo is reachable from the pilot.

## 10. First pilot task after dry-run acceptance

First prove the loop using a single-file glossary task such as `docs/agent-loop/pilot-glossary.md`, with no external research and no product, account-risk, or strategy semantics. Keep `allowed_paths` to that exact file and do not merge until the owner approves.

After the dry-run passes, use the reviewed XAUUSD research note as context only for the second task:
- Source: `quantresearch/work_files/XAUUSD_ML_LIQUIDITY_RESPONSE_RESEARCH_NOTE.md`
- Source PR #140, reviewed note commit `eb859efcc6cbec1b0ac13ca1c1f3bb3156e240b9`

**Second task ID:** `PROP-01-RULEBOOK-AUDIT`  
**Task type:** documentation/specification only; no simulator implementation in this round.

Cursor should inspect the current account policy/simulator, verify FTMO Challenge 2-Step rules from dated official FTMO sources, and draft a source matrix, existing-simulator audit, and deterministic simulator SPEC/PLAN with state transitions and boundary scenarios. Record product phase and unresolved account/platform/currency dimensions. Stop if official evidence or semantics are ambiguous; do not infer rules from 1-Step, Futures, or Instant products.
