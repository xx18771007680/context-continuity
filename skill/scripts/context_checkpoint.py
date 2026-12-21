#!/usr/bin/env python3
"""Create and validate compact, resumable task checkpoints."""

from __future__ import annotations

import argparse
import copy
import fcntl
import hashlib
import json
import os
import re
import secrets
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
DEFAULT_STATE_ROOT = Path(
    os.environ.get("CONTEXT_CONTINUITY_STATE_DIR", ".context-continuity")
)
ACTIVE_DIR = "进行中"
COMPLETED_DIR = "已完成"
STATE_FILE = "state.json"
VIEW_FILES = {
    "task_card": "任务卡.md",
    "progress": "进度.md",
    "evidence": "证据.md",
    "recovery": "恢复包.md",
}
ALLOWED_STATUSES = {"active", "blocked", "completed"}
AGENT_STATUSES = {"assigned", "running", "blocked", "completed"}
AGENT_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")
TASK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{7,63}$")
MAX_TEXT = 800
MAX_OBJECTIVE = 1200
MAX_TITLE = 160
MAX_ITEMS = 100
MAX_RECOVERY_CHARS = 16000
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----", re.IGNORECASE),
    re.compile(r"\b(?:sk|pk)-[A-Za-z0-9_-]{16,}\b", re.IGNORECASE),
    re.compile(r"\b(?:ghp|github_pat)_[A-Za-z0-9_]{16,}\b", re.IGNORECASE),
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{12,}", re.IGNORECASE),
    re.compile(
        r"\b(?:password|passwd|pwd|secret|api[_ -]?key|access[_ -]?token|refresh[_ -]?token)\s*[:=]\s*\S{4,}",
        re.IGNORECASE,
    ),
    re.compile(r"(?:密码|密钥|令牌)\s*[:=：]\s*\S{4,}"),
)


class CheckpointError(Exception):
    """A safe, user-facing checkpoint error."""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def generated_task_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"task-{stamp}-{secrets.token_hex(3)}"


def validate_task_id(task_id: str) -> str:
    if not TASK_ID_RE.fullmatch(task_id):
        raise CheckpointError(
            "task id must contain only lowercase letters, digits, and hyphens (8-64 chars)"
        )
    return task_id


def validate_text(label: str, value: str, limit: int = MAX_TEXT) -> str:
    value = value.strip()
    if not value:
        raise CheckpointError(f"{label} must not be empty")
    if len(value) > limit:
        raise CheckpointError(f"{label} exceeds {limit} characters")
    for pattern in SECRET_PATTERNS:
        if pattern.search(value):
            raise CheckpointError(f"{label} looks like credential material and was not written")
    return value


def validate_optional_text(label: str, value: str | None, limit: int = MAX_TEXT) -> str | None:
    if value is None:
        return None
    return validate_text(label, value, limit)


