# Solo merge guard design

**Status** Proposed design for independent review. This document does not authorize activation, new credentials or ruleset changes.

## Goal

The owner should be able to merge routine eligible documentation without a second person. Agents may finish bounded work and leave PRs ready for the owner. Protected changes retain code-owner review. The initial pilot is limited to `docs/agent-loop/pilot-glossary.md`. Expansion requires a separately reviewed owner decision.

PR #168 is superseded as a design. A CODEOWNERS exception alone cannot check file modes or ensure the intended rules remain enabled.

## Components and identities

Use a dedicated GitHub App to publish the `solo-merge-guard-v1` commit status. Install it only on this repository with metadata read, contents read, pull requests read and commit statuses write. No contents write, administration, review write or bypass. GitHub documents App-sourced required status checks and `integration_id`. Pin the App integration ID in the ruleset, read it back and prove a different source cannot satisfy it. Do not select any source. A check run would require checks write and is not the selected API. If GitHub cannot bind the commit status to this App in the actual repository, stop and retain the current rules.

The separate n8n verifier receives the App's signed pull-request webhook. The installed n8n UI offers GitHub App authentication. Verify raw-body signature handling and status API authentication in a test before relying on them. n8n documents Crypto HMAC credentials. Verify the installed node can use the exact raw bytes with an encrypted credential and constant-time comparison. If it cannot, stop and review a separate verifier. Store App keys and webhook secrets only in encrypted credentials. Restrict workflow and credential editing to the owner, exclude secrets from logs, and disable execution-data retention where secrets could appear. Treat n8n administrators as trusted operators.

Protected agent PRs need an author distinct from the owner for the owner's code-owner approval. Use a separate, narrowly scoped author identity for task branches and PRs. Audit the actual identity, permissions and accessible credential references of every Cursor, n8n and model integration. Record evidence without token values. No agent or workflow may use an owner token or the verifier key. The author and verifier must be separate installations with separately restricted key storage. If n8n editors can access both credentials, separate the verifier into an owner-controlled instance or stop. No app, bot or agent receives bypass rights.

Create a separate ruleset restricting updates to main, with only the owner allowed a pull-request-only bypass of that restriction. Use the supported repository admin role only if the owner is the sole member and no automation can act as that role. The separate protection ruleset must have no bypass actors and must require the guard, existing CI checks, PRs and code-owner review. Bypassing the update restriction must leave those protections enforced. Prove the result on a test branch through both UI and API, including denied direct pushes and unauthorized merge attempts. If the repository cannot enforce this separation, retain the current protected route and stop the rollout. The existing `protect-main` bypass is not proof of this separation.

## Verification

1. Verify `X-Hub-Signature-256` over the original request bytes with constant-time comparison before parsing or acting. Reject missing or invalid signatures, malformed payloads and unexpected repository IDs. No public manual-retry endpoint is allowed. Only the owner may invoke a separate authenticated manual entry point, which refetches all data and never accepts a caller-supplied verdict. Never execute PR code, commands or URLs.
2. Refetch the open PR targeting main, current full head and base SHAs, all changed-file pages and Git tree entries. Require the number of unique entries to equal the PR's changed-file count. Reject incomplete, duplicate, inconsistent or capped results. GitHub's files endpoint has a limit. Read trees through GitHub without checking out PR code. Forks may be evaluated only if all required objects are accessible with the same read-only identity. Otherwise fail closed.
3. Fetch GitHub's current test merge SHA and verify its two parents equal the current base and head. Require a conflict-free, available test merge commit. Compare the base tree to the test merge tree and reconcile the change list with the PR files. Publish the guard status **only on that test merge SHA**, never on the head SHA. GitHub uses the test merge commit when it has a status and otherwise falls back to the head; with no guard success on the head, fallback must block. Verify this behaviour and compatibility with all existing CI checks on a real test branch. A new base produces a different test merge SHA even when the head is unchanged. If GitHub cannot enforce the status this way, stop and redesign.
4. Read active rules using `GET /repos/{owner}/{repo}/rules/branches/main` with metadata read. Inspect the effective base CODEOWNERS file, its precedence and size, and `GET /repos/{owner}/{repo}/codeowners/errors?ref=<base-sha>` with contents read. Pin the reviewed ownership mapping, including ownership of CODEOWNERS itself. Verify strict up-to-date, required checks and code-owner review after activation. Read the expected App integration ID from the rules response. The read-only App cannot see bypass actors, so the owner must verify and record bypass configuration separately.
5. Recheck head, base and test merge SHA immediately before posting. Publish success only for the verified test merge SHA. On a valid event with an error, post failure to the known test merge SHA if possible. Timeouts, rate limits, incomplete responses and App revocation never produce a success. Retry only bounded read requests with backoff, then alert the owner. Log SHAs, outcome and configuration fingerprints without secrets. Recompute on relevant PR events and owner requests. Duplicate deliveries may be recomputed safely. Invalid webhooks cannot alter any status.
6. GitHub status is attached to a commit, not a PR. Never claim atomic validation of mutable rules. Freeze merges during owner changes to rules or CODEOWNERS, verify the new configuration, and re-evaluate affected PRs. Change the versioned required status context when the guard policy changes. Monitor configuration drift and alert the owner. Require strict up-to-date branches. The pilot excludes merge queues until a separately reviewed `merge_group` design exists. Test base changes and configuration changes between status and merge. If stale success can permit an ineligible merge, do not activate.
7. The guard checks structure and configuration. It cannot prove the meaning of prose, authorship, or independent review. The owner checks the exact diff before merging. Before activation verify that the pilot glossary is not consumed as executable instructions or policy. A change to a rule or instruction is ineligible even if the file mode matches.

