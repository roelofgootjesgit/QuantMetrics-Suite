# Agent Loop Decision Log

**Purpose:** Carry forward settled decisions and evidence so later sessions do not repeat the same review. Append new dated entries; do not reopen a recorded decision unless new evidence changes it.
**Repository:** roelofgootjesgit/QuantMetrics-Suite
**Updated:** 2026-12-18

## 2026-12-13 — Gate 2 stop route merged

### Decision and outcome

- PR [#153](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/153) added the owner-only `agent:stop` job and the start/stop handshake to `.github/workflows/agent-cursor-intake.yml`.
- Reviewed head: `36dcd4161eb913876e7ab440fedeacc54aaf4cf3`.
- Reviewed workflow blob: `99331aa7d90af28bfde7268b945e97765b7bbd92`.
- Merge commit on `main`: `aef5bf8167fef56976d50ad9f28645d0e94f24ee`.
- The PR-only admin bypass was used with an owner rationale. No direct-push bypass was used.
- This is the final workflow-path exception authorized by [WORKPLAN.md §2.1.2](WORKPLAN.md). The path checker was not changed; no further workflow repair exception is authorized by this decision.

### Evidence

- Independent exact-head review: [Claude APPROVE on #153](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/153#issuecomment-7679994660).
- Owner bypass rationale: [comment on #153](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/153#issuecomment-7680053424).
- Required policy failure: [job log](https://github.com/roelofgootjesgit/QuantMetrics-Suite/actions/runs/49161823171/job/151232266772) reports exactly one hard-deny hit, `.github/workflows/agent-cursor-intake.yml`.
- Green `test-and-demo` runs on the reviewed head: [push run](https://github.com/roelofgootjesgit/QuantMetrics-Suite/actions/runs/49158140044/job/151220415127) and [pull-request run](https://github.com/roelofgootjesgit/QuantMetrics-Suite/actions/runs/49159506049/job/151224812190).

### Settled operational decisions

- The stop job is independent of `AGENT_INTAKE_ENABLED`; the start job remains gated by that variable.
- Merging #153 did not configure a secret or repository variable. Their current values were not verified in this review. Do not infer that intake is disabled or enabled from this merge.
- No Cursor task was started by merging #153.
- Keep the existing monthly usage cap in Cursor billing settings. Treat the daily amount derived from it as a manual monitoring target, not a hard per-run cap. Do not record the account's numeric cap or currency in this public log.
- Use one small, owner-authorized task at a time. Check actual on-demand spend in Usage & Billing before and after each run; if spend cannot be checked or unexpected on-demand use appears, stop starting runs.

### Do not reuse the old pilot manifest

- `PHASE-A-001.md` is still `READY_FOR_MANUAL_PICKUP`, has base SHA `dd083a70cedb2dcf3ebc0e095b99ef3e953b3651`, and targets the glossary page that is already on `main`.
- It is not ready for automated intake and should not receive `agent:ready`.
- The next controlled pilot needs a fresh, small docs-only task manifest linked to its own issue and based on the then-current `main`.

### Gate 2 remains open

Before Gate 2 can exit, complete the workplan's documented checks, including:

- document and verify a per-task budget with a manual stop (or amend the SPEC through its own reviewed change);
- verify the exact Cursor actor against the approved Cloud Agents start path;
- run controlled owner-authorization, duplicate-event/idempotency, and scope-failure checks;
- on a docs-only task, live-test stop-before-lock and stop-after-accepted; retain the documented code walkthrough for the two race orderings;
- verify the actual Cursor auth, run-ID, cancel response, timestamp fields, and cancellation behavior during `CREATING`.

Until those conditions are met, do not treat Gate 2 as complete or begin quantitative research automation.

## 2026-12-14 — PHASE-A-002 smoke-test plan clarified

- PR [#156](https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/156) was approved at exact head `164a84334e07ab9ecb4f8772649e8840e3892c7e` and merged to `main` as `d8e5c7158a2152f5e72a9acc86951711726932ba`.
- PR #157 records the PHASE-A-002 manifest clarifications; its reviewed head must be current before any activation.
- Use PHASE-A-002 for one ordinary docs-only run and one duplicate-event/idempotency check by removing and reapplying `agent:ready` exactly once while the durable lock exists. Expected evidence: the Actions log says the durable lock already exists and intake is not repeated; no second lock comment appears; and Cursor shows no second agent.
- Temporarily enable intake only for this controlled experiment after preflight; disable `AGENT_INTAKE_ENABLED` after the ordinary and duplicate-event checks. This experiment does not complete Gate 2.
- Stop-before-lock means `agent:stop` is already present when `agent:ready` is applied: intake is skipped and the stop job reports no eligible lock. Stop-before-create means `agent:stop` is added after the ready event but before the start job's pre-create check. Keep these tests distinct.
- Use separate docs-only manifests, separate issues, and fresh base SHAs for stop-before-lock, stop-before-create, and stop-after-accepted. The first two should create no agent; stop-after-accepted creates a real run. Schedule any test that could create a run on a different local calendar day from the smoke run, and initiate no more than one agent run per local calendar day.
- No label has been applied and no Cursor run has been started. The monthly cap remains the hard monthly limit; its derived daily target is a manual monitoring stop, not a hard per-run ceiling.

## 2026-12-18 — Shared project context

### Decision

- Use the approved repository rules, workplan and decision log as the shared source of project context. Load the relevant context for each n8n review and bind findings to the exact PR head SHA.
- The external report for manual n8n execution 38 states that the context review was published for manual or explicit invocation and that GPT and Claude received the same pinned context and complete patch for manifest head `9f7b087a26047cd33bf05bb5b6a3fd599d924037`. The repository does not independently verify this external execution or its coverage. The called-workflow path has not been tested end to end. For future Cursor tasks, include the relevant repository context paths in the owner-reviewed manifest and instruct Cursor to read them at the pinned base SHA. The separate intake route passes the manifest and starting ref. It does not directly inject n8n's mentor guidance. Cursor remains subject to owner authorization and Gate 2 evidence.
- n8n reviews are advisory. They do not implement Gates 3 or 4, establish independent review, or authorize merges. Model API calls through n8n are external to repository workflows and remain subject to the owner's budget decisions. Human approval and any permitted admin bypass remain subject to the existing merge rules.
- Record new decisions explicitly through a reviewed decision-log change. ChatGPT project chats do not automatically synchronize with API conversations. Never publish private transcripts, credentials or billing amounts.
- Apply the QuantMetrics mentor approach. Treat edge as unproven, define a testable hypothesis and deterministic entry and invalidation, assess risk, regimes and failure modes, and specify instrumentation, validation and promotion criteria. Include realistic costs and reproducible evidence for empirical claims.
- The owner retains merge and task authorization. Existing restrictions on live execution, broker access and scope remain in force.
