# Loupe: Independently verified code review

Loupe runs several independent external reviewers against one Git review scope, then uses the active Codex session to verify their candidate findings and combine them into one structured review. It is designed as the final judgment-oriented check after deterministic formatters, linters, type checks, and tests have passed.

Loupe is a team-ready skill in the `la-review` marketplace plugin. Its command and configuration remain pre-1.0 interfaces. Loupe does not modify project files, stage changes, commit, or install dependencies during a review. See the [plugin FAQ](../plugins/faq.md) for common comparisons and adoption questions and the [compatibility policy](../plugins/compatibility.md) for interface guarantees.

## How Loupe works

1. **Independent candidate generation:** Every available reviewer receives the same requested review scope in a role-specific prompt and inspects the repository independently. Loupe can launch one Claude reviewer and three Codex reviewers in parallel.
2. **Evidence-based verification:** After the external reviews finish, the active Codex session checks every candidate against the captured verification diff and current source, running focused local validation when useful.
3. **Consolidation without silent promotion:** The final review identifies duplicates and normally retains unsupported, rejected, or unresolved claims as `Unsure`. It does not simply concatenate reviewer responses or silently promote every allegation to a finding.

The consolidated result includes a diff summary, each eligible reviewer's status and elapsed time, continuously numbered findings with evidence and recommendations, duplicate relationships, and failure details.

## Data and trust boundary

An explicit Loupe invocation requests an ordinary review from the existing Git checkout by all available reviewers. The Codex reviewer processes use the installed Codex CLI and OpenAI services. The Claude reviewer uses the installed Claude CLI and Anthropic services. Invoke Loupe when you are authorized to disclose the review material to every available provider and specify any restrictions that apply to the run.

The explicit input passed to each reviewer is the textual review scope, such as `uncommitted changes` or `HEAD~2..HEAD`. Each reviewer starts at the repository's Git root and may inspect the working tree, full files, Git metadata and history, and output from local validation commands. The reviewer processes are not technically restricted to the captured diff or to files changed within it. Depending on the child CLI's controls, other host-readable files may also be technically accessible. Loupe does not redact secrets or establish a file allowlist.

The reviewer subprocesses inherit their launch environment and use normal user-level authentication and configuration state under locations such as `~/.codex/` and `~/.claude/`. Loupe does not add environment-variable values to reviewer prompts, but the review-only prompt is a behavioral instruction rather than a confidentiality boundary. Repository files, command output, or other context that a reviewer reads can enter that provider's model context. Provider-side storage and retention follow the applicable account, CLI, and service policies rather than a Loupe-specific policy.

Private repositories and requests for specific diffs, commits, or paths use the ordinary workflow by default. When your request or repository instructions restrict reviewer access to an approved export, Loupe verifies filesystem isolation for the entire run before sending material. Identify the approved export when requesting an isolated review.

Ordinary Claude reviews use the launch environment's normal authentication, typically the native login. For an isolated review, choose and verify Claude's authentication source before sending material. Provide a setup token through a private secret source in Claude's launch environment only. Keep `--bare` off because it skips `CLAUDE_CODE_OAUTH_TOKEN`. Alternatively, use a dedicated native login with a writable `CLAUDE_CONFIG_DIR` and keep the default profile outside the isolated environment. Claude locks the profile and can atomically replace its credential file during refresh. A read-only single-file bind blocks saving the refresh, and a writable single-file bind can still block replacement or stay attached to an old inode. For text-only review, pair the isolation with an empty tool list and strict empty MCP configuration. [Claude authentication](https://code.claude.com/docs/en/authentication#generate-a-long-lived-token), [CLI reference](https://code.claude.com/docs/en/cli-reference)

