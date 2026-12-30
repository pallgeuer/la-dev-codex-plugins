# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and the project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## Release diffs

- **Unreleased:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.6.2...HEAD
- **v0.6.2:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.6.1...v0.6.2
- **v0.6.1:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.6.0...v0.6.1
- **v0.6.0:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.5.5...v0.6.0
- **v0.5.5:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.5.4...v0.5.5
- **v0.5.4:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.5.3...v0.5.4
- **v0.5.3:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.5.2...v0.5.3
- **v0.5.2:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.5.1...v0.5.2
- **v0.5.1:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.5.0...v0.5.1
- **v0.5.0:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.4.4...v0.5.0
- **v0.4.4:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.4.3...v0.4.4
- **v0.4.3:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.4.2...v0.4.3
- **v0.4.2:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.4.1...v0.4.2
- **v0.4.1:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.4.0...v0.4.1
- **v0.4.0:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.3.0...v0.4.0
- **v0.3.0:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.2.0...v0.3.0
- **v0.2.0:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.1.6...v0.2.0
- **v0.1.6:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.1.5...v0.1.6
- **v0.1.5:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.1.3...v0.1.5
- **v0.1.3:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.1.2...v0.1.3
- **v0.1.2:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.1.1...v0.1.2
- **v0.1.1:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.1.0...v0.1.1
- **v0.1.0:** https://github.com/pallgeuer/la-dev-codex-plugins/releases/tag/v0.1.0

---

## Unreleased

---

## 0.6.2 (2026-12-30)

### Changed

#### Loupe

