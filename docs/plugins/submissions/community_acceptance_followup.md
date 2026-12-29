# Source backports and community submission updates

Bring the reviewed changes into `develop`, then release the source when it is ready. Refresh authorized submissions from the immutable release tag. Community acceptance is tracked independently for each plugin. Acceptance requires a merged PR and the package on the destination's default branch.

## Integrate on develop

- [ ] Reconcile the reviewed changes with the source using the `v0.5.5` package trees as the baseline. Use the source's current Loupe runner and document its data flows, permissions, and retention. Integrate Perform's definition-source preview and fail-closed configuration handling while preserving newer source actions and bundled setup guides.
- [ ] Cover source behavior in pytest. Keep Community Plugins' Node tests, root test registration, and CI workflow in that repository. Update each project's tests through its own normal entry points.
- [ ] Run the affected functional suites, Python compatibility checks, and complete non-mutating pre-commit check in [TESTING.md](../../../TESTING.md). When a shipped plugin script changes, run the required all-files pre-commit check as well.

## Release the source

- [ ] Follow [RELEASE.md](../../../RELEASE.md). Classify the accumulated repository changes and included plugins independently, obtain confirmation for the versions, and complete the release checks and publication checkpoints. The community candidates' versions belong to their submission records.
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
