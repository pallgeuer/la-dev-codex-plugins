# Published discovery channels

This document is the cross-plugin source of truth for publishing and maintaining this repository's plugins through external discovery channels. Plugin-specific artifacts, listing copy, test cases, validation evidence, and submitted pull-request text belong in the [Loupe dossier](loupe.md) and [Perform dossier](perform.md).

Channel rules and user interfaces can change. Re-read each channel's authoritative instructions immediately before a submission, update, comment, or pull request. Keep each plugin independently installable and independently tracked; success or delay in one channel must not be treated as the status of another.

## Current status

| Channel                          | Loupe                                                                         | Perform                                                                       | Waiting for                                                                                           | Last checked |
|----------------------------------|-------------------------------------------------------------------------------|-------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------|--------------|
| Official OpenAI plugin directory | `0.2.5` last published, `0.2.8` ZIP ready                                     | `0.4.5` declined, no resubmission                                             | Signed-in Loupe upload and review                                                                     | 2026-12-31   |
| Codex Plugin Marketplace         | [`0.2.5`](https://www.codex-marketplace.com/plugins/la-review)                | [`0.4.5`](https://www.codex-marketplace.com/plugins/toolkit)                  | Two signed-in updates, then Browse checks                                                             | 2026-12-31   |
| Hashgraph Awesome Codex Plugins  | `0.2.5` on main, `0.2.8` staged                                               | `0.4.5` on main, `0.5.1` staged                                               | [Sync #1127](https://github.com/hashgraph-online/awesome-codex-plugins/pull/1127) and registry checks | 2026-12-31   |
| OpenAI Community Plugins         | [#25](https://github.com/openai/community-plugins/pull/25) updated to `0.2.8` | [#26](https://github.com/openai/community-plugins/pull/26) updated to `0.5.1` | Workflow approval, CLA, CI and CDE review                                                             | 2026-12-31   |

The Codex Plugin Marketplace is an independent curated marketplace and is not the official OpenAI plugin directory. The OpenAI Community Plugins repository is also a separate Git-backed marketplace; inclusion there does not publish a plugin to OpenAI's universal directory.

The [source backport and submission checklist](community_acceptance_followup.md) records the completed source release and tracks the approved updates and acceptance. Track acceptance separately for each community submission.

## Published release baseline

The annotated [v0.6.2 release](https://github.com/pallgeuer/la-dev-codex-plugins/releases/tag/v0.6.2) points to [`61d22d1`](https://github.com/pallgeuer/la-dev-codex-plugins/commit/61d22d198f00e784b8c661acdb17d6d75ec9f1f4). Both Community PRs now contain their released plugin trees. The ZIPs are verified locally. Neither ZIP has been uploaded to the official directory. Only Loupe is scheduled for an official update.

| Plugin  | Version | Immutable source                                                                             | Archive and checks                                |
|---------|---------|----------------------------------------------------------------------------------------------|---------------------------------------------------|
| Loupe   | `0.2.8` | [la-review](https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.6.2/plugins/la-review) | [Loupe dossier](loupe.md#candidate-from-v062)     |
| Perform | `0.5.1` | [toolkit](https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.6.2/plugins/toolkit)     | [Perform dossier](perform.md#candidate-from-v062) |

On 2026-12-31 we built each archive twice, once from Git blobs at the peeled commit and once from a clean `git archive` tar export of the tag. Both paths produced identical ZIPs for each plugin. To reproduce them with Python 3.14.4 `zipfile` and zlib 1.3.1, follow these steps.

1. Include the plugin directory itself, every subdirectory and all tracked files. Drop only the leading `plugins/` prefix. Use forward slashes and sort the full entry names, including the trailing slash on each directory.
2. Set each Unix entry timestamp to 1980-01-01 00:00:00. Store directories uncompressed with mode `040755` and the DOS directory bit. Preserve Git file modes `100644` and `100755`. Deflate file bytes at level 9 without comments or extra fields.
3. Check each digest against its dossier before use. Extract into a clean copy of the tagged repository, restore modes, compare the complete inventory and bytes against Git, validate manifests and run each plugin's focused tests in a Git worktree.

The first publication used [v0.5.4](https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.5.4) for the initial Codex Plugin Marketplace and Community Plugins submissions. [v0.5.5](https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.5.5) supplied the previous Marketplace updates and official directory submissions. The dossiers retain the earlier ZIP records, including the unreleased channel candidates from `v0.6.1`.

## Steps taken for the initial publication

### Official OpenAI plugin directory

The [OpenAI submission guide](https://developers.openai.com/plugins/deploy/submission) changed on 2026-09-30 to match a new ZIP-first publisher portal. **Upload new or existing plugin** now accepts a complete package, imports its manifest metadata and skills, runs automated checks, accepts the resulting draft for review, and leaves publication as an explicit action after approval. Skills-only packages do not require an MCP server, MCP test cases, or a demo recording. The five positive cases, three negative cases, video, MCP connection, domain verification, and tool scan documented by the portal apply to plugins with remote MCP connections.

The initial preparation and blocked attempt on 2026-09-29 proceeded as follows for both plugins:

1. Prepared and verified a complete skills-only plugin ZIP containing `.codex-plugin/plugin.json`, the declared `skills/` tree, package documentation, license, security policy, and branding.
2. Prepared listing fields, starter prompts, optional skills-only test material, release notes, and public policy/support URLs in the plugin dossier.
3. Opened the signed-in publisher portal under the verified individual identity `Philipp Allgeuer`.
4. Found that **Create plugin** exposed only **With MCP**. That flow required an MCP server at final validation even when its Skills tab accepted uploaded skill bundles.
5. Stopped rather than adding a dummy MCP server or uploading a partial standalone-skill package in place of the complete plugin.
6. Submitted an OpenAI Support ticket describing the missing documented **Skills only** route.

On 2026-09-30, the portal replaced that form with the documented complete-package upload flow, resolving the blocker. Repository release `0.5.5` then produced `la-review-0.2.5.zip` and `toolkit-0.4.5.zip` with the preferred imported metadata. Each archive contains exactly one plugin root, an accepted `.codex-plugin/plugin.json` compatibility manifest, one declared skill tree, required square SVG branding, and no MCP configuration. The newer portable root `plugin.json` format is recommended for newly authored packages but is not required for these compatibility packages.

Loupe `0.2.5` was uploaded from the verified archive, passed the package checks with one reviewed non-blocking warning about its accurate optional Claude capability disclosure, and was submitted for review on 2026-09-30. OpenAI approved it, the publisher explicitly published it, and its directory availability was confirmed at `https://chatgpt.com/plugins?search=loupe`. Its portal identity is `plugins_6abd26efa26c8191bfe2f781bdde6ec2`, available to the authenticated publisher at `https://platform.openai.com/plugins/manage/plugins_6abd26efa26c8191bfe2f781bdde6ec2`.

Perform `0.4.5` was uploaded independently from the verified `toolkit-0.4.5.zip`. Its metadata and one bundled skill completed automated checks without issues, and the draft was submitted for review on 2026-09-30. Its portal identity is `plugins_6abd7373e7c48191881e21ff87014f38`, available to the authenticated publisher at `https://platform.openai.com/plugins/manage/plugins_6abd7373e7c48191881e21ff87014f38`. OpenAI subsequently emailed that the submission **was not approved for inclusion in the public directory at this time**. The stated reason was the directory's current focus on plugins with specialized capabilities and connected ChatGPT experiences while broader support for sharing and discovering skills is still being developed. The email offered an appeal by direct reply if the publisher has questions or believes the decision was an error. No appeal or revised official-directory submission is recorded. The decision email's date was not provided; the outcome was recorded on 2026-10-19.

The [Perform eligibility check](perform.md#official-openai-plugin-directory) on 2026-12-29 found no explicit change covering general-purpose action toolkits. Loupe's last verified directory version remains `0.2.5`. No new portal review was requested.

### Codex Plugin Marketplace

The [marketplace documentation](https://www.codex-marketplace.com/docs) accepts a repository or direct tree URL and sends signed-in submissions through automated review before publication.

The plugins were submitted independently at `https://www.codex-marketplace.com/submit` using their immutable release-tree URLs:

| Plugin  | Submitted source                                                                  | Submission ID                          | Submitted                  | Automated result                                                  | Public listing                                        |
|---------|-----------------------------------------------------------------------------------|----------------------------------------|----------------------------|-------------------------------------------------------------------|-------------------------------------------------------|
| Loupe   | `https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.5.4/plugins/la-review` | `18247881-7092-45da-921b-47841d9f0ee4` | 2026-09-29 15:36 displayed | Personal owner match; repository and plugin approved; no findings | `https://www.codex-marketplace.com/plugins/la-review` |
| Perform | `https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.5.4/plugins/toolkit`   | `828e9134-a244-4a8a-bea2-dd5f3e6e6675` | 2026-09-29 15:43 displayed | Personal owner match; repository and plugin approved; clean scan  | `https://www.codex-marketplace.com/plugins/toolkit`   |

The public pages were subsequently verified to display Loupe `0.2.4` and Perform `0.4.4`, publisher `Philipp Allgeuer`, their intended descriptions, and these install commands:

```bash
npx codex-marketplace add pallgeuer/la-dev-codex-plugins/plugins/la-review --plugin
npx codex-marketplace add pallgeuer/la-dev-codex-plugins/plugins/toolkit --plugin
```

The direct pages were live when checked, but neither entry appeared in the general `/plugins` response yet. Treat that as browse/search indexing lag, not as an unpublished listing.

On 2026-09-30, the `v0.5.5` release changed both plugin manifests while the public pages remained at their originally submitted versions. The signed-in submission interface exposed no separate update or rescan control. Submitting each new immutable release-tree URL as type **PLUGIN** rescanned and updated the existing slug rather than creating a duplicate listing:

| Plugin  | Updated source                                                                    | Submission ID                          | Authentication       | Verified public result |
|---------|-----------------------------------------------------------------------------------|----------------------------------------|----------------------|------------------------|
| Loupe   | `https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.5.5/plugins/la-review` | `e33bdbf6-d3e5-40c8-81b7-05ec895610a8` | Personal owner match | `la-review` `0.2.5`    |
| Perform | `https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.5.5/plugins/toolkit`   | `6f7d98ba-8508-48b5-b431-8e788e4a11b5` | Personal owner match | `toolkit` `0.4.5`      |

Both direct pages immediately displayed the new version and intended long description. Perform displayed an updated date of 2026-09-30; Loupe retained its original displayed update date despite serving the new version and description. The unpinned install commands resolved the `main` branch packages and retrieved manifests for `0.2.5` and `0.4.5`. Neither plugin appeared in the general `/plugins` response when rechecked, so Browse/search discovery remains an independent indexing state.

On 2026-12-29 both direct pages still displayed their `v0.5.5` versions and the older website paths under `docs/`. Both unpinned install commands still target the correct plugin directories. The default branch then matched `v0.6.1`, with sites under `docs/skills/`. Neither slug appeared among the first 50 links in the public Browse response. Search and installation of an updated listing remain unverified.

On 2026-12-31 both listings still showed their previous versions. Neither appeared among the first 50 Browse links. In separate clean projects both unpinned install commands with `codex-marketplace@0.2.1` fetched `61d22d1`. The project and cache copies matched the tagged plugin files and modes. The listing metadata still needs a signed-in [submission](https://www.codex-marketplace.com/submit) for each tagged URL above. Recheck direct pages, Browse and search after review.

### Hashgraph Awesome Codex Plugins

The [contribution guide](https://github.com/hashgraph-online/awesome-codex-plugins/blob/main/CONTRIBUTING.md) permits separate README entries for separately named nested plugins, each linking to the repository root. [PR #585](https://github.com/hashgraph-online/awesome-codex-plugins/pull/585) merged that clarification on 2026-10-27, resolving the question raised in [issue #430](https://github.com/hashgraph-online/awesome-codex-plugins/issues/430).

HOL opened the combined Loupe/Perform [proposal #599](https://github.com/hashgraph-online/awesome-codex-plugins/pull/599). The source owner [confirmed the names, descriptions, independent package paths, and current-main source](https://github.com/hashgraph-online/awesome-codex-plugins/pull/599#issuecomment-6542661494) on 2026-10-31. The checked source was `61bbb45a0875279b97aa916e9e2a5a5230b243b6`, declaring Loupe `0.2.5` and Perform `0.4.5` with unreleased changes beyond `v0.5.5`. Record the source commit alongside manifest versions because root links fetch the default branch.

The dark-logo correction [#624](https://github.com/hashgraph-online/awesome-codex-plugins/pull/624) merged on 2026-11-19. The listing [#599](https://github.com/hashgraph-online/awesome-codex-plugins/pull/599) merged on 2026-11-21 at `82bfc1d4fe96c7ce834a5fe9e2824022769d22d1`, following the approved [November 16 follow-up](https://github.com/hashgraph-online/awesome-codex-plugins/pull/599#issuecomment-6915901746). Both separate README listings and catalogue entries are now present. The initial Hashgraph submission is complete.

Post-merge verification on 2026-11-23 used Hashgraph main at `9a2ab0090ae040abbca6bcc099501f70d9a2ac22`. The [published catalogue](https://github.com/hashgraph-online/awesome-codex-plugins/blob/9a2ab0090ae040abbca6bcc099501f70d9a2ac22/.agents/plugins/marketplace.json) declares `la-review` and `toolkit` independently with installation policy `AVAILABLE`, at `./plugins/pallgeuer/la-dev-codex-plugins/plugins/la-review` and `./plugins/pallgeuer/la-dev-codex-plugins/plugins/toolkit`. Their manifests declare Loupe `0.2.5` and Perform `0.4.5`.

All 12 Loupe files and 57 Perform files were fetched from the published Git blobs. Their inventories and non-manifest bytes match source commit `148b349e8a46be89fcc18d18cba099f594a87171`; parsed manifests are equal. Both declared dark-logo assets are present. These mirror packages include unreleased source changes and are not immutable `v0.5.5` release archives. A local catalogue copy retaining just the two unchanged entries installed both exact package trees successfully in isolated `CODEX_HOME` with Codex CLI `0.170.0`; `plugin list --json` reported both installed and enabled. All five top-level Python helper entry points passed `--help`. This verifies package installation and offline entry points; provider-backed review/action execution and a separate HOL registry/website listing were not tested.

On 2026-12-29 the [catalogue](https://github.com/hashgraph-online/awesome-codex-plugins/blob/3e0d8b2187e70f5d9dee6115b22c593b6fd636a6/.agents/plugins/marketplace.json) still declared both packages independently as `AVAILABLE` at the paths above. Both README entries remain present. Comparing the complete Git tree against `v0.6.1` confirmed both mirrors are stale. The three declared SVG assets per plugin and all shared file modes match. [Loupe differences](loupe.md#hashgraph-awesome-codex-plugins) · [Perform differences](perform.md#hashgraph-awesome-codex-plugins)

On 2026-12-31 [main at `9fc317a`](https://github.com/hashgraph-online/awesome-codex-plugins/tree/9fc317aa64bbd517797c849c90500a222ea807fa) still had the older packages. [Automated sync #1127](https://github.com/hashgraph-online/awesome-codex-plugins/pull/1127) already stages both updates at [`79eace9`](https://github.com/hashgraph-online/awesome-codex-plugins/commit/79eace94da84566e545f55393cdf9d1a14598e97). No duplicate request was sent. The generator reproduced both inventories from `v0.6.2`, including modes, assets, non-manifest bytes and parsed manifests. Both candidates installed and were enabled from an isolated catalogue retaining their two entries. All six helper smoke tests passed. [Upstream validation](https://github.com/hashgraph-online/awesome-codex-plugins/actions/runs/52984858491/job/164052733830) passed both packages but reported errors elsewhere. Check the actual merged packages and registry independently.

The [contribution guide](https://github.com/hashgraph-online/awesome-codex-plugins/blob/9fc317aa64bbd517797c849c90500a222ea807fa/CONTRIBUTING.md) specified scanner `3.63.0` and a minimum of 75. Its default checks passed on the release repository (91), Loupe (90) and Toolkit (96). The repository scan flagged 18 unpinned action references and missing Dependabot configuration. Both plugins drew informational screenshot findings. The optional Cisco skill scanner was unavailable. Separate registry checks found a [blocked Loupe badge](loupe.md#hashgraph-awesome-codex-plugins) and [partial Perform scan](perform.md#hashgraph-awesome-codex-plugins).

The earlier source-owner checks and [centralized scanner evidence](https://github.com/hashgraph-online/awesome-codex-plugins/actions/runs/41169480616) remain historical evidence, not a claim of a new security assessment. PRs [#597](https://github.com/hashgraph-online/awesome-codex-plugins/pull/597) and [#586](https://github.com/hashgraph-online/awesome-codex-plugins/pull/586) remain open, but are no longer pending gates for our already merged listing. Verify actual mirror contents after future source releases; do not assume a source push triggers a refresh.

### OpenAI Community Plugins

The [contribution guide](https://github.com/openai/community-plugins/blob/main/CONTRIBUTING.md) requires the plugin package, catalogue entry, package-local documentation, tests, a root `test:<plugin-name>` suite, a single plugin workflow, CLA verification, and CDE code-owner approval.

The following steps were completed:

1. Prepared two isolated contributions from upstream commit `62844ca1cd865b76c7fed7180fc1ffef16e9167b`, one plugin per branch and pull request.
2. Copied each plugin tree byte-for-byte from tag `v0.5.4` and added only its matching catalogue entry, root test command, focused tests, and single-job workflow.
3. Passed `npm run validate:marketplace`, each five-test plugin suite, and `npm run validate` for both contributions.
4. Ran the complete marketplace dispatcher as far as the local managed sandbox allowed. Its pre-existing Autodesk Fusion storage test rejected the sandbox's service-owned `/` ancestry; this limitation was disclosed in each PR body and clean-host CI remains authoritative.
5. Created the contributor fork `https://github.com/pallgeuer/community-plugins`.
6. Published and verified the independent branches and opened the pull requests:

| Plugin  | Branch                | Initial commit                             | Pull request                                          | Initial result                                |
|---------|-----------------------|--------------------------------------------|-------------------------------------------------------|-----------------------------------------------|
| Loupe   | `add-la-review`       | `1c4e575d48b479c8240cf9d772af2555e9ab0949` | `https://github.com/openai/community-plugins/pull/25` | Open; CLA passed; review required; no reviews |
| Perform | `add-perform-toolkit` | `bbab6f73a1215efcc03e53cdb69c59224cab3676` | `https://github.com/openai/community-plugins/pull/26` | Open; CLA passed; review required; no reviews |

7. After personally reading and agreeing to the Community Plugins CLA, the contributor authorized the exact signature comment on Loupe PR #25 at `https://github.com/openai/community-plugins/pull/25#issuecomment-5892082519`. The CLA bot recorded the signature. Perform PR #26 recognized the repository-wide signature automatically, so no duplicate comment was posted.

The exact submitted PR bodies and plugin-specific source/test evidence are retained in the plugin dossiers.

The October 19 review responses added Loupe data-flow/retention documentation and offline runner coverage, and Perform action-source visibility, fail-closed selection, boundary documentation, and isolated tests. Loupe retains write-capable child reviewer modes for test-based verification; CDE assessment of that boundary remains pending. Review-response heads are Loupe `7e63c1214d59c60cfe5cd3449e7546f871ac1ad0` and Perform `cb0c0505398cfe279a0502419928c44f21f243fd`.

As checked on 2026-10-31, both PRs remained open without reviews or new maintainer feedback. Plugin E2E suites, CLA, dependency review, marketplace catalogue/dispatcher, and runner-matrix jobs passed. Workflow approval had cleared for those revisions. At that time Autodesk Fusion and ReviewOps jobs failed at unrelated dependency audits; those failures have since cleared.

CDE follow-ups were posted on 2026-10-31: [Loupe #25](https://github.com/openai/community-plugins/pull/25#issuecomment-6542656262) and [Perform #26](https://github.com/openai/community-plugins/pull/26#issuecomment-6542657988). The [source backport and submission checklist](community_acceptance_followup.md) records the subsequent integration and release.

As checked on 2026-11-23, both Community PRs remain open without formal reviews or a maintainer response to the approved November 16 follow-ups: [Loupe](https://github.com/openai/community-plugins/pull/25#issuecomment-6915900586) and [Perform](https://github.com/openai/community-plugins/pull/26#issuecomment-6915901212). Current heads are Loupe `ce75bd93aec1df313c80d627aeaf0c2c1a15e3c0` and Perform `117b0b82f675d630f31c34073b3cb76ecb28b5ac`. All 12 reported checks on each PR pass, including Fusion and ReviewOps. Only final CDE review and merge remain as recorded acceptance gates.

On 2026-12-29, both PR heads and their 12 successful checks were unchanged. GitHub reported conflicts with community main in `.agents/plugins/marketplace.json` and `package.json`. Both files also overlap between the submissions. Final CDE review was still required, with Loupe's write-capable child reviewer boundary awaiting maintainer feedback.

Failure emails on 2026-11-18 concerned superseded October 19 Loupe runs: [Grafana](https://github.com/openai/community-plugins/actions/runs/39246250140) and [React Native to SwiftUI](https://github.com/openai/community-plugins/actions/runs/39243918790). Both expired after 30 days waiting for workflow approval, without running test jobs. The November checks passed on the replacement commits.

On 2026-12-31 both PRs incorporated [community main at `a90599f`](https://github.com/openai/community-plugins/commit/a90599f63c069bc34bc3898c8c6ac907962a6961). [Loupe `7febebb`](https://github.com/openai/community-plugins/pull/25/commits/7febebbc8933579463032d30f658feef409e92a9) and [Perform `3b2cd37`](https://github.com/openai/community-plugins/pull/26/commits/3b2cd37f3ca776a36cf8955eabe54528da5cfb58) resolve the shared catalogue and test registrations. Both merge orders produced the same tree and the combined catalogue passed validation. GitHub reported both PRs mergeable with review required. Recheck the remaining PR after either merges.

Both local Linux runs of `npm run test:marketplace` stopped at Physical Engineering. Its Python suite ran 218 tests on each branch with one failure and 13 skips. [The Whoop demo](https://github.com/openai/community-plugins/blob/a90599f63c069bc34bc3898c8c6ac907962a6961/tests/physical-engineering/integration/test_whoop_demo.py#L33) failed the `print-canopy` check on the first export. Running the isolated test against unmodified `a90599f` in the same Python 3.14 environment reproduced the failure. Neither contribution changes Physical Engineering. Both branches passed validation and all 63 PCBA tests separately, with explicit skips in the dataset verifier. The focused Loupe and Toolkit suites also passed separately on Node 22, 24 and 26.

All 12 fork workflows per PR awaited maintainer approval. CLA Assistant failed at startup before any job ran. A local run of the [upstream signature verifier](https://github.com/openai/community-plugins/blob/a90599f63c069bc34bc3898c8c6ac907962a6961/.github/workflows/cla-verify.yml) recognized existing signatures for all authors on both PRs. Hosted verification, required checks and CDE approval remain outstanding. Neither submission is accepted yet.

## Updating channels after a new plugin release

Perform these steps separately for every plugin whose version changed. Do not update an unchanged plugin merely because the repository or another plugin was released.

### Shared release preflight

1. Complete the repository release according to [RELEASE.md](../../../RELEASE.md), including the independent plugin version bump, repository version classification, annotated tag, GitHub release, and required validation.
2. Build the complete plugin archive from the immutable release tag, not from the working tree. Reproduce it independently and record its SHA-256 digest, entries, uncompressed size, and tag in the plugin dossier.
3. Extract the archive cleanly, compare it with the tagged plugin directory, validate its package boundary and manifest, and repeat the focused smoke test from the extracted package.
4. Update the dossier's listing copy, prerequisites, prompts, tests, release notes, artifact record, and per-channel history before starting any external update.
5. Re-read each channel's current instructions. Record approvals, IDs, URLs, review state, feedback, and final public version as the work proceeds.
6. Never replace or mutate an existing tag or published archive. If review feedback requires packaged-content changes, make a new release.

### Official OpenAI plugin directory

For a plugin that has not yet been accepted:

1. Open `https://platform.openai.com/plugins`, select **Upload new or existing plugin**, and choose the verified developer identity.
2. Upload the complete released plugin ZIP. Do not upload a standalone skill ZIP and do not add dummy MCP configuration.
3. Confirm the imported plugin ID, semantic version, listing metadata, URLs, starter prompts, branding, and skill inventory in **Metadata & Skills**.
4. Wait for metadata and skill safety checks to finish. Required skill scans can take up to two hours. Copy any findings into the development workflow; if a packaged field or skill must change, fix it in source, make a new release, and upload that complete ZIP rather than editing the released archive.
5. Ignore MCP connection, domain verification, MCP test-case, and video-walkthrough instructions for these skills-only plugins. Complete only the review details and policy attestations the portal actually requires.
6. Select the draft and **Submit for review**. Record the submission or draft identity, selected version, date, and review status in the plugin dossier and status table.
7. After approval, open the approved package version and select **Publish plugin**. Verify the public directory listing, version, prompts, assets, links, and install behavior before recording it as published.

For an existing official listing:

1. Open the existing plugin in `https://platform.openai.com/plugins` and select **Upload plugin** rather than creating another plugin identity.
2. Upload the newly verified complete ZIP, including every component that should remain. Confirm that its manifest name matches the existing plugin and its semantic version matches the new release.
3. Check the selected version in **Metadata & Skills**, wait for automated checks, and resolve required findings through another source release and complete ZIP when necessary.
4. Review the imported listing information, skills, starter prompts, availability, and release notes. Skills-only updates do not need MCP review cases or a demo recording.
5. Complete applicable review details and policy attestations, then submit the package version for review. Only one review can be active for a plugin at a time.
6. Track portal status and email. Prepare any response locally and do not modify the released tag in response to review feedback.
7. After approval, explicitly publish the approved replacement from the portal. Verify the directory page, exact version, prompts, assets, public links, and install behavior.
8. Update this status table and the plugin dossier with the new version, submission ID, review result, publication date, and listing URL.

OpenAI's submission documentation states that metadata, asset, bundled-skill, and packaged MCP-configuration changes require a new complete ZIP and package version. Adding or removing skills uses the existing plugin identity. Adding an MCP server to an existing skills-only plugin is not currently supported, so include an MCP server in the initial ZIP if that capability is planned. Hosted MCP tool changes follow a separate scan process and do not apply to Loupe or Perform.

### Codex Plugin Marketplace

The marketplace documents repository and direct-tree submissions but does not expose a separate author update or rescan control. A 2026-09-30 update confirmed that a new immutable tag-tree submission for an existing plugin ID updates its existing public slug after review.

1. Ensure the new release is on the repository's default branch and the plugin manifest there reports the released plugin version.
2. Open the existing public listing and verify whether its displayed version, description, publisher, links, and install command already match the release.
3. If the listing is stale, open `https://www.codex-marketplace.com/submit`, select the same artifact type, and submit the changed plugin's direct tree URL under the new immutable release tag. For example, use `https://github.com/<owner>/<repo>/tree/vX.Y.Z/plugins/<plugin-id>` with type **PLUGIN**.
4. Do not use a reusable `main` target for release updates. Although branch tree URLs are accepted, the submission system reuses an already approved exact target; a unique immutable tag URL both preserves the reviewed source and permits a fresh scan on every release.
5. Record the new submission ID, authentication result, review result, exact tag URL, plugin version, and date. If the submission is rejected, routed to manual review, or unexpectedly creates a second identity instead of updating the existing slug, stop and contact the marketplace maintainer before taking further action.
6. After approval, verify the existing direct page shows the new version and description. Test that the unpinned install command retrieves the released manifest from the default branch.
7. Verify the general Browse/search surface separately. A current direct page can precede Browse indexing, so record that lag without treating the plugin as unpublished.

### Hashgraph Awesome Codex Plugins

The supported convention is one separately named README entry per plugin, linking to the same source repository root. Both initial entries merged in #599 on 2026-11-21; maintain the existing entries instead of opening duplicate initial submissions.

1. Re-read the guide and inspect the current listing, generator dependencies, and contribution gate. Keep source-owner copy confirmation separate from installed-bundle/security acceptance.
2. Record the exact source commit in addition to each manifest version. Root links fetch the default branch, which can contain unreleased changes.
3. Run the currently pinned scanner against that source and both actual package boundaries. Record findings and unavailable integrations; use the current admission threshold.
4. Verify the corrected and reconciled generator preserves distinct package paths, all declared assets, skill references, and complete file inventories. Check the current generator and package output rather than treating historical generator PRs as current submission gates.
5. After a source release, inspect the actual mirror rather than assuming refresh. The current sync workflow runs on catalogue-side changes or manual dispatch; a source-side release alone does not trigger it. If stale, check pending sync PRs for the exact packages. Request a maintainer refresh on the existing thread only if no pending sync covers the release.
6. After merge/refresh, verify each upstream package, catalogue identity, install flow, and any public registry listing independently. Record missing or pending surfaces without treating them as published.

### OpenAI Community Plugins

1. Fetch the latest `openai/community-plugins` `main` and review its current `CONTRIBUTING.md`, review-and-publish checklist, package layout, tests, and workflows.
2. Check the existing PR for each changed plugin. Refresh its branch if it is still open, incorporating current upstream `main`. If it merged, compare the accepted package with the release tag. Create a clean update branch from current upstream `main` only if the package differs. If the original PR closed without merging, confirm the applicable submission path with the maintainer.
3. Replace `plugins/<plugin-id>/` with the exact tree from the new immutable release tag. Reconcile `.agents/plugins/marketplace.json` and the root `package.json` with current upstream. Preserve distinct entries and test commands for both plugins and existing upstream registrations. Recheck the other PR after either one merges.
4. Update the plugin's focused tests, package tests, security tests, root `test:<plugin-id>` script, and single plugin workflow only as required by the new version or current upstream conventions.
5. Compare the contributed plugin directory byte-for-byte with the tagged source. Run the changed-plugin master suite, marketplace validation, general validation, and any current review-and-publish checks. Record any genuinely external or host-specific gate rather than claiming it passed.
6. Push the focused branch to the contributor fork after authorization. Update the existing open PR or open one focused PR for a changed package that was already merged. State the old and new versions, behavior/data boundaries, exact tests, artifact digest, and any intentionally external gates.
7. Confirm the CLA check recognizes the existing signature. Do not post another signature unless the bot requests one and the contributor still agrees to the current CLA.
8. Respond to review or push requested revisions only after reviewing the request. If a packaged-content change is required, release a new source version instead of changing the contribution away from its cited tag.
9. After merge, verify the upstream plugin tree, marketplace entry, version, and documented install flow, then update the status table and dossier.

## Record-keeping rules

- Distinguish **prepared**, **submitted**, **accepted into review**, **approved**, **published**, and **indexed**. These states are not interchangeable.
- Keep one record per plugin and channel with the source tag, plugin version, artifact digest, external ID or URL, submitted date, last checked date, review feedback, and next action.
- Put shared channel procedure and cross-plugin status here. Put exact plugin-specific listing copy, tests, archive inventory, validation evidence, and PR body in the relevant dossier.
- Record the public listing URL only after independently opening it and verifying the displayed plugin identity and version.
- Re-check open reviews and issues before posting. Never duplicate an existing submission or response because a local record is stale.
- Preserve released tags. Channel-specific corrections that alter plugin content require a new release, not an overwritten artifact.

Local scanner reports, file inventories, and upstream patch snapshots may be kept in the Git-ignored `docs/plugins/submissions/evidence/` and `docs/plugins/submissions/patches/` directories. These are disposable working artifacts; committed records must remain useful without them. Preserve upstream PR links, dated outcomes, blockers, and next steps in the documents.