- The [first review example](plugins/la-review/README.md#first-prompt) shows how to try Loupe in a disposable repository and explains what reviewers can access.

#### Perform

- A single chat header now shows the selected action, its source and fixed priority, and the defining JSON filename.
- The [first prompt example](plugins/toolkit/README.md#first-prompt) shows how to list available actions without running one.

---

## 0.6.1 (2026-12-29)

### Changed

#### Loupe

- Loupe reviews the existing checkout by default, including private repositories and requests for specific diffs. When access restrictions require an isolated export, Loupe verifies the boundary before launching reviewers.
- For isolated Claude reviews, Loupe verifies the chosen authentication source and transcript location. [Recovery guidance](docs/skills/loupe.md#claude-authentication-recovery) now covers native logins, setup tokens and dedicated profiles.

### Fixed

#### Python package

- The release workflow uses uv to install Python 3.8 for wheel checks on Ubuntu 26.04.

---

## 0.6.0 (2026-12-29)

### Added

#### Watch

- Install the new `la-watch` plugin and use `$la-watch:watch` to wait for a deadline, poll a condition, or listen for an event. Watch can notify you on the desktop and request continuation in the same chat. It requires stable Codex CLI 0.166.0 or newer and trusted lifecycle hooks. [Watch setup](docs/skills/codex_watch.md#setup)
- Starting a watch enrolls the chat automatically. An ordinary prompt cancels the current wait and filters stale triggers. Use `rearm` to reuse a saved condition.

#### Perform

- Use `setup-new-repo` and `setup-computer-workspace` to plan setup or migration with bundled guides and templates. Use `loupe-fixes` to plan follow-up work and `finalize-work` to check completion and finish approved publication and cleanup.
- Perform now shows the defining JSON file and its precedence before running an action.

#### Loupe

- Recover partial findings, diagnostics, and exit status when a reviewer fails or times out. Large reviews can be read in pages, and the runner's `--artifact-only` option saves results directly to the file specified by `--output`.

#### Python package

- Create, verify, and compare portable directory manifests with `la-dev-directory-checksums`. The Python API also supports streaming scans, progress reporting, and offline comparison. [Directory checksums](docs/python_package/directory_checksums.md)
- Capture a verified single-file database copy with `la-dev-sqlite-snapshot`, including committed transactions in the write-ahead log. Python staging callers can explicitly allow a known missing application collation. A result with `check is None` requires separate validation. [SQLite snapshots](docs/python_package/sqlite_snapshot.md)
- Generate Bash completion scripts from an `argparse` parser with `argparse_completion.render_bash`, including subcommands and variable-length arguments.
- Sort Markdown table rows by one or more columns with `la-dev-markdown-tables --sort-by`. Use `--check` to verify order or `--write` to apply it. [Row sorting](docs/python_package/markdown_tables.md#sort-table-rows)

#### Codex notifications

- Set up the optional Codex Ding helper for completion, approval, and question sounds on Linux and macOS. It supports per-chat pitches, configurable volume, playback previews, and local diagnostics. [Notification setup](docs/guides/codex_notifications.md)

#### Computer workspaces

- Create a private administration workspace with templates for installation, host configuration, tasks, history, deployment receipts, and backup and restore checks. The templates and overview can be adapted for these workspaces without copying license notices. See the [workspace recipe](docs/guides/computer_workspace/computer_workspace_recipe.md) and [template permission](LICENSE).
- Opt into recurring maintenance checks, workspace-local Perform actions, CI checks, Codex login starters, and an upstream feedback workflow. [Workspace templates](docs/guides/computer_workspace/templates/README.md)

### Changed

#### Perform

- **Breaking change.** A named `codex-perform list --json` request for a blocked action or invalid variant could previously return a fallback with exit code 0. Toolkit 0.5.0 returns `invalid_override` and exit code 2. Handle that error in scripts, or use unfiltered `codex-perform list --json` and inspect `blocked_actions` when present. Launcher API v1 supports both versions.
- Repair or remove invalid overrides before selecting the affected variant. When a name is blocked, select a valid sibling explicitly with `ACTION[LANGUAGE]`. Built-in help remains available if a catalogue file cannot be read.

#### Pytest isolation

- **Breaking change.** Active private and shared isolation now clear inherited repository-local Git variables by default and restore them at teardown. This prevents temporary repositories from sharing a caller's Git index during commit hooks. To restore the previous behavior, set `la_dev_cwd_isolation_git_environment = "inherit"` under `[tool.pytest.ini_options]` in `pyproject.toml`. [Git environment policy](docs/python_package/pytest_isolation.md#git-environment-isolation)

#### Loupe

- The guide explains what reviewers can read and write, how providers receive review material, and when artifacts are retained. For restricted reviews, verify the filesystem boundary before launching the reviewers. [Reviewer access](docs/skills/loupe.md#data-and-trust-boundary)
- Background Codex reviewers route eligible requests through Auto-review and silence their own Codex Ding notifications. Update separately installed copies of the helper to enable this behavior.

#### Documentation and development

- Update links that use the old flat `docs/` layout. Skill guides now live under `docs/skills/`, plugin documentation under `docs/plugins/`, and Python references under `docs/python_package/`. Replace `docs/computer_workspace_recipe.md` and `docs/templates/computer_workspace.md` with the [workspace recipe](docs/guides/computer_workspace/computer_workspace_recipe.md) and [template index](docs/guides/computer_workspace/templates/README.md). [Documentation index](docs/README.md)
- In existing workspaces, update links to `docs/codex_watch.md` and `docs/codex_perform.md#computer-workspace-actions` to point to the [Watch guide](docs/skills/codex_watch.md) and [workspace actions](docs/skills/codex_perform.md#computer-workspace-actions).
- The setup guides now cover Git and Git Cola, PyCharm, Codex configuration and notifications, and Python release checks. The repository runs ShellCheck on tracked shell sources and publishes through checked release PRs to `main`.

### Fixed

#### Perform

- Invalid definitions can no longer silently supply stale inherited fields. Perform reports unreadable files and parser failures, blocks unsafe catalogue writes, and stops if the selected action changes between inspection and rendering.

#### Loupe

- Preserve available output after a failed artifact write or truncated summary. Loupe drains pending output before classifying a timeout and cleans up surviving reviewer processes on interruption.

### Removed

#### Loupe

- Loupe 0.2.6 no longer requires `jq`.

---

## 0.5.5 (2026-09-30)

### Added

#### Plugin discovery

- Added a durable cross-channel publication history and future-release update runbook, with current Loupe and Perform status plus plugin-specific submission evidence retained in their dossiers.

### Changed

#### Loupe

- Expanded directory metadata with optional Claude reviewer diversity, local-execution and data-handling boundaries, and user-facing starter prompts.

#### Perform

- Expanded directory metadata with workflow safeguards, local-execution boundaries, companion-package clarification, and user-facing starter prompts.

#### Plugin discovery

- Updated the official OpenAI directory runbook and plugin dossiers for the unified complete-ZIP upload, automated-check, review, and explicit-publication workflow, including the reduced requirements for skills-only plugins.

#### Project setup

- Refreshed the recommended Python development snapshot to `pydocformatter==1.2.1` while retaining the current direct dependency pins from that release.

#### Release safety

- Made post-release updates to already-published plugin channels explicitly opt-in, with no external channel changes unless the user approves them after release verification.

---

## 0.5.4 (2026-09-24)

### Added

#### Plugin discovery

- Added standalone Loupe and Perform package documents, directory-ready SVG branding, public submission dossiers, and shared privacy, terms, security, and support routes.

### Changed

#### Loupe

- Prepared Loupe for independent public directory submission with verified-publisher metadata, developer-tool classification, supported listing fields, concise capability copy, and explicit local-execution disclosures.

#### Perform

- Prepared Perform for independent public directory submission with verified-publisher metadata, developer-tool classification, supported listing fields, concise capability copy, and a clear separation between the in-chat plugin and optional standalone launcher.

#### Repository quality

- Expanded plugin validation to enforce directory field limits, canonical publisher and policy metadata, accessible brand colors, standalone package documents, and valid square SVG assets.

---

## 0.5.3 (2026-09-23)

### Added

#### Documentation

- Added a central plugin FAQ and compatibility policy with direct navigation between the marketplace, Loupe, Perform, and their public stability guarantees.

#### Repository quality

- Added a dependency-free plugin-manifest validator with automatic pre-commit, pre-push, and CI enforcement covering supported metadata, canonical ownership, marketplace registration, component paths, malformed URLs, and unsafe symlinks.

### Changed

#### Loupe

- Reframed marketplace metadata around Loupe Code Review and expanded its product guide with an end-to-end verification example plus reviewer-context, privacy, cost, latency, degradation, installation, and troubleshooting guidance.

#### Perform

- Reframed marketplace metadata around the Perform Action Toolkit and expanded its product guide with reusable-action examples, requirements, installation, and smoke-test guidance.

#### Python distribution

- Clarified that the separately installed package supplies dependency-free Codex development tools rather than marketplace plugin payloads.

#### Documentation

- Reorganized the repository around developer tasks with a plugin catalog, quick-start examples, a cross-distribution tool finder, team-readiness guidance, independent plugin update and removal procedures, and focused troubleshooting.
- Established stable Codex CLI 0.137.0 as the minimum supported version, documented stable-release and prerelease support expectations, and clarified documentation selection for pinned marketplace releases.

#### Release safety

- Required product-specific changelog headings and explicit migration guidance for incompatible Loupe and Perform interface changes.

---

## 0.5.2 (2026-08-14)

### Changed

#### Project setup

- Expanded the pydocformatter 1.2.0 setup guidance and pre-commit examples for fenced Python in Markdown, language-aware fragment defaults, custom source extensions, case-insensitive built-in filename filters, and split class/module attribute-order rules.

---

## 0.5.1 (2026-08-13)

### Changed

#### Project setup

- Standardized changelog structure and release-note consolidation guidance across the repository and reusable project templates.
- Updated the Python setup snapshot to `pydocformatter==1.2.0` and corrected formatter-scope guidance.

### Fixed

#### Documentation

- Removed an outdated implementation comparison from the Markdown table formatter documentation.

---

## 0.5.0 (2026-08-12)

### Added

#### Project development

- Added recommended project-setup guides and provenance-grouped Perform action catalogues.
- Added this retrospective changelog and made it part of the release workflow.

### Changed

#### Project checks

- Enabled parallel pytest execution by default and strengthened ty exclusion handling.
- Added baseline editor, swap-file, and tool-cache ignores.

#### Release safety

- Added explicit version and publication approvals, protected-environment handoff, prepublication checksums, checksum release assets, and a user-confirmed pydocformatter `main` fallback for coordinated releases.

#### Codex workflows

- Refined repository instructions, action prompts, audit notes, local Perform testing guidance, and GitHub CLI cache access.

#### Maintenance

- Simplified project code and documentation.

### Removed

#### Markdown tables

- Removed the redundant public `tracked_markdown_paths()` API; callers can use `select_markdown_paths(use_config=False)` for the same tracked-file selection.

### Fixed

#### Release safety

- Corrected the recommended Python artifact layout, GitHub Release upload context, protected-environment handoff, and changelog comparison instructions.

---

## 0.4.4 (2026-08-10)

### Added

#### Pytest isolation

- Added the pytest-retained cleanup lifecycle for interpreter-owned resources.

#### Perform actions

- Added Python-distribution compatibility auditing.

---

## 0.4.3 (2026-08-05)

### Added

#### Pytest isolation

- Added session-shared guarded working-directory isolation.

### Changed

#### Documentation

- Reorganized project documentation around the expanded isolation workflow.

---

## 0.4.2 (2026-08-04)

### Added

#### Development workflow

- Added guidance for AI-supported repository development.

---

## 0.4.1 (2026-08-02)

### Fixed

#### Python distribution

- Made the Python 3.6 package smoke test trust its mounted source checkout.

---

## 0.4.0 (2026-08-02)

### Added

#### Development tools

- Added Markdown table formatting, release checksum generation, and pytest working-directory isolation.

#### Markdown tables

- Added configurable Git-aware path selection and exclusions.

### Changed

#### Codex Perform

- Reorganized launcher packaging, tests, and documentation.

#### Platform support

- Clarified operating-system support and expanded macOS wheel testing.

#### Loupe

- Added recovery of truncated reviewer output from Claude session logs.

---

## 0.3.0 (2026-07-28)

### Added

#### Python distribution

- Added the installable `la-dev-codex-plugins` package and PyPI release workflow.

---

## 0.2.0 (2026-07-28)

### Added

#### Codex Perform

- Added the dependency-free source launcher, runtime API, executable help, question support, and cross-platform audit actions.

#### Repository guidance

- Added reusable user-level Codex instructions and setup guidance.

### Changed

#### Codex Perform

- Made interactive execution the default, improved noninteractive output and standard-error handling, and added the `--ni` alias.

#### Project quality

- Added ASCII enforcement and simplified unnecessary re-exports and thin wrappers.

---

## 0.1.6 (2026-07-23)

### Changed

#### Loupe

- Improved polling guidance and related user documentation.

---

## 0.1.5 (2026-07-21)

### Added

#### Action Toolkit

- Added the Toolkit plugin and the initial JSON-configured Perform skill.

### Changed

#### Codex Perform

- Adopted compact direct-argument JSON protocols and expanded action configuration.

#### Repository quality

- Hardened pre-commit, CI, release versioning, and code-style guidance.

#### Loupe

- Improved polling and temporary-artifact cleanup behavior.

---

## 0.1.3 (2026-07-03)

### Changed

#### Loupe

- Improved timeout handling and reviewer instructions.

---

## 0.1.2 (2026-06-30)

### Changed

#### Documentation

- Improved repository usage documentation and agent instructions.

---

## 0.1.1 (2026-06-30)

### Added

#### Codex configuration

- Added repository-local Codex defaults.

### Changed

#### Loupe

- Namespaced skill invocation and refined marker handling.

---

## 0.1.0 (2026-06-30)

### Added

#### Initial release

- Added the Language-Agnostic Review marketplace plugin, Loupe skill, baseline project checks, and documentation.
