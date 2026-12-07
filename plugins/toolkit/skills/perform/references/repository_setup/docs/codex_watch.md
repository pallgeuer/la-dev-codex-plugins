# Codex Watch

Use `$toolkit:watch` to arrange an independent background wait and return automatically to the same Codex chat after a deadline, custom condition, or system event. Codex can end its turn while the OS-managed watcher runs without model tokens. The trigger message contains a watcher ID, short topic, trigger, and optional summary; the chat keeps its intended next steps in its own history.

## Setup

Install the [Toolkit plugin](installation.md), restart Codex, and review/trust its bundled hooks through `/hooks`. Ask Codex to activate the intended chat, then submit a new ordinary prompt after trust so the hooks can establish readiness. Hook review/trust and that ordinary prompt are user actions. Codex runs the helper commands. Activation is safe to repeat and preserves any live watch and current readiness. Unenrolled chats perform no Watch-state writes during hooks. Perform remains explicitly invoked; Watch also supports normal implicit skill selection.

After a plugin update, `/hooks` sometimes does not offer review/trust for updated hooks in the current chat. The most reliable recovery is to close and resume that chat with `codex resume UUID`, using its actual UUID, then complete the startup hook review/trust prompt. Send a new ordinary prompt afterward. The error `plugin contents changed; hook approval required` comes from Codex before Watch runs. See [updated-hook recovery](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/plugins/toolkit/skills/watch/references/workflow.md#review-updated-hooks) for the agent/user handoff.

For regular use, set up the [optional Watch allow rule](installation.md#optional-auto-allow-the-watch-helper) to avoid repeated command approvals. Hook trust remains separate. After observed or user-reported manual approval, or on your explicit request, Codex can inspect existing rules and propose replacing an obsolete helper rule or adding one if absent. It edits only after acceptance, avoids duplicates and does not repeat declined offers in that chat. Watch does not monitor approvals or edit rules itself.

Watch requires stable Codex CLI 0.166.0+, Python 3.6+ with only its standard library, trusted Toolkit hooks, and an existing systemd user manager on Ubuntu 18.04+ or launchd on macOS 14+. Automatic chat wake requires the existing Codex daemon. It does not need the repository's Python package. Windows and WSL are unsupported. See the [CLI compatibility policy](compatibility.md#codex-cli-compatibility) for the version boundary.

Ask Codex explicitly:

```text
$toolkit:watch Wait until the deployment finishes, with a maximum wait of four hours, then investigate the result and continue our approved work.
```

Or let Codex select Watch implicitly:

```text
Wait in the background until the deployment finishes, with a maximum wait of four hours. End your turn while waiting, then return to this chat to investigate the result and continue our approved work.
```

For a non-mutating installation check, ask it to run the installed skill's `scripts/watch.py doctor`. Do not start a timer merely to check discovery. The helper returns `readiness.next_action` to distinguish activation, a new ordinary prompt, actual hook approval needs, disabled/missing hooks and chat restart. False `hook_ready` alone does not mean hooks need trust. If the existing daemon's hook inventory cannot be checked, approval is reported as unknown and the genuine-prompt handshake still applies. See [readiness results](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/plugins/toolkit/skills/watch/references/operations.md#readiness-results).

## Use and reuse

The helper takes the chat UUID from `CODEX_THREAD_ID`. Codex executes the installed helper directly by absolute path; these are agent calls, not commands you need to run manually:

```bash
/ABSOLUTE/SKILL/scripts/watch.py activate
/ABSOLUTE/SKILL/scripts/watch.py start --after 4h --label "Deployment monitoring"
/ABSOLUTE/SKILL/scripts/watch.py rearm
/ABSOLUTE/SKILL/scripts/watch.py cancel
/ABSOLUTE/SKILL/scripts/watch.py clear
/ABSOLUTE/SKILL/scripts/watch.py status
```

Only one generation is current per chat. Ordinary new prompts invalidate it automatically before model work; the worker observes cancellation within five seconds, and completed delivery outcomes remain visible. `cancel` keeps the definition and saved Python code, so Codex can `rearm` after handling an unrelated question without rewriting the condition. `clear` cancels and forgets the definition while preserving enrollment. `deactivate` additionally removes enrollment, invalidates late events, and stops future prompt-state writes. Enrollment expires after 30 inactive days, with active watches and pending delivery protected. After expiry, activate again and submit an ordinary prompt. New starts and rearms receive fresh UUIDs; hooks reject obsolete and duplicate event messages, including delayed messages already queued before cancellation.

Choose `--after 4h` for a fresh relative wait on every rearm, or `--at 2026-12-06T09:00:00+01:00` for a fixed deadline. Rearm retains that form unless overridden and rejects expired absolute times. Deadlines include sleep; delivery happens after wake without waking the machine.

For custom logic, use periodic probes or long-lived newline-delimited JSON event streams. Self-contained Python files are snapshotted for reuse; explicit argv supports other languages and external dependencies. Read the [trigger-authoring reference](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/plugins/toolkit/skills/watch/references/conditions.md#choose-a-condition), including its [system-event guidance](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/plugins/toolkit/skills/watch/references/conditions.md#watch-system-events), only when needed. A broken condition triggers a monitoring-error event immediately rather than retrying silently. The watcher does not launch, own, or stop the underlying job.

For more detail, use the relevant [workflow section](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/plugins/toolkit/skills/watch/references/workflow.md), [diagnostics and maintenance](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/plugins/toolkit/skills/watch/references/operations.md), or [implementation section](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/plugins/toolkit/skills/watch/references/internals.md). These references separate routine use from trigger code, delivery diagnosis, and mechanisms such as hooks, supervision and storage.

## Lifecycle and delivery

For an unenrolled chat, both hooks return after checking for its activation marker, before opening SQLite, with no Watch-state writes or output for ordinary prompts. They still start Python and parse the hook input. In enrolled chats, `SessionStart` runs bounded cleanup and reconciliation on startup/resume, reporting interrupted executions such as watchers lost at reboot; compaction skips that maintenance. It does not cancel live watches or establish readiness. `UserPromptSubmit` establishes readiness, invalidates watches on ordinary new prompts, and admits only current, unconsumed Watch events. Hook commands and internal workers retain isolated Python startup; ordinary helper calls use its executable shebang.

Ubuntu watchers are transient systemd user services; macOS watchers are one-shot launchd jobs outside login-start directories. They survive Codex/terminal closure. macOS condition attempts use additional supervised one-shot jobs; command guardians retain process-group ownership, use selectable child-exit signals, and clean up descendants when a controller dies. They do not restart after failure, logout, reboot, or manager shutdown, and install no boot/login automation. The next helper use reports interrupted executions without automatically restarting them or queueing old work. Explicit rearm remains available while the saved definition is retained.

Temporary database contention is retried in the background while independent markers continue to enforce cancellation and replacement. Observed triggers and submission outcomes are journaled locally; delivery proceeds when the database recovers. Permanent storage errors independently attempt a bounded local failure record and a current-generation native alert. Failure alerts retain ownership when journaling is available; otherwise the fallback requests transient presentation (desktop settings still apply). Neither reboot nor maintenance replays delivery.

Each trigger makes one queue-submission attempt, with no retry that could duplicate an uncertain submission. The receipt distinguishes queue acceptance from wake warnings and failed/uncertain submission. Open the chat manually if wake is unavailable. Delivery acceptance is not evidence that the chat processed the message or completed further work.

Native notifications use a topic-first title, a readable explanation of the trigger, delivery status and a labelled `Open chat: codex resume UUID` command. Custom-condition summaries explain what happened; supplied spelling is preserved. Successful delivery says "Codex was asked to resume working." If the chat message was queued but wake is unconfirmed, open the chat to check whether Codex resumed working. Delivery failures, uncertainty and internal Watch errors give a clear prompt to check the chat; known delivery outcomes remain visible even after an internal error. Linux requests resident, non-expiring Freedesktop notifications through `gdbus`; macOS uses `osascript`, with persistence controlled by notification settings. Notifications are best available and never change settings or install dependencies. Failure to notify does not prevent queue delivery. Keep Toolkit's hooks enabled while using Watch and cancel/clear watches before removing the plugin.

Independent per-chat markers are written before SQLite access, so a failed database update cannot revalidate old work. If the marker itself cannot be written while Watch state may exist, the prompt is blocked with a clear error.

Private state lives under `${CODEX_HOME:-~/.codex}/toolkit/watchers/`, outside version caches and temporary directories. It retains one reusable definition per chat for 30 inactive days and one latest completed receipt for 30 days after completion. Event admission independently enforces receipt expiry. Execution payloads are removed on completion; subsequent helper use reaps registered state and registrations across chats with bounded indexed maintenance and reclaims database space. `gc` performs a full sweep; `doctor` does not run cleanup. `gc` exposes the same automatic cleanup; chats do not need to acknowledge or remember cleanup. Explicit, atomic state migrations preserve compatible running snapshots. Owned paths are indexed before creation, and atomic writes use one bounded pending file per destination. No transcripts, credentials, or full shell environment are saved.

Watch operates within the approved task and normal launch permissions. Its independently managed worker and conditions run as the OS user; their launch is not a way to bypass Codex permissions. An automatic return grants no new approval.

## Verification

Behavioral tests use isolated fake queue and notification executables, covering cancellation/replacement, deadlines, custom conditions, delivery outcomes, stale events, private state and retention. The dependency-free supported-platform smoke checks exercise runtime behavior on the repository's Linux/macOS matrix. Native service-manager lifecycle tests are opt-in:

```bash
TOOLKIT_WATCH_NATIVE_TESTS=1 uvx --python 3.8 --from pytest==8.3.5 --with pytest-xdist==3.6.1 pytest -n 0 tests/plugins/toolkit/skills/watch/
```

Real idle wake, hook trust/admission, and desktop presentation require a controlled in-session acceptance check. Mocked CLI success is not proof of those behaviors. Follow [Testing](../TESTING.md) for all repository checks.

### New-chat acceptance

Use the normally installed updated Toolkit. Finish any startup hook review first. Do not disable hooks while a watch is active.

1. In a fresh chat, send: `$toolkit:watch Run doctor only. Report readiness.next_action and readiness.hooks.state. Do not activate or start a watch.` With enabled/trusted hooks, expect `activate` and `trusted`, even though `hook_ready` is false. No trust request should be invented. An unavailable inventory must be reported as unknown.
2. Send: `Activate Watch for this chat and follow its next action. Do not start a timer yet.` Expect `send-prompt`, asking for one ordinary prompt rather than hook approval.
3. Send: `Start a 30-second deadline watch labelled Watch readiness test. End your turn while waiting. When its current trigger arrives, report that it passed and preserve the desktop notification for me.` Expect a quick start, an idle wait, a desktop alert and automatic continuation with the current trigger.
4. After seeing the notification and automatic result, send: `Clear this chat's Watch test definition and notification.`
5. With no active watch, in a separate fresh chat temporarily disable one Toolkit hook through `/hooks`. Repeat the doctor-only prompt. Expect `enable-hooks`, not a request for another ordinary prompt. Re-enable the hook afterward and check again.
6. After a real plugin update, if approval is required, doctor should request `review-hooks`. Complete the review yourself. If `/hooks` offers no review, close/resume that chat and complete startup review. Repeat activation if needed, submit an ordinary prompt, then repeat the short timer test. If startup review already approved the update, `trusted` is the correct result.

Hook trust, desktop visibility and idle continuation are user-observed outcomes. A successfully submitted queue message alone does not prove all three.