The outer Codex session requests escalated sandbox permission to launch the reviewer CLIs with their normal user-level state. See the [optional Loupe allow rule](../plugins/installation.md#optional-auto-allow-the-loupe-review-script) for that launcher approval.

Each child Codex reviewer starts in `workspace-write` with `on-request` approvals routed to Auto-review. Auto-review can approve or deny eligible requests, subject to managed requirements and command rules. These settings apply to the child invocation. Claude uses its own automatic permission mode and inherited permissions. The reviewer prompt describes the review scope, and each provider's permission controls govern file and tool access.

Loupe sets `CODEX_DING_SILENT=1` on its background Codex reviewers. Update any independently installed [Codex attention helper](../guides/codex_notifications.md#silence-a-headless-invocation) to enable the quieter behavior. The surrounding chat retains its own notification settings.

After observed or user-reported manual approval of the runner, or on your explicit request, Loupe can inspect existing rules and propose replacing an obsolete helper rule or adding one if absent. It edits only after acceptance, avoids duplicates and does not repeat declined offers in that chat. Requesting escalation alone does not establish that manual approval occurred. The reviewer script does not monitor approvals or manage rules automatically.

Loupe itself does not provide a hosted service, developer authentication flow, telemetry collector, or external data store. Its subagents and tools operate under the user's active Codex session, local provider configuration, and granted permissions. See the shared [privacy policy](../../PRIVACY.md), [terms of use](../../TERMS.md), and [security policy](../../SECURITY.md); use [GitHub Issues](https://github.com/pallgeuer/la-dev-codex-plugins/issues) for support.

## Install and run in 30 seconds

Loupe requires stable Codex CLI 0.137.0+, Python 3.6+ with the standard library, Bash, Git, and at least one authenticated supported reviewer executable. `claude` enables Claude Code Review. `codex` enables Codex Review, Codex Correctness, and Codex Design. Install and authenticate both reviewer CLIs when you want provider diversity. See the [Codex CLI compatibility policy](../plugins/compatibility.md#codex-cli-compatibility) for later stable releases and prerelease builds.

Add the marketplace and install only the independent **Loupe Code Review** (`la-review`) plugin:

```bash
codex plugin marketplace add pallgeuer/la-dev-codex-plugins --ref main
codex plugin add la-review@la-dev-codex-plugins
```

Confirm that `la-review` reports `installed, enabled`:

```bash
codex plugin list --marketplace la-dev-codex-plugins
```

Restart Codex, type `$la-review:loupe`, and confirm that autocomplete recognizes the skill. Do not submit that invocation merely as an installation check because it launches external reviewers. To perform the first review, open Codex in a Git repository with an uncommitted change and run:

```text
$la-review:loupe
```

An unavailable provider is skipped rather than installed automatically. If neither provider is available, Loupe cannot perform a review. The [marketplace plugin installation guide](../plugins/installation.md) covers stable release pinning, updates, removal, and detailed installation verification.

## End-to-end example

This illustrative example is intentionally stable documentation, not a captured benchmark result. Assume a configuration contract that treats a missing or malformed retry count as `3`, requires an explicitly supplied count to contain decimal digits only and represent a positive integer, and defines no maximum.

### Code change

The change adds parsing but omits the positive-value validation:

```diff
 DEFAULT_RETRY_COUNT = 3

+def parse_retry_count(raw):
+    if raw is None:
+        return DEFAULT_RETRY_COUNT
+    try:
+        return int(raw)
+    except ValueError:
+        return DEFAULT_RETRY_COUNT
```

### Independent candidates

| Reviewer           | Candidate                                                                                             |
|--------------------|-------------------------------------------------------------------------------------------------------|
| Claude Code Review | Zero and negative values are returned even though configured retry counts must be positive.           |
| Codex Review       | Catching `ValueError` can mask an unrelated programming error in the parser.                          |
| Codex Correctness  | Negative retry counts bypass the documented positive-value requirement.                               |
| Codex Correctness  | Values with surrounding whitespace are accepted even though supplied values must contain digits only. |
| Codex Design       | The parser should impose an upper bound to prevent unreasonable retry counts.                         |

### Verification

| Candidate                | Decision  | Evidence                                                                                                                    |
|--------------------------|-----------|-----------------------------------------------------------------------------------------------------------------------------|
| Non-positive values      | Confirmed | `parse_retry_count("-1")` returns `-1`, contradicting the stated positive-value contract.                                   |
| Broad exception handling | Rejected  | The `try` block contains only `int(raw)`, whose `ValueError` is exactly the malformed-input case that should fall back.     |
| Negative values          | Duplicate | It identifies the same missing lower-bound validation and impact as the first candidate.                                    |
| Surrounding whitespace   | Confirmed | `parse_retry_count(" 2 ")` returns `2` instead of treating the noncanonical value as malformed.                             |
| Missing upper bound      | Unsure    | No maximum is part of the stated contract, so adopting one requires a product decision rather than a code-review assertion. |

### Consolidated result

The shortened representative result keeps every candidate while distinguishing evidence quality. Reviewer timings and the diff summary are omitted here for brevity:

```text
**Claude Code Review:** Succeeded

1. [Medium] Reject zero and negative retry counts. The parser returns non-positive integers despite the positive-value contract.

**Codex Review:** Succeeded

2. [Unsure] The ValueError handler does not mask an unrelated error. Verification showed that the guarded conversion raises ValueError for the intended malformed-input case.

**Codex Correctness:** Succeeded

3. [Medium] Duplicate of #1. Negative retry counts bypass the required lower bound.

4. [Low] Reject retry counts with surrounding whitespace. The parser accepts a value that violates the digits-only input contract.

**Codex Design:** Succeeded

5. [Unsure] An upper retry-count limit needs a product decision because the current contract defines no maximum.
```

`Unsure` preserves the audit trail for both disproved allegations and unresolved product questions; it does not mean that Loupe recommends implementing them. Exact findings, severity judgments, timings, and wording depend on the reviewed change, available reviewers, model behavior, and verification evidence.

## Choose a review scope

With no qualification, Loupe reviews all current uncommitted changes:

```text
$la-review:loupe
```

Specify another scope in ordinary text:

```text
$la-review:loupe unstaged and untracked changes
$la-review:loupe last commit
$la-review:loupe last two commits
$la-review:loupe HEAD~2..HEAD
$la-review:loupe feature/example branch
$la-review:loupe PR #123
```

Loupe passes the requested textual scope to every external reviewer. The reviewers resolve and inspect that scope from the repository rather than receiving `review.diff` as their only context.

For the default scope, the active Codex session separately captures a verification snapshot containing staged tracked changes, unstaged tracked changes, and untracked non-ignored files. A file with both staged and unstaged changes can therefore appear in more than one diff segment. Binary changes are represented by compact Git markers rather than binary patch payloads. For a custom scope, the active session selects the corresponding Git diff used for verification. State the scope precisely when distinctions such as staged versus unstaged changes matter.

When requesting reviews of multiple repositories, specify the scope for each repository.

## Reviewer roles

Loupe launches every available reviewer in parallel:

| Reviewer           | Provider | Emphasis                                                                 |
|--------------------|----------|--------------------------------------------------------------------------|
| Claude Code Review | Claude   | Claude Code's code-review workflow                                       |
| Codex Review       | Codex    | General code review                                                      |
| Codex Correctness  | Codex    | Correctness, robustness, edge cases, side effects, and adversarial tests |
| Codex Design       | Codex    | Structure, interfaces, maintainability, duplication, and efficiency      |

The reviewers are instructed to review without changing the repository. Loupe does not replace human review of intent, product trade-offs, security-sensitive decisions, or the final patch. Its consolidated output is evidence to assess, not an instruction to apply every suggestion automatically.

## Cost and latency

One Loupe invocation can launch up to four separately billed or quota-consuming external reviewer sessions: one Claude review and three Codex reviews. It then uses the active Codex session for verification and consolidation. When only one provider CLI is available, fewer reviewers run and provider usage falls, but review diversity and coverage also decrease. Loupe does not provide a monetary estimate because pricing, plans, quotas, model behavior, repository size, and reasoning effort are provider- and account-dependent.

The reviewers run concurrently, so reviewer wall time is usually closer to the slowest reviewer than to the sum of all reviewer durations. Verification and consolidation happen afterward and add their own latency. The parallel reviewer batch has a 30-minute global timeout; focused verification in the active session can extend the total end-to-end time beyond that limit. Higher reasoning efforts generally trade additional time and provider usage for more analysis. A failed or timed-out request may still have consumed provider resources before it stopped.

## Failure and degradation modes

| Situation                                       | Result                                                                                                                                                                 |
|-------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| One provider executable is unavailable          | Reviewers from that provider are skipped; available reviewers still run with reduced coverage.                                                                         |
| Neither `codex` nor `claude` is available       | No reviewer can launch, so Loupe stops and reports the missing capability.                                                                                             |
| A validation command is blocked                 | The reviewer continues with source inspection and any permitted equivalent checks. The final review reports skipped checks and their impact on coverage.               |
| A reviewer fails or returns no usable response  | The reviewer is marked failed. Loupe reports the available diagnostics and exit code, verifies any usable partial candidates, and includes completed sibling results.  |
| One or more reviewers exceed the global timeout | Loupe drains ready output, terminates surviving reviewer groups, and verifies usable findings from incomplete and completed reviews.                                   |
| Reviewers disagree                              | The active session checks each claim independently. Supported claims remain findings; duplicates are linked; rejected or unresolved claims remain visible as `Unsure`. |
| Reviewer results are too large for a tool reply | Loupe can page both the reviewer summary and individual evidence fields, and retry truncated pages at a smaller size.                                                  |
| Reviewer artifact cannot be written             | Loupe tries a new private artifact, then stdout if writing both files fails. It reports the failure and any evidence unavailable through the fallback.                 |
| Verification is blocked                         | Loupe reports the blocker and retains diagnostic artifacts instead of presenting unverified candidates as confirmed findings.                                          |

Loupe keeps two files in a private temporary directory while it works:

- `review.diff` is the captured verification diff used by the active Codex session.
- `reviewers.json` contains the exact structured runner results. Loupe reads it with a small summary and bounded evidence pages. It includes a successful reviewer's final response or an incomplete reviewer's ordered partial messages, with annotations for aborted or unknown-origin Claude text. Diagnostics can include the last observed command activity. They record omitted characters and whole entries, and raw stderr excerpts record omitted bytes beyond the 64 KiB budget per reviewer.

Claude also records its assigned reviewer session under its effective configuration tree so truncated findings can be recovered when necessary. In isolated runs, verify that the runner's login shell and Claude use the same config root, and map that path into the approved private artifacts if the consolidator sees a different path. Read the reported transcript or look for the exact assigned session ID in that profile's projects tree. Codex reviewers are launched as ephemeral sessions. Loupe removes its temporary artifacts after an uncomplicated successful review. It retains both artifacts and reports their directory when a reviewer fails to launch or finish, a needed summary or evidence page remains unavailable, or consolidation is otherwise blocked.

### Claude authentication recovery

Check the reviewer diagnostics for `authentication_failed`, `api_error_status` and terminal details. HTTP 401 confirms an authentication failure. The reason for the failure may still be unknown. Pause dependent retries and recover the credential selected by the launch:

- Native login: use `/login` or `claude auth login` in the environment that launched Claude.
- Setup token: replace the token in the configured secret source and verify that the Claude launch uses it.
- Dedicated profile: sign in with the exact `CLAUDE_CONFIG_DIR` used by the launch and verify that the directory allows atomic credential replacement.

If the source is unclear, check trusted launcher metadata before choosing a recovery step. Completed reviewers' results remain available. Explicitly request the missing review after recovery. [Claude Code authentication](https://code.claude.com/docs/en/authentication)

## Configure reasoning effort

Claude reviewers use `medium` reasoning effort and Codex reviewers use `high` by default. Provider-wide and reviewer-specific configuration uses these stable keys:

| Key                  | Persistent environment variable   |
|----------------------|-----------------------------------|
| `claude`             | `LOUPE_EFFORT_CLAUDE`             |
| `codex`              | `LOUPE_EFFORT_CODEX`              |
| `claude-code-review` | `LOUPE_EFFORT_CLAUDE_CODE_REVIEW` |
| `codex-review`       | `LOUPE_EFFORT_CODEX_REVIEW`       |
| `codex-correctness`  | `LOUPE_EFFORT_CODEX_CORRECTNESS`  |
| `codex-design`       | `LOUPE_EFFORT_CODEX_DESIGN`       |

Export the variables normally, or persist them for Codex-launched commands in `~/.codex/config.toml`:

```toml
[shell_environment_policy]
set = { LOUPE_EFFORT_CLAUDE = "high", LOUPE_EFFORT_CODEX = "medium", LOUPE_EFFORT_CODEX_DESIGN = "xhigh" }
```

For a one-off override, include the desired effort in the invocation:

```text
$la-review:loupe last commit; high Claude effort, medium Codex effort
$la-review:loupe uncommitted changes; xhigh Codex Design effort
```

One-off requests take precedence over persistent environment settings, and reviewer-specific values take precedence over provider-wide values within the same layer. Claude accepts `low`, `medium`, `high`, `xhigh`, and `max`. Codex accepts `minimal`, `low`, `medium`, `high`, `xhigh`, `max`, and `ultra`.

## Use Loupe during development

Run deterministic checks before Loupe so the external reviewers can spend their effort on correctness, design, and other contextual judgment. This repository's [AI-supported development guide](../guides/repository_setup/ai_supported_development.md) recommends Loupe before committing every non-trivial change and describes how review fits into the wider enforcement ladder.

A practical sequence is:

1. Inspect the intended review scope and remove unrelated changes.
2. Run the applicable formatters, linters, type checks, and tests.
3. Invoke Loupe for the exact uncommitted change, commit, range, branch, or pull request.
4. In Plan mode, manually tell Codex which numbered findings to address and how, selecting fix options when alternatives are offered. This is the preferred follow-up: agree on the selected fixes before requesting implementation.
5. Resolve or consciously reject every actionable finding.
6. Perform the final human review, optionally staging accepted diff hunks or files individually.

Toolkit's optional [`loupe-fixes` action](codex_perform.md#plan-fixes-after-loupe) can automate assessment and fix planning when wanted. It does not replace the preferred manual selection workflow or implement fixes itself.
