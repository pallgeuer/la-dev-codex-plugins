# Codex Perform: Reusable development actions

Codex Perform runs reusable actions configured by the Toolkit plugin. The same action catalogue is available through two interfaces:

- `$toolkit:perform` selects, prepares, shows, and executes an action inside the current Codex chat.
- `codex-perform` is a dependency-free standalone launcher installed by the repository's Python distribution or activated directly from a source checkout.

The Python distribution contains only the launcher. It does not install Codex, the marketplace, any plugin, or the Toolkit runtime and action assets. The launcher discovers an installed and enabled `toolkit@la-dev-codex-plugins` plugin and checks its launcher API compatibility. The Python distribution and plugin versions do not need to match when that API version is compatible.

See [Marketplace plugin installation](../plugins/installation.md) to install and verify the required `toolkit` plugin separately. The [plugin FAQ](../plugins/faq.md) answers common adoption and configuration questions, and the [compatibility policy](../plugins/compatibility.md) defines the stability of Perform's documented names and commands.

## Local execution and data handling

Perform itself has no hosted service, developer authentication flow, telemetry collector, or external data store. It selects and renders action definitions, then executes the selected workflow through the user's active Codex session and permissions. An action may read or write files, invoke tools, or access networks only according to its displayed definition and the permissions the user grants. Repository content, prompts, command output, and credentials processed by Codex or another selected tool remain subject to that service's policies.

The optional `codex-perform` companion launches the same displayed action prompt through a separately installed Python command. It does not change the selected action's permissions or add a developer-operated service. See the shared [privacy policy](../../PRIVACY.md), [terms of use](../../TERMS.md), and [security policy](../../SECURITY.md); use [GitHub Issues](https://github.com/pallgeuer/la-dev-codex-plugins/issues) for support.

## Requirements and plugin installation

