# Documentation for Loupe, Perform, and development tools

## Guides

- [Recommended Codex setup](guides/recommended_setup.md) covers optional user-level instructions and configuration.
- [Recommended Git setup](guides/git_setup.md) covers core defaults, Delta, native word diffs, editors, and an optional toolbox.
- [Codex attention sounds](guides/codex_notifications.md) covers optional completion, approval, and question sounds on Linux and macOS.

### Repository setup and development

- [New repository setup recipe](guides/repository_setup/new_repo_recipe.md) guides Codex through setting up a repository from a directory and project brief. Start in Plan mode with `$toolkit:perform setup-new-repo` or give Codex the recipe directly.
- [Language-agnostic project setup](guides/repository_setup/project_setup_agnostic.md) covers project documents, editor settings, Git hooks, and CI.
- [Python project setup](guides/repository_setup/project_setup_python.md) covers uv, packaging, testing, code quality tools, CI, and PyPI releases.
- [PyCharm setup](guides/repository_setup/pycharm_setup.md) covers Toolbox installation, Git staging, editor defaults, plugins, and project configuration.
- [AI-supported repository development](guides/repository_setup/ai_supported_development.md) describes the development loop after setup.
- [Python and GitHub release template](guides/repository_setup/release_python_github.md) provides a reusable `RELEASE.md` for manual GitHub releases.

### Computer workspace

- [Computer workspace overview](guides/computer_workspace/computer_workspace_overview.md) introduces the workspace, its records, and how to use it.
- [Computer workspace recipe](guides/computer_workspace/computer_workspace_recipe.md) establishes or migrates a private administration knowledgebase on Ubuntu or macOS. Start in Plan mode with `$toolkit:perform setup-computer-workspace` or give Codex the recipe directly.
- [Workspace templates](guides/computer_workspace/templates/README.md) cover navigation, records, configuration, helper sources, and recurring maintenance.
- [Maintainer extension](guides/computer_workspace/computer_workspace_maintainer.md) sets up opt-in upstream feedback and adoption.

## Marketplace plugins

- [Marketplace plugin installation](plugins/installation.md) covers selection, installation, verification, permissions, updates, and removal.
- [Plugin FAQ](plugins/faq.md) covers choosing, configuring, and trusting the plugins.
- [Plugin compatibility and stability](plugins/compatibility.md) defines public interfaces, versioning, and compatibility.
- [Privacy policy](../PRIVACY.md), [terms of use](../TERMS.md), and [security policy](../SECURITY.md) cover data handling, user responsibilities, and vulnerability reporting.

### Publication and submissions

- [Published discovery channels](plugins/submissions/published_channels.md) records channel status and update procedures.
- [Loupe dossier](plugins/submissions/loupe.md) and [Perform dossier](plugins/submissions/perform.md) retain listing fields, release artifacts, review tests, and submitted contribution text.
- [Community submission follow-up](plugins/submissions/community_acceptance_followup.md) tracks the source release and the authorized submission updates that follow it.

## Skills and actions

- [Loupe code review](skills/loupe.md) explains review scopes, reviewers, effort settings, and output.
- [Codex Perform](skills/codex_perform.md) covers reusable actions, overrides, catalogues, and the standalone launcher.
- [Codex Watch](skills/codex_watch.md) covers background waits, conditions, and same-chat continuation.
- [Test-performance audit action](actions/audit_test_performance.md) documents the bundled test-suite performance audit.

## Python package

- [Markdown table formatting](python_package/markdown_tables.md) documents the formatter, library, and pre-commit hooks.
- [Pytest working-directory isolation](python_package/pytest_isolation.md) documents the optional pytest integration.
- [Directory checksum manifests](python_package/directory_checksums.md) documents baseline creation and comparison for directory trees.
- [SQLite snapshots](python_package/sqlite_snapshot.md) documents standalone snapshots of live database files.
- [Bash completion for argparse](python_package/argparse_completion.md) documents the Python script-rendering API.
- [Release checksum manifests](python_package/release_checksums.md) documents the checksum library and command.

## Developing this repository

- [Testing](../TESTING.md) lists focused and complete validation commands.
- [Releasing](../RELEASE.md) defines release preparation, validation, and publication.
