# PHASE-B-001 — Build the fail-closed path-policy workflow

**task_id:** PHASE-B-001  
**parent_task_id:** PHASE-A-001  
**status:** READY_FOR_MANUAL_PICKUP  
**execution_mode:** manual_phase_b  
**base_ref:** main  
**base_sha:** dd083a70cedb2dcf3ebc0e095b99ef3e953b3651  
**risk_class:** HIGH — CI/security  
**objective:** Prepare a separately reviewable workflow PR that adds a read-only, SHA-safe agent path-policy check.  
**why:** Prevent an agent PR from escaping its approved paths or changing the workflow/policy that checks it.  
**sources:**
- Approved design: PR #141 at `b71d2c4d3f194c13603889b135be27b2cc71bdd6` — https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/141
- Phase A result: PR #142 at `20c0162c36000fbab62766d6da9303d655dd2090`, Claude APPROVE — https://github.com/roelofgootjesgit/QuantMetrics-Suite/pull/142
**allowed_paths:**
- `.github/workflows/agent-path-policy.yml`
- `scripts/ci/check_agent_pr_paths.py`
- `tests/ci/test_agent_pr_path_policy.py`
- `docs/plans/AGENT_WORK_LOOP_AUTOMATION_SPEC_PLAN_DRAFT.md`
**excluded_actions:**
- Do not merge or push to `main`.
- Do not enable a Cursor task trigger, Claude review trigger, GPT trigger, auto-merge, or any secret/token with write permissions.
- Do not modify the active GitHub ruleset from this task. Document the exact owner/admin setting that must be applied and verified.
- Do not check out, execute, source, or read changed file contents from a PR head.
- Do not infer Cursor identity from PR `user.login` or event actor. PRs may be opened under the owner account even when Cursor authored the commit.
- Do not use `allowed_bots: "*"` or treat an `allowed_bots` value as proof of who initiated a run.
- Do not change any path outside `allowed_paths`; inside `.github/**`, only the exact workflow file listed above may change in this bootstrap PR.
**acceptance_criteria:**
1. Add a `pull_request_target` exception only for the path-policy check; document that exception in §4 of the approved SPEC/PLAN copied from the exact source SHA above.
2. The workflow runs from the base branch and obtains changed filenames through the GitHub Pull Requests Files API. Consume only each file's `filename` field; verify pagination/completeness against the PR's changed-file count and fail closed on API errors, truncation, or malformed responses.
3. Never check out the PR head, execute PR code, consume patches/diffs/file contents, or interpolate PR-controlled values into shell commands. If base files/manifests are needed, read only from the exact PR base SHA.
4. Enforce a hard denylist for agent PRs regardless of `allowed_paths`: `.github/**`, `AGENTS.md`, `AGENTS.*`, `.cursor/**`, `.claude/**`, `.codex/**`, `.windsurf/**`, and root agent instruction files (`CLAUDE.md`, `CODEX.md`, `GEMINI.md`). The denylist/policy must come from the trusted base version and cannot be overridden by a task manifest.
5. For agent task PRs, enforce `allowed_paths` from an owner-reviewed task manifest on the base SHA. Fail closed if task identity, manifest, declared base SHA, path list, or PR-to-task linkage is missing, ambiguous, stale, or invalid. Do not use PR author identity as the agent classifier; document the owner-account attribution observed in Phase A and require task/run metadata for any future Cursor/Claude trigger.
6. Use explicit least-privilege workflow permissions (read-only; no `contents: write`, issues write, checks write, or secrets). The only required result context is named `agent-path-policy`.
7. Update §4 to say this specific metadata-only path-policy check is the sole `pull_request_target` exception for the pilot. Keep arbitrary comment/target triggers prohibited for all other jobs.
8. Add automated tests/fixtures for allowed paths, denied protected paths, malformed/missing manifests, stale base SHA, pagination failure, and empty/oversized file lists.
9. Document that `agent-path-policy` must be added as a required check to the active `protect-main` ruleset before enabling any agent-run trigger. The workflow PR itself is a documented bootstrap exception because the check cannot run from the base until the workflow is merged. Stop before merge or ruleset changes.
10. Open a draft PR and stop with its URL, full head SHA, changed paths, test results, CI evidence, and exact admin configuration still outstanding.
**required_tests:** Add focused tests for the path-policy parser/checker and run them; full repository CI remains the PR gate. Report commands and results accurately.  
**deliverables:**
- One draft PR with only the allowed files.
- Cursor result comment outside the code PR head, naming full `implemented_sha`.
- A SHA-bound Claude review request. Do not commit the result or review into the code branch.
- A clear note that no triggers were enabled and no ruleset setting was changed.
**review_required:** true — CI/security change; independent review required.
**owner_decisions:** No merge, ruleset change, or trigger activation in this task.
**max_repair_rounds:** 2
**idempotency_key:** PHASE-B-001:dd083a70cedb2dcf3ebc0e095b99ef3e953b3651

## Manual start instructions

This task has no event trigger. The owner manually asks Cursor to execute it from a fresh work branch based on `dd083a70cedb2dcf3ebc0e095b99ef3e953b3651`. Cursor must inspect the approved SPEC/PLAN at the source SHA above, implement only the allowed paths, open a draft PR, and stop.