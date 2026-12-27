# Separate GitHub App identity for draft PR creation

**Status:** Design for independent review. This document authorizes no installation, activation, merge or ruleset change.

## Objective and limits

A solo owner cannot formally approve a PR authored by their own GitHub account. Provide draft PRs authored by a separate GitHub App so the owner can approve and merge under the existing rules. The owner remains responsible for task authorization and final merge. This is a high-impact CI/security design following the stopped #169 route. The existing SPEC and WORKPLAN remain authoritative until their separately reviewed updates are merged.

Cursor works on an authorized task branch with automatic PR creation disabled. The isolated n8n opener creates one draft PR from the verified branch. Existing CI, path policy, Claude advisory review and GPT triage remain required. Independent authorized tasks may continue while a PR awaits the owner's merge decision. Existing PRs cannot be reattributed and remain untouched.

## Feasibility gate

Before production implementation or activation, check existing evidence and document a go/no-go result. Verify the supported Cursor API mode can push a branch without opening a PR and that GitHub reports a non-owner Cursor push actor. Verify the app-authored draft can be marked ready and formally approved by the owner under the actual last-push rules. Commit author fields do not establish the pusher. If existing evidence is insufficient, request separate owner authorization for one bounded test in an isolated repository or branch with equivalent rules. A failed or inconclusive test stops this route. No automatic paid run or ruleset change is authorized.

Only the verified Cursor identity may push repairs to the task branch. An owner push or missing identity evidence blocks the solo route. A new push requires fresh exact-SHA review and applicable checks.

## Authorization and event handling

Use one owner-configured GitHub repository webhook for issue and push events. Verify HMAC-SHA256 over the raw body before parsing, with constant-time comparison. The webhook secret is separate from the GitHub App private key and bound to the n8n ingress. Check repository ID, signed payload shape, exact owner actor, issue state and `agent:ready` label. Header values alone do not authenticate an event. Persist signed-body and task-key deduplication records. Only the authenticated ingress may create authorization records. The opener has no public start endpoint and accepts records only from the restricted internal workflow.

Pin task ID, linked issue, base SHA, idempotency key and allowed paths in the authorization record. Read the manifest at that exact base SHA from GitHub and verify its issue and fields. Bind the Cursor agent and run IDs returned by the existing intake to the record. Verify the completed run and GitHub branch against it. Stop if the API cannot prove the binding. PR text and model output are untrusted data.

For each signed push, verify the exact task ref, actor and before/after SHA against the recorded chain and current GitHub head. Do not overwrite newer records with late deliveries. Missing or out-of-order evidence blocks creation until the owner reconciles the chain. Rotate the webhook secret through a controlled change in GitHub and the ingress. For suspected compromise, pause ingestion and revoke the old secret immediately.

## PR creation and recovery

Before any PR lookup or creation, atomically insert a unique `repository_id + task_id + base_sha` claim in a durable store with a real uniqueness constraint. Only the winning execution can proceed. Check the complete paginated comparison, including previous paths for renames, against the pinned manifest and hard denylist. Never execute PR-head code. Check all PR states for the exact branch and base. An existing closed or merged PR, or a conflicting open PR, blocks creation.

Persist `CREATING` before the POST. Create a draft targeting main, then re-read and verify app bot ID and login, repository, base, head ref and SHA. Persist the PR number and SHA. If the head changes, keep the draft and block triage. After a timeout or crash, never automatically repeat the POST. Reconcile the claim against all matching GitHub PRs. Record a uniquely matching PR only when identity and head match. If no unique match can be established, retain the claim as blocked for owner inspection. The owner may release a blocked claim only after confirming no PR or in-flight create exists. Preserve the audit record. Test concurrency and crash recovery before activation.

## App permissions and n8n boundaries

Install the dedicated app only on this repository with Pull requests write, Contents read and Metadata read. Contents read supports the pinned manifest and comparison. No Contents write, administration, checks write or bypass. The GitHub merge endpoint requires Contents write. Pull requests write also allows other PR mutations, which is a residual credential risk.

The opener may only read GitHub and create the draft. It must not submit reviews, mark ready, edit or close PRs, change labels or reviewers, merge, or modify rules. Use fixed URLs and methods. Isolate the app credential from unrelated workflows and editors. Generate a short-lived repository-scoped installation token per execution and do not log or persist it. If n8n cannot enforce the required credential isolation, stop. The expected bot ID and login come from trusted configuration outside the PR. No secret goes to Cursor, model prompts or the repository.

## Rollback and ownership

The owner disables new intake and the opener, preserves claims and inventories all created PRs. Reconcile `CREATING` and blocked claims against GitHub before any restart. Open PRs remain for owner review, including those with CI or review evidence. The owner decides whether to close them. For suspected compromise, revoke the installation, rotate the app private key and webhook secret, verify old credentials no longer work, and restrict and review execution logs under the applicable retention policy. Resume only after verification. Existing branch protection stays unchanged.

## Acceptance and tests

Use isolated fixtures for valid creation, duplicate and concurrent events, invalid signatures and replays, missing or mismatched manifests, hostile PR text, forbidden and renamed paths, incomplete pagination, owner pushes, out-of-order events, head changes before and after creation, identity mismatch, credential failure, ambiguous POST and crashes before and after creation. Assert that only read and draft-create operations occur. Verify the actual permissions and last-push eligibility in the feasibility gate.

After independent design approval, separately review the SPEC and WORKPLAN updates. Prepare an inactive n8n workflow with fixture tests. App installation, credential access, webhook configuration and a bounded live pilot each require an explicit owner decision. No live trading, paid challenge or automatic merge is in scope.

## Sources

- `AGENTS.md`, `docs/agent-loop/WORKPLAN.md` §2.1, §5–§9, and `docs/plans/AGENT_WORK_LOOP_AUTOMATION_SPEC_PLAN_DRAFT.md`
- GitHub PR permissions https://docs.github.com/en/rest/pulls/pulls
- GitHub protected branches https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches
- GitHub webhook validation https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries
- Cursor SDK PR option https://cursor.com/blog/typescript-sdk
