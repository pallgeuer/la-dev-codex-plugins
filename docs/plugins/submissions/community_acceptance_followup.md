# Source backports and community submission updates

Bring the reviewed changes into `develop`, then release the source when it is ready. Refresh authorized submissions from the immutable release tag. Community acceptance is tracked independently for each plugin. Acceptance requires a merged PR and the package on the destination's default branch.

## Integrate on develop

- [x] Reconciled the reviewed changes against the `v0.5.5` package trees and merged them to `develop` at [`a8aefe3`](https://github.com/pallgeuer/la-dev-codex-plugins/commit/a8aefe3e498fb879d69995ff1d608c9dacb9e445) in [source PR #25](https://github.com/pallgeuer/la-dev-codex-plugins/pull/25). The backport documents Loupe's data flows, permissions, and retention and adds Perform's definition-source preview and fail-closed configuration handling.
- [x] Covered source behavior in pytest, including Loupe's review scope and Perform's invalid definitions, valid siblings, and guarded rendering. Community Plugins owns its Node tests, test registration, and CI workflow.
- [x] Passed the affected functional suites and the all-files pre-commit checks for the default and manual stages. All eight [PR checks](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52425143385) passed, including compatibility checks, on the same Git tree that landed on `develop`.

All eight [post-merge checks on `develop`](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52426163097) passed at `a8aefe3`. Seven jobs passed on the [first attempt](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52426163097/attempts/1). GitHub cancelled `macos_latest` when no hosted runner was available, and the [macOS retry](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52426163097/job/162181930016) passed on the same commit.

## Release the source

- [x] Published [v0.6.1](https://github.com/pallgeuer/la-dev-codex-plugins/releases/tag/v0.6.1) from `84b6a6c` with Loupe `0.2.7`, Toolkit `0.5.0` and Watch `0.1.0`.

GitHub cancelled both macOS [tag preflight attempts](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52559990611) before assigning a runner. The maintainer approved proceeding with locally verified artifacts as an exception to the [release procedure](../../../RELEASE.md#10-recovery-rules). All eight [publication jobs](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52566261102/attempts/3) passed, including the macOS wheel test. The [PyPI distributions](https://pypi.org/project/la-dev-codex-plugins/0.6.1/#files) and [checksums](https://github.com/pallgeuer/la-dev-codex-plugins/releases/download/v0.6.1/SHA256SUMS) matched the finalized artifacts.

- [ ] Reproduce complete Loupe and Perform ZIPs from the immutable release tag. Record the digests, file inventories, release source, and validation evidence in the submission dossiers.

## Refresh authorized submissions

- [ ] For [Loupe #25](https://github.com/openai/community-plugins/pull/25) and [Perform #26](https://github.com/openai/community-plugins/pull/26), check the PR state and refresh any still-open PR from the source tag when authorized. Incorporate current upstream `main` and reconcile the shared marketplace catalogue and `package.json` test entries. Recheck the second PR after the first merges. For a merged PR, open a focused update only when the package differs from the tag. Follow the [Community Plugins update procedure](published_channels.md#openai-community-plugins-1).
- [ ] Record CDE review, CI, merge, and install verification for each submission. Keep Loupe's write-capable reviewer boundary explicit in the review. Verify that Perform still shows source and precedence, blocks invalid selectors and ambiguous names, and permits exact valid siblings.
- [ ] At the source release's channel-update checkpoint, obtain the user's choices for already published channels. Obtain separate authorization to update open Community Plugins submissions or start any new official-directory submission.
- [ ] For the official OpenAI directory, upload Loupe's complete ZIP to its existing identity when authorized, track review, and publish after approval. Recheck Perform's eligibility. Prepare a fresh submission only if the channel explicitly supports this kind of skills-only plugin.
- [ ] For the Codex Plugin Marketplace, submit each authorized immutable tag-tree URL and verify the existing listing, install command, and Browse/search visibility.
- [ ] For Hashgraph, compare both mirror packages and catalogue entries with the release. Request a maintainer refresh where stale, then verify the inventories, declared assets, install paths, and any public registry entry.
- [ ] Record versions, source tags, artifact digests, external IDs, review outcomes, and verification dates in the [Loupe dossier](loupe.md), [Perform dossier](perform.md), and [shared channel record](published_channels.md).

## Retire this checklist

- [ ] After the source release and authorized updates have been verified and recorded, remove this temporary checklist and its links. Keep any open review or deferred channel action in the relevant dossier.
