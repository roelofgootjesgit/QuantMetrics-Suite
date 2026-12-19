# Solo merge guard design

**Status** Proposed redesign for external design review. No ruleset change or runtime activation is authorized by this document.

## Objective

Allow the owner to merge routine, explicitly eligible documentation without a second human approval. Keep the existing protected route for policy, CI, security, execution, trading, risk and all other changes. The owner makes every merge decision. Start with `docs/agent-loop/pilot-glossary.md` only. Expand the allowlist only through a separately reviewed owner change.

PR #168 is superseded as a design. Its proposed CODEOWNERS-only exception cannot enforce file type or protect against an accidentally disabled code-owner setting.

## Architecture

Use a dedicated GitHub App identity for a commit status named `solo-merge-guard`. Host the verifier in a separate n8n workflow if its installed version supports the required raw webhook verification and GitHub App authentication. Verify those capabilities before implementation. Do not reuse the owner's personal token. The app is installed only on this repository with metadata read, contents read, pull requests read and commit statuses write. No contents write, administration, secrets, merge or bypass access. App installation and credential storage require separate owner authorization at action time.

The GitHub App sends signed pull-request webhooks to the verifier. Validate the signature over the unmodified request bytes before accepting an event, reject replay or malformed deliveries, and allow only the fixed repository ID. Re-fetch the PR and all relevant data from GitHub using the app installation identity. No code, scripts, commands, URLs or instructions from a PR are executed. Treat titles, descriptions and filenames as untrusted strings.

The guard publishes a status to the exact current PR head SHA using the commit status API. Select the dedicated app as the expected source of the required status in the ruleset. A status name or GitHub Actions identity alone does not uniquely identify this verifier.

## Classification

1. Confirm the PR is open, targets `main`, and its current head and base are full SHAs. Fetch all changed-file pages, compare their count with the PR metadata, and fail closed on missing, inconsistent, truncated or unrecognised data. Fetch Git tree metadata for base and head without checking out PR code.
2. The solo candidate must be exactly one modified existing file at the allowlisted path. Both tree entries must be ordinary files of mode `100644`. Reject additions, deletions, renames, symlinks, submodules, mode changes, mixed paths and incomplete tree data. An invalid change to the exempt path is blocked rather than treated as a protected change.
3. For every other change, use the protected route. Verify the base has the expected effective CODEOWNERS file, no higher-priority override, no parsing errors, and the reviewed ownership mapping. The default owner covers all paths except the single exempt path. A mixed PR remains protected because its other paths have an owner. Check the active ruleset requires code-owner review, required checks and a PR. If ownership or ruleset information cannot be verified with the scoped app, fail closed. The guard does not itself grant approval.
4. For a solo candidate the owner still checks the exact diff for semantic changes, especially policy, trading, risk and instructions. The guard cannot establish meaning or prove authorship. Confirm the glossary is not consumed as executable instructions or policy input before activation. A changed definition that changes a rule is not eligible even if the file mode is valid. Review and triage artifacts must match the current head; model comments do not count as formal approvals.
5. The guard checks the current head again immediately before posting. Publish success only for the verified SHA, otherwise publish failure or leave the new SHA pending. On a new commit, retarget, reopen or other relevant PR change, re-evaluate. Deduplicate deliveries without reusing a result for a different head or base. Enforce strict up-to-date branches. The status is never evidence that a different SHA was reviewed.

## Activation and protected route

Keep the current approval rule until the design, verifier and tests have independent review. Publish CODEOWNERS through its own protected PR and verify GitHub recognises it and the intended owner. The CODEOWNERS file assigns all paths to the owner except the exact glossary path. Verify code-owner review is required for protected and mixed PRs, and check CODEOWNERS itself is protected. Keep the existing general approval count while testing this configuration.

Install and test the dedicated app and verifier, require its status from the expected app source, and verify a deliberately failing status prevents merging. Verify actual permissions of every integration and that none can merge or bypass. Shared owner credentials cannot establish this; do not activate while an agent can use a merge-capable credential. Do not give the guard app an admin or bypass role.

Only after these tests may the owner set general approvals to zero and turn off last-push approval. Retain PR-only changes, required checks, strict up-to-date, stale-review dismissal, conversation resolution, force-push and deletion restrictions. Keep code-owner review on. Recheck both routes. If the expected result fails, restore the prior ruleset immediately and stop the rollout. Record the observed configuration, test PRs and exact SHAs.

Protected changes still require code-owner approval. An owner cannot approve their own PR. The existing PR-only admin bypass remains an exceptional owner action with the existing independent exact-head APPROVE, green checks and prior rationale requirements. No bot bypass or direct-push bypass is permitted. The bootstrap PR for this design also follows the current protected route. Do not relax the existing path-policy or re-open consumed Gate 2 exceptions.

## Acceptance tests

- Eligible single-file modification with both modes `100644` succeeds as a classification; an owner must still review its content.
- Rename, delete, new file, symlink, executable mode, submodule, mixed file set, missing pages or inconsistent SHAs never receive solo success.
- A protected file and a mixed change require code-owner approval in GitHub; changing CODEOWNERS itself remains protected. Invalid or shadowed CODEOWNERS, missing required rules or unavailable API data fail closed.
- Status from a different app or a different SHA cannot satisfy the required check. A new push invalidates the previous result. Exercise stale events, duplicate deliveries, changed base and webhook signature failure.
- Use test fixtures for the verifier and an isolated or explicitly owner-authorized GitHub test to confirm actual ruleset behaviour. Never report a fixture as a live test.
- Verify that the app cannot merge or change settings and that no other integration can use an owner credential to merge.

## Implementation boundary

The design is reviewed before implementation because this is a CI/security change. The existing `agent-path-policy` and workflow files stay unchanged. A separately reviewed n8n verifier and its dedicated app can be prepared after design approval. Installation, credentials, and ruleset changes are owner-controlled actions. No secret values belong in this repository or review output.

## References

- [GitHub ruleset required status checks and expected source](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
- [GitHub App installation authentication](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation)
- [GitHub webhook signature validation](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries)
- [GitHub CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)
- [Commit statuses API](https://docs.github.com/en/rest/commits/statuses)
