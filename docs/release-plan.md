# Public release plan

This directory is the future repository root. A release is allowed only after every blocking gate below passes.

## Blocking gates

- [x] Select and add the project license.
- [x] Extract the checkpoint core into `src/context_continuity/`.
- [x] Replace private absolute paths and workspace assumptions with parameters or project discovery.
- [x] Package the project with `pyproject.toml` and a versioned CLI.
- [x] Copy the sanitized Skill into `skill/`.
- [x] Copy the sanitized Hook into `hooks/`.
- [x] Keep Serena support optional under `integrations/serena/`.
- [x] Move public tests into `tests/` and remove private fixtures and names.
- [x] Add install, upgrade, uninstall, recovery, and troubleshooting documentation.
- [x] Add `SECURITY.md`, `CONTRIBUTING.md`, and `CHANGELOG.md`.
- [x] Pass unit, concurrency, tamper, archive, and recovery tests.
- [x] Pass installation and uninstall tests in a clean environment without the private workspace.
- [x] Scan the release tree for credentials, personal paths, private names, private data, and incompatible licenses.
- [x] Confirm every numeric claim has a public methodology and evidence boundary.

## Explicitly excluded

- development history outside this repository root;
- live checkpoint state and recovery packages;
- machine configuration and service registries;
- raw session transcripts or private rollout data;
- deployment credentials and private infrastructure details.

## Release rule

A Git repository or release archive must be created from this directory only. Parent and sibling directories are never part of the public source set.
