# Repository instructions

This repository is a Codex plugin marketplace.

## Package layout

- Marketplace file: `.agents/plugins/marketplace.json`
- Plugin roots: `plugins/<plugin-name>/`
- Plugin manifests: `plugins/<plugin-name>/.codex-plugin/plugin.json`
- Skill roots: `plugins/<plugin-name>/skills/<skill-name>/`
- Skill scripts: `plugins/<plugin-name>/skills/<skill-name>/scripts/`
- Skill tests: `tests/plugins/<plugin-name>/skills/<skill-name>/`
- Codex Perform tests: `tests/codex_perform/`
- Shared behavioral contracts: `tests/contracts/`
- Supported-platform smoke tests: `tests/platform/`
- Python distribution tests: `tests/python_distribution/`
- Repository contracts: `tests/repo/`
- Repository script tests: `tests/scripts/`

Tests must not be placed inside `plugins/<plugin-name>/` unless a test fixture is intentionally part of the runtime plugin payload.
Do not write or generate test assertions that lock in exact wording or wording components of `actions.json` entries.
Do not lock incidental text into test assertions. If tests fail only because wording changed, determine whether the wording is a public contract and ask when unclear; do not blindly revert the wording.

## Commands

- Use the fixed-version `uvx` commands documented in `TESTING.md`; do not introduce a project lock or development environment without an explicit decision to change this policy.
- Run the complete non-mutating check with `uvx --python 3.12 --from pre-commit==4.7.0 pre-commit run --all-files --hook-stage manual`.

## Tests

- Write tests as module-level pytest functions using plain `assert`, fixtures, `pytest.raises`, and `@pytest.mark.parametrize` where appropriate.
- Copyable workspace fixture suites use `unittest` when users are expected to run them with only the standard library.
- Pytest uses pytest-xdist multiprocessing by default; pass `-n 0` for serial debugging or focused runs where worker startup is slower.

## Branches and publication

- Use the permanent `develop` branch for development. Start from the current `origin/develop`. Land small, isolated changes directly on `develop` with approval. Use topic branches and pull requests into `develop` for larger changes or parallel work. Review and test the exact changes before integrating them.
- When creating a temporary worktree that will outlast the current run, record its absolute path, branch or base commit, and retirement trigger in the task record or PR. Arrange cleanup in the same run for temporary test worktrees.
- When closing a task or merging a topic, run `git worktree list --porcelain` and check its worktrees for active use, staged and unstaged changes, untracked and ignored files, and commits or artifacts still needed. Use `git worktree remove` for approved disposable worktrees. Record the reason and next review checkpoint for retained worktrees. Treat forced removal and local or remote branch deletion as separate approvals. Verify ancestry into the intended published branch before retiring a merged topic branch and guard remote deletion against a changed tip.
- Publish to `main` through a release pull request as described in [RELEASE.md](RELEASE.md). Marketplace installations that track `main` receive the merged bundle, so group changes into tested releases. An urgent fix requires an explicitly approved PR to `main` and a follow-up that integrates the fix into `develop`.
- Keep each release PR up to date with `main` and require its GitHub Actions checks to pass before using a merge commit. Obtain approval for the exact PR and head revision before merging. Treat permission to commit, push a development branch, or open a PR as separate from approval to publish to `main`.

## Release versioning

Do not change repository or plugin versions during ordinary development; update them only when the user explicitly requests a version bump or release. The rules below govern those explicit versioning and release tasks; they do not authorize automatic development-time bumps.

The repository and every plugin have independent semantic versions. The repository version is declared in `setup.cfg` and `src/la_dev_codex_plugins/__init__.py` and displayed in the opening sentence of `README.md`; all three values must match. Each plugin version is declared in its own `plugins/<plugin-name>/.codex-plugin/plugin.json` manifest and does not need to match the repository or any other plugin.

Marketplace release refs should be annotated Git tags named `vX.Y.Z`, where `X.Y.Z` is the repository version, and listed at https://github.com/pallgeuer/la-dev-codex-plugins/tags.

For every release, classify repository-only changes independently from plugin changes. Bump each changed existing plugin according to the repository's release classifications and leave unchanged plugin versions untouched. A backward-compatible, narrowly scoped capability addition is an `enhancement` and receives a patch bump; reserve a `feature` minor bump for a substantial public capability or workflow expansion. A new plugin identity starts at `0.1.0` and is not incremented for its first release. A renamed plugin is a removed identity plus a new identity rather than a continuation of the old plugin version.

Bump the repository exactly once using the highest effective bump required by repository-only changes, structural marketplace changes, and changed plugins. Adding a plugin requires at least a repository minor bump. Removing or renaming a plugin is a breaking repository change. A plugin patch contributes a repository patch, and a plugin minor contributes a repository minor. A plugin major contributes a repository major when the repository is at or above `1.0.0`, but contributes a repository minor while the repository remains below `1.0.0`. As with every component in initial development, a breaking repository change below `1.0.0` advances the repository minor; moving the repository to `1.0.0` is reserved for an explicit declaration that its public interface is stable.

