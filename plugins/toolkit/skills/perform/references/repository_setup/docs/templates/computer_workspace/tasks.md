# Active work

Copy only applicable blocks to the named workspace destinations. Replace placeholders with confirmed facts or explicit unknown/pending state. These are templates, not authorization to execute commands.

## tasks/README.md

```markdown
# Tasks

Link active work and permanent recurring maintenance. After resolving a one-time task preserve useful results in references/history and close it; never retire the permanent spring-clean task through routine task cleanup. Track its due/not-due/unknown result using its configured read-only checker. The installation document may own the detailed setup queue; link rather than duplicate it.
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

## tasks/spring-clean.md

Create this permanent task independently of Toolkit. Fill initialization fields only after verified setup, using a distinct dated verification record. Preserve an existing completed task and baseline during migration instead of filling new initialization fields over it. Adapt this destination and relative links to the explicitly selected task_file.

````markdown
# Recurring spring cleaning

Keep this task permanently. When reviewing tasks or maintenance priorities, run the [read-only checker](../automation/scripts/spring-clean/README.md). Follow the calendar/word policy in [agents.json](../config/agents.json). Due maintenance is pending; not-due maintenance stays low-priority recurring. Unknown history/availability stays explicit with the calendar checkpoint rather than assuming zero change. Planning or suggesting cleanup authorizes no implementation and resets nothing.

## Tracking state

```json
{
  "tracking_started": "{{VERIFIED_SETUP_DATE}}",
  "tracking_record": "{{INITIALIZATION_RECORD_PATH}}",
  "last_completed": null,
  "completion_record": null
}
```

Verified setup starts tracking without claiming completed cleanup. The original commit adding that distinct record supplies the word baseline; before it is committed, volume is pending and the calendar remains usable. After actual verified cleanup, set last_completed and completion_record to its date and distinct outcome record, retaining the initialization fields and this task. The first commit adding that outcome becomes the new baseline through the normal approved workflow; no extra bookkeeping commit or self-referencing hash is needed.

Keep the original lookup paths as historical Git provenance across later consolidation; repair human-facing links separately. Existing two-field completed-cleanup state remains valid. Missing/shallow history is unknown, not zero change or a substitute baseline. Follow the [checker guide](../automation/scripts/spring-clean/README.md) for units, exclusions and limitations.

When due, request a spring-clean plan in Plan mode. With Toolkit available, use `$toolkit:perform spring-clean`; otherwise make the equivalent Plan-mode request directly. Only verified implementation advances completion. No schedule, popup, deletion, job or publication is authorized by this task.
````
