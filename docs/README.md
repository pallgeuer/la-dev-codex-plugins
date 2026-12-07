# Documentation for Loupe, Perform, and development tools

## Getting started

- [Computer workspace recipe](computer_workspace_recipe.md) establishes or migrates a private `~/Agents` knowledgebase for later administration on Ubuntu and macOS. Its [templates](templates/computer_workspace.md) define record ownership, navigation, installation-document integration, evidence retention and source/deployment conventions. It covers approved prerequisites, optional private publication and Codex integrations, without carrying out machine-administration tasks. With Toolkit installed and enabled, invoke `$toolkit:perform setup-computer-workspace` in Plan mode to plan setup or migration, then request implementation in Default mode; without Toolkit, follow the recipe directly. The separate [maintainer extension](computer_workspace_maintainer.md) is explicit opt-in.
- [New repository setup recipe](new_repo_recipe.md) contains machine-followable instructions for Codex to turn an empty or essentially empty directory and a project brief into an initial configured repository. With Toolkit installed and enabled, invoke `$toolkit:perform setup-new-repo` in Plan mode to follow it.
- [Marketplace plugin installation](installation.md) covers marketplace refs, plugin installation and verification, Loupe permissions, and updates.
- [Plugin FAQ](faq.md) answers common questions about choosing, installing, configuring, and trusting Loupe and Perform.
- [Plugin compatibility and stability](compatibility.md) defines public plugin interfaces, independent versioning, and breaking-change documentation.
- [Privacy policy](../PRIVACY.md), [terms of use](../TERMS.md), and [security policy](../SECURITY.md) document the plugins' local execution, data handling, user responsibilities, and private vulnerability-reporting process.
- [Codex attention sounds](codex_notifications.md) covers optional completion, approval, and question sounds with stable per-chat pitches, audio previews, and Linux/macOS setup.
- [Codex Watch](codex_watch.md) covers independent background waits, reusable custom conditions/event streams, automatic same-chat continuation, trusted-hook cancellation, native notifications and automatic cleanup.
- [Recommended Codex setup](recommended_setup.md) collects optional user-level instructions and configuration that complement the plugins.
- [Recommended Git setup](git_setup.md) covers core defaults, Delta, safe native word diffs, editors and an optional toolbox, independently of Codex or an administration workspace.
- [Language-agnostic project setup](project_setup_agnostic.md) covers project documents, editor settings, Git hooks, and CI.
- [Python project setup](project_setup_python.md) covers uv, packaging, pytest, Ruff, pydocformatter, ty, CI, and PyPI releases.
- [PyCharm setup](pycharm_setup.md) covers Toolbox installation on Ubuntu/macOS, Git staging, editor defaults, plugins and project configuration.
- [AI-supported repository development](ai_supported_development.md) describes the development loop to use after repository setup.

## Plugin guides

- [Loupe code review](loupe.md) explains review scopes, reviewer roles, effort configuration, output, failure handling, and its place in the development workflow.
- [Codex Perform reusable actions](codex_perform.md) covers reusable action discovery and overrides, inheritance, catalogues, the in-chat skill, and the standalone launcher.
- [Test-performance audit action](actions/audit_test_performance.md) documents the bundled evidence-based test-suite performance audit.

## Reusable development tools

- [Markdown table formatting](markdown_tables.md) documents the `la-dev-markdown-tables` library, command, and pre-commit hooks.
- [Pytest working-directory isolation](pytest_isolation.md) documents the explicitly loaded `la_dev_codex_plugins.pytest_isolation.plugin` module.
- [Release checksum manifests](release_checksums.md) documents the `la-dev-release-checksums` library and command.
- [Python/GitHub release template](templates/release_python_github.md) contains a complete reusable `RELEASE.md` runbook for manual GitHub releases.

## Repository development

- [Testing](../TESTING.md) lists focused and complete validation commands.
- [Releasing](../RELEASE.md) defines release preparation, validation, and publication.
- [Published discovery channels](submissions/published_channels.md) records the cross-channel status, completed publication steps, and update procedure for future plugin releases.
- [Loupe public submission dossier](submissions/loupe.md) and [Perform public submission dossier](submissions/perform.md) retain plugin-specific artifacts, listing fields, review tests, validation evidence, and submitted contribution text.
