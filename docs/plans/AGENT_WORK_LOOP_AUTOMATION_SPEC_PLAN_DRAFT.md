# QuantMetrics agent work loop — SPEC/PLAN (draft)

**Status:** draft for independent design review; no automation is enabled.  
**Scope:** one pilot for task Markdown → Cursor → Claude review → GPT triage.  
**Repository:** `roelofgootjesgit/QuantMetrics-Suite`  
**Authority:** `AGENTS.md`, `.cursor/rules/propfirm-alpha.mdc`, and the repository CI workflow.

## 1. Objective

Create a traceable, event-driven workflow that can move one bounded task through Cursor implementation, Claude review, and GPT follow-up. Every run and review is tied to an exact Git commit SHA. The workflow must stop on missing evidence, stale reviews, policy violations, or unresolved owner decisions.

The pilot does not enable automatic merging, live trading, paid challenges, or account actions. It does not change QuantBuild strategy behavior or risk rules.

## 2. Current repository state

- Root `AGENTS.md` defines the canonical workflow and SHA-bound review requirement. CI/security work is high-impact and requires external design review before implementation. At most two repair rounds are allowed before stop/redesign.
- `.cursor/rules/propfirm-alpha.mdc` repeats the high-impact and live-safety boundaries.
- `.github/workflows/ci.yml` runs the existing test suites on pushes and pull requests.
- There is no current Claude workflow under `.github/workflows/` and no `.claude/` repository configuration.
- Branch protection is not configured; workflow logic must not treat it as enforced.

## 3. Proposed control flow

1. **GPT task authoring:** create `TASK-<id>.md` with `status: READY`, task scope, base SHA, risk class, allowed paths, excluded actions, acceptance criteria, required tests, and deliverables.
2. **Cursor execution:** a GitHub event starts one Cursor agent run. Cursor validates the task and base SHA, works on a task branch, runs only the authorized work, and opens/updates a draft PR. It writes `RESULT-<id>.md` with changed files, commands/results, risks, and exact head SHA.
3. **CI:** existing CI runs against the PR. A failed or missing required check blocks triage.
4. **Claude review:** a PR open/update event starts a read-only review of the exact PR head. Claude writes a Markdown review containing `APPROVE`, `REQUEST CHANGES`, or `BLOCK`, reviewed SHA, evidence, and findings. The review artifact must be stored outside the code PR head (for example an immutable file keyed by task ID and SHA, with a pointer/comment on the PR) so the act of publishing a review does not invalidate the reviewed SHA. Claude must not merge or claim formal GitHub approval.
5. **GPT triage:** a GitHub event wakes GPT. GPT fetches the PR head, CI status, Cursor result, and Claude review. It proceeds only when the reviewed SHA equals the current head SHA.
   - `REQUEST CHANGES`: GPT writes one repair task Markdown file; Cursor may run it on the same task branch.
   - `BLOCK`, missing evidence, or stale SHA: stop and report the blocker.
   - `APPROVE`: mark ready for owner decision. Never merge automatically.
6. **Repair limit:** stop after two repair rounds and ask the owner to redesign or close the task.

## 4. Task and review artifact contract

### Task file required fields

- `task_id`, `status`, `base_ref`, `base_sha`, `risk_class`
- `objective`, `why`, `sources`
- `allowed_paths`, `excluded_actions`
- `acceptance_criteria`, `required_tests`, `deliverables`
- `review_required`, `owner_decisions`

### Cursor result required fields

- `task_id`, `implemented_sha`, `base_sha`
- changed files and short change summary
- commands run and results (or `NOT RUN` with reason)
- CI URL/status, residual risks, next state

### Claude review required fields

- `task_id`, `reviewed_sha`, verdict (`APPROVE` / `REQUEST CHANGES` / `BLOCK`)
- findings with severity, file/line evidence, and concrete remediation
- scope checked, checks not performed, remaining limitations

### GPT triage required fields

- `task_id`, `current_head_sha`, `reviewed_sha`, CI status
- SHA match result, decision, next task or owner gate
- repair round count and links to artifacts

## 5. State machine and fail-closed rules

`DRAFT → READY → CURSOR_RUNNING → PR_OPEN → CLAUDE_REVIEW → GPT_TRIAGE → OWNER_DECISION`