def validate_timestamp(label: str, value: Any) -> str:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise CheckpointError(f"{label} must be an absolute UTC timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise CheckpointError(f"{label} is not a valid timestamp") from exc
    if parsed.utcoffset() is None:
        raise CheckpointError(f"{label} must include a timezone")
    return value


def validate_items(label: str, items: list[str]) -> list[str]:
    if len(items) > MAX_ITEMS:
        raise CheckpointError(f"{label} exceeds {MAX_ITEMS} items")
    clean: list[str] = []
    for item in items:
        normalized = validate_text(label, item)
        if normalized not in clean:
            clean.append(normalized)
    return clean


def add_unique(items: list[str], additions: list[str]) -> list[str]:
    result = list(items)
    for item in additions:
        if item not in result:
            result.append(item)
    if len(result) > MAX_ITEMS:
        raise CheckpointError(f"checkpoint list exceeds {MAX_ITEMS} items")
    return result


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    temporary_path = Path(temporary)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
        path.chmod(0o600)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


@contextmanager
def task_lock(root: Path, task_id: str):
    validate_task_id(task_id)
    lock_root = (root / ".locks").resolve()
    lock_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock_root.chmod(0o700)
    lock_path = (lock_root / f"{task_id}.lock").resolve()
    if lock_path.parent != lock_root:
        raise CheckpointError("lock path escapes the state root")
    descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(descriptor, "a+", encoding="utf-8") as handle:
        os.fchmod(handle.fileno(), 0o600)
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def bullets(items: list[str], empty: str = "无") -> str:
    if not items:
        return f"- {empty}"
    return "\n".join(f"- {item}" for item in items)


def original_title(state: dict[str, Any]) -> str:
    """Return the immutable task title, with a safe fallback for legacy bundles."""
    stored = state.get("original_title")
    if isinstance(stored, str) and stored.strip():
        return stored.strip()
    objective = str(state.get("objective") or "").strip()
    return objective.splitlines()[0][:MAX_TITLE]


def render_views(state: dict[str, Any], task_dir: Path | None = None) -> dict[str, str]:
    team = state.get("team", [])
    team_lines = [
        f"- `{item['agent_id']}` | {item['role']} | `{item['status']}` | "
        f"分工：{item['assignment']} | 恢复动作：{item['next_action']} | "
        f"证据：{item['evidence']}"
        for item in team
    ]
    task_card = f"""# 任务卡

- 任务 ID：`{state['task_id']}`
- 原始任务标题：{original_title(state)}
- 创建时间：{state['created_at']}
- 当前状态：`{state['status']}`

## 目标

{state['objective']}

## 完成标准

{bullets(state['acceptance'])}

## 范围

{bullets(state['scope'])}

## 约束

{bullets(state['constraints'])}
"""

    progress = f"""# 进度

- 更新时间：{state['updated_at']}
- 当前阶段：`{state['phase']}`
- 当前状态：`{state['status']}`

## 已完成

{bullets(state['completed'])}

## 待处理

{bullets(state['pending'])}

## 阻塞

{bullets(state['blockers'])}

## 下一动作

{state['next_action']}
"""

    evidence_lines = []
    for item in state["evidence"]:
        evidence_lines.append(f"- {item['at']} | `{item['kind']}` | {item['summary']}")
    evidence = "# 证据\n\n" + ("\n".join(evidence_lines) if evidence_lines else "- 无") + "\n"

    recent_evidence = state["evidence"][-10:]
    recent_lines = [
        f"{item['at']} | `{item['kind']}` | {item['summary']}" for item in recent_evidence
    ]
    recovery_path = (
        str((task_dir / VIEW_FILES["recovery"]).resolve())
        if task_dir is not None
        else "（保存后由控制器确定）"
    )
    recovery = f"""# 恢复包

- 任务 ID：`{state['task_id']}`
- 恢复包绝对路径：`{recovery_path}`
- 原始任务标题：{original_title(state)}
- 更新时间：{state['updated_at']}
- 当前阶段：`{state['phase']}`
- 当前状态：`{state['status']}`

## 目标与完成标准

{state['objective']}

{bullets(state['acceptance'])}

## 授权范围与约束

{bullets(state['scope'])}

{bullets(state['constraints'])}

## 已完成

{bullets(state['completed'][-20:])}

## 待处理与阻塞

{bullets(state['pending'])}

{bullets(state['blockers'])}

## 最近证据

{bullets(recent_lines)}

## Agent 分工（上次记录，不代表当前仍在运行）

{bullets(team_lines)}

## 下一动作

{state['next_action']}
"""
    if len(recovery) > MAX_RECOVERY_CHARS:
        raise CheckpointError(
            f"recovery package exceeds {MAX_RECOVERY_CHARS} characters; summarize before writing"
        )
    return {
        "task_card": task_card,
        "progress": progress,
        "evidence": evidence,
        "recovery": recovery,
    }


def validate_state_shape(state: dict[str, Any]) -> None:
    if state.get("schema_version") != SCHEMA_VERSION:
        raise CheckpointError("unsupported checkpoint schema version")
    validate_task_id(str(state.get("task_id", "")))
    if state.get("status") not in ALLOWED_STATUSES:
        raise CheckpointError("invalid checkpoint status")
    revision = state.get("revision", 0)
    if not isinstance(revision, int) or revision < 0:
        raise CheckpointError("checkpoint revision must be a non-negative integer")
    validate_timestamp("created_at", state.get("created_at"))
    validate_timestamp("updated_at", state.get("updated_at"))
    if "archived_at" in state:
        validate_timestamp("archived_at", state["archived_at"])
    if state.get("files") != VIEW_FILES:
        raise CheckpointError("checkpoint file mapping is invalid")
    validate_text("phase", str(state.get("phase", "")), 120)
    if "original_title" in state:
        validate_text("original_title", str(state["original_title"]), MAX_TITLE)
    validate_text("objective", str(state.get("objective", "")), MAX_OBJECTIVE)
    for key in ("acceptance", "scope", "constraints", "completed", "pending", "blockers"):
        value = state.get(key)
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise CheckpointError(f"{key} must be a string list")
        validate_items(key, value)
    validate_text("next_action", str(state.get("next_action", "")))
    evidence = state.get("evidence")
    if not isinstance(evidence, list) or len(evidence) > MAX_ITEMS:
        raise CheckpointError("evidence must be a bounded list")
    for item in evidence:
        if not isinstance(item, dict):
            raise CheckpointError("invalid evidence entry")
        validate_timestamp("evidence timestamp", item.get("at"))
        validate_text("evidence kind", str(item.get("kind", "")), 80)
        validate_text("evidence summary", str(item.get("summary", "")))
    team = state.get("team", [])
    if not isinstance(team, list) or len(team) > MAX_ITEMS:
        raise CheckpointError("team must be a bounded list")
    seen_agents: set[str] = set()
    for item in team:
        if not isinstance(item, dict):
            raise CheckpointError("invalid team entry")
        agent_id = item.get("agent_id")
        if not isinstance(agent_id, str) or not AGENT_ID_RE.fullmatch(agent_id):
            raise CheckpointError("invalid agent id")
        if agent_id in seen_agents:
            raise CheckpointError("duplicate agent id")
        seen_agents.add(agent_id)
        if item.get("status") not in AGENT_STATUSES:
            raise CheckpointError("invalid agent status")
        for key in ("role", "assignment", "next_action", "evidence"):
            validate_text(f"team {key}", str(item.get(key, "")))
    if state["status"] == "completed" and (state["pending"] or state["blockers"]):
        raise CheckpointError("completed tasks cannot retain pending work or blockers")


def state_root(value: Path) -> Path:
    return value.expanduser().resolve()


def task_path(root: Path, category: str, task_id: str) -> Path:
    validate_task_id(task_id)
    category_root = (root / category).resolve()
    candidate = (category_root / task_id).resolve()
    if candidate.parent != category_root:
        raise CheckpointError("task path escapes the state root")
    return candidate


def locate_task(root: Path, task_id: str, active_only: bool = False) -> Path:
    active = task_path(root, ACTIVE_DIR, task_id)
    if active.is_dir():
        return active
    if not active_only:
        completed = task_path(root, COMPLETED_DIR, task_id)
        if completed.is_dir():
            return completed
    raise CheckpointError(f"task not found: {task_id}")


def load_state(task_dir: Path) -> dict[str, Any]:
    try:
        state = json.loads((task_dir / STATE_FILE).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CheckpointError(f"cannot read checkpoint state: {exc}") from exc
    if not isinstance(state, dict):
        raise CheckpointError("checkpoint state must be an object")
    validate_state_shape(state)
    if state["task_id"] != task_dir.name:
        raise CheckpointError("task id does not match its directory")
    return state


def save_state(task_dir: Path, state: dict[str, Any]) -> None:
    validate_state_shape(state)
    views = render_views(state, task_dir)
    task_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    task_dir.chmod(0o700)
    for key, content in views.items():
        atomic_write(task_dir / VIEW_FILES[key], content)
    state["files"] = dict(VIEW_FILES)
    state["file_hashes"] = {
        filename: sha256_file(task_dir / filename) for filename in VIEW_FILES.values()
    }
    atomic_write(
        task_dir / STATE_FILE,
        json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )


def validate_bundle(task_dir: Path) -> dict[str, Any]:
    state = load_state(task_dir)
    expected = state.get("file_hashes")
    if not isinstance(expected, dict) or set(expected) != set(VIEW_FILES.values()):
        raise CheckpointError("checkpoint hash manifest is incomplete")
    for filename, stored_hash in expected.items():
        path = task_dir / filename
        if not path.is_file() or sha256_file(path) != stored_hash:
            raise CheckpointError(f"checkpoint file hash mismatch: {filename}")
    return state


def output_summary(task_dir: Path, state: dict[str, Any]) -> None:
    payload = {
        "ok": True,
        "task_id": state["task_id"],
        "original_title": original_title(state),
        "status": state["status"],
        "phase": state["phase"],
        "revision": state.get("revision", 0),
        "next_action": state["next_action"],
        "task_dir": str(task_dir),
        "recovery_file": str(task_dir / VIEW_FILES["recovery"]),
    }
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True))