The Perform skill and standalone launcher require stable Codex CLI 0.137.0+ and Python 3.6+ with the standard library. Git improves repository-root discovery, but Perform falls back to walking for supported version-control markers when Git is unavailable. Individual actions can require tools belonging to the project they operate on. See the [Codex CLI compatibility policy](../plugins/compatibility.md#codex-cli-compatibility) for later stable releases and prerelease builds.

Install only the independent **Perform Action Toolkit** (`toolkit`) plugin:

```bash
codex plugin marketplace add pallgeuer/la-dev-codex-plugins --ref main
codex plugin add toolkit@la-dev-codex-plugins
codex plugin list --marketplace la-dev-codex-plugins
```

Confirm that `toolkit` reports `installed, enabled`, restart Codex, then use the no-argument invocation in the next section as the smoke test. It lists actions without executing one. The in-chat skill needs neither the `la-review` plugin nor the Python distribution. The standalone `codex-perform` interface additionally requires either the installed Python distribution or an activated source checkout, plus an installed and enabled compatible Toolkit plugin.

## 30-second example

Open Codex in a repository and list the actions available from the layered catalog:

```text
$toolkit:perform
```

Then run one action:

```text
$toolkit:perform find-todos
```

Perform previews the selected `find-todos[agnostic]` action and resolved scope before execution. A representative result is an enumerated inventory of unfinished or cleanup-related work with file and line references, or an explicit conclusion that no matching work was found. Exact result wording depends on the repository and selected action.

## Use the Perform skill in Codex

List configured actions:

```text
$toolkit:perform
```

Run a known action by bare name, optionally with an explicit scope:

```text
$toolkit:perform find-todos
$toolkit:perform find-todos in tools/
```

Select an exact language variant:

```text
$toolkit:perform find-todos[agnostic]
```

Use a natural-language request when it clearly identifies an available action:

```text
$toolkit:perform list the todos in tools/
```

Read or query the installed Perform guides:

```text
$toolkit:perform help
$toolkit:perform help How can I define custom repo-specific actions?
```

The in-chat skill accepts strict `ACTION[LANGUAGE]` selectors, bare action names, and compatible natural-language selection. It binds declared prompt variables from explicit invocation text and asks for missing values. Text remaining after selection is used only when it is one short compatible scope or detail qualification; it cannot add another task, change the action's purpose, weaken constraints, or replace a missing variable.

For the complete in-chat workflow, see the [Codex Perform skill guide](../../plugins/toolkit/skills/perform/references/codex_skill.md).

Action definitions determine whether a run is observational or can edit files. After an action changes a non-trivial codebase, run the repository's deterministic checks and use [Loupe](loupe.md#use-loupe-during-development) for the final independent review when appropriate.

## Finalize work

Run this bundled action in Default mode when the current task is ready to close out.

```text
$toolkit:perform finalize-work
```

It checks the original request, agreed plan, decisions, approvals, and follow-up commitments against the actual results. If earlier context is missing, it looks for relevant messages in the current session's transcript. It pauses for substantive gaps, failed or unavailable required checks, or missing context that prevents a reliable audit. Where applicable rules permit, invoking it authorizes a scoped commit and push to the configured upstream and removal of verified task-created disposables. It pauses Git closeout for an unclear scope or a known push blocker and reports any cleanup left pending.

Use the original conversation, or identify the task explicitly and provide enough context to verify it. The standalone action requires an interactive session.

## Plan fixes after Loupe

The preferred follow-up after Loupe is to tell Codex manually in Plan mode which numbered findings to address and how, including which fix option to use when alternatives are offered. For example: "Address findings #1 and #4; use the smaller fix for #4 and leave #7 deferred." Agree on the plan before requesting implementation.

If you want to automate that fix-planning step, `loupe-fixes` is an optional shortcut. Use it in a Plan-mode chat containing the returned findings:

```text
$toolkit:perform loupe-fixes
```

This general bundled action checks findings against current code and plans worthwhile fixes, asking about consequential refactors or uncertain tradeoffs. It does not launch another review or implement fixes. Missing or pending results must be resolved first. It inherits the model, has high/high reasoning metadata, requires interaction and permits no edits. In-chat execution inherits the client's actual model/reasoning settings. As a Plan-only action, it cannot be launched by `codex-perform`.

## Set up a new repository

In an empty or essentially empty project directory, start a Plan-mode chat with high or xhigh reasoning and run:

```text
$toolkit:perform setup-new-repo
```

The action follows the [New repository setup recipe](../guides/repository_setup/new_repo_recipe.md), using any project brief already in the conversation and asking for missing decisions. It preserves small starter contents such as notes, a README, a license, or instructions, and asks before applying the bootstrap workflow to an established project. After agreeing on the plan, switch to Default mode and request implementation in the same chat. This Plan-mode action cannot be launched by `codex-perform`.

The installed skill bundles setup recipes, workspace templates, recommended user instructions, and supporting setup and release guides under `references/repository_setup/`. The files preserve their source-relative paths and match their sources byte for byte. Both setup actions prefer the bundled copies when available. The two `audit-project-setup` variants use the bundled project-setup guides.

The [development guide](../guides/repository_setup/ai_supported_development.md), [Markdown table formatter](../python_package/markdown_tables.md), [pytest isolation](../python_package/pytest_isolation.md), and [release checksums](../python_package/release_checksums.md) are public references.

## Set up a computer workspace

In the intended computer-administration workspace, start a Plan-mode chat with high or xhigh reasoning, provide any existing documentation, and run:

```text
$toolkit:perform setup-computer-workspace
```

The action follows the [Computer workspace recipe](../guides/computer_workspace/computer_workspace_recipe.md) to plan a private `~/Agents` knowledgebase or a reviewed migration of an existing administration workspace. It confirms the actual location, preserves records and decisions, and asks about suitability before applying the workflow to an unrelated repository. The recipe establishes workspace structure and operating conventions; later machine-administration tasks are separately requested. After agreeing on the plan, switch to Default mode and request implementation in the same chat. Like setup-new-repo, this Plan-mode action cannot be launched by codex-perform. Without Toolkit, follow the recipe directly.

## Computer-workspace actions

The computer-workspace recipe generates the following definitions in that workspace's `.codex/toolkit_perform_actions/actions.json` when Toolkit is available. These are local administration workflows, not general bundled actions inherited by every repository.

| Action          | Mode                         | Purpose and boundary                                                                                                                                                                                                                           |
|-----------------|------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `list-tasks`    | Default, read-only           | Report unfinished work across current tasks, installation records, topic follow-ups and explicitly enabled upstream scope. Discover any maintenance policy/checker without assuming one exists; report uncertainty and execute no maintenance. |
| `reboot-checks` | Default, interactive         | Establish reboot/login freshness, preserve startup evidence, perform authorized outstanding verification and record actual results. Keep holds and separate system-change approvals; the action does not request a reboot.                     |
| `spring-clean`  | Plan, read-only, interactive | Plan substantive review of administration records, automation, artifacts, documentation and Git branches under workspace approval boundaries; no cleanup is executed.                                                                          |
| `wrap-up`       | Default, interactive         | Audit completion before scoped documentation, disposable-artifact cleanup and attributable commit/push. Substantive gaps stop closeout before mutation.                                                                                        |

The workspace-local `software-updates` action is interactive, Plan-only, and configured for high/high. It reads the local task and inventory, prepares approval batches, and reports via one consolidated entry in `list-tasks`. It performs no updates.

Invoke these workflows in the existing conversation when they depend on its decisions and approvals, for example `$toolkit:perform wrap-up`. A new standalone session does not automatically recover another chat's context. Each action inherits the model and has empty notes; spring-clean uses xhigh/xhigh metadata while the other workspace actions use high/high, and keeps its displayed prompt's distinct scope. Listing/inspection/rendering do not execute the workflow.

Spring-clean includes local Git branch review under its [permanent task guidance](../guides/computer_workspace/templates/tasks.md). Ask each run before including a configured editable upstream checkout and separately before reviewing merged remote branches in each selected repository. Unused local work requires individual assessment; discarding unmerged commits needs explicit branch-specific approval. Review does not authorize ref changes or make ordinary workspaces maintainers.

Where applicable instructions permit it, invoking `wrap-up` authorizes the scoped closeout described by its prompt: show exact disposable paths/reasons and intended Git contents/destination before acting. Ask for pre-existing/shared/ambiguous material, unclear attribution, unrelated outgoing commits or uncertain destinations. Stricter workspace/destination confirmation requirements still apply; the action grants no system changes, broad cleanup, force-push or automatic merge/rebase. `check-work-complete` remains a separate verification-only action.

Existing workspaces adopt through a reviewed merge, preserving custom definitions and effective precedence. Consolidate the old maintenance file only after checking existing `actions.json` and other JSON sources for conflicts or ordering effects. A small collection conventionally uses one `actions.json`; multiple files and deliberate ordering remain supported. Do not remove deliberate local overrides merely because a bundled definition becomes available.

## Discover and customize actions

Perform discovers direct lowercase `*.json` files from these `toolkit_perform_actions` directories, from lowest to highest precedence:

1. The directory bundled with the installed skill: `/PATH/TO/skills/perform/assets/toolkit_perform_actions/`.
2. The system Codex configuration: `/etc/codex/toolkit_perform_actions/` on Unix.
3. The user Codex configuration: `$CODEX_HOME/toolkit_perform_actions/`, defaulting to `~/.codex/toolkit_perform_actions/` when `CODEX_HOME` is unset or empty.
4. The repository configuration: `<repository-root>/.codex/toolkit_perform_actions/`, enabled only when `<repository-root>/.codex/config.toml` exists.

Files from higher-precedence directories override lower-precedence definitions. Within one directory, filenames are applied in exact UTF-8 byte order, so names such as `10-team.json`, `50-personal.json`, and `90-overrides.json` can make ordering explicit.

An action is a named workflow and may have several language variants. `ACTION[LANGUAGE]` is the canonical selector, and `agnostic` is the language-independent variant. Language-specific variants inherit omitted fields from `agnostic`; later definitions replace or patch the same exact `(action, language)` identity. Inheritance is shallow: supplied objects and lists replace inherited values rather than merging them.

Use repository or user overrides instead of editing bundled action files. Repository discovery uses the single resolved VCS root containing the current working directory; nested action directories are not loaded unless they belong to that root.

The full schema, discovery behavior, precedence, inheritance, variables, overrides, ignores, examples, and troubleshooting are documented in [Perform action files and catalogues](../../plugins/toolkit/skills/perform/references/action_files.md).

## Generate an action catalogue

Generate or update a stable Markdown quick reference for the effective actions:

```text
$toolkit:perform update-action-catalogue
$toolkit:perform update-action-catalogue docs/action_catalogue.md
```

The default output is `<repository-root>/.codex/toolkit_perform_actions/action_catalogue.md`. An explicit relative output is resolved from the repository root, may traverse into parent directories, and is not confined to the repository. Parent-directory symlinks are followed, but a symlink in the final target component is refused. Existing files are replaced only when they contain the generator's ownership marker.

The standalone equivalent is:

```bash
codex-perform catalogue
codex-perform catalogue --output docs/action_catalogue.md
```

## Install in a virtual environment

Create and activate a Python 3.6+ virtual environment, then install the distribution:

```bash
python3 -m venv /PATH/TO/VENV
source /PATH/TO/VENV/bin/activate
python -m pip install la-dev-codex-plugins
codex-perform --version
codex-perform --help
```

The command is available while that environment is active and always uses its interpreter. It re-executes that interpreter with `-I` before importing `la_dev_codex_plugins.codex_perform.cli`, so the caller's current directory, `PYTHONPATH`, and user site-packages cannot replace the installed launcher.

On an older Python installation, use `--only-binary=:all:` when installation should fail instead of attempting a source build:

```bash
python -m pip install --only-binary=:all: la-dev-codex-plugins
```

## Activate from a source checkout

No package installation is required for the source path. In each new Bash session, source the repository activation script:

```bash
# FIND IT:  find "${CODEX_HOME:-$HOME/.codex}" -path "*/la-dev-codex-plugins/activate.sh"
# OFTEN IS: source ~/.codex/.tmp/marketplaces/la-dev-codex-plugins/activate.sh
source /PATH/TO/la-dev-codex-plugins/activate.sh
```

This defines `codex-perform` as a shell function that launches the checkout through isolated Python. Executing `activate.sh` instead of sourcing it is an error.

For this source-only path, `CODEX_PERFORM_PYTHON` selects another Python 3.6+ standard-library interpreter:

```bash
CODEX_PERFORM_PYTHON=/usr/bin/python3 codex-perform list
```

The installed virtual-environment command deliberately ignores `CODEX_PERFORM_PYTHON`. If the source-defined shell function already exists, it takes precedence over an executable from a subsequently activated virtual environment. Start a fresh shell or run `unset -f codex-perform` before using the virtual-environment executable.

## Use the standalone CLI

The launcher accepts an explicit subcommand or treats the first non-command positional argument as an action:

```bash
codex-perform
codex-perform --help
codex-perform --version
codex-perform list
codex-perform catalogue
codex-perform show find-todos
codex-perform show help
codex-perform help
codex-perform help --question 'How do repository action overrides work?'
codex-perform find-todos
codex-perform find-todos --qualification 'Limit the search to tools/'
codex-perform find-todos --ni
codex-perform find-todos --non-interactive --verbose
codex-perform find-todos --json
codex-perform exec-md-goal --var 'MarkdownPlanFile=docs/plans/plan.md'
```

`list` searches the effective catalogue. `show` displays a complete materialized action without launching. `help` selects the immutable Perform documentation action, while `-h` and `--help` display launcher syntax. The standalone launcher accepts strict selectors and bare names but does not perform semantic natural-language selection.

Bind every declared action variable exactly once with repeatable literal `--var 'Name=VALUE'` arguments. `--qualification` adds one compatible scope or detail adjustment. For built-in help, the synonymous `--question` spelling adds a documentation question.

Runs are interactive by default:

- `--non-interactive` or `--ni` launches `codex exec`, shows the action and prompt on stderr, hides successful Codex progress, and leaves the final response on stdout.
- `--non-interactive --verbose` restores live progress.
- `--json` launches noninteractive Codex JSONL output while keeping launcher context on stderr.
- `--dry-run` builds and displays the complete invocation without executing Codex.

Plan-mode actions must run through `$toolkit:perform` in an existing Plan-mode chat. Goal actions use a normal bootstrap prompt that asks Codex to create a goal whose objective is the exact rendered action prompt.

Use `--plugin-root /PATH/TO/la-dev-codex-plugins/plugins/toolkit` during marketplace development to select a checkout explicitly. By default the launcher asks the selected Codex executable for the installed Toolkit plugin, validates its cache path and manifest, and imports only its versioned launcher-facing API.

For every option, output mode, exit code, process-supervision behavior, and launcher API detail, see the [Standalone Perform CLI and launcher API guide](../../plugins/toolkit/skills/perform/references/standalone_cli.md).
