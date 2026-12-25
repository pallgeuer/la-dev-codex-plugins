# Language-Agnostic Development Codex Plugins

This repository is a Codex plugin marketplace, version 0.5.5.

Use the marketplace plugins to get a second, independently verified perspective on a code change, to turn recurring development work into reusable Codex actions, or to wait independently and return to a chat automatically. Install Loupe, Perform, or Watch according to the work you want to do.

## Plugin catalog

| Plugin                  | Problem it solves                                                                                                                                | Start with         | Status                         | Guide                                                          |
|-------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------|--------------------|--------------------------------|----------------------------------------------------------------|
| **Loupe** (`la-review`) | Runs independent code reviews, verifies their candidate findings, and consolidates the evidence instead of merely concatenating reviewer output. | `$la-review:loupe` | Team-ready (pre-1.0 interface) | [Loupe code review](docs/skills/loupe.md)                      |
| **Perform** (`toolkit`) | Runs reusable development actions selected from built-in and custom catalogs.                                                                    | `$toolkit:perform` | Team-ready (pre-1.0 interface) | [Codex Perform reusable actions](docs/skills/codex_perform.md) |
| **Watch** (`la-watch`)  | Waits independently for deadlines, conditions, or events and requests automatic continuation in the same chat.                                   | `$la-watch:watch`  | Team-ready (pre-1.0 interface) | [Codex Watch](docs/skills/codex_watch.md)                      |

The plugins are maintained for team-wide adoption. Their current `0.x` versions mean that commands and configuration remain pre-1.0 interfaces; incompatible changes are identified and versioned according to the repository's semantic-versioning policy.

See the [plugin FAQ](docs/plugins/faq.md) for common adoption questions and [plugin compatibility and stability](docs/plugins/compatibility.md) for the public interface and release guarantees.

The plugins run locally with the user's permissions. They do not provide a hosted service, developer authentication flow, telemetry collector, or external data store. Review the repository [privacy policy](PRIVACY.md), [terms of use](TERMS.md), and [security policy](SECURITY.md). Use [GitHub Issues](https://github.com/pallgeuer/la-dev-codex-plugins/issues) for support and non-security bugs.

## Find a tool by task

| Task                                                                 | Tool                                                                          | Delivery                                 | Start with                                                           |
|----------------------------------------------------------------------|-------------------------------------------------------------------------------|------------------------------------------|----------------------------------------------------------------------|
| Review a code change from several independent perspectives           | [Loupe](docs/skills/loupe.md)                                                 | `la-review` marketplace plugin           | `$la-review:loupe`                                                   |
| Run or define reusable development actions                           | [Perform](docs/skills/codex_perform.md)                                       | `toolkit` marketplace plugin             | `$toolkit:perform`                                                   |
| Measure a test suite and produce an evidence-based performance audit | [Test-performance audit](docs/actions/audit_test_performance.md)              | Action bundled with the `toolkit` plugin | `$toolkit:perform audit-test-performance`                            |
| Format or check Markdown tables                                      | [Markdown table formatting](docs/python_package/markdown_tables.md)           | Python distribution                      | `la-dev-markdown-tables --check`                                     |
| Isolate pytest working directories                                   | [Pytest working-directory isolation](docs/python_package/pytest_isolation.md) | Optional Python integration              | `pytest -p la_dev_codex_plugins.pytest_isolation.plugin`             |
| Verify a directory tree against a saved manifest                     | [Directory checksum manifests](docs/python_package/directory_checksums.md)    | Python distribution                      | `la-dev-directory-checksums verify source baseline.jsonl.gz`         |
| Create a coherent SQLite snapshot                                    | [SQLite snapshots](docs/python_package/sqlite_snapshot.md)                    | Python distribution                      | `la-dev-sqlite-snapshot source.db snapshot.db`                       |
| Generate Bash completion for a command                               | [Bash completion for argparse](docs/python_package/argparse_completion.md)    | Python distribution                      | `argparse_completion.render_bash(parser, command=...)`               |
| Generate and verify release checksum manifests                       | [Release checksum manifests](docs/python_package/release_checksums.md)        | Python distribution                      | `la-dev-release-checksums --output dist/SHA256SUMS dist/package.whl` |
| Wait for long-running work and check back into the same chat         | [Watch](docs/skills/codex_watch.md)                                           | `la-watch` marketplace plugin            | `$la-watch:watch`                                                    |

