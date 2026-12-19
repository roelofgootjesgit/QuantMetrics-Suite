# Solo merge guard design

**Status** Proposed design for independent review. This document does not authorize activation, new credentials or ruleset changes.

## Goal

The owner should be able to merge routine eligible documentation without a second person. Agents may finish bounded work and leave PRs ready for the owner. Protected changes retain code-owner review. The initial pilot is limited to `docs/agent-loop/pilot-glossary.md`. Expansion requires a separately reviewed owner decision.

PR #168 is superseded as a design. A CODEOWNERS exception alone cannot check file modes or ensure the intended rules remain enabled.

## Components and identities

A dedicated GitHub App posts the `solo-merge-guard` commit status. Install it only on this repository with metadata read, contents read, pull requests read and commit statuses write. No contents write, administration, review write or bypass. Pin this App as the expected source of the required status. An unpinned status name is insufficient.

The separate n8n verifier receives the App's signed pull-request webhook. The installed n8n UI offers GitHub App authentication. Verify raw-body signature handling and status API authentication in a test before relying on them. Store the App key and webhook secret only in encrypted credentials with restricted editors. Treat n8n administrators as trusted operators. Do not put secrets in workflow data, logs, repo files or model prompts.

The authoring identity must be distinct from the owner for protected agent PRs that need the owner's code-owner approval. Use a separately scoped author identity with only the permissions needed to write task branches and PRs. Audit actual Cursor, n8n and model integration credentials and identities before activation. A shared owner token can merge or bypass as the owner and defeats owner-only merging. Block activation until that access is removed or isolated. Do not grant the verifier authoring rights.

Enforce owner-only merges with a separate ruleset restricting updates to main. Give only the owner the minimum supported pull-request-only bypass for this restriction. Keep this rule separate from the protection ruleset so bypassing the update restriction does not bypass the guard, checks or review rules. Verify on the actual repository that the owner can merge normally, other identities cannot, and direct pushes remain blocked. If the available GitHub plan or actor types cannot enforce this separation, do not activate.

## Verification

1. Verify the HMAC over the original request bytes with constant-time comparison. Reject invalid signatures, malformed payloads and unexpected repository IDs. Never execute PR code, commands or URLs.
2. Refetch the open PR, full current head and base SHAs, all changed-file pages and necessary Git tree entries from GitHub. Require the number of unique file entries to equal the PR's changed-file count. Reject incomplete, duplicate, inconsistent or capped results. GitHub's files endpoint has a limit, so an over-limit PR fails closed.
3. Evaluate the active rules for main and the effective base CODEOWNERS file. Respect GitHub's location precedence, size limit and parsing rules. Pin the reviewed ownership mapping, including ownership of CODEOWNERS itself. Require the code-owner review setting, required checks and PR-only controls after activation. Read the rules through the branch rules API. The App cannot see bypass actors without write access, so the owner must verify and record bypass configuration separately.
4. Recheck the head and base before posting the status. Publish only to the verified head SHA. For an error or uncertain classification publish failure when the head is known, or leave it without a passing status. Never reuse a previous result for another head or base. Recompute on relevant PR events and on demand. Duplicate deliveries may be recomputed safely. Store no decision based solely on a delivery ID. Require up-to-date branches and retest after base changes. A missed webhook on a new SHA leaves the required status unsatisfied.
5. The guard checks structure and configuration. It cannot prove the meaning of prose, authorship, or independent review. The owner checks the exact diff before merging. Before activation verify that the pilot glossary is not consumed as executable instructions or policy. A change to a rule or instruction is ineligible even if the file mode matches.

## Decision table

| Change | Guard result after activation | GitHub review |
| --- | --- | --- |
| Exactly one modification to the existing pilot file, mode `100644` in both trees | Success, solo candidate | No general approval, owner reviews diff before merge |
| Addition, deletion, rename, mode change or non-regular file involving the pilot | Failure | Split or redesign the PR |
| Other files, including mixed PRs with a valid pilot modification | Success only when protected ownership and active rules are verified | Code-owner approval required by GitHub |
| Missing data, invalid ownership, unexpected configuration or failed signature | No passing status | Merge blocked |

The owner is the code owner of all paths except the exact pilot file. Use a root CODEOWNERS file with an explicit default owner, explicit ownership of CODEOWNERS and a final exact-path exception. Verify there is no higher-priority `.github/CODEOWNERS` or `docs/CODEOWNERS` override and that GitHub accepts the patterns. Protected bot-authored PRs can receive the owner's approval. An owner-authored protected PR cannot receive self-approval. It must use the existing exceptional PR-only bypass with the required independent exact-head review, green checks and recorded rationale, or be recreated by a genuinely separate author. Model comments alone do not count as formal approval.

## Activation and rollback

1. Obtain independent design review, then implement the verifier and fixtures in isolation. Independently review the exact implementation SHA and test outputs. Keep existing protections active.
2. Owner reviews and authorizes App installation, credential storage and ruleset changes at action time. Export existing rules and bypass configuration before changes. Audit all integration access. Establish a separate owner-only update restriction and test it without relaxing existing protections.
3. Bootstrap root CODEOWNERS through the current protected route. Keep the existing general approval count and last-push rule while enabling code-owner review and requiring the App-sourced status. The verifier may report pilot classifications in a non-required shadow mode during bootstrap. The bootstrap PR follows the existing protected process and cannot approve itself.
4. Test a valid pilot PR, protected and mixed PRs, a failing guard, an incorrect status source, a new head and an unauthorized merge attempt. Test the actual expected App identity and ruleset behavior on an owner-authorized test branch before changing main. Only after results are verified may the owner set general approvals to zero and turn off last-push approval. Retain code-owner review, required checks, PR-only updates, resolved conversations, stale-review dismissal, force-push and deletion restrictions. Keep protections against protected-path self-approval.
5. If any test fails, restore the exported ruleset and stop activation. Disable the verifier and revoke its key if compromised. Record exact SHAs, test evidence, configuration and observed outcomes. Never claim a fixture proves live GitHub enforcement.

## Acceptance tests

Exercise valid pilot and protected changes, mixed files, add/delete/rename, symlinks, executable files, submodules, missing pages, inconsistent SHAs, invalid signatures, duplicate and stale events, wrong repositories, unknown CODEOWNERS syntax and missing rules. Check protected changes to CODEOWNERS and the verifier design itself. Test failure and recovery after a base update. Validate live enforcement separately from fixture tests.

## Implementation boundary

The existing `agent-path-policy` and workflow files stay unchanged. No gate exceptions are reopened. The verifier does not approve reviews, merge PRs or change rules. All merge decisions stay with the owner. App installation and security rule changes remain separate owner-controlled actions.

## References

- [GitHub required status checks and expected source](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- [GitHub rules API](https://docs.github.com/en/rest/repos/rules)
- [GitHub App installation authentication](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation)
- [GitHub webhook signature validation](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries)
- [GitHub CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)
- [Commit statuses API](https://docs.github.com/en/rest/commits/statuses)