def sync_controller_root_binding(root: Path, state: dict[str, Any]) -> None:
    """Extension point for private controller integrations.

    The public core deliberately performs no external database or service writes.
    """

    del root, state


def command_init(args: argparse.Namespace) -> None:
    root = state_root(args.root)
    task_id = validate_task_id(args.task_id or generated_task_id())
    with task_lock(root, task_id):
        task_dir = task_path(root, ACTIVE_DIR, task_id)
        if task_dir.exists() or task_path(root, COMPLETED_DIR, task_id).exists():
            raise CheckpointError(f"task already exists: {task_id}")
        created = utc_now()
        state: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "revision": 1,
            "task_id": task_id,
            "created_at": created,
            "updated_at": created,
            "status": "active",
            "phase": validate_text("phase", args.phase, 120),
            "original_title": validate_text(
                "original_title", args.title or args.objective, MAX_TITLE
            ),
            "objective": validate_text("objective", args.objective, MAX_OBJECTIVE),
            "acceptance": validate_items("acceptance", args.acceptance),
            "scope": validate_items("scope", args.scope),
            "constraints": validate_items("constraints", args.constraint),
            "completed": [],
            "pending": validate_items("pending", args.pending),
            "blockers": [],
            "next_action": validate_text("next_action", args.next_action),
            "evidence": [],
            "team": [],
            "files": dict(VIEW_FILES),
            "file_hashes": {},
        }
        if not state["acceptance"]:
            raise CheckpointError("at least one acceptance condition is required")
        validate_state_shape(state)
        save_state(task_dir, state)
        sync_controller_root_binding(root, state)
        output_summary(task_dir, state)


