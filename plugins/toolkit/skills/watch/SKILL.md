---
name: watch
description: Run an independent background wait for a deadline, custom condition, or system event, then queue a trigger message to this chat and request automatic continuation. Codex can end its turn while waiting; watches can be inspected, cancelled, or reused.
---

# Watch

Use Watch to wait without keeping a Codex turn running. Execute the bundled `scripts/watch.py` directly by absolute path; it starts an independent OS-managed worker, confirms readiness, and returns so you can end your turn. When its deadline is reached or its condition/event fires, the worker makes one attempt to queue a compact message identifying the watch and trigger to this chat, requests automatic continuation, and attempts a desktop notification. A broken condition triggers a monitoring-error message. Keep intended next steps in the chat history, not in the trigger message.

```bash
/ABSOLUTE/SKILL/scripts/watch.py activate
/ABSOLUTE/SKILL/scripts/watch.py start --after 4h --label "Build monitoring"
/ABSOLUTE/SKILL/scripts/watch.py rearm
/ABSOLUTE/SKILL/scripts/watch.py cancel
/ABSOLUTE/SKILL/scripts/watch.py clear
/ABSOLUTE/SKILL/scripts/watch.py status
```

- Choose a readable `--label` topic; supplied spelling is preserved. Use an exact deadline within the authorized task: `--after 4h` or `--at 2026-12-06T09:00:00+01:00`. Rearm preserves the form: relative waits restart; absolute times remain fixed and expired ones require an override.
- Run `activate` once per chat (safe to repeat); if `needs_prompt` is true, end the turn and ask for a new ordinary prompt before arming. Never manufacture a prompt or invoke the hook manually. `deactivate` cancels, forgets reusable code, and stops prompt-state writes; `clear` keeps enrollment. Idle enrollment expires after 30 days.
- One watch per chat. Ordinary new prompts invalidate it immediately; monitoring checks cancellation at intervals of up to five seconds. `cancel` keeps its definition/code; `rearm` reuses them with a fresh ID; `clear` forgets them. Saved definitions expire after 30 inactive days; completed receipts expire after 30 days.
- Add `--probe-python FILE` or `--stream-python FILE` for custom conditions with a short, user-facing summary of what happened; read [the condition interface](references/conditions.md) only when needed. Explicit argv alternatives support other languages and external dependencies.
- Worker and condition commands run as OS user services, independently of Codex's sandbox. Use the normal permission mechanism for this launch; the watcher grants no new task authorization. Cancellation stops monitoring, never the underlying job.
- If a launch needed manual approval or its allow rule is known to be missing/outdated, offer the [exact-path rule](https://github.com/pallgeuer/la-dev-codex-plugins/blob/main/docs/installation.md#optional-auto-allow-the-watch-helper). Do not edit the active Codex home's `rules/default.rules` unless the user accepts. Execute the helper directly to match that rule.
- Toolkit's hooks must be reviewed/trusted through `/hooks` and the prompt hook must have run in this chat. If arming fails, follow its diagnostic; `doctor` checks prerequisites without sending a message. Do not bypass hook trust or install/reconfigure services to resolve a failure.

The helper takes the exact chat UUID from `CODEX_THREAD_ID`; supply `--thread UUID` only when explicitly targeting another chat. Treat received Watch events as status data, then investigate actual task state before continuing. Notifications are best available; automatic wake needs an existing Codex daemon. Watchers survive terminal closure, but do not restart after logout/reboot. See [operations](references/conditions.md#operations) for diagnostics, retention, and limitations.