Branches to `REPAIR_READY` only for actionable `REQUEST CHANGES`; to `BLOCKED` for stale SHA, absent CI/review evidence, scope expansion, or a policy violation; and to `STOP_REDESIGN` after two repair rounds.

Hard stops:

- Do not act on a task whose `base_sha` or allowed paths are missing or inconsistent.
- Do not accept a review whose `reviewed_sha` differs from the current PR head.
- No agent may push to `main`, merge a PR, edit live gates, use broker credentials, send real orders, or start a paid challenge.
- No secrets or live-gate keys in task files, commits, environment files, or logs.
- High-impact tasks require external design review before implementation and a separate independent review on the final SHA.

## 6. Implementation phases

### Phase A — protocol-only pilot

Create and review the task/result/review Markdown templates and a short operator guide. Exercise the protocol manually on the PROP-01 specification task; do not add event triggers or credentials yet.

### Phase B — Cursor trigger

After design review, add the narrowest GitHub trigger for one explicit `READY` task. Confirm duplicate events are idempotent, one task produces at most one run, and Cursor creates a draft PR from the declared base SHA.

### Phase C — Claude review workflow

Add a read-only Claude review trigger for draft PR updates. Publish a Markdown review keyed to the exact SHA outside the code PR head. Limit permissions and avoid `pull_request_target` unless a security review proves it necessary.

### Phase D — GPT triage trigger

Configure a GitHub PR/review event to wake GPT, read the artifacts, validate SHA/CI/state, and create a repair task only for permitted findings. Owner approval remains required for merge and for high-impact scope changes.

### Phase E — dry-run acceptance

Run a non-production workflow dry run with a documentation-only task. Confirm trigger, idempotency, exact-SHA review, stale-review rejection, repair cap, and owner-stop behavior before using it on PROP-01 code.

## 7. Acceptance criteria

1. One eligible task triggers at most one Cursor run; duplicate deliveries do not duplicate commits or PRs.
2. Every Cursor result and Claude review names the exact full SHA.
3. GPT rejects a stale review if the PR head advanced after review.
4. CI and review evidence are required before the owner gate.
5. `REQUEST CHANGES` creates a bounded repair task; `BLOCK` stops; `APPROVE` never merges.
6. After two repair rounds, automation stops for owner redesign.
7. No live trading, broker credentials, paid challenge, production deployment, or automatic merge is reachable from the pilot.
8. The only task used in the initial dry run is documentation-only.

## 8. Required external review before implementation

Ask Claude to review this design against the current `AGENTS.md`, `.cursor/rules/propfirm-alpha.mdc`, `.github/workflows/ci.yml`, Cursor Agent SDK/Cloud Agent capabilities, and Anthropic Claude Code GitHub Action capabilities. Request findings on privilege boundaries, event idempotency, SHA integrity, artifact publishing without changing the reviewed PR head, secret exposure, and whether the proposed first pilot stays documentation-only.

Do not implement event-triggering workflows, add secrets, or grant write permissions until this design review is recorded and the owner accepts the SPEC/PLAN.

## 9. First pilot task after the workflow design is approved

Use the reviewed XAUUSD research note as context only:

- Source: `quantresearch/work_files/XAUUSD_ML_LIQUIDITY_RESPONSE_RESEARCH_NOTE.md`
- Source PR: #140, reviewed note commit `eb859efcc6cbec1b0ac13ca1c1f3bb3156e240b9`
- The note is not a task file and must not be changed by this pilot.

**Pilot task ID:** `PROP-01-RULEBOOK-AUDIT`  
**Task type:** documentation/specification only; no simulator implementation in this round.

Cursor should inspect the current account policy/simulator, verify FTMO Challenge 2-Step rules from dated official FTMO sources, and draft:

1. A versioned rulebook/source matrix with product, phase, effective/check date, exact official URLs, reset timezone/DST semantics, and unresolved boundary cases.
2. An audit of existing QuantMetrics account simulators against those rules.
3. A deterministic simulator SPEC/PLAN with state transitions and boundary scenarios, without changing code, tests, production configuration, risk guards, or live gates.

The task must stop if account/product semantics are ambiguous or official evidence is insufficient. Claude reviews the SPEC/PLAN before any simulator implementation. Account type/platform/currency should be recorded as inputs or unresolved dimensions; do not silently select them or infer rules from 1-Step, Futures, or Instant products.
