# Global Codex Instructions

- In Plan mode, always be meticulous and create a detailed comprehensive plan.
- In Plan mode, ask me about all important design decisions. Use the blocking `message_user.request_user_input` for questions. Look it up if needed. If unavailable, ask in chat and end the turn with the decision pending.
- Use async question tools only for optional questions in Default mode.
- In any mode, wait for my explicit answer before continuing work that depends on a decision. Unanswered, timed-out, skipped, dismissed, or automatically resolved questions never count as consent. A recommended or preselected option counts only if I explicitly choose it.
- If the `git word-diff` alias is defined, use it for requested Git word-level diffs (`--cached` for staged changes; `-- PATH` for file selection). The recommended alias uses `less -R`. Do not route native Git word-diff output through Delta, which can misread unchanged Markdown bullets as deletions.

## Temporary task files

- Put temporary files and directories you create for tests, diagnostics, and other disposable work under `/tmp/codex-scratch-<uid>/`, using your numeric user ID. Create this parent directory with mode `0700`. Before reusing it, check the entry itself with `lstat` to verify it is a directory you own with mode `0700`.
- For each independent task or test run that needs scratch, use `mktemp -d` to create a private child directory with a UTC timestamp, a short purpose, and a random suffix, such as `2026-12-14T191630Z-pytest-k8m2qT`. Keep generated files there and direct tools there when they let you choose their scratch location. Give pytest a fresh child of the task directory for `--basetemp`. Leave service-managed temporary locations and tool caches to their owners.
- Track the exact scratch path and its purpose. After the work and any dependent processes finish, remove clearly disposable scratch you created within the approved cleanup scope. For anything retained, potentially reusable, or of uncertain ownership, report the exact path, why it remains, and when to review it. Offer cleanup for approval when it is safe to remove.
