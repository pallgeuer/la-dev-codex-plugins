# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and the project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## Release diffs

- **Unreleased:** https://github.com/pallgeuer/la-dev-codex-plugins/compare/v0.5.5...HEAD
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

### Added

#### Python package

- Add `la-dev-directory-checksums` and a Python API for portable directory manifests, live verification, and offline comparison.
- Add streaming directory manifest APIs for remote scanning, progress reporting, record conversion, and comparison.
- Add `la-dev-sqlite-snapshot` and a Python API for verified single-file SQLite snapshots.
- Add a Python API that renders Bash completions for an argparse parser.
- Support optional and variable-length argparse completion, including positional groups before subcommands and value runs for options.
- Let Python staging callers opt into a coherent copy with `SnapshotResult.check` set to `None` when SQLite first reports the explicitly named missing application collation during validation preparation.

#### Markdown tables

- Add opt-in Markdown table row sorting by one or more columns, including numeric, date, and workspace path comparisons.

#### Perform actions

- Add `finalize-work` to verify task completion, commit and push scoped changes, and finish authorized cleanup.
- Show the latest defining JSON file and its precedence before running a Perform action in chat.

#### Loupe reviews

- Add `--artifact-only` to save runner results directly to the requested artifact.
- Verify restricted Loupe launch boundaries and wait for an explicit retry request after a Claude sign-in failure.

#### Computer workspace

- Add reusable automation record templates and an optional helper to prepare and verify deployment receipts for user-owned copies. The helper rejects repeated mode options, malformed receipts, and receipts that change during verification. Offer an optional standard-library suite for checking the workspace copy.
- Add optional desktop integration starters, offline diagnostic examples and hardware deployment guidance for computer workspaces.
- Add optional computer workspace templates for backup operations and restore verification.
- Add a task-based index for finding existing workspace tools and helpers.
- Standardize the host overview used before system changes and provide system record templates with durable layout, maintenance and cleanup guidance.
- Add opt-in workspace templates for path inventory checks, CI, Markdown formatting, and Python and shell checks.
- Added a reusable human overview for `overview.md` with common planning, implementation, review, closeout, and reboot-check workflows.
- Add portable software update tracking, a read-only status checker and a Plan-mode review action with consolidated task-list reporting. Reserve user post-update checks for specific unresolved risks.

#### Development setup

- Added an independent Git setup guide covering core defaults, Delta, safe native word diffs, editors and an optional cross-platform toolbox, linked from general and computer-workspace setup.
- Added a portable PyCharm guide covering Toolbox installation on Ubuntu/macOS, Git staging, language-specific indentation, editing plugins, optional AI integration and project verification, with bundled setup references.

### Changed

#### Computer workspace

- Point to record starters from the workspace overview, clarify setup and migration checks, and give pending installation handoffs an owner and next action.
- Document workspace-specific Perform workflows in the computer workspace guide and provide opt-in Codex CLI daemon login starters for Linux and macOS.
- Add copyable opt-in maintainer instructions, an upstream proposal index and proposal starter, and shared guidance for verification, adoption and retirement.
- Organize computer-workspace tasks by subject, with shared guidance for readiness, resumption and closure, and place the software review inventory alongside its task.
- Group system records and maintained artifacts by subject, preserve the stable host overview and provenance paths, and add descriptive navigation across workspace indexes.
- Discount unambiguous unchanged passages moved into new Markdown files in the spring-clean estimate, so straightforward document splits contribute less artificial churn.
- Organize workspace history by subject with guidance for dated notes, continuing topic records, and splits that preserve provenance and navigation.
- Clarify evidence manifest, deployment receipt and recovery ownership. Add an adaptable bundle starter with separate integrity, backup coverage and restore checks.
- Group software references by purpose and provide reusable index, group, and application templates with maintenance and migration guidance.
- Align workspace configuration and automation guides on ownership, activation, record formatting and deployment verification.
- Group multi-file workspace helpers with their dedicated tests and include empty or cache-only automation directories in spring-clean review.

#### Development checks

- Update the pinned development check tools and run ShellCheck on tracked shell sources before commits and in CI.

#### Development workflow

- Integrate development on `develop` and publish stable updates through checked release pull requests to `main`.
- Backport reviewed community submission improvements on `develop` and refresh authorized submissions from the next immutable source release.

#### Documentation