## Decision table

| Change | Guard result after activation | GitHub review |
| --- | --- | --- |
| Exactly one modification to the existing pilot file, mode `100644` in both trees | Success, solo candidate | No general approval, owner reviews diff before merge |
| Addition, deletion, rename, mode change or non-regular file involving the pilot | Failure | Split or redesign the PR |
| Other files, including mixed PRs with a valid pilot modification | Success only when protected ownership and active rules are verified | Code-owner approval required by GitHub |
| Missing data, invalid ownership, unexpected configuration or failed signature | No passing status | Merge blocked |

The owner is the code owner of all paths except the exact pilot file. Use a root CODEOWNERS file with an explicit default owner, explicit ownership of CODEOWNERS and a final exact-path exception. Verify no higher-priority `.github/CODEOWNERS` exists and that GitHub accepts the patterns. Protected bot-authored PRs can receive the owner's approval. An owner-authored protected PR cannot receive self-approval. Before activation the existing exceptional PR-only bypass remains subject to WORKPLAN §5. After activation the new no-bypass protection still applies, so use a genuinely separate author for protected changes or stop for an authorized human review. Model comments alone do not count as formal approval.

## Activation and rollback

1. Obtain independent design review, then implement the verifier and fixtures in isolation. Independently review the exact implementation SHA and test outputs. Keep existing protections active.
2. Owner reviews and authorizes App installation, credential storage and ruleset changes at action time. Export existing rules and bypass configuration before changes. Audit all integration access. Establish and test the separate owner-only update restriction without relaxing existing protections.
3. Bootstrap root CODEOWNERS through the current protected route. Its PR is governed by the old base configuration and cannot approve itself. The new ownership applies only after merge to main. Keep the existing approval count and last-push rule during bootstrap. No new required status is enabled yet.
4. On an authorized test branch, run the verifier in shadow mode and establish a successful status on the actual test merge SHA. Confirm the App identity and strict rule behaviour. Test pilot, protected and mixed PRs, failed guard, wrong App, new head, base update, changed CODEOWNERS or ruleset and unauthorized merge. Establish that the owner cannot bypass the no-bypass protection. Prove required CI still passes on the SHA GitHub evaluates. Stop on any failure.
5. After the first successful verifier run and the bootstrap merge are documented, enable code-owner review and the App-pinned required status in the no-bypass protection ruleset while keeping existing approvals and last-push rules. Read back the live rules and repeat tests. Only then may the owner set general approvals to zero and turn off last-push approval. Keep required checks, PR-only updates, resolved conversations, stale-review dismissal, force-push and deletion restrictions. Verify protected paths still require code-owner approval.
6. If any test fails, restore the exported ruleset and stop activation. Disable the verifier and revoke its key if compromised. Record exact SHAs, test evidence, configuration and observed outcomes. Never claim a fixture proves live GitHub enforcement.

## Acceptance tests

Exercise valid pilot and protected changes, mixed files, add/delete/rename, symlinks, executable files, submodules, missing pages, inconsistent SHAs, invalid signatures, duplicate and stale events, wrong repositories, unknown CODEOWNERS syntax and missing rules. Check protected changes to CODEOWNERS and the verifier design itself. Test failure and recovery after a base update and configuration drift. Validate live enforcement separately from fixture tests.

## Implementation boundary

The existing `agent-path-policy` and workflow files stay unchanged. No gate exceptions are reopened. The verifier does not approve reviews, merge PRs or change rules. All merge decisions stay with the owner. If the proposed controls cannot be proven, retain the current protected route and do not activate the exception.

## References

- [GitHub required status checks and expected source](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- [GitHub rules API](https://docs.github.com/en/rest/repos/rules)
- [GitHub CODEOWNERS errors API](https://docs.github.com/en/rest/repos/repos#list-codeowners-errors)
- [GitHub test merge commit status behaviour](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)
- [GitHub App installation authentication](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation)
- [GitHub webhook signature validation](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries)
- [GitHub CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)
- [Commit statuses API](https://docs.github.com/en/rest/commits/statuses)
- [n8n Crypto credentials](https://docs.n8n.io/integrations/builtin/credentials/crypto)
