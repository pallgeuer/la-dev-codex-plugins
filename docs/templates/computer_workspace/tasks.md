# Active work

Copy only applicable blocks to the named workspace destinations. Replace placeholders with confirmed facts or explicit unknown/pending state. These are templates, not authorization to execute commands.

## tasks/README.md

```markdown
# Tasks

Active work only. Link actual pending tasks; after resolution preserve useful results in references/history and close the task. The installation document may own the detailed setup queue; link rather than duplicate it.
```

## Optional tasks/README.md addition: Toolkit

When Toolkit is available and the workspace actions are generated, append this paragraph to tasks/README.md. Omit it otherwise.

```markdown
Use `$toolkit:perform list-tasks` for a read-only report across the workspace's task sources. After a normal reboot/login, `$toolkit:perform reboot-checks` establishes freshness and verifies outstanding transition-dependent work within its approvals. Both use Default mode; their [definitions](../.codex/toolkit_perform_actions/actions.json) preserve holds, deferrals and required confirmations. Neither invocation requests a reboot or starts unrelated maintenance.
```

## tasks/{{TASK_SLUG}}.md

```markdown
# {{TASK_TITLE}}

- Intended outcome/status: {{DETAILS}}.
- Approved scope and verified progress: {{DETAILS}}.
- Remaining decision/blocker and precise resumption condition: {{DETAILS}}.
- Authoritative procedure, current references and useful evidence: {{LINKS}}.
```
