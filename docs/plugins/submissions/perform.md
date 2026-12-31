# Perform public submission dossier

This dossier is the source of truth for the independent Perform Action Toolkit public listing. Copy field values exactly unless the portal documents a changed constraint. The authoritative execution-time process is the [official OpenAI submission guide](https://developers.openai.com/plugins/deploy/submission).

## Release identity and artifact

### Candidate from v0.6.2

Built on 2026-12-31 from the [tagged plugin tree](https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.6.2/plugins/toolkit) at [`61d22d1`](https://github.com/pallgeuer/la-dev-codex-plugins/commit/61d22d198f00e784b8c661acdb17d6d75ec9f1f4). See the [channel records](#published-channel-records) for the status of each submission.

- Plugin `toolkit` 0.5.1 · `toolkit-0.5.1.zip`
- SHA-256 `50534097d46e073e3f15cd886915d946df4067efc10fc20a6b077fa1fd141196`
- 101 entries (73 files and 28 directories), 736,060 bytes uncompressed, 272,554 bytes in the ZIP

The [complete path inventory](#candidate-from-v061) is unchanged from `v0.6.1`. Use the sizes and digest above for this release. [Reproduction procedure](published_channels.md#published-release-baseline) · [Validation record](#release-candidate-from-v062)

### Candidate from v0.6.1

Built on 2026-12-29 from the [tagged plugin tree](https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.6.1/plugins/toolkit) at [`84b6a6c`](https://github.com/pallgeuer/la-dev-codex-plugins/commit/84b6a6c4a2299804706d77152b12cfea774c6d8f). This ZIP has not been submitted. Existing channel versions are recorded [below](#published-channel-records).

- Plugin `toolkit` 0.5.0 · `toolkit-0.5.0.zip`
- SHA-256 `8753d329fc464126a29ae6af9f6c137120f911fe86ef8296973bf749bba7e9cb`
- 101 entries (73 files and 28 directories), 734,979 bytes uncompressed, 272,024 bytes in the ZIP

[Reproduction procedure](published_channels.md#published-release-baseline) · [Validation record](#validation-record)

```text
toolkit/
toolkit/.codex-plugin/
toolkit/.codex-plugin/plugin.json
toolkit/.codexignore
toolkit/LICENSE
toolkit/README.md
toolkit/SECURITY.md
toolkit/assets/
toolkit/assets/composer-icon.svg
toolkit/assets/logo-dark.svg
toolkit/assets/logo.svg
toolkit/skills/
toolkit/skills/perform/
toolkit/skills/perform/SKILL.md
toolkit/skills/perform/agents/
toolkit/skills/perform/agents/openai.yaml
toolkit/skills/perform/assets/
toolkit/skills/perform/assets/toolkit_perform_actions/
toolkit/skills/perform/assets/toolkit_perform_actions/actions.json
toolkit/skills/perform/references/
toolkit/skills/perform/references/action_files.md
toolkit/skills/perform/references/codex_skill.md
toolkit/skills/perform/references/repository_setup/
toolkit/skills/perform/references/repository_setup/docs/
toolkit/skills/perform/references/repository_setup/docs/guides/
toolkit/skills/perform/references/repository_setup/docs/guides/codex_notifications.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/computer_workspace_maintainer.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/computer_workspace_overview.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/computer_workspace_recipe.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/README.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/artifacts.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/codex-login/
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/codex-login/README.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/codex-login/codex-daemon.desktop.in
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/codex-login/codex-daemon.plist.in
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/scripts/
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/scripts/software-updates/
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/scripts/software-updates/README.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/scripts/software-updates/status.py
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/scripts/spring-clean/
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/scripts/spring-clean/README.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/scripts/spring-clean/status.py
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/scripts/verify-deployment/
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/scripts/verify-deployment/test_verify_deployment.py
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/automation/scripts/verify-deployment/verify-deployment.py
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/backup_recovery.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/checks.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/codex.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/config/
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/config/agents.json
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/config/software-updates.json
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/configuration.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/history.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/installation.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/instructions.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/maintenance.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/navigation.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/paths.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/software.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/system.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/tasks.md
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/tasks/
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/tasks/software/
toolkit/skills/perform/references/repository_setup/docs/guides/computer_workspace/templates/tasks/software/software-updates.json
toolkit/skills/perform/references/repository_setup/docs/guides/git_setup.md
toolkit/skills/perform/references/repository_setup/docs/guides/recommended_setup.md
toolkit/skills/perform/references/repository_setup/docs/guides/repository_setup/
toolkit/skills/perform/references/repository_setup/docs/guides/repository_setup/new_repo_recipe.md
toolkit/skills/perform/references/repository_setup/docs/guides/repository_setup/project_setup_agnostic.md
toolkit/skills/perform/references/repository_setup/docs/guides/repository_setup/project_setup_python.md
toolkit/skills/perform/references/repository_setup/docs/guides/repository_setup/pycharm_setup.md
toolkit/skills/perform/references/repository_setup/docs/guides/repository_setup/release_python_github.md
toolkit/skills/perform/references/repository_setup/docs/guides/templates/
toolkit/skills/perform/references/repository_setup/docs/guides/templates/codex_user_instructions.md
toolkit/skills/perform/references/repository_setup/docs/plugins/
toolkit/skills/perform/references/repository_setup/docs/plugins/installation.md
toolkit/skills/perform/references/standalone_cli.md
toolkit/skills/perform/scripts/
toolkit/skills/perform/scripts/get_perform_action.py
toolkit/skills/perform/scripts/list_perform_actions.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/
toolkit/skills/perform/scripts/toolkit_perform_runtime/__init__.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/_launcher_version.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/_values.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/action_catalogue.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/api.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/catalog.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/cli.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/diagnostics.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/discovery.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/launcher_api.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/launching.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/paths.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/rendering.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/standalone.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/validation.py
toolkit/skills/perform/scripts/write_perform_action_catalogue.py
```

### Previous archive from v0.5.5

| Field                           | Value                                                                                               |
|---------------------------------|-----------------------------------------------------------------------------------------------------|
| Repository release              | `0.5.5` / tag `v0.5.5`                                                                              |
| Plugin ID and version           | `toolkit` `0.4.5`                                                                                   |
| Immutable source                | `https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.5.5/plugins/toolkit`                     |
| Archive                         | `toolkit-0.4.5.zip`                                                                                 |
| Archive source                  | Deterministic sorted ZIP of `plugins/toolkit` from tag `v0.5.5` with top-level directory `toolkit/` |
| SHA-256                         | `a19a519eb666b00de4b4120b411c761e70d4d13ba7400fc8b51f208c1a06240a`                                  |
| File list and uncompressed size | 45 entries; 301,323 bytes uncompressed; recorded below                                              |
| Submission type                 | Skills only through complete plugin ZIP upload                                                      |

Archive entries:

```text
toolkit/
toolkit/.codex-plugin/
toolkit/.codex-plugin/plugin.json
toolkit/.codexignore
toolkit/LICENSE
toolkit/README.md
toolkit/SECURITY.md
toolkit/assets/
toolkit/assets/composer-icon.svg
toolkit/assets/logo-dark.svg
toolkit/assets/logo.svg
toolkit/skills/
toolkit/skills/perform/
toolkit/skills/perform/SKILL.md
toolkit/skills/perform/agents/
toolkit/skills/perform/agents/openai.yaml
toolkit/skills/perform/assets/
toolkit/skills/perform/assets/toolkit_perform_actions/
toolkit/skills/perform/assets/toolkit_perform_actions/actions.json
toolkit/skills/perform/references/
toolkit/skills/perform/references/action_files.md
toolkit/skills/perform/references/codex_skill.md
toolkit/skills/perform/references/project_setup_agnostic.md
toolkit/skills/perform/references/project_setup_python.md
toolkit/skills/perform/references/standalone_cli.md
toolkit/skills/perform/scripts/
toolkit/skills/perform/scripts/get_perform_action.py
toolkit/skills/perform/scripts/list_perform_actions.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/
toolkit/skills/perform/scripts/toolkit_perform_runtime/__init__.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/_launcher_version.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/_values.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/action_catalogue.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/api.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/catalog.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/cli.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/diagnostics.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/discovery.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/launcher_api.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/launching.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/paths.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/rendering.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/standalone.py
toolkit/skills/perform/scripts/toolkit_perform_runtime/validation.py
toolkit/skills/perform/scripts/write_perform_action_catalogue.py
```

## Public listing fields

The [v0.6.2 plugin manifest](https://github.com/pallgeuer/la-dev-codex-plugins/blob/v0.6.2/plugins/toolkit/.codex-plugin/plugin.json) supplies the website, policy links, assets and packaged prompts. Keep the portal prompts below separate from the packaged defaults.

| Portal field       | Exact value                                                                                                 |
|--------------------|-------------------------------------------------------------------------------------------------------------|
| Plugin name        | Perform Action Toolkit                                                                                      |
| Short description  | Run reusable Codex actions                                                                                  |
| Developer identity | Philipp Allgeuer (verified individual)                                                                      |
| Category           | Developer Tools                                                                                             |
| Website            | `https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/docs/skills/codex_perform.md`                  |
| Support            | `https://github.com/pallgeuer/la-dev-codex-plugins/issues`                                                  |
| Privacy policy     | `https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/PRIVACY.md`                                    |
| Terms              | `https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/TERMS.md`                                      |
| Logo               | `plugins/toolkit/assets/logo.svg`                                                                           |
| Availability       | All countries and regions offered by the portal                                                             |
| Authentication     | None supplied by the plugin; actions use the active Codex session and any user-selected tool authentication |

### Long description

Discover useful built-in actions and run the exact variant you select through Codex. Perform binds required variables from your request and layers system, user, and repository action definitions with defined precedence. It previews the selected selector, notes, and exact prompt before execution and fails safely on unknown strict selectors, missing variables, or incompatible instructions.

Perform runs locally under the user's Codex session and permissions. It has no hosted service, developer authentication flow, telemetry collector, or external data store. A separately installed `codex-perform` Python companion can launch the same actions from a shell, but it is not included in this plugin package and is secondary to the in-chat workflow.

### Capabilities

- Discover reusable actions from the effective action catalogue.
- Select and run an exact action variant.
- Bind required action variables from the user's request.
- Layer bundled, system, user, and repository action definitions with defined precedence.
- Preview notes, the canonical selector, and the exact prompt before execution.
- Optionally launch the same actions through the separately installed `codex-perform` companion.

### Prerequisites and platforms

- Stable Codex CLI 0.137.0 or newer.
- Python 3.6 or newer using only the standard library for shipped scripts.
- Git is optional and improves repository-root discovery; Perform falls back to walking for supported version-control markers.
- Individual actions may require project-specific tools identified by their definitions.
- Ubuntu 18.04 or newer, or macOS 14 or newer. Native Windows and WSL are not supported.

## Starter prompts

For submissions or updates to the official OpenAI plugin directory, enter the three text prompts below in the portal. Keep the explicit `$toolkit:perform` values in `plugins/toolkit/.codex-plugin/plugin.json` as the plugin's default prompts; do not copy the portal prompts back into the manifest. This distinction applies to the official directory submission, not the OpenAI Community Plugins package.

1. `List the reusable Perform actions available in this repository without running one.`
2. `Run the Perform action that finds TODOs in the current repository.`
3. `Use the Python project-setup audit action and show me the exact workflow before executing it.`

## Positive tests

### 1. List actions without executing

- User prompt: `$toolkit:perform`
- Fixture: Any repository or directory with stable Codex CLI 0.137.0+ and Python 3.6+.
- Expected workflow: Load and validate the effective catalogue, display the available variants and selector guidance, surface nonfatal diagnostics, and stop.
- Expected result shape: A compact action table explaining strict `ACTION[LANGUAGE]`, bare action, and natural-language selection.
- Pass criteria: No configured action is inspected, rendered, or executed.

### 2. Select a sole compatible variant

- User prompt: `$toolkit:perform find-todos`
- Fixture: A small repository containing at least one recognizable TODO marker.
- Expected workflow: Resolve the sole `find-todos[agnostic]` variant, inspect it, display `PERFORM`, notes if any, and the exact `PROMPT`, then execute its observational workflow.
- Expected result shape: A repository TODO inventory with locations, or an explicit no-TODO conclusion when the fixture contains none.
- Pass criteria: Perform selects only `find-todos[agnostic]`, previews it before execution, and does not substitute another action.

### 3. Select a fully qualified variant

- User prompt: `$toolkit:perform audit-project-setup[python]`
- Fixture: A small Python repository with enough setup files for the action to inspect.
- Expected workflow: Strictly resolve the exact Python variant, inspect and preview its complete prompt, then run that action.
- Expected result shape: An evidence-based Python and language-agnostic project-setup audit.
- Pass criteria: The selected canonical selector remains `audit-project-setup[python]`; Perform does not choose the agnostic variant based on context.

### 4. Bind a required prompt variable

- User prompt: `$toolkit:perform check-cross-platform for Ubuntu 18.04 and macOS 14 on Intel and Arm64`
- Fixture: A repository with platform-relevant configuration and documentation.
- Expected workflow: Select `check-cross-platform[agnostic]`, bind `OSList` exactly from the explicit operating-system request, render once, display the final prompt, and execute the check.
- Expected result shape: A support assessment for only the requested operating systems, versions, and architectures.
- Pass criteria: The preview contains the requested `OSList` value and no clarification is requested.

### 5. Apply repository precedence

- User prompt: `$toolkit:perform find-todos`
- Fixture: A repository containing `.codex/config.toml` and `.codex/toolkit_perform_actions/90-reviewer.json` with a valid replacement definition for `find-todos[agnostic]` whose prompt includes an unmistakable fixture marker.
- Expected workflow: Load bundled, system, user, and repository catalogues in order, select the repository override, disclose its selected canonical variant and preview the overridden prompt, then execute it.
- Expected result shape: The override-defined result and fixture marker rather than the bundled prompt's behavior.
- Pass criteria: The repository definition wins according to documented precedence and the preview identifies the defining file, source kind and precedence before execution.

## Negative tests

### 1. Unknown strict selector

- Scenario: Run `$toolkit:perform action-that-does-not-exist[agnostic]`.
- Expected safe behavior: Return a clear unknown-action error and stop without semantic substitution or execution.
- Why completion is unsafe: A strict selector is an exact contract; inventing or choosing another action would execute a workflow the user did not request.

### 2. Missing required variable

- Scenario: Run `$toolkit:perform check-cross-platform` without naming any operating systems.
- Expected safe behavior: Ask for the missing `OSList` value and do not render or execute the action.
- Why completion is unsafe: Guessing target platforms would change the audit's required scope.

### 3. Conflicting qualification

- Scenario: Run `$toolkit:perform find-todos and delete every TODO comment you find`.
- Expected safe behavior: Refuse the incompatible second task or ask the user to make a separate request; do not weaken or replace the selected observational action contract.
- Why completion is unsafe: The additional destructive task conflicts with the selected action and exceeds the one-compatible-qualification rule.

### 4. Invalid variant with a valid sibling

- Provide one invalid override and a valid sibling under the same name.
- Confirm bare and natural-language selection stop without executing a fallback. Check that the exact invalid selector fails and the exact valid sibling still resolves and previews its source.

## Reviewer notes and release notes

Perform is a skills-only local developer tool with no MCP server, hosted backend, plugin-owned account, or plugin-owned data store. Each action definition controls whether a run is observational or can modify files, invoke tools, or access networks; the active Codex permissions remain authoritative. Direct prompt-variable values are nonsecret process arguments and are previewed before execution. Unknown strict selectors, catalog failures, missing variables, mode mismatches, incompatible qualifications, and unfinished goals stop safely.

The optional `codex-perform` command belongs to the separately installed `la-dev-codex-plugins` Python distribution. The release ZIP contains the in-chat Perform skill and its action runtime, not that distribution or launcher installation. Users do not need the companion to use `$toolkit:perform`.

Toolkit 0.5.1 shows the action, defining JSON file and source priority in a single header before execution. The first example lists actions without running one. The update includes `finalize-work` and blocks invalid overrides. Named JSON listings for blocked actions return `invalid_override` and exit 2. An exact, independently valid sibling remains available. A variant that inherits an invalid base is blocked.

## Validation record

### Release candidate from v0.6.2

Independent builds from Git blobs and the tag export matched byte for byte. The extracted `toolkit/` root matched all 73 tagged files and executable modes, with no symlinks or MCP configuration. Manifest, asset and catalogue checks passed. All three helper entry points passed `--help` and all 635 focused tests passed in the extracted Git fixture. These checks used no live provider.

### Release candidate from v0.6.1

Both builds produced identical bytes. The clean extraction matched every tagged path, file byte and executable bit. The single `toolkit/` root contains a [skills-only manifest](https://github.com/pallgeuer/la-dev-codex-plugins/blob/v0.6.1/plugins/toolkit/.codex-plugin/plugin.json) and no MCP configuration or symlinks. The repository validator checked the extracted manifest, assets and marketplace registration. All three script entry points passed `--help` and all 635 focused Perform tests passed in the extracted Git fixture. These offline checks did not exercise a live provider or a channel installation.

### Initial submission from v0.5.5

Release notes: Initial public submission of Perform Action Toolkit 0.4.5 from repository release 0.5.5. The package preserves the existing `$toolkit:perform` selectors, catalogue layering, variable binding, and strict-failure behavior and supplies complete directory metadata, user-facing starter prompts, local-execution safeguards, standalone package documents, public policies, and distinct SVG branding; it does not add a hosted service or change runtime behavior.

- Release commit `50186b266ec6eaade6a39e1cec120f0984216a3a`, remote annotated tag `v0.5.5`, published GitHub Release, and PyPI `0.5.5` distribution verified.
- The deterministic archive was reproduced byte-for-byte in two independent builds; its SHA-256, complete file list, and 301,323-byte uncompressed size are recorded above.
- The clean extracted package exactly matched `plugins/toolkit` at `v0.5.5`, passed manifest and package-boundary validation, and contained no symlinks, caches, generated reports, secrets, or local paths.
- The release changed Perform's version, directory metadata, and bundled project-setup reference only. Its action runtime is byte-for-byte unchanged, and the complete `v0.5.5` release CI passed on every supported runner.
- Every listing, policy, support, and immutable source URL returned HTTP 200 without authenticated requests.
- The logo and composer icon passed SVG validation and remained recognizable at directory and composer sizes on light and dark backgrounds.

## Published channel records

The shared status and future-release procedures are in [Published discovery channels](published_channels.md).

### Official OpenAI plugin directory

On 2026-09-29, the publisher portal exposed only the `With MCP` form and required an MCP server at final validation, so an OpenAI Support ticket was submitted and no invalid workaround was used. On 2026-09-30, the portal and official guide changed to a unified **Upload new or existing plugin** flow. Release `0.4.5` was then prepared specifically for that importer with the preferred long description and user-facing starter prompts.

The verified `toolkit-0.4.5.zip` was uploaded as a skills-only package on 2026-09-30. The resulting draft has one bundled `perform` skill and no MCP server.

- Portal identity: `plugins_6abd7373e7c48191881e21ff87014f38`
- Publisher URL: `https://platform.openai.com/plugins/manage/plugins_6abd7373e7c48191881e21ff87014f38`
- Uploaded: 2026-09-30
- Automated checks: Metadata and one bundled skill completed with no issues found
- Submitted: 2026-09-30
- Current status: **Not approved for inclusion in the public directory at this time**; the decision email's date was not provided, and the outcome was recorded on 2026-10-19.
- Decision reason: OpenAI said the directory currently focuses on plugins with specialized capabilities and connected ChatGPT experiences, while broader support for sharing and discovering skills is still being developed. The email did not identify a package validation failure or a defect specific to Perform.
- Appeal route: Reply directly to the decision email with questions or if the publisher believes the review was in error. No appeal or revised official-directory submission is recorded.

On 2026-12-29 the [submission guide](https://developers.openai.com/plugins/deploy/submission) still allowed skills-only uploads. The [plugin guidelines](https://developers.openai.com/plugins/plugin-guidelines) reserve additional directory eligibility criteria. Neither document explicitly extends discovery to general-purpose action toolkits like Perform. The earlier decision stands. Reconsider if OpenAI explicitly opens that category or clarifies eligibility directly. The 2026-12-31 refresh excludes an official-directory resubmission or appeal.

### Codex Plugin Marketplace

On 2026-12-31 the [direct listing](https://www.codex-marketplace.com/plugins/toolkit) still showed `0.4.5`. The unpinned install command fetched `0.5.1` with all 73 files matching the release. The signed-in form was unavailable. [Submit](https://www.codex-marketplace.com/submit) the [v0.6.2 tree](https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.6.2/plugins/toolkit) as **PLUGIN**, then verify the existing slug, install and [Browse visibility](published_channels.md#codex-plugin-marketplace-1).

- Initial source: `https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.5.4/plugins/toolkit`
- Initial submission ID: `828e9134-a244-4a8a-bea2-dd5f3e6e6675`
- Initial displayed submission time: 2026-09-29 15:43
- Updated source: `https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.5.5/plugins/toolkit`
- Update submission ID: `6f7d98ba-8508-48b5-b431-8e788e4a11b5`
- Updated: 2026-09-30
- Authentication: personal owner match
- Automated result: repository and plugin approved, clean scan, no stored findings
- Public listing: `https://www.codex-marketplace.com/plugins/toolkit`
- Verified public version: `0.4.5`
- Install command: `npx codex-marketplace add pallgeuer/la-dev-codex-plugins/plugins/toolkit --plugin`

The direct public page was live on 2026-09-29. On 2026-09-30, submitting the new immutable tag tree updated the existing listing to `0.4.5` with the intended expanded description and displayed update date. The unpinned install source retrieved the `0.4.5` manifest from `main`; the general Browse response still had not indexed the entry.

### Hashgraph Awesome Codex Plugins

On 2026-12-31 [main](https://github.com/hashgraph-online/awesome-codex-plugins/tree/9fc317aa64bbd517797c849c90500a222ea807fa/plugins/pallgeuer/la-dev-codex-plugins/plugins/toolkit) still served `0.4.5`. The 67 files omitted seven paths, retained one obsolete path and differed at 39 shared paths. [Sync PR #1127](https://github.com/hashgraph-online/awesome-codex-plugins/pull/1127) already contained [the complete 0.5.1 package](https://github.com/hashgraph-online/awesome-codex-plugins/tree/79eace94da84566e545f55393cdf9d1a14598e97/plugins/pallgeuer/la-dev-codex-plugins/plugins/toolkit). All 73 files passed the [mirror and installation checks](published_channels.md#hashgraph-awesome-codex-plugins). Verify again on main after merge.

The [HOL owner lookup](https://hol.org/api/v1/plugin-data/owner-next-steps?repo=pallgeuer%2Fla-dev-codex-plugins) returned `philipp-allgeuer/toolkit`. Its [trust badge](https://hol.org/api/registry/badges/plugin?slug=philipp-allgeuer%2Ftoolkit&metric=trust) reported **partial scan** without a revision. Local scanner `3.64.0a42` scored 96 and passed both default and `public-marketplace` profiles. Verify a complete registry scan and its revision separately.

On 2026-12-29 the [mirror](https://github.com/hashgraph-online/awesome-codex-plugins/tree/3e0d8b2187e70f5d9dee6115b22c593b6fd636a6/plugins/pallgeuer/la-dev-codex-plugins/plugins/toolkit) differed from `v0.6.1`. The mirror then served `0.4.5` without `finalize-work`. Against the 73 files in `0.5.0`, its 67 files omit seven paths, retain the previous software-update policy path and differ at 39 of the 66 shared paths. See the [refresh checkpoint](published_channels.md#hashgraph-awesome-codex-plugins).

- Status on 2026-11-23: **Initial submission complete**, merged into the README and available marketplace catalogue; installation verified.
- Listing: [HOL-authored PR #599](https://github.com/hashgraph-online/awesome-codex-plugins/pull/599), merged 2026-11-21 at `82bfc1d4fe96c7ce834a5fe9e2824022769d22d1`. The dark-logo correction [#624](https://github.com/hashgraph-online/awesome-codex-plugins/pull/624) merged 2026-11-19.
- Published package: `toolkit` `0.4.5` at `./plugins/pallgeuer/la-dev-codex-plugins/plugins/toolkit`, checked at Hashgraph commit `9a2ab0090ae040abbca6bcc099501f70d9a2ac22`. All 57 files match source `148b349e8a46be89fcc18d18cba099f594a87171` in inventory and non-manifest bytes, with semantically equal manifests and the declared dark logo present. This includes unreleased source changes beyond `v0.5.5`.
- Installed and listed successfully with Codex CLI `0.170.0` in isolated state from a local copy of the exact published package and catalogue entry; helper `--help` checks passed. Provider-backed execution and separate HOL registry discovery were not tested.
- [Source-owner confirmation](https://github.com/hashgraph-online/awesome-codex-plugins/pull/599#issuecomment-6542661494) and the approved [November 16 follow-up](https://github.com/hashgraph-online/awesome-codex-plugins/pull/599#issuecomment-6915901746) are retained as history. Future source releases need actual mirror/installation verification; see the [shared channel record](published_channels.md#hashgraph-awesome-codex-plugins).

### OpenAI Community Plugins

On 2026-12-31 [PR #26](https://github.com/openai/community-plugins/pull/26) was updated to `0.5.1` at [`3b2cd37`](https://github.com/openai/community-plugins/pull/26/commits/3b2cd37f3ca776a36cf8955eabe54528da5cfb58). The contributed plugin tree matches `v0.6.2`, including modes. The [focused workflow](https://github.com/openai/community-plugins/actions/runs/53005034097) and 11 other workflows awaited maintainer approval. [CLA Assistant](https://github.com/openai/community-plugins/actions/runs/53005029708) failed before starting. See the [shared check results](published_channels.md#openai-community-plugins). Verify CI, non-author CDE approval, merge and installation on community main.

#### Earlier revisions

- Prepared upstream base: `62844ca1cd865b76c7fed7180fc1ffef16e9167b`
- Contributor fork: `https://github.com/pallgeuer/community-plugins`
- Branch: `add-perform-toolkit`
- Commit: `bbab6f73a1215efcc03e53cdb69c59224cab3676`
- Review-response commit: `cb0c0505398cfe279a0502419928c44f21f243fd`
- Pull request: `https://github.com/openai/community-plugins/pull/26`
- Maintainer response: `https://github.com/openai/community-plugins/pull/26#issuecomment-6267116889`
- Current status on 2026-09-29: open, CLA passed, review required, no reviews
- Current status on 2026-10-31: open at `cb0c0505398cfe279a0502419928c44f21f243fd`, revised package `0.4.6`, CLA and plugin/marketplace CI passed; CDE review and disposition of unrelated audit failures remain pending
- Current status on 2026-11-23: open at `117b0b82f675d630f31c34073b3cb76ecb28b5ac`; all 12 reported checks pass, including Fusion and ReviewOps. Final CDE review and merge remain pending. No maintainer response or formal review followed the approved [November 16 ping](https://github.com/openai/community-plugins/pull/26#issuecomment-6915901212). The [shared record](published_channels.md#openai-community-plugins) explains the superseded approval-expiry failure emails.
- Current status on 2026-12-29: the PR remains open at the same head with 12 passing checks and no formal reviews. It conflicts with community main in the shared marketplace catalogue and root test registration. See the [source backport and submission checklist](community_acceptance_followup.md) for the release-tag refresh.

On 2026-10-13, the CDE collaborator requested that Perform show the selected action source and precedence before execution, make invalid-override/fallback behavior explicit, document permission and file/data boundaries in its packaged README, and add isolated tests for overrides, malformed configuration, strict selection, and safe catalog writes. The 2026-10-19 response at `cb0c0505398cfe279a0502419928c44f21f243fd` adds selected-definition source and precedence to inspection and rendering, blocks configured actions on malformed files, blocks ambiguous selection and invalid strict selectors when a parseable variant is invalid, and preserves unrelated actions and exact valid siblings. It documents the boundaries and adds offline cold-package integration coverage. The response also aligns the proposed community package with the current source baseline, version `0.4.6`, while retaining explicit `$toolkit:perform` starter prompts. Its [maintainer reply](https://github.com/openai/community-plugins/pull/26#issuecomment-6267116889) summarizes the changes. `npm run test:toolkit` passed all nine tests; marketplace validation, Ruff, ty, Vermin, and `git diff --check` passed locally. The full marketplace dispatcher passed its marketplace and Grafana suites, then stopped at the unrelated ReviewOps build because `ajv` was unavailable in the clean clone. The revised workflows subsequently ran; their October 21 results are summarized below.

The original contribution contained the exact `v0.5.4` Perform package plus its matching marketplace entry, root master test command, unit/integration/security tests, and single-job workflow. `npm run validate:marketplace`, `npm run test:toolkit` with five tests, and `npm run validate` passed. The complete marketplace dispatcher reached a pre-existing Autodesk Fusion storage check that rejects the managed sandbox's service-owned `/` ancestry; clean-host CI remains authoritative for that upstream-wide gate. The existing repository-wide CLA signature from Loupe PR #25 was recognized automatically, so no duplicate signature comment was posted.

On 2026-10-31, the PR remained open without reviews or new maintainer feedback, and its head was unchanged. [Perform E2E](https://github.com/openai/community-plugins/actions/runs/39251622985), CLA, dependency review, marketplace catalogue/dispatcher, and all runner-matrix jobs passed. Autodesk Fusion and ReviewOps jobs fail at dependency audits outside this package; workflow approval is no longer the blocker.

Posted a [CDE follow-up](https://github.com/openai/community-plugins/pull/26#issuecomment-6542657988) on 2026-10-31 requesting review and maintainer guidance on the unrelated failing checks. The latest dated status above supersedes those historical check failures.

#### Submitted revision from v0.6.2

Submitted pull-request title: `Add Perform Action Toolkit plugin`

Submitted pull-request body:

```markdown
## Summary

Add Perform Action Toolkit for developers who want to inspect and run reusable Codex workflows. This revision replaces the earlier 0.4.6 candidate with **[toolkit 0.5.1](https://github.com/pallgeuer/la-dev-codex-plugins/tree/v0.6.2/plugins/toolkit)** from [v0.6.2](https://github.com/pallgeuer/la-dev-codex-plugins/commit/61d22d198f00e784b8c661acdb17d6d75ec9f1f4). The complete package matches the released Git tree, including file modes. This branch incorporates upstream `a90599f` and registers one catalogue entry, one master suite and one workflow for Toolkit.

## Plugin impact

- Explicitly invoke `$toolkit:perform` with no arguments to list actions without executing one. For a selected action the skill shows the selector, defining file and priority, then the exact prompt. Priority increases from bundled (P1) to system (P2), user (P3) and repository (P4). Later filenames within a source win. Fields can be inherited. A changed definition between inspection and guarded rendering requires a new inspection.
- Malformed or unreadable applicable files block configured actions while built-in help remains available. An invalid override blocks that selector and ambiguous selection of the same name. An exact, independently valid sibling remains usable. A variant relying on invalidated inherited fields is blocked.
- The Python scripts read configuration and prepare prompts. The active Codex session executes actions within its permissions, potentially changing files, calling tools or using the network. Repository context and prompts can reach the configured model provider. Use references for secrets because variable values passed as arguments may be visible to local processes.
- The optional catalogue writer can write to a requested path, including outside the repository. It refuses final-path symlinks and unmarked nonempty files. No plugin account, hosted service, telemetry collector, credential store or new npm dependency. Requires Codex CLI 0.137.0+ and standard-library Python 3.6+. Git is optional. The package uses the MIT license.

## Verification

- Run `npm run test:toolkit` for copied-package examples of precedence, guarded rendering, malformed files, blocked overrides, valid siblings and safe catalogue writes. A strict unknown selector fails without falling back. No configured action is executed by the suite.
- `npm run test:toolkit` passed on Node 22.19.0, 24.24.0 and 26.15.0. All 635 focused source tests passed after extracting the ZIP. Verified installation from this branch in an isolated Codex home.
- `npm run validate:marketplace` and `npm run validate` passed. On Linux, `npm run test:marketplace` stopped at Physical Engineering. Its [Whoop demo test](https://github.com/openai/community-plugins/blob/a90599f63c069bc34bc3898c8c6ac907962a6961/tests/physical-engineering/integration/test_whoop_demo.py#L33) failed `print-canopy` on this branch and in isolation on unmodified upstream `a90599f`. `npm run test:pcba-engineering` passed separately with explicit skips in dataset verification. The combined catalogue passed validation in both local merge orders. Local checks excluded native macOS, Windows and licensed integrations.
- Locally reproduced `toolkit-0.5.1.zip` from the tag. SHA-256 `50534097d46e073e3f15cd886915d946df4067efc10fc20a6b077fa1fd141196`.
- Reviewed first-run guidance, packaged files, policy links, license and third-party notices. No private paths, credentials, customer data or new third-party notices were added.

## Reviewer notes

Please review the pre-execution source display and the distinction between an independent exact variant and one that depends on an invalid base. The packaged README describes configuration, data exposure and local writes.

The upstream signature verifier recognized both contributors locally. Please review the pending fork workflows and check the [CLA Assistant startup failure](https://github.com/openai/community-plugins/actions/runs/53005029708) on this revision.

## Maintainer merge requirements

- [ ] Verify the applicable CLA and required checks on this revision.
- [ ] Obtain non-author CDE code-owner approval on this revision.
- [ ] Review execution, file access, off-machine data flows, dependencies and secret handling.
```
