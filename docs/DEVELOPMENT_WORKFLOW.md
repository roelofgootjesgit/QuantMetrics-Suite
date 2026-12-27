# Lean development workflow — v2 (2026-12-27)

Owner direction: get out of the review loop; prioritize working software and evidence. This is the human-directed local development process for AgentEnsemble, QuantMetrics/QuantLab and goldbump. It replaces generic mandatory-Claude handoffs where adopted; it does not authorize or modify automation, incident gates, security controls, licenses or specific existing task contracts. Existing technical rules remain enforced. GitHub is the source of truth; n8n is legacy, not a dependency.

## One short sprint, one measurable outcome

1. GPT: choose the smallest next task from the roadmap. State why, scope, exclusions, importance (1–5), acceptance, tests, budget/timebox and any real owner decision in one issue. For empirical work preregister hypothesis, data rights/provenance, chronological splits, null/simple baseline, costs, metrics and holdout rules before testing. Avoid new infrastructure unless necessary to answer the research question.
2. Cursor: after applicable owner authorization and preflight, implement on one task branch/PR; reuse existing code; run relevant tests, record commands/results, exact base/head SHA and limitations. Start with 1–3 relevant files; expand only when necessary. No speculative refactors, paid or cloud starts, or auto retries.
3. Review by risk, as below. GPT classifies before work; if actual scope expands, use the higher tier. Relevant CI must pass where available/required. If CI is absent, say so and record actual local tests; never call missing CI PASS.
4. Owner authorizes merge on exact current head after required checks and blockers are resolved. No automatic merge/deploy. Return to the roadmap immediately.

## Importance and review

| Level | Examples | Required review |
|---|---|---|
| 1 | Wording, routine docs, report formatting (not policy/safety) | Cursor self-check + relevant CI; GPT checks scope/closure. No Claude by default. |
| 2 | Isolated installation/tooling, small reversible tests/fixes | GPT targeted diff/acceptance check + Cursor tests + relevant CI. No Claude by default. |
| 3 | Data adapters, ingestion, timestamps/PIT, cross-module architecture | One targeted independent Claude implementation review; prior design review only where an existing high-impact gate requires it. Keep each check bounded, do not repeat resolved points. |
| 4 | Model/strategy changes, evaluation and validation logic | Independent substantive review of hypothesis/design and implementation/results; leakage, holdout, costs, baseline, robustness. |
| 5 | Real-account risk, propfirm semantics, broker/execution, security/CI/agent policy, spending or credentials | Full independent validation and explicit owner authorization; all technical/safety gates remain. No live action in agent sessions. |

Highest applicable risk wins; stronger project/task, legal, incident, budget or security gate wins. Documentation that changes such a gate is not routine documentation. GPT can perform low-risk checks but cannot impersonate an independent reviewer or owner. Existing specifically required independent reviews remain required until legitimately amended; no retrospective approval. Claude should identify material bugs, safety/legal issues and failed acceptance, not optional improvements. Optional suggestions go to backlog, not blockers.

## Anti-loop rule

- One initial review per required stage (for normal level 3 work this means one targeted review rather than a standing review loop). Use exact current head/base, relevant diff and actual test outputs; never review the stale SHA. Report APPROVE / REQUEST CHANGES / BLOCKED and blockers with file/evidence, impact, minimal fix and verification. Keep settled findings closed unless fresh evidence shows a regression.
- At most two bounded repair rounds per task; only fix blockers, no new features. Reassess the changed SHA and rerun affected checks. For non-substantive follow-up changes, GPT may verify the delta and record evidence if no independent review is specifically required. For levels 3–5 or a binding task gate, the required reviewer verifies only the repaired findings and regressions, not a full restart of the review.
- After two unsuccessful repairs: stop that work item; present owner with accept only a safe narrowed scope, park, or redesign. Never bypass data rights, required technical checks, risk, policy, budget or incident gates. Move to an unrelated authorized unblocked task if WIP permits.
- No review of a mere status message, no agent chain for routine edits, no new PR for a correction. Owner can resolve business decisions without another full review; verify the exact final diff according to applicable tier. If no current reviewer is available, mark required independent review pending, not fabricated.
- One active implementation/run account-wide; parked PRs do not mean active execution or prove that WIP is free. No new cloud starts while N6 is unresolved. No automatic retries/follow-ups or paid APIs; local AI requires applicable existing owner decision and preflight. Budget target EUR 150/month, on-demand off, verify usage before any paid action; no hardcap claim. Never expose credentials.
- No new n8n work or activation; keep historical evidence. No alteration to GitHub rulesets, path policy, CI security, intake or live gates by this process.

## Done and reporting

Issue + one PR; exact base/head; changed files; test commands/results and CI link/status; required review verdict and SHA or documented not-required; limitations/remaining risks; owner decision and next concrete task. For technical experiments, distinguish execution PASS from reproducibility, data rights and proven edge. Negative results are valid. A technical PASS does not authorize live trading or a paid challenge.

Target allocation (not measured): 60% build/experiments, 25% research, 10% review, 5% governance. Review effort is proportional to consequence; no artificial reporting overhead. Timebox each task upfront. A blocked task gets an explicit decision, not an infinite loop.

## Current application: QLAB-001

The reported official LightGBM workflow passed technically; B1 and B3 were reported resolved on 61568223. B2 remains data-rights uncertainty. Owner must explicitly approve a narrowed text-only closeout and confirm MSVC/SDK installation if true. Do not further use/download/share/commit that dataset; owner consent does not confer rights. Record the decision, only permissible technical evidence and portable instructions. Required exact-head reassessment and owner merge authorization still apply; no automatic exception. Sprint 2 starts only under its own boundaries with data rights checked before download. This example does not itself approve or merge PR #189.

## QuantMetrics adoption — owner action required

The trusted agent-path-policy prohibits agent-authored AGENTS.md, .cursor/** and .github/** changes. This document is a proposal for the general workflow until the owner adopts it in those protected instruction files through the existing legitimate owner-controlled procedure. It does not override AGENTS.md, required CI or task manifests. Do not bypass the path policy.

Owner change: replace only the canonical workflow paragraphs in AGENTS.md with: 'Use docs/DEVELOPMENT_WORKFLOW.md (v2) for human-directed local development. Importance 1–5 determines the review level; high-impact design and independent validation, exact-head evidence, max two bounded repairs and owner merge approval remain mandatory where required. No generic Claude review for levels 1–2. Safety, research preregistration, existing project/task/incident gates and protected paths always win.' Preserve every hard safety prohibition and research constraint. In .cursor/rules/propfirm-alpha.mdc refer to that AGENTS.md section. In .github/PULL_REQUEST_TEMPLATE.md make independent review conditional on the adopted tier/task, not every PR. Do not change the automation SPEC/workplan or path-policy itself; they remain binding for automated pilot activity. Owner-controlled changes to protected files require their existing review/merge procedure, not an agent bypass.
