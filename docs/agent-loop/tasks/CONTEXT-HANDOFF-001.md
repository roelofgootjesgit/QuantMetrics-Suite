# CONTEXT-HANDOFF-001 — Project context handoff

**task_id:** CONTEXT-HANDOFF-001
**status:** PROPOSED_OWNER_REVIEW
**base_ref:** main
**base_sha:** 0c5548e372a089cdafac26beb1e1ee14c4d7bdd6
**risk_class:** LOW — documentation only
**objective:** Append the approved project-context handoff decisions to the decision log.
**why:** Keep GPT, Claude and Cursor aligned with the same versioned project decisions when n8n loads context.
**sources:** AGENTS.md, docs/agent-loop/WORKPLAN.md, docs/agent-loop/DECISION_LOG.md and the owner's project-context request.
**allowed_paths:**
- `docs/agent-loop/DECISION_LOG.md`

**excluded_actions:**
- No changes to workflows, policies, agent instructions, task manifests or application code.
- No credentials, private chat transcripts, billing amounts or personal data in the public repository.
- No Cursor run, model API call, trading operation, merge or push to main.
- Stop if the proposed entry conflicts with the current project rules. No automatic retry.

**acceptance_criteria:**
- Append a dated, concise entry describing the versioned context handoff.
- State that n8n reads approved repository context per run and passes relevant context to reviewers.
- State that new ChatGPT chat decisions require explicit recording. No automatic ChatGPT chat synchronization is claimed.
- Preserve the owner approval and merge route and the existing safety restrictions.
- Record the mentor's evidence-first principles and hypothesis-to-promotion review structure in a short project-specific summary.

**required_tests:**
- Check the diff changes only the decision log and contains no private data. Documentation only.

**deliverables:**
- One draft PR with the log entry and exact head SHA.
- Report validation results and leave merge to the owner.

**max_repair_rounds:** 0
**owner_decisions:** This is a proposed documentation task. Owner review of this manifest and a separate task authorization are required before execution. Merging this manifest does not authorize an agent run.
