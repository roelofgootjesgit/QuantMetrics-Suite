# Separate GitHub App identity for draft PR creation

**Status:** Design for independent review. No installation, activation, merge or ruleset change is authorized by this document.

## Objective and context

The owner works alone. A PR authored as the owner cannot receive that owner's formal GitHub approval. PR #169 proposed a separate merge guard and reached the repair limit. This design starts a new route. It preserves the existing protection and puts the owner in a position to review and merge an independently authored draft PR.

This is a high-impact CI/security design. The existing SPEC and WORKPLAN remain authoritative until their separately reviewed updates are merged. Do not treat this proposal as permission to run an agent or change a protection.

## Proposed flow

1. The owner authorizes a bounded task using the existing task manifest and intake. Cursor works on its task branch. Configure the supported Cursor API mode with automatic PR creation disabled. Require the exact completed branch and full head SHA. Verify that the branch was pushed without an owner-authored PR; otherwise stop. Never infer a branch from free-form agent text.
2. An isolated n8n workflow validates the authorized task, repository, branch, head, base and changed paths using GitHub metadata. It checks the complete paginated diff, including previous paths for renames, against the trusted base manifest and hard denylist. It rejects missing, stale or conflicting evidence and an existing open PR for the branch. No PR-head code is executed.
3. The workflow uses a dedicated GitHub App installation token to create a draft PR targeting main. It re-reads the created PR and verifies the exact app bot login and ID, repository, base, head ref and SHA. It records the task key and PR number durably. Ambiguous create responses are reconciled by reading GitHub before any further attempt. A mismatch stops the task for inspection.
4. Existing CI and path-policy checks run normally. Claude reviews the exact current head and posts an advisory artifact. GPT triages the matching evidence. Any push invalidates the earlier review and approval as required by the existing rules. The owner reviews, formally approves and merges in GitHub when ready. Work on another independently authorized task can proceed while a PR awaits merge.

The GitHub App is a PR opener, not a reviewer or merger. No workflow calls the merge, approval, ruleset, permission or branch-write endpoints. Its installation has **Pull requests: write**, **Contents: read**, and implicit **Metadata: read** only, limited to this repository. No administration, checks write, contents write, bypass or broker access. GitHub's merge endpoint requires Contents write. Pull requests write also permits other PR operations, so isolate the credential and restrict the n8n workflow to the specific create/read operations. Do not give the app private key or installation token to Cursor, a model, or a public workflow. Store it in the credential store, never in the repository or execution output.

## Verification and limits

- Verify the actual installation permissions and exact bot identity using GitHub, without logging tokens. Verify that the owner can formally approve a bot-authored draft after it is marked ready, and that last-push approval and all required checks are still enforced. A bot author alone does not guarantee mergeability. The owner must not be the last pusher if the active rule disallows that.
- Verify Cursor's actual push actor, permissions and branch behavior for the selected API mode. Its existing installation may have broader permissions. No agent or app gets bypass or admin rights. If the required identity or restrictions cannot be established, stop and report the limitation.
- Only a trusted owner-authorized task may start the opener. The signed-event and durable-claim protocol below is mandatory. Recheck the head immediately after creating the PR and again before triage. No automatic retries of uncertain create requests.
- Keep existing hard deny paths, required checks, independent exact-SHA review, owner merge approval and all trading and spending boundaries. Do not relax branch protection or permit app approvals to satisfy human approval. A successful opener is not evidence that the full gate passed.
- Existing PRs cannot have their author changed. Leave them intact. Any replacement must preserve the branch and evidence, avoid duplicate PRs and receive fresh review and checks. Closing an existing PR requires a separate owner decision.

## Authorization, push identity and durable claims

