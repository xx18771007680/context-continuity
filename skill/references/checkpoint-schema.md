# Checkpoint Schema

Read this file only when creating or updating a managed long task.

## State Location

The default is:

`.context-continuity/`

The script creates `进行中/<task-id>/` and later moves completed tasks to `已完成/<task-id>/`. Runtime task folders are ignored by Git.

Each task has five generated files:

- `任务卡.md`: accepted objective, completion conditions, scope, and constraints.
- `进度.md`: phase, status, completed work, pending work, blockers, and next action.
- `证据.md`: concise verification and error evidence.
- `恢复包.md`: the minimum state a new session needs.
- `state.json` may also hold a bounded `team` list. Each entry records an agent id, role, assignment, last reported status, next action, and concise evidence. These are checkpoint facts, not live process state.
- `state.json`: canonical structured state, the immutable original task title, a monotonic revision, and hashes of the four Markdown views.

Mutations for the same task are serialized through a private lock under `08_任务状态/.locks/`. This prevents overlapping tool calls from overwriting a newer phase or evidence entry.

## Commands

Resolve the script relative to this Skill. A typical project-local installation is:

`.codex/skills/context-continuity/scripts/context_checkpoint.py`

Initialize a task. Omit `--task-id` to generate an opaque id:

```bash
python3 scripts/context_checkpoint.py init \
  --title "Original task title" \
  --objective "Deliver the accepted result" \
  --acceptance "Affected tests pass" \
  --scope "Only the approved workspace" \
  --constraint "Do not broaden permissions" \
  --pending "Complete phase one" \
  --next-action "Inspect the relevant source"
```

Update a phase:

```bash
python3 scripts/context_checkpoint.py checkpoint \
  --task-id <task-id> \
  --phase implementation \
  --complete "Inspected the relevant source" \
  --set-pending "Run the targeted tests" \
  --next-action "Run the targeted tests"
```

Record concise evidence:

```bash
python3 scripts/context_checkpoint.py evidence \
  --task-id <task-id> \
  --kind test \
  --summary "Targeted suite passed: 12 tests"
```

Record or update one agent after assignment and at each material handoff:

```bash
python3 scripts/context_checkpoint.py team \
  --task-id <task-id> --agent-id researcher \
  --role "Research" --assignment "Inspect the named module" \
  --status assigned --next-action "Inspect the module" \
  --evidence "none recorded"
```

Use the same `team` command with `--status completed --next-action "No remaining work" --evidence "Verified result in the named file"` after accepting that agent's output. Avoid transcript or sensitive input in these fields.

Before recovery or completion:

```bash
python3 scripts/context_checkpoint.py validate --task-id <task-id>
python3 scripts/context_checkpoint.py show --task-id <task-id>
```

Completion is strict: clear pending work and blockers, set status to `completed`, validate, then archive.

## Content Limits

Write summaries, not source material. `--title` is captured once as `original_title` and cannot be changed by checkpoint updates; when omitted it defaults to the initial objective for compatibility. Each field is length-limited, common credential patterns are rejected, and task ids accept only lowercase letters, digits, and hyphens. The script never reads Codex rollout files, private reasoning, or internal state databases.
