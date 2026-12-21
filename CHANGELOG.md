# Changelog

All notable changes to this project will be documented here.

## Unreleased

### Added

- Bounded agent assignment records in checkpoints and recovery packages.
- Recovery guidance for reconciling completed work and reassigning unfinished agent work.

### Fixed

- Include the generated recovery package path in the package itself.

## 0.1.0 - 2026-12-14

### Added

- Atomic, private checkpoint state writes.
- Per-task locking and monotonic revisions.
- Tamper-evident generated views and recovery bundles.
- Immutable original task titles with legacy fallback.
- Strict completion and archive gates.
- Optional Codex continuity Hook and Skill.
- Idempotent native context-compaction configuration helper.
- Sanitized real-world context-reduction methodology.