The marketplace plugins and the Python distribution are installed separately. Installing one plugin does not require any of the other plugins or the Python package.

## Install and verify marketplace plugins

Loupe and Perform require stable Codex CLI `0.137.0` or newer; Watch requires `0.166.0` or newer. Prerelease Codex builds are supported only on a best-effort basis; see [Plugin compatibility and stability](docs/plugins/compatibility.md#codex-cli-compatibility) for the complete policy.

Add the marketplace from `main` once:

```bash
codex plugin marketplace add pallgeuer/la-dev-codex-plugins --ref main
```

Install **Loupe Code Review** when you want independent review with verified findings:

```bash
codex plugin add la-review@la-dev-codex-plugins
```

Install the **Perform Action Toolkit** when you want reusable development actions:

```bash
codex plugin add toolkit@la-dev-codex-plugins
```

Install **Codex Watch** when you want independent waits with automatic same-chat continuation.

```bash
codex plugin add la-watch@la-dev-codex-plugins
```

Verify that every plugin you selected reports `installed, enabled`:

```bash
codex plugin list --marketplace la-dev-codex-plugins
```

Restart Codex. To smoke-test Loupe without launching external reviewers, type `$la-review:loupe` and confirm that autocomplete recognizes it, but do not submit it. To smoke-test Perform, submit `$toolkit:perform` with no arguments. It should list the effective actions without executing one. For Watch, review and trust its hooks through `/hooks`, then ask `$la-watch:watch` to run `doctor` without arming a timer.

See [Marketplace plugin installation](docs/plugins/installation.md) for per-skill requirements, stable release pinning, focused troubleshooting, optional Loupe/Watch allow rules, updates, and removal.

## Plugins in 30 seconds

### Loupe

Loupe runs the available Claude and Codex reviewers in parallel, independently verifies their candidate findings, and consolidates the results into one structured review. Default review of current uncommitted changes:

```text
$la-review:loupe
```

The representative result contains a diff summary, each reviewer's completion status, numbered findings with evidence and recommendations, duplicate relationships, and verification outcomes. Rejected or unresolved candidates remain visible as unsure rather than silently becoming accepted findings.

After the review, the preferred workflow is to tell Codex manually in Plan mode which numbered findings to address and which fix options to use. Toolkit's [`loupe-fixes`](docs/skills/codex_perform.md#plan-fixes-after-loupe) is optional automation for that fix-planning step.

**Tip:** Typing `$lou` and then accepting the Codex autocomplete suggestion is usually enough to insert the full `$la-review:loupe` invocation without typing it out manually.

Specify another scope in ordinary text:

```text
$la-review:loupe unstaged changes
$la-review:loupe unstaged and untracked changes
$la-review:loupe last commit
$la-review:loupe feature/example branch
$la-review:loupe PR #123
```

Reasoning effort can also be overridden in ordinary text:

```text
$la-review:loupe last commit; high Claude effort, medium Codex effort
```

See [Loupe code review](docs/skills/loupe.md) for requirements, scopes, reviewer roles, effort configuration, diff capture, output, timeouts, partial failures, artifacts, and recommended development use.

### Perform

List the configured actions without executing one:

```text
$toolkit:perform
```

Run a known action:

```text
$toolkit:perform find-todos
$toolkit:perform find-todos in tools/
```

The representative result previews the selected action and scope, then reports the repository's TODO inventory by location or explicitly reports that no matching TODOs were found. The wording depends on the selected action and repository rather than forming a fixed output contract.

The same Toolkit actions are available through the dependency-free `codex-perform` launcher:

```bash
codex-perform list
codex-perform find-todos
```

Install the launcher in a Python 3.6+ virtual environment:

```bash
python3 -m venv /PATH/TO/VENV
source /PATH/TO/VENV/bin/activate
python -m pip install la-dev-codex-plugins
```

Alternatively, activate it directly from a source checkout, e.g. to run install-free with any system Python 3.6+ interpreter:

```bash
source /PATH/TO/la-dev-codex-plugins/activate.sh
```

See [Codex Perform](docs/skills/codex_perform.md) for action discovery and overrides, inheritance, catalogue safety, installation and activation, all CLI forms, output modes, variables, qualifications, and launcher/plugin compatibility.

The bundled `audit-test-performance[agnostic]` action measures a repository's test suite and creates or updates one evidence-based audit document without changing implementation or tests. See [Test-performance audit action](docs/actions/audit_test_performance.md).

### Watch

Use `$la-watch:watch` to wait for deadlines, custom conditions, or event streams without keeping a model turn active. Trusted Watch hooks handle cancellation and obsolete events. Saved definitions can be rearmed. See [Codex Watch](docs/skills/codex_watch.md) for setup and lifecycle behavior.

## Recommended further setup

For Git configuration and optional terminal/desktop tools, see [Recommended Git setup](docs/guides/git_setup.md): core defaults, Delta for ordinary diffs, a safe native `git word-diff` alias, editors and a workflow cheatsheet. This guide works independently of Codex, the plugins and an administration workspace.

For an optional development IDE, see [PyCharm setup](docs/guides/repository_setup/pycharm_setup.md): Toolbox installation on Ubuntu/macOS, Git staging, editor preferences, plugins and project configuration.

For an introduction to administering a computer with a private knowledgebase, see the [Computer workspace overview](docs/guides/computer_workspace/computer_workspace_overview.md).

To establish a persistent `~/Agents` knowledgebase for later computer administration, follow the [Computer workspace recipe](docs/guides/computer_workspace/computer_workspace_recipe.md). It creates or migrates an independent private repository using [workspace templates](docs/guides/computer_workspace/templates/README.md), with current references, dated history, active tasks, installation-document integration and evidence/source lifecycle conventions. Ubuntu 18.04+ and macOS 14+ are first-class targets. With Toolkit installed and enabled, invoke `$toolkit:perform setup-computer-workspace` in a Plan-mode chat with high or xhigh reasoning, then switch to Default mode and request implementation of the agreed setup or migration plan. Without Toolkit, follow the recipe directly. Toolkit supplies the general `loupe-fixes` action and enables workspace-local task, reboot/login, documentation-maintenance and wrap-up actions when available; the recipe asks before installing missing tools or configuring recommended Watch/sound integrations. Actual machine-administration tasks are separately requested. The [maintainer extension](docs/guides/computer_workspace/computer_workspace_maintainer.md) is a separate explicit opt-in.

For optional per-chat completion, approval, and question sounds, see [Codex attention sounds](docs/guides/codex_notifications.md). The standalone Python helper works independently of the plugins and Python package, with native-player detection for Linux and macOS.

See [Recommended Codex setup](docs/guides/recommended_setup.md) for optional user-level instructions, baseline sandbox and reasoning settings, network access, Python cache roots, model selection, and TUI configuration. For a new empty or essentially empty repository, follow the [New repository setup recipe](docs/guides/repository_setup/new_repo_recipe.md). With Toolkit installed and enabled, start it in a Plan-mode chat with `$toolkit:perform setup-new-repo`. For an existing repository, follow [Language-agnostic project setup](docs/guides/repository_setup/project_setup_agnostic.md) and, when applicable, [Python project setup](docs/guides/repository_setup/project_setup_python.md) directly. To have Codex check an existing project against those guides, run `$toolkit:perform audit-project-setup[agnostic]` or `$toolkit:perform audit-project-setup[python]`.

Normally, launch Codex with `codex`. The setup guide also explains model and reasoning-effort configuration; command-line overrides can be combined when needed, for example:

```bash
codex --model gpt-5.6 -c model_reasoning_effort=high -c plan_mode_reasoning_effort=high
```

## Reusable development tools

The Python distribution also installs reusable development tools that are independent of the marketplace plugins:

- [Markdown table formatting](docs/python_package/markdown_tables.md) documents the `la-dev-markdown-tables` checker, formatter, library, and pre-commit hooks.
- [Pytest working-directory isolation](docs/python_package/pytest_isolation.md) documents the explicitly loaded `la_dev_codex_plugins.pytest_isolation.plugin` module, including private per-test fixtures, the opt-in session-shared guard, and eager or pytest-retained boundary lifecycles.
- [Directory checksum manifests](docs/python_package/directory_checksums.md) documents portable creation, live verification, and offline comparison.
- [SQLite snapshots](docs/python_package/sqlite_snapshot.md) explains how to create and verify a standalone copy of a live database.
- [Bash completion for argparse](docs/python_package/argparse_completion.md) describes generating a completion script from a Python parser.
- [Release checksum manifests](docs/python_package/release_checksums.md) documents the deterministic, failure-safe `la-dev-release-checksums` library and command.

The [documentation index](docs/README.md) collects these guides with the marketplace plugin and repository-development documentation.

The base installation remains standard-library-only and has no mandatory dependencies:

```bash
python -m pip install la-dev-codex-plugins
```

Install `la-dev-codex-plugins[pytest]` to obtain the optional pytest dependency, or `[dev]` for the same development integration. The package deliberately has no `pytest11` entry point: downstream suites must explicitly load `la_dev_codex_plugins.pytest_isolation.plugin` as documented. Installing these Python tools does not install the Codex marketplace or its plugins.

## Operating-system support

The officially supported host operating systems are:

- Ubuntu 18.04 or newer, with the shipped runtime code supporting the system Python 3.6+ included with Ubuntu 18.04+
- macOS 14 or newer, with Python 3.6 or newer installed separately; current macOS releases do not include a system `python3`

The repository runs dependency-free runtime smoke checks on Ubuntu 18.04 with Python 3.6, on the oldest non-deprecated GitHub-hosted macOS Intel runner with Python 3.8, and on the current `macos-latest` Arm64 runner with the newest stable Python 3.x. The full development suite runs on current Ubuntu with Python 3.12 tools. Type checks model Python 3.8 on Linux, and CI retains the full functional suite on Python 3.8. GitHub retires older macOS runner images over time, so exact macOS 14 execution continues only while GitHub offers it as a non-deprecated hosted image; after that point, the support floor relies on static portability assessment and the portable standard-library runtime constraints rather than continuous execution on macOS 14. Shipped plugin scripts, the source launcher, and the base installation require only Python 3.6+ and the Python standard library. The explicitly loaded pytest-isolation plugin additionally requires caller-supplied pytest 7.0.1 or newer. Loupe additionally requires Bash, Git, and at least one supported external reviewer executable (`codex` or `claude`); it reports unavailable reviewer tools rather than attempting to install them.

Only the Ubuntu and macOS hosts listed above are officially supported. Compatibility with other POSIX Linux distributions is intended but is not part of the official support guarantee. Native Windows and WSL are not supported, tested, or maintained, and the runtime intentionally relies on POSIX process, filesystem, signal, and shell behavior.

## Development

Use these guides as the entry points for repository development:

- [New repository setup recipe](docs/guides/repository_setup/new_repo_recipe.md) provides Codex instructions for a new repository. With Toolkit installed and enabled, invoke `$toolkit:perform setup-new-repo` in Plan mode to follow it. [Language-agnostic project setup](docs/guides/repository_setup/project_setup_agnostic.md) and [Python project setup](docs/guides/repository_setup/project_setup_python.md) are reference guides for project files and tooling.
- [AI-supported repository development](docs/guides/repository_setup/ai_supported_development.md) explains how to turn recurring decisions into tools, tests, specifications, and repeatable workflows.
- [Testing](TESTING.md) lists focused checks and the complete validation suite.
- [Loupe code review](docs/skills/loupe.md) documents the final multi-reviewer check recommended before every non-trivial commit.
- [Codex Perform](docs/skills/codex_perform.md) documents reusable development actions available in chat and through the standalone launcher.
- [Markdown table formatting](docs/python_package/markdown_tables.md), [pytest working-directory isolation](docs/python_package/pytest_isolation.md), and [release checksum manifests](docs/python_package/release_checksums.md) document the reusable development tools maintained in this repository.
- [Releasing](RELEASE.md) covers release preparation, validation, and publication.
- [Changelog](CHANGELOG.md) records released outcomes and current unreleased work.

The [documentation index](docs/README.md) provides the complete grouped list.

Shipped plugin scripts and package source support Python 3.6+. The base runtime uses only the Python standard library; only the explicitly loaded pytest-isolation plugin may import its declared optional pytest dependency.

## License

This project is licensed under the [MIT License](LICENSE).
