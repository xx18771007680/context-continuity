# Context Continuity by Lingdong Technology (灵动科技)

[简体中文](README.md) | [English](README_EN.md)

> Make long-running AI coding tasks resumable, verifiable, and safer to continue.

An open-source project by **Lingdong Technology (灵动科技)**.

![Real-world context reduction](assets/real-world-results-hero.png)

Context Continuity combines native context compaction, persistent checkpoints, recovery guards, and bounded phase handoffs. It does not enlarge a model's context window. Instead, it keeps long tasks recoverable while reducing repeated historical context.

## Real-world result

One observed native compaction event reduced active context from `294,828` to `24,165` tokens:

- context reduction: `91.8%`;
- historical context removed from subsequent replay: `270,663` tokens;
- observation period for the current operational sample: 5 consecutive days;
- completed managed tasks in that sample: 155.

This is an active-context reduction measurement, not a claim that the total API bill fell by 91.8%. See [the measurement methodology](docs/token-methodology.md).

## Repository status

This repository is the single source of truth for the public project. Version `0.1.0` is an alpha release candidate.

Public-ready content belongs here. Internal research history, runtime checkpoints, machine-specific configuration, private evidence, and unsanitized source remain outside this repository and must never be copied into a public release.

## Repository layout

```text
.
├── README.md
├── README_EN.md
├── LICENSE
├── CHANGELOG.md
├── SECURITY.md
├── CONTRIBUTING.md
├── pyproject.toml
├── assets/
├── docs/
├── examples/
├── hooks/
├── integrations/
│   └── serena/
├── skill/
├── src/
│   └── context_continuity/
└── tests/
```

## Publication boundary

Allowed in this repository:

- parameterized, standalone source code;
- public Skill and Hook files;
- optional integrations with explicit dependency boundaries;
- synthetic examples and sanitized evidence;
- tests that run without private services or local absolute paths;
- public documentation and media assets.

Not allowed in this repository:

- runtime checkpoint folders, locks, caches, logs, or screenshots;
- credentials, cookies, tokens, private paths, personal data, or customer data;
- machine-specific configuration or absolute home-directory paths;
- internal databases, service registries, deployment records, or raw transcripts;
- source files that still depend on a private workspace layout.

## Release gates

The first public release requires all items in [the release plan](docs/release-plan.md) to pass. In particular, the extracted package must install and run in a clean environment without access to the private development workspace.

## Install the Python CLI

From a clone of this repository:

```bash
python3 -m pip install .
```

Create a checkpoint in the default project-local `.context-continuity/` directory:

```bash
context-checkpoint init \
  --title "Ship the accepted result" \
  --objective "Deliver a verified result" \
  --acceptance "Targeted checks pass" \
  --scope "Only the approved project" \
  --constraint "Do not broaden permissions" \
  --pending "Complete implementation" \
  --next-action "Inspect the target source"
```

Set `CONTEXT_CONTINUITY_STATE_DIR` to choose another state directory. Run `context-checkpoint --help` for all commands.

For upgrades, uninstall, recovery, and troubleshooting, see the [user guide](docs/user-guide.md).

## Install the Codex Skill and Hook

Copy `skill/` to `.codex/skills/context-continuity/` in the target project. Copy `hooks/continuity_guard.py` to `.codex/hooks/`, then register it for `SessionStart` and `UserPromptSubmit` using the current Codex Hook configuration format.

The Hook defaults to `.context-continuity/` and the project-local Skill script. Both locations can be overridden with `CONTEXT_CONTINUITY_STATE_DIR` and `CONTEXT_CONTINUITY_CHECKPOINT_SCRIPT`.

## Existing public assets

- [PNG hero image](assets/real-world-results-hero.png)
- [Editable SVG hero image](assets/real-world-results-hero.svg)

## License

Released under the [MIT License](LICENSE).
