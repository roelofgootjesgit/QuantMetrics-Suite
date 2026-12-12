# PHASE-A-001 — Docs-only manual loop pilot

**task_id:** PHASE-A-001  
**parent_task_id:** null  
**status:** READY_FOR_MANUAL_PICKUP  
**execution_mode:** manual_phase_a  
**base_ref:** main  
**base_sha:** dd083a70cedb2dcf3ebc0e095b99ef3e953b3651  
**risk_class:** LOW — documentation only  
**objective:** Create a small glossary page that lets us manually test the Cursor → Claude → GPT review loop without enabling event triggers.  
**why:** Validate task scope, exact-SHA result/review handling, and stop behavior on one trivial in-repository Markdown change before building workflow automation.  
**sources:** none; use only the definitions in this task.  
**allowed_paths:**
- `docs/agent-loop/pilot-glossary.md`
**excluded_actions:**
- Do not change any other path.
- Do not edit `.github/**`, `AGENTS.md`, `AGENTS.*`, `.cursor/**`, `.claude/**`, `.codex/**`, `.windsurf/**`, or root agent instruction files.
- Do not add workflows, triggers, secrets, tokens, or permissions.
- Do not change trading logic, account-risk rules, prop-firm rules, or data sources.
- Do not merge or push to `main`.
**acceptance_criteria:**
1. The PR changes exactly `docs/agent-loop/pilot-glossary.md`.
2. The page defines: Task ID, PR head SHA, Required check, and Stop condition in plain language.
3. No external sources or unsupported repository claims are introduced.
4. The Cursor result names the full 40-character implementation SHA and is posted outside the code PR head.
5. Claude reviews the exact current PR head SHA; GPT triages only if the result, review, and current head SHAs match.
6. If any path or SHA is out of scope or mismatched, stop and report it; do not repair outside the two-round limit.
**required_tests:** none; docs-only. Record tests as NOT RUN with that reason.
**deliverables:**
- One draft PR with the single allowed file.
- A PR comment or retained artifact with task_id, base_sha, implemented_sha, changed paths, CI status, and tests NOT RUN.
- A Claude review comment bound to the exact full head SHA.
- A GPT triage note with SHA-match result and any stop condition.
**review_required:** true
**owner_decisions:** none for this bounded pilot.
**max_repair_rounds:** 2
**idempotency_key:** PHASE-A-001:dd083a70cedb2dcf3ebc0e095b99ef3e953b3651

## Manual start instructions

This task has no event trigger. The owner manually asks Cursor to execute this Markdown task from a fresh task branch based on `dd083a70cedb2dcf3ebc0e095b99ef3e953b3651`. Cursor must open a draft PR and stop after reporting the PR URL and head SHA. Do not merge it.