- Document native Git Cola diff colors and a launcher with a sample palette for older Linux packages.
- Align installation recipe conventions, organize workspace paths into topic inventories, and distinguish adopted guidance from editable and installed sources.
- Clarified the computer workspace guidance Codex loads at startup, what it reads for a task, and how to apply the templates.
- Grouped guides, skill and action references, marketplace documentation, and Python package references by topic. Links to the former paths on `main` stop resolving. This affects earlier plugin manifests and PyPI descriptions, plus published listings and generated computer workspaces that use those URLs. Use the [documentation index](docs/README.md) to find the current paths.
- In existing computer workspaces, replace `docs/computer_workspace_recipe.md` with the [workspace recipe](docs/guides/computer_workspace/computer_workspace_recipe.md), `docs/templates/computer_workspace.md` with the [template index](docs/guides/computer_workspace/templates/README.md), `docs/codex_watch.md` with the [Watch guide](docs/skills/codex_watch.md), and `docs/codex_perform.md#computer-workspace-actions` with the [workspace actions section](docs/skills/codex_perform.md#computer-workspace-actions).

#### Loupe reviews

- Review from the existing checkout by default and use an isolated export only when explicit access restrictions require one.
- Select Claude authentication explicitly for isolated reviews, verify transcript recovery within the approved boundary, and recover the credential the failed launch used.
- Ask reviewers to keep validation scratch in a private directory and report any files they retain.
- Document provider data flows, write-capable reviewer permissions, and local result retention in the Loupe package.

#### Perform actions

- Keep the setup and audit inputs bundled and link to the public Watch, development, and Python utility guides for further reading. Updates to those guides no longer change the Toolkit bundle through its setup references.
- Added optional general `loupe-fixes` planning automation alongside the preferred manual Plan-mode selection of numbered findings and fix options, plus computer-workspace-local task reporting, reboot/login verification and scoped wrap-up definitions with high/high metadata and a shared `actions.json` template preserving existing maintenance behavior.
- Clarified that optional action notes are startup notices for the user, with empty notes as the default; separated their purpose from selection advice, input guidance and execution instructions, and corrected misleading examples.
- **Standalone listing compatibility:** A named `codex-perform list --json` request for a blocked action or variant now returns `invalid_override` and exit 2 where earlier Toolkit versions could return a fallback variant with exit 0. Launcher API v1 still loads either Toolkit revision. Use unfiltered `list --json` for the diagnostic inventory and read `blocked_actions` when present.

#### Command approvals

- Aligned Watch and Loupe rule-maintenance offers around observed or user-reported manual approval, with acceptance-controlled obsolete-rule replacement, duplicate avoidance, ambiguity handling and suppression of declined offers within a chat.

#### Background watches

- Made starts and rearms enroll chats automatically, preserving verified first-prompt readiness and explicit recovery without requiring activation preflights.
- Enabled first use during the original prompt using bounded, expiring hook-execution receipts verified against the current running turn, with automatic repair of malformed cache data and the existing extra-prompt fallback when verification is unavailable.
- Made the helper directly executable with a matching exact-path command allow rule and approval-controlled setup offer, while retaining isolated hooks and workers.
- Documented per-skill requirements with Watch's stable Codex CLI 0.166.0+ minimum, concise rule setup, explicit/implicit invocation, hook roles and precise background continuation guidance.
- Organized Watch around its complete activation-to-cleanup workflow, with targeted links to separate lifecycle, trigger-authoring, operations and implementation references.

#### Project setup

- Use the thread name in the recommended Codex terminal title and provide comment-free workspace templates for project settings and Git command rules.
- Allow workspace and user defaults for private Codex task scratch ahead of the platform default, with a copyable command for consistent UTC names and guidance on cleanup.
- Ask Codex to track and report Git worktrees and clones it creates, including outside private scratch, and clean up temporary checkouts within the approved scope.
- In the recommended user-level instructions, use blocking questions in Plan mode and reserve async questions for optional input in Default mode.
- Recommended high reasoning in both modes across user/project setup and documentation examples, preserving existing explicit choices and noting model support and latency/token costs.
- Added permissions and command approval mode to the recommended Codex status line, placing usage allowances before token totals while retaining run state and task progress.
- Made the read-only Toolkit setup audits discoverable in both project-setup guide introductions, including the combined Python and language-agnostic audit.

#### Computer administration

- Added proportionate helper verification guidance for effective settings, consistent deployment, trustworthy status and incomplete outcomes.

- Added Git branch housekeeping to spring-clean planning, with per-run upstream/remote scope choices and individual review of unused local work.

- Added canonical workspace configuration, independent recurring maintenance with separate verified-setup/cleanup provenance, and a read-only portable checker; expanded the local spring-clean action and grouped owned sources under automation/.

- Added `.idea/` exclusions, recommended project-scoped Git add/fetch allowances with explicit acceptance, conditional KDE configuration guidance and an optional Bash workspace shortcut.
- Added graphical Linux authentication guidance for approved commands, with exact trusted executables, polkit dialog discovery and platform-aware terminal fallbacks.
- Expanded the workspace path-inventory template to cover core directories and conditional source/integration locations, grouping ordinary documents under their directories and giving distinct ownership, activation or sync/backup boundaries explicit entries.
- Renamed and rewrote the computer workspace recipe around `~/Agents` setup, with explicit assumptions/scope, portable source conventions and Ubuntu/macOS parity; removed incidental machine-task examples and notes-application assumptions.
- Separated the opt-in maintainer extension from the base templates and clarified prerequisite, Toolkit maintenance and approval-controlled Watch/sound setup.
- Made evidence retention depend on concrete active/recovery needs and review checkpoints, with completion review, separately approved cleanup and explicit backup decisions.
- Ordered completed installation procedures before planned/OLD material and established early agent/workspace/documentation bootstrap with a verified temporary-to-canonical handoff.

### Fixed

#### Perform actions

- Block unsafe action selection and catalogue writes when applicable configuration is invalid, while preserving built-in help and exact valid siblings where precedence is known.
- Refuse stale inherited Perform fields after an invalid base override, and stop rendering when the effective action changes after inspection.
- Report action-file metadata and parser depth failures as catalogue diagnostics, and keep exact selectors visible for valid siblings of blocked action names.

#### Python package

- Accept filesystem-derived exclusion names in the directory manifest API, including POSIX byte escapes from an ASCII locale.
- Clean up directory manifest staging on SIGINT and SIGTERM and sync the directory when publication took effect before interruption.
- Refuse multiply linked SQLite source WAL indexes before capture.

#### Loupe reviews

- Continue Claude and Codex reviews when a validation check is blocked and explain any remaining coverage limits.
- Preserve partial reviewer findings, structured diagnostics, and exit status so incomplete reviews can be assessed alongside completed sibling reviews.
- Read reviewer results with a small artifact summary and bounded evidence pages, keeping large reviews accessible.
- Retry truncated summaries in smaller pages and retain artifacts when needed pages stay unavailable.
- Mark clipped diagnostic text with exact omitted-character counts.
- Keep Loupe quiet in chat while external reviewers run.
- Drain reviewer output through process-group timeouts and report the last observed command activity within a bounded diagnostic budget.
- Keep older diagnostics that fit when a newer record exceeds the remaining diagnostic budget.
- Keep Claude's original review separate from background follow-ups and preserve details when the original review stops early.
- Preserve reviewer results after an artifact write failure and keep large stderr streams from exhausting batch memory.
- Drain ready output before classifying a deadline and clean up surviving reviewer groups after completion, interruption, or a wait failure.
- Route eligible approval requests from Loupe's background Codex reviewers through Auto-review.
- Silence Codex Ding in Loupe's background Codex reviewers when the installed attention helper supports the opt-out.

#### Background watches

- Make Watch's SQLite recovery tests acquire the database lock before releasing the trigger, preventing load-dependent CI failures.
- Removed a timing race from Watch's runtime-cleanup verification by waiting for worker exit.
- Added structured readiness actions that distinguish hook approval, disabled/missing hooks, chat activation and the genuine-prompt handshake, with bounded existing-daemon inspection and an explicit unknown fallback.
- Made desktop alerts explain triggers, delivery outcomes and how to open the chat in readable sentences, using condition summaries and preserving known delivery results through internal failures.
- Clarified user-owned hook review and prompt submission, documented close-and-resume recovery after plugin updates, and made Watch's readiness diagnostic identify the exact chat to resume.
- Distinguished custom event names from built-in deadline/error reasons and preserved existing sentence punctuation before closing quotes and brackets.

#### Codex notifications

- Allowed four seconds per audio player so normal cold-start playback can finish within the existing eight-second total budget, while continuing to stop fallback after uncertain timeouts.
- Prevented duplicate sounds after audio-player timeouts by stopping fallback when playback is uncertain, and requested a short PulseAudio buffer to avoid normal drain delays exceeding the playback deadline.
- Retained completion alerts when state-directory resolution fails, including relative paths after the working directory is deleted, and skipped state lookups and retries for muted notifications.
- Preserved whitespace in configured state-directory environment paths and rejected non-regular state databases without falling back to stale records or blocking on FIFOs.
- Rejected unrepresentable installation paths consistently for generated completion and lifecycle-hook configuration.
- Suppressed completion sounds for threads without a stored record and delegated agents, while preserving built-in `/review`, approval, and question sounds; unfamiliar metadata and failed lookups retain completion alerts.
- Generated valid TOML configuration for supplementary Unicode installation paths and rejected paths that TOML cannot represent, with parser-backed regression tests.
- Restored playback fallback after known fatal `ffplay` diagnostics even when the player exits zero, while keeping notifications quiet.

#### Test isolation

- Keep synthetic pytest-isolation leftovers and Loupe fallback test artifacts inside pytest-owned directories.
- Nested Git-hook pytest runs now preserve the outer run's scratch.
- Forkserver retention, Watch readiness, and release checksum tests now work with long pytest and temporary directory paths.
- Isolated temporary Git repositories from inherited commit-hook state by default, with exact environment restoration and a suite-wide compatibility opt-out, so `git commit -a` hooks cannot make isolated tests share the caller's index.
- Made CLI directory/symlink rejection tests independent of the caller's repository and migrated release-validator tests to the shared Git environment isolation policy.

### Removed

#### Loupe reviews

- Remove `jq` from Loupe's runtime prerequisites.

### Added

#### Computer workspaces

- Added the interactive Plan-mode `setup-computer-workspace` Perform action for recipe-led administration-workspace setup and reviewed migration, with bundled guides and templates.

#### Background watches

- Added the `la-watch` plugin for independent OS-managed deadlines, custom probes and event streams, compact same-chat trigger messages, and native desktop notifications. Invoke it with `$la-watch:watch`.
- Added trusted-hook cancellation and stale-event filtering, reusable saved conditions, and automatically expiring private state without boot/login automation.
- Integrated Watch setup and reuse guidance into plugin documentation and workspace templates.
- Hardened Watch prompt-hook readiness, atomic event expiry and lifecycle transitions, cancellation receipts, independent delivery paths and stream EOF/clock handling; bounded maintenance work, reduced cancellation polling and retained rolling stream diagnostics.
- Preserved notification ownership across repeated rearms and clearing, retained failed service-removal ownership for retries, acknowledged completed workers after concurrent cleanup, and corrected Unicode protocol/notification handling and interruption cleanup.
- Made cancellation survive database contention through independent markers, added supervised macOS condition jobs, and guarded command process groups against orphaning and PID reuse.
- Added repeat-safe per-chat activation and separate deactivation, recovery from temporary database contention without delivery retries, and indexed cleanup ownership with shared hook budgets.
- Corrected nested JSON handling, subscriber-exit detection with noisy descendants, launchd domain inheritance, cross-platform test isolation, and notification cleanup after marker-only cancellation.
- Added atomic state migrations and selectable guardian wakeups, centralized confirmed-stop cleanup, and retained fatal-alert ownership while protecting failed starts and replaced notification leases.

#### Codex notifications

- Added opt-in local diagnostic logging to distinguish duplicate event delivery from audio-player fallback, with live activation for installed handlers and no conversation-text logging.
- Added a standalone, standard-library-only completion-sound helper with stable per-chat musical pitches, Linux/macOS player detection, adjustable amplitude, previews, diagnostics, and generated user-level configuration.
- Documented installation from an existing Codex-managed marketplace checkout or a separate clone, playback requirements, troubleshooting, updates, and removal without requiring a marketplace plugin or Python package installation.

#### Computer administration

- Required installation documents to remain actionable, extensively bullet-led recipes, keeping dated outcomes and completion narratives in reference/history records; aligned starter instructions, navigation and installation templates.

- Extended the workspace recipe and templates with a helper inventory, optional script/launcher/service directories, explicit deployment and activation rules, and isolated validation guidance for machine-specific automation.
- Added a reusable computer-administration workspace recipe and starter templates for independent private machine repositories, explicit change approvals, verified operational records, and integration with existing installation notes.
- Linked the workspace workflow from the setup documentation and included matching offline references with the existing mirror checks.
- Documented how verified local workspace improvements become reviewed upstream recipe/template updates, with source checkout provenance and explicit edit/publication boundaries.

#### Repository setup

- Documented session-storage measurement, native CLI deletion and desktop bulk deletion of archived chats, and cleanup of empty directories without relying on an internal database schema.
- Expanded Codex setup guidance with standalone and npm installation, optional NVM/Node setup for plugin dependencies, shell completion, terminal preferences, opt-in apps and memories, memory inspection/reset, model selection, and storage limits.
- Added the interactive Plan-mode `setup-new-repo` Perform action, documented at the recipe's opening and across the setup guides, and backed by the complete setup recipe and a bundled, equivalence-tested set of guides and templates.
- Added an empty-directory setup recipe with project intake, an ignored checkpoint journal, early Codex activation, verbatim permanent instructions, and final deferred-work/cleanup reporting.
- Added release-diff examples and a complete reusable manual GitHub release template, linked from the setup recipe and Python guide.

### Changed

#### Computer administration

- Reworked Agents setup into a modular Markdown knowledgebase with explicit installation-document selection, tracked absolute external links, dated private evidence bundles, portable shared-document links, private Git publication and ongoing maintenance.
- Split starter templates into focused source-relative guides, included repository spring-clean setup when Toolkit is available, and made maintainer feedback collection explicit opt-in.
- Granted scoped template reuse without notice/license-file retention while preserving source provenance and unrelated MIT terms.


#### Codex notifications

- Renamed the PulseAudio application to "Codex ding" so notification playback is easier to identify in audio controls.
- Consolidated platform selection, player arguments, and diagnostic policies into shared backend definitions.
- Shared configuration command construction and question-tool matching, and separated populated state fixtures from unrelated sound-helper tests.
- Required an explicit setup choice between the default 85% and full 100% ding amplitude when Codex runs the steps, applying the choice consistently to completion, approval, and question sounds.
- Extended the standalone sound helper with generated lifecycle hooks for approval requests and structured questions, preserving per-chat pitch and independent playback for each event; documented hook trust, coverage limits, and Linux output routing.

#### Plugin publication

- Recorded Hashgraph acceptance and verified separate Loupe/Perform installations, refreshed Community Plugins review gates, and explained expired historical workflow notifications.
- Updated submission status and pending review gates for Hashgraph and Community Plugins, and clarified coordinated release reconciliation to preserve newer source features.

#### Repository setup

- Made optional machine-level ding setup explicit in the new-repository recipe, with full/completion-only/skip choices, explicit amplitude selection, preservation of working installations, and bundled attention-sound guidance.
- Kept plugin/project guides concise and human-readable, with repository bootstrap, handoffs, and automation confined to the Codex recipe; retained editor/hook hygiene, trust/cache configuration, and package-validation references.
- Clarified Zensical's fixed build-cache location, the required ignore/editor exclusions, and the eventual migration to a dedicated cache directory in the setup guides and bundled references.
- Made immediate pytest-extra/xdist configuration and report-only runtime branch coverage part of the complete Python setup, and synchronized Perform's offline audit references.

#### Codex instructions

- Updated the recommended global instructions to require explicit answers before dependent work and reject unanswered, dismissed, timed-out, or automatically resolved questions as consent.

#### Plugin discovery

- Recorded the verified `v0.5.5` Loupe and Perform directory archives and advanced both official-submission dossiers to the ZIPs prepared for the unified OpenAI portal.
- Updated the independent Codex Plugin Marketplace listings to Loupe `0.2.5` and Perform `0.4.5`, and documented the verified immutable-tag resubmission procedure for future listing updates.
- Recorded Loupe `0.2.5` as approved, published, and discoverable in the official OpenAI plugin directory, including its portal identity and reviewed non-blocking third-party-platform metadata warning.
- Recorded that Perform `0.4.5` passed automated package checks but was not approved for the official OpenAI public directory under its current focus on connected experiences and specialized capabilities.
- Recorded Community Plugins review feedback for Loupe and Perform and prepared a coordinated source-release checklist for after both contributions are accepted.
- Submitted Perform's Community Plugins review response with source visibility, fail-closed invalid-configuration behavior, documented boundaries, and offline integration coverage; source backport awaits acceptance.
- Restored explicit `$la-review:loupe` starter prompts in Loupe's package metadata.
- Restored explicit `$toolkit:perform` starter prompts in Perform's package metadata and kept the directory's text prompts in the submission dossiers.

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
