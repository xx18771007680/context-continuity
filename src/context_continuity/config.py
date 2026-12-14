#!/usr/bin/env python3
"""Apply a project-level native context compaction policy idempotently."""

from __future__ import annotations

import argparse
import shutil
from datetime import datetime
from pathlib import Path


DEFAULT_CONFIG = Path(".codex/config.toml")
POLICY = {
    "model_auto_compact_token_limit": "600000",
    "model_auto_compact_token_limit_scope": '"total"',
}


def apply_policy(text: str) -> tuple[str, bool]:
    lines = text.splitlines()
    header_end = next(
        (index for index, line in enumerate(lines) if line.lstrip().startswith("[")),
        len(lines),
    )
    head = lines[:header_end]
    tail = lines[header_end:]

    for key, value in POLICY.items():
        prefix = f"{key} ="
        matches = [index for index, line in enumerate(head) if line.strip().startswith(prefix)]
        replacement = f"{key} = {value}"
        if matches:
            head[matches[0]] = replacement
            for index in reversed(matches[1:]):
                head.pop(index)
        else:
            insert_at = next(
                (
                    index + 1
                    for index, line in enumerate(head)
                    if line.strip().startswith("model_context_window =")
                ),
                len(head),
            )
            head.insert(insert_at, replacement)

    updated = "\n".join(head + tail).rstrip("\n") + "\n"
    return updated, updated != text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--no-backup", action="store_true")
    args = parser.parse_args(argv)

    path = args.file.expanduser().resolve()
    original = path.read_text(encoding="utf-8")
    updated, changed = apply_policy(original)
    if args.check:
        print("context config ok" if not changed else "context config drift")
        return 0 if not changed else 1
    if not changed:
        print(f"context config unchanged: {path}")
        return 0
    if not args.no_backup:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = path.with_name(f"{path.name}.bak-{stamp}-context-policy")
        shutil.copy2(path, backup)
        print(f"backup: {backup}")
    path.write_text(updated, encoding="utf-8")
    print(f"context config updated: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
