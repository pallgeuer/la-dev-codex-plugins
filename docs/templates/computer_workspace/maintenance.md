# Toolkit computer-workspace actions

Copy only applicable blocks to the named workspace destinations. Replace placeholders with confirmed facts or explicit unknown/pending state. These are templates, not authorization to execute commands.

## .codex/config.toml

```toml
# Enable repository-local Perform action discovery; no runtime overrides.
```

## .codex/toolkit_perform_actions/actions.json

```json
{
  "version": 1,
  "actions": {
    "list-tasks": {
      "agnostic": {
        "gloss": "List outstanding tasks by readiness, deferral, recurrence and upstream scope",
        "model": "default",
        "reasoning_effort": "high",
        "goal_mode": false,
        "plan_mode": false,
        "plan_reasoning_effort": "high",
        "no_edits": true,
        "prompt_vars": {},
        "prompt": "List outstanding work across this administration workspace as a read-only report. Follow workspace and destination instructions; review current working-tree tasks, the linked installation queue, topic follow-ups, any explicitly enabled upstream backlog and available conversation decisions through indexes and targeted searches. Reconcile authoritative current records with later decisions and selective history. Include only unfinished work: omit completed, declined, dropped, waived and superseded items, and do not turn historical procedures, optional suggestions or accepted limitations into tasks without a recorded reopening trigger. Use focused safe checks to resolve uncertainty; disclose inaccessible sources or missing context rather than inventing status or authorization. Discover any configured recurring-maintenance policy and read-only checker through workspace guidance, and follow them where available; do not assume paths, thresholds or helper availability. Classify due maintenance as pending, not-due maintenance as low-priority recurring, and unknown status/baselines as uncertain with the next calendar checkpoint; never reset maintenance checkpoints or remove permanent tasks.\n\nUse these headings in order: Pending now; After reboot, sleep/resume or fresh login; Deferred; Future; Recurring. Append Upstream only if upstream/maintainer work is explicitly enabled for this workspace; otherwise omit that heading entirely. Give each heading a numbered list restarting at 1, or None. when empty. Assign each remaining step once, applying this precedence: enabled upstream scope, explicit deferral, required transition, not-due or unknown recurrence under Recurring, unmet prerequisites or future triggers under Future, otherwise pending now. Consolidate duplicate references and split steps whose readiness differs. Give each item an authoritative source link, concise next action and any blocker, required decision, transition or timing/trigger; order by practical dependency or supported priority. Distinguish approved execution from investigation or proposals. Report material uncertainty without routine questions. This report authorizes no edits, cleanup, Git operations, job execution or system/session changes; preserve existing safety and approval boundaries.",
        "requires_interactive": false,
        "custom_codex_args": [],
        "notes": ""
      }
    },
    "reboot-checks": {
      "agnostic": {
        "gloss": "Perform outstanding reboot and fresh-login checks and record verified completion",
        "model": "default",
        "reasoning_effort": "high",
        "goal_mode": false,
        "plan_mode": false,
        "plan_reasoning_effort": "high",
        "no_edits": false,
        "prompt_vars": {},
        "prompt": "First check this host's last reboot time/uptime and relevant login/session timing. If unexpectedly old for the pending post-reboot checks, or freshness cannot be established, report what you found and ask whether to proceed; otherwise continue without routine confirmation. Do not assume the user has left the session untouched: clarify intervening activity only where a check depends on it. Find and perform all unfinished checks and authorized actions explicitly awaiting a reboot or fresh login, then tick off and record actual passes. Follow workspace/destination instructions; discover candidates from current working-tree tasks, the linked installation queue, topic follow-ups and available decisions using indexes, targeted searches and selective history. Reconcile later closures and waivers, consolidate duplicates and keep only unfinished portions. Skip completed, declined, dropped and superseded work, historical checklists and unrelated maintenance; preserve deferrals, holds and separate resume decisions. This computer's reboot does not satisfy sleep/resume tests or another machine's transition. If nothing remains, say so without inventing checks.\n\nPreserve remaining startup evidence and compare relevant recorded baselines using bounded safe checks against actual acceptance criteria, prioritizing transient evidence. Pause freshness-dependent checks while required answers are pending; continue independent verification where possible. Do not manually start, unlock, connect or reconfigure components under automatic-startup acceptance. Distinguish saved settings, effective/automatic behavior and user observations; ask for required visual/manual results, credentials or consequential decisions that evidence cannot establish. Continue independent checks while dependent work awaits explicit input; follow any applicable check-in guidance for longer waits. Execute follow-up actions only within surviving authorization and prerequisites, and obtain applicable system-change approvals before changes or repairs. Invocation authorizes scoped verification/documentation updates: record actual checks, passes and limits in authoritative tasks/topics, dated history and relevant indexes/installation instructions; preserve reusable procedures and unrelated unfinished work. Retire resolved one-time tasks only after preserving conclusions and repairing links. Leave failed, partial or blocked checks pending with next steps; passing a reboot prerequisite does not complete the entire task. Preserve existing credential, storage, evidence-cleanup and Git approval boundaries. Finish with concise source-linked results, recorded completions, blockers/next steps and coverage uncertainty.",
        "requires_interactive": true,
        "custom_codex_args": [],
        "notes": ""
      }
    },
    "spring-clean-docs": {
      "agnostic": {
        "gloss": "Perform substantive pruning and consolidation of Agents documentation",
        "model": "default",
        "reasoning_effort": "high",
        "goal_mode": false,
        "plan_mode": true,
        "plan_reasoning_effort": "high",
        "no_edits": true,
        "prompt_vars": {},
        "prompt": "Perform substantive pruning and consolidation of this Agents knowledgebase by developing an implementation-ready cleanup plan. Review the applicable AGENTS instructions, host overview, navigation hub, relevant folder READMEs and documentation intended for Git, including currently untracked notes and local/README.md. This is a Plan-only review: propose the changes rather than implementing them.\n\nFind outdated or unsupported current claims, superseded instructions, duplication, stale tasks, misplaced material, verbose process narratives and detail very unlikely to help future administration. Judge usefulness rather than age alone: do not rewrite dated evidence as current truth. Preserve active requirements and constraints, consequential decisions and their rationale, recurring troubleshooting lessons, useful recovery context, unresolved questions and information needed by pending work. Substantively remove or consolidate low-value detail once its durable value is preserved; do not merely relocate clutter into new archives or rewrite everything for style.\n\nIf a maintainer extension is explicitly enabled here, preserve its detailed unpublished feedback needed for pending upstream work; otherwise do not introduce maintainer obligations. You may propose consolidating duplicate or superseded examples, but retain enough rationale, decisions, edge cases and acceptance criteria to implement those proposals without recovering this chat. Respect canonical content ownership: current references, dated work/decisions, active tasks, maintainer proposals and artifact context have different purposes.\n\nDefault scope is repository documentation. Ignored artifact payloads, external documents (including repository symlink targets) and managed software/checkouts are outside the cleanup scope. Inspect symlink metadata without treating external contents as repository-owned. Read linked evidence selectively only when needed and after its context README; do not bulk-load local/. Flag separate artifact cleanup or external-document implications without changing them. For separate artifact review, use local/README.md: require a concrete retention purpose and review checkpoint, preserve durable conclusions, and offer exact disposable paths only through separately approved cleanup. A baseline label alone does not justify indefinite retention. Avoid printing secret-bearing content. Verify questionable current claims through proportionate read-only checks or authoritative sources as needed; clearly distinguish confirmed obsolescence from uncertainty and ask only consequential questions that evidence cannot resolve.\n\nProduce a concrete, prioritized cleanup plan grouped by coherent change. For each proposal identify exact files/sections, whether to remove, condense, consolidate, move or update, why the material has low future value or needs correction, what useful information remains and its authoritative destination, affected indexes/incoming links/path records, and the smallest meaningful verification. Include brief before/after examples where they clarify the intended pruning. Recommend keeping material when the evidence for removal is weak. Preserve all existing approval, credential, protected-drive, cleanup and publication boundaries; no deletion, runtime change, staging, commit or push is authorized by this review.",
        "requires_interactive": true,
        "custom_codex_args": [],
        "notes": ""
      }
    },
    "wrap-up": {
      "agnostic": {
        "gloss": "Audit chat completion, update records, clean up, commit and push",
        "model": "default",
        "reasoning_effort": "high",
        "goal_mode": false,
        "plan_mode": false,
        "plan_reasoning_effort": "high",
        "no_edits": false,
        "prompt_vars": {},
        "prompt": "Audit the available conversation's requirements, decisions, approvals and follow-up commitments against actual results, repository changes and proportionate live checks. Follow workspace/destination instructions and disclose missing context that prevents a reliable judgment. If substantive work or validation remains, list the gaps, reasons and next actions/decisions, distinguishing required work, optional recommendations and intentional deferrals; stop before edits, cleanup or Git closeout and wait for direction. Routine documentation/cleanup and optional out-of-scope improvements do not alone block closeout; respect explicit deferrals.\n\nOnce substantive work is complete, update affected authoritative references, dated history, tasks, indexes and path records with verified results and preserved decisions. Discover the workspace's authoritative installation record, if any, and follow its destination instructions, retaining an actionable recipe and reconciling completed/remaining steps; external edits are separate from Git-tracked content. Review this conversation's artifacts under the cleanup guidance. Invocation authorizes deletion only of verified task-created disposables with no remaining recovery/reference/work dependency: show exact paths/reasons, recheck for intervening changes and stay within the approved targets. Ask before deleting pre-existing, shared, ambiguous or otherwise unapproved material. Preserve useful conclusions, retain evidence only for a concrete need/checkpoint, repair manifests/links and avoid replacement archives. System changes, protected-disk operations and broader cleanup retain their existing approval boundaries.\n\nRun the smallest meaningful final checks, inspect the intended diff and affected documentation consistency/links, resolve closeout failures within scope, and pause for decisions outside it. Invocation authorizes the final commit/push of attributable conversation changes: show contents and destination, preserve unrelated working-tree/staged changes, and stage only owned files/hunks; ask when ownership is unclear. Verify branch, existing upstream and outgoing commits, asking before publishing unrelated commits or choosing a missing/ambiguous destination. Make a descriptive commit when needed and push to the verified upstream; no empty commits, remote creation, force-push, history rewriting or automatic merge/rebase. Verify publication and final status, then report checks, records updated, cleanup/retention, commit, push destination/result and remaining limitations without claiming unverified work.",
        "requires_interactive": true,
        "custom_codex_args": [],
        "notes": ""
      }
    }
  }
}
```