## Python runtime requirements for plugin scripts

Python scripts shipped inside any plugin must support Python 3.6+ and must run with only the Python standard library. Assume the runtime can be any system Python from Ubuntu 18.04 onward (Python 3.6+). Do not use syntax, standard-library APIs, or typing features that require Python 3.7+.

Do not add non-standard Python runtime dependencies for shipped plugin scripts.

Test-only dependencies are allowed only through the fixed-version `uvx` commands documented in `TESTING.md`.

## Python distribution runtime requirements

Runtime code shipped in the `la-dev-codex-plugins` Python distribution must support Python 3.6+ and use only the Python standard library. The base distribution has no mandatory dependencies.

The sole permitted third-party runtime import is `pytest` in `src/la_dev_codex_plugins/pytest_isolation/plugin.py`. This is an optional integration boundary: `src/la_dev_codex_plugins/pytest_isolation/__init__.py` must not import the plugin eagerly, and no other distribution runtime code or plugin script may import it, directly or indirectly.

Ubuntu 18.04 or newer and macOS 14 or newer are officially supported. Compatibility with other POSIX Linux distributions is intended but is not part of the official support guarantee. Native Windows and WSL are not supported, tested, or maintained.

Keep the wheel and sdist manifests minimal. The wheel must not contain plugin payloads, tests, repository helpers, or source-only activation files. The sdist may additionally contain only `tests/python_distribution/smoke_*.py` plus the files required to build and describe the distribution.

## Required checks after editing plugin scripts

After changing any file under `plugins/*/skills/*/scripts/`, run:

```bash
uvx --python 3.12 --from pre-commit==4.7.0 pre-commit run --all-files
```

As part of the pre-commit hooks, Vermin checks minimum Python-version compatibility. After changing behavior, run applicable functional tests in addition to formatting, linting, type checking, and compatibility checks.

Refer to `TESTING.md` for more details on linting, formatting, type checking, unit testing, and version compatibility check commands. [Recommended pre-commit check](TESTING.md#recommended-pre-commit-check) also lists example commands to check JSON files.

## Code style

- NEVER manually wrap code/comments/in-code documentation during code writing and edits; allow the formatters to later enforce line length.
- Use ASCII-only project source; represent required non-ASCII values with escapes. Markdown files may use literal non-ASCII when required, but should still make obvious near-equivalent ASCII replacements where suitable (e.g. do keep the literal middle-dot separators in the final Loupe review).
- Use sentence case for Markdown headings and table headers; capitalize only the first word, the first word after a colon, and proper nouns.
- Do not import functions directly into the local namespace; import the containing module and call functions through it (for example, `from X import Y` followed by `Y.func()`, or `import X.Y` followed by `X.Y.func()`, or `import X.Y as Z` followed by `Z.func()`). Classes, exceptions, types, and constants may be imported directly. Direct function imports are allowed in `__init__.py` files (or other clearly sole-purpose public API files) solely to re-export functions as part of the package's public API.
- Write concise, meaningful docstrings. Module docstrings should identify what the file/package is, not say that it "provides support" or "implements" something. Attribute documentation must explain the role, semantics, units, source, or downstream use of the attribute; never restate the identifier with filler like "The foo value" or "The FOO enum member."

## Workflows

- For independent waits within approved work, use [Watch](docs/skills/codex_watch.md) rather than rebuilding waiting/notification machinery. Supply a concrete deadline and topic, reuse saved conditions with `rearm`, and keep intended next steps in chat history. Trusted hooks cancel on ordinary prompts and filter obsolete events; an automatic return grants no new approval.
- Interview me for relevant details when making plans, unless the details are quite clear already from the provided information.
- When changing function signatures or class attributes, update all affected docstrings in the same change.
- Update `CHANGELOG.md` under `Unreleased` when significant user-facing or development-workflow outcomes change, using `Added`/`Changed`/`Fixed`/`Removed` headings, short general level-four category headings, outcome bullets beneath those category headings, and horizontal rules between top-level changelog sections.

- After significant work and task completion, review temporary evidence for a concrete active dependency, relevant rollback option or unique recovery need, with an explicit review checkpoint. Preserve durable conclusions; a baseline label alone does not justify indefinite retention. Offer exact disposable paths with their purpose, why removal is useful and what useful information remains, then await explicit deletion approval. Update links/manifests and remove empty evidence bundles without creating replacement archives; retention and independent backup are separate decisions.
- When changing workspace setup guidance/templates, update bundled source-relative mirrors and their exact payload checks together.