def command_checkpoint(args: argparse.Namespace) -> None:
    root = state_root(args.root)
    with task_lock(root, args.task_id):
        task_dir = locate_task(root, args.task_id, active_only=True)
        state = copy.deepcopy(validate_bundle(task_dir))
        if args.phase is not None:
            state["phase"] = validate_text("phase", args.phase, 120)
        if args.complete:
            completed = validate_items("complete", args.complete)
            state["completed"] = add_unique(state["completed"], completed)
            state["pending"] = [item for item in state["pending"] if item not in completed]
        if args.clear_pending:
            state["pending"] = []
        elif args.set_pending is not None:
            state["pending"] = validate_items("pending", args.set_pending)
        if args.clear_blockers:
            state["blockers"] = []
        if args.blocker:
            state["blockers"] = add_unique(
                state["blockers"], validate_items("blocker", args.blocker)
            )
        if args.next_action is not None:
            state["next_action"] = validate_text("next_action", args.next_action)
        if args.status is not None:
            state["status"] = args.status
        state["revision"] = state.get("revision", 0) + 1
        state["updated_at"] = utc_now()
        validate_state_shape(state)
        save_state(task_dir, state)
        sync_controller_root_binding(root, state)
        output_summary(task_dir, state)


def command_evidence(args: argparse.Namespace) -> None:
    root = state_root(args.root)
    with task_lock(root, args.task_id):
        task_dir = locate_task(root, args.task_id, active_only=True)
        state = copy.deepcopy(validate_bundle(task_dir))
        item = {
            "at": utc_now(),
            "kind": validate_text("evidence kind", args.kind, 80),
            "summary": validate_text("evidence summary", args.summary),
        }
        state["evidence"].append(item)
        if len(state["evidence"]) > MAX_ITEMS:
            raise CheckpointError(f"evidence exceeds {MAX_ITEMS} entries")
        state["revision"] = state.get("revision", 0) + 1
        state["updated_at"] = item["at"]
        save_state(task_dir, state)
        sync_controller_root_binding(root, state)
        output_summary(task_dir, state)


def command_team(args: argparse.Namespace) -> None:
    root = state_root(args.root)
    with task_lock(root, args.task_id):
        task_dir = locate_task(root, args.task_id, active_only=True)
        state = copy.deepcopy(validate_bundle(task_dir))
        agent_id = args.agent_id
        if not AGENT_ID_RE.fullmatch(agent_id):
            raise CheckpointError("invalid agent id")
        team = state.setdefault("team", [])
        previous = next((item for item in team if item["agent_id"] == agent_id), None)
        if previous is None and not all((args.role, args.assignment, args.next_action)):
            raise CheckpointError("new agent requires role, assignment, and next action")
        entry = {
            "agent_id": agent_id,
            "role": args.role or (previous or {}).get("role"),
            "assignment": args.assignment or (previous or {}).get("assignment"),
            "status": args.status or (previous or {}).get("status", "assigned"),
            "next_action": args.next_action or (previous or {}).get("next_action"),
            "evidence": args.evidence or (previous or {}).get("evidence", "none recorded"),
        }
        if previous is None:
            team.append(entry)
        else:
            team[team.index(previous)] = entry
        state["revision"] += 1
        state["updated_at"] = utc_now()
        save_state(task_dir, state)
        output_summary(task_dir, state)


