# Source backports and community submission updates

The reviewed source changes shipped in `v0.6.1`. The current submissions use `v0.6.2`. Each Community Plugins submission requires a merged PR and installation verification on the destination's default branch.

## Integrate on develop

- [x] Reconciled the reviewed changes against the `v0.5.5` package trees and merged them to `develop` at [`a8aefe3`](https://github.com/pallgeuer/la-dev-codex-plugins/commit/a8aefe3e498fb879d69995ff1d608c9dacb9e445) in [source PR #25](https://github.com/pallgeuer/la-dev-codex-plugins/pull/25). The backport documents Loupe's data flows, permissions, and retention and adds Perform's definition-source preview and fail-closed configuration handling.
- [x] Covered source behavior in pytest, including Loupe's review scope and Perform's invalid definitions, valid siblings, and guarded rendering. Community Plugins owns its Node tests, test registration, and CI workflow.
- [x] Passed the affected functional suites and the all-files pre-commit checks for the default and manual stages. All eight [PR checks](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52425143385) passed, including compatibility checks, on the same Git tree that landed on `develop`.

All eight [post-merge checks on `develop`](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52426163097) passed at `a8aefe3`. Seven jobs passed on the [first attempt](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52426163097/attempts/1). GitHub cancelled `macos_latest` when no hosted runner was available, and the [macOS retry](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52426163097/job/162181930016) passed on the same commit.

## Release the source

- [x] Published [v0.6.1](https://github.com/pallgeuer/la-dev-codex-plugins/releases/tag/v0.6.1) from `84b6a6c` with Loupe `0.2.7`, Toolkit `0.5.0` and Watch `0.1.0`.

GitHub cancelled both macOS [tag preflight attempts](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52559990611) before assigning a runner. The maintainer approved proceeding with locally verified artifacts as an exception to the [release procedure](../../../RELEASE.md#10-recovery-rules). All eight [publication jobs](https://github.com/pallgeuer/la-dev-codex-plugins/actions/runs/52566261102/attempts/3) passed, including the macOS wheel test. The [PyPI distributions](https://pypi.org/project/la-dev-codex-plugins/0.6.1/#files) and [checksums](https://github.com/pallgeuer/la-dev-codex-plugins/releases/download/v0.6.1/SHA256SUMS) matched the finalized artifacts.

- [x] Reproduced [Loupe 0.2.7](loupe.md#candidate-from-v061) and [Perform 0.5.0](perform.md#candidate-from-v061) from [v0.6.1](https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.6.1). Both dossiers record SHA-256, full inventories and extracted-package tests.
- [x] Released [v0.6.2](https://github.com/pallgeuer/la-dev-codex-plugins/releases/tag/v0.6.2) at `61d22d1`. Verified [Loupe 0.2.8](loupe.md#candidate-from-v062) and [Perform 0.5.1](perform.md#candidate-from-v062) from the annotated tag.

## Refresh authorized submissions

- [x] Confirmed the selected channels on 2026-12-31. The [channel record](published_channels.md#current-status) separates submitted versions from published versions.
- [x] Refreshed [Loupe #25](https://github.com/openai/community-plugins/pull/25) at `7febebb` and [Perform #26](https://github.com/openai/community-plugins/pull/26) at `3b2cd37`. Both packages match the [release](published_channels.md#published-release-baseline). Both merge orders preserved the catalogue and test commands.
- [ ] Record workflow approval, CLA checks, CI, CDE review, merge and install verification for [Loupe](loupe.md#openai-community-plugins). Review the write-capable reviewer boundary. Recheck against current main after either merge.
- [ ] Verify the same gates for [Perform](perform.md#openai-community-plugins). Check source preview, invalid selectors, ambiguous names and independently valid exact siblings.
- [ ] Upload [Loupe's ZIP](loupe.md#official-openai-plugin-directory) to its existing official identity in a signed-in session. Submit for review, then publish and verify after approval.
- [x] Retain [Perform's existing official-directory decision](perform.md#official-openai-plugin-directory).
- [ ] Submit the tagged [Loupe](loupe.md#codex-plugin-marketplace) and [Perform](perform.md#codex-plugin-marketplace) URLs to Codex Plugin Marketplace. Check each direct listing, installation and Browse/search visibility.
- [x] Verified both staged mirrors in [Hashgraph sync #1127](https://github.com/hashgraph-online/awesome-codex-plugins/pull/1127). No additional refresh request is due while that update is pending.
- [ ] After sync, verify both [published packages](published_channels.md#hashgraph-awesome-codex-plugins) and investigate the separate [Loupe](loupe.md#hashgraph-awesome-codex-plugins) and [Perform](perform.md#hashgraph-awesome-codex-plugins) registry results.
- [ ] Record remaining submission IDs, results and verification dates in the dossiers and update the status table.

## Retire this checklist

- [ ] After the source release and authorized updates have been verified and recorded, remove this temporary checklist and its links. Keep any open review or deferred channel action in the relevant dossier.