- The ingress accepts only GitHub repository webhook deliveries with a valid HMAC-SHA256 signature over the raw body, verified with a dedicated secret before parsing. Check the exact repository ID, expected event/action and owner actor for the existing `issues.labeled` / `agent:ready` transition. Validate the signed payload shape for the declared event. Delivery headers alone are not authenticated. Deduplicate the signed body and the task key durably, check the current issue label and state, and retain claims to reject replays. Only the authenticated ingress may create an authorization record. The opener has no public start endpoint and accepts only records from the restricted internal workflow.
- Pin the owner-authorized task ID, linked issue, base SHA, idempotency key and permitted paths in that record. Read the manifest from that exact base SHA using GitHub, verify the linked issue and task fields, and reject any mismatch. The PR body and model output are untrusted data. Bind the Cursor agent/run IDs returned by the existing intake to the same record. Check the completed run and the actual GitHub branch against it. If the API cannot prove the binding, stop.
- Require signed GitHub push deliveries for the exact task ref and head SHA, with a verified Cursor actor distinct from the owner. Commit author fields alone do not prove the last pusher. For a repair, only the authorized Cursor identity may push to the task branch. An owner push, missing/out-of-order evidence or an unverified actor blocks the solo path. Recheck the active last-push rule and GitHub's actual approval eligibility before activation and after any push. If Cursor's API mode pushes as the owner, this route is unavailable until a verified non-owner identity is configured.
- Before any PR lookup or creation, atomically insert a unique `repository_id + task_id + base_sha` claim in a durable store with a real uniqueness constraint. Only the winning execution can proceed. Persist `CREATING` before the POST and the PR number and SHA after success. Check all PR states for the exact branch and base. A conflicting, closed or merged PR stops creation. After a timeout or crash, reconcile by reading GitHub and the claim. Never repeat an uncertain POST automatically. An inconclusive claim requires owner inspection. Verify the store's atomicity with concurrent fixtures before activation.
- Fix the expected app bot ID and login in trusted configuration outside the PR. Use a short-lived installation token generated for this repository. Restrict access to the dedicated credential and workflow in n8n. Use fixed URLs and HTTP methods. If the n8n plan cannot isolate credentials from unrelated editors or workflows, do not activate. Contents read is required to fetch the pinned manifest and compare branch content.

## Rollback

Disable new intake and the opener first. Preserve claims, PRs and evidence for owner inspection. The owner reviews any open or suspicious PRs and decides whether to close them. Revoke the installation and rotate the app private key if compromise is suspected. Restrict access to execution history, redact or purge sensitive logs under the applicable retention policy, and verify credentials and actor identity before any reactivation. Existing branch protection remains unchanged.

## Acceptance and tests

Use isolated fixtures for correct creation, duplicate events, an existing PR, head changes before and after creation, missing or invalid manifest, renamed or forbidden paths, incomplete pagination, app identity mismatch, ambiguous API responses, and credential failure, invalid signatures and replayed deliveries, owner pushes, out-of-order push events, concurrent claims, a crash after create and hostile PR text. Test that the opener never calls merge or review endpoints and never receives contents-write or bypass. Check that a human-authored PR remains subject to existing rules.

After independent design approval, separately review the SPEC and WORKPLAN changes needed to authorize the new PR-opening actor. Implement an inactive n8n workflow with fixture tests first. The owner must separately approve any new app installation and credential access. Run one bounded, authorized pilot only after permissions and identity are verified. No paid run, new secret, ruleset change or merge is implied by this design.

## Sources and rollback

- `AGENTS.md`, `docs/agent-loop/WORKPLAN.md` §2.1, §5–§9, and `docs/plans/AGENT_WORK_LOOP_AUTOMATION_SPEC_PLAN_DRAFT.md`
- GitHub REST create PR and merge permission requirements at https://docs.github.com/en/rest/pulls/pulls
- Cursor's SDK describes the `autoCreatePR` option at https://cursor.com/blog/typescript-sdk

Disable the new n8n opener and revoke only its dedicated installation if verification fails. Preserve PRs and evidence for the owner. Existing protection and unrelated workflows stay unchanged.
