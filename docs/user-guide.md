# User guide

## Install

Context Continuity requires Python 3.11 or newer.

```bash
python3 -m pip install .
context-checkpoint --help
```

To install the Codex Skill, copy `skill/` to `.codex/skills/context-continuity/`. The Hook in `hooks/continuity_guard.py` is optional and must be registered using the Hook format supported by your Codex version.

## Upgrade

Pull or download the intended release, review its changelog, then reinstall from that checked-out source:

```bash
python3 -m pip install --upgrade .
```

Back up active `.context-continuity/` state before a major-version upgrade. Do not copy runtime state between unrelated projects.

## Recover a managed task

Validate the exact task before trusting its recovery bundle:

```bash
context-checkpoint validate --task-id task-YYYYMMDD-HHMMSS-abcdef
```

If validation succeeds, read that task's generated recovery file and continue only from its recorded next action. If validation fails, preserve the task directory and review it; do not overwrite or auto-repair the evidence.

For a task using multiple agents, record each bounded assignment when delegated:

```bash
context-checkpoint team --task-id task-YYYYMMDD-HHMMSS-abcdef \
  --agent-id researcher --role Research \
  --assignment "Inspect the named module" --status assigned \
  --next-action "Inspect the module"
```

Update the agent's status, next action, and concise evidence at handoff. On recovery, these are last reported facts, not live agent processes. Verify completed output and reassign unfinished work only when current instructions authorize delegation.

## Uninstall

Remove the Python package:

```bash
python3 -m pip uninstall context-continuity
```

Separately remove the copied Skill and Hook registration if you installed them. Uninstall does not delete `.context-continuity/` runtime state; review and remove that directory yourself only after confirming it is no longer needed.

## Troubleshooting

- `command not found`: run `python3 -m pip show context-continuity` and ensure that interpreter's scripts directory is on `PATH`.
- `requires a different Python`: use Python 3.11 or newer for both installation and execution.
- validation reports a hash or schema error: stop recovery and preserve the task directory for review.
- Hook reports an invalid active bundle: validate the named task directly; unrelated stale tasks do not authorize guessing another recovery target.
- permissions or lock errors: confirm the state directory is writable by the current user and is not shared across machines or unrelated projects.