def command_validate(args: argparse.Namespace) -> None:
    root = state_root(args.root)
    with task_lock(root, args.task_id):
        task_dir = locate_task(root, args.task_id)
        state = validate_bundle(task_dir)
        output_summary(task_dir, state)


def command_show(args: argparse.Namespace) -> None:
    root = state_root(args.root)
    with task_lock(root, args.task_id):
        task_dir = locate_task(root, args.task_id)
        state = validate_bundle(task_dir)
        output_summary(task_dir, state)


def command_archive(args: argparse.Namespace) -> None:
    root = state_root(args.root)
    with task_lock(root, args.task_id):
        task_dir = locate_task(root, args.task_id, active_only=True)
        state = copy.deepcopy(validate_bundle(task_dir))
        if state["status"] != "completed":
            raise CheckpointError("only completed tasks can be archived")
        state["revision"] = state.get("revision", 0) + 1
        state["archived_at"] = utc_now()
        state["updated_at"] = state["archived_at"]
        save_state(task_dir, state)
        destination = task_path(root, COMPLETED_DIR, args.task_id)
        if destination.exists():
            raise CheckpointError(f"archive destination already exists: {destination}")
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.replace(task_dir, destination)
        validate_bundle(destination)
        output_summary(destination, state)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_STATE_ROOT,
        help=f"checkpoint root (default: {DEFAULT_STATE_ROOT})",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="initialize a managed task")
    init_parser.add_argument("--task-id")
    init_parser.add_argument(
        "--title",
        help="immutable original task title (defaults to the objective for compatibility)",
    )
    init_parser.add_argument("--objective", required=True)
    init_parser.add_argument("--acceptance", action="append", default=[], required=True)
    init_parser.add_argument("--scope", action="append", default=[])
    init_parser.add_argument("--constraint", action="append", default=[])
    init_parser.add_argument("--phase", default="planning")
    init_parser.add_argument("--pending", action="append", default=[])
    init_parser.add_argument("--next-action", required=True)
    init_parser.set_defaults(handler=command_init)

    checkpoint_parser = subparsers.add_parser("checkpoint", help="update task progress")
    checkpoint_parser.add_argument("--task-id", required=True)
    checkpoint_parser.add_argument("--phase")
    checkpoint_parser.add_argument("--status", choices=sorted(ALLOWED_STATUSES))
    checkpoint_parser.add_argument("--complete", action="append", default=[])
    checkpoint_parser.add_argument("--set-pending", action="append")
    checkpoint_parser.add_argument("--clear-pending", action="store_true")
    checkpoint_parser.add_argument("--blocker", action="append", default=[])
    checkpoint_parser.add_argument("--clear-blockers", action="store_true")
    checkpoint_parser.add_argument("--next-action")
    checkpoint_parser.set_defaults(handler=command_checkpoint)

    evidence_parser = subparsers.add_parser("evidence", help="append concise evidence")
    evidence_parser.add_argument("--task-id", required=True)
    evidence_parser.add_argument("--kind", required=True)
    evidence_parser.add_argument("--summary", required=True)
    evidence_parser.set_defaults(handler=command_evidence)

    team_parser = subparsers.add_parser("team", help="record one agent's last reported assignment")
    team_parser.add_argument("--task-id", required=True)
    team_parser.add_argument("--agent-id", required=True)
    team_parser.add_argument("--role")
    team_parser.add_argument("--assignment")
    team_parser.add_argument("--status", choices=sorted(AGENT_STATUSES))
    team_parser.add_argument("--next-action")
    team_parser.add_argument("--evidence")
    team_parser.set_defaults(handler=command_team)

    for name, help_text, handler in (
        ("validate", "validate schema and file hashes", command_validate),
        ("show", "show a compact task summary", command_show),
        ("archive", "move a completed task to the archive", command_archive),
    ):
        command_parser = subparsers.add_parser(name, help=help_text)
        command_parser.add_argument("--task-id", required=True)
        command_parser.set_defaults(handler=handler)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.handler(args)
    except CheckpointError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
