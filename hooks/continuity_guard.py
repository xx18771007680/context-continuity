#!/usr/bin/env python3
"""Inject bounded continuity admission and recovery context into Codex hooks."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


sys.dont_write_bytecode = True

STATE_RELATIVE = Path(
    os.environ.get("CONTEXT_CONTINUITY_STATE_DIR", ".context-continuity")
)
CHECKPOINT_SCRIPT_RELATIVE = Path(
    os.environ.get(
        "CONTEXT_CONTINUITY_CHECKPOINT_SCRIPT",
        ".codex/skills/context-continuity/scripts/context_checkpoint.py",
    )
)
MAX_ACTIVE_TASKS = 3
STALE_TASK_DAYS = 14
PATH_REF_RE = re.compile(
    r"@?((?:src|memory|docs|\.codex)/[^\s，。；;]+)", re.IGNORECASE
)
OVERFLOW_RECOVERY_RE = re.compile(
    r"(?:上下文.{0,4}(?:爆|溢出|超(?:了|限)?|不够)|"
    r"(?:又|再次)(?:上下文)?(?:爆|溢出|超)(?:了|限)?|"
    r"context[- ]?(?:overflow|exhaust(?:ed|ion)?))",
    re.IGNORECASE,
)
EXPLICIT_SIGNALS = (
    "context-continuity",
    "上下文连续",
    "上下文不够",
    "长任务",
    "多阶段",
    "做到一半",
    "中断续接",
    "恢复任务",
    "继续上次",
    "继续上一个任务",
    "继续指定任务",
    "checkpoint",
    "resume",
)
RECOVERY_SIGNALS = (
    "上下文不够",
    "做到一半",
    "中断续接",
    "恢复任务",
    "继续上次",
    "继续上一个任务",
    "继续指定任务",
    "resume",
)
DIRECTED_TASK_RE = re.compile(r"继续指定任务\s*[：:]\s*(task-[a-z0-9-]+)", re.IGNORECASE)
EXPLICIT_AUTHORIZATION_RE = re.compile(
    r"(?:我(?:在此|现)?明确?授权|现(?:在)?授权|明确授权|授权执行|同意执行|批准执行|"
    r"I\s+(?:hereby\s+)?authori[sz]e|explicitly\s+authori[sz]e)",
    re.IGNORECASE,
)
DIRECTED_HANDOFF_POLICY = (
    "Context Continuity handoff format is mandatory only for a validated active or blocked task "
    "that still has a concrete next action. Never emit a /clear handoff for a task whose "
    "validated status and phase are completed, whose pending work and blockers are empty, "
    "or whose next action is empty or states that no action remains. When a handoff is required, output "
    "`恢复包已验证。输入 /clear 后粘贴：`, then a four-line copy block containing "
    "(1) the immutable original task title from the validated checkpoint, "
    "(2) `继续指定任务：<task-id>`, "
    "(3) `恢复：<absolute recovery path>`, and (4) the validate-first continuation rule. "
    "Never substitute the legacy `继续上一个任务` handoff when a validated task id is available. "
    "If the concrete next action is to obtain fresh explicit authorization, do not emit a /clear "
    "handoff that merely repeats that authorization request. Ask for authorization in the current "
    "session. After the user grants it, persist the granted scope and constraints before continuing "
    "or handing off. Never invent authorization text on the user's behalf."
)
DIRECTED_AUTHORIZATION_POLICY = (
    "Context Continuity authorization candidate: the current directed-resume prompt contains an "
    "explicit user authorization statement. Validate the named checkpoint first, then compare that "
    "statement with the exact blocked action, scope, count, retry policy, and other constraints. If "
    "they match, record the authorization in the checkpoint and continue without asking again. If "
    "they do not match exactly, explain the mismatch and request only the missing authorization. A "
    "resume request without an explicit authorization statement is never authorization."
)
ACTION_RE = re.compile(
    r"(?:重做|重构|建设|实现|开发|搭建|改进|优化|整理|编写|生成|制作|输出|"
    r"迁移|部署|上线|验收|build|implement|refactor|redesign|migrate|deploy|"
    r"ship|optimize|write|generate|create|prepare)",
    re.IGNORECASE,
)
PHASE_SIGNALS = (
    "调研",
    "方案",
    "设计",
    "实现",
    "开发",
    "测试",
    "验收",
    "浏览器",
    "部署",
    "文档",
    "research",
    "design",
    "implement",
    "test",
    "verify",
    "browser",
    "deploy",
    "document",
)
ARTIFACT_SIGNALS = (
    "方案",
    "计划",
    "报告",
    "清单",
    "文档",
    "markdown",
    "md文件",
    "html",
    "docx",
    "xlsx",
    "pdf",
)
SCOPE_SIGNALS = (
    "学习",
    "采购",
    "材料",
    "步骤",
    "阶段",
    "验收",
    "安全",
    "预算",
    "对比",
    "建议",
    "research",
    "purchase",
    "material",
    "step",
    "phase",
    "verify",
    "safety",
    "budget",
    "compare",
)
SERENA_CODE_INTENT_RE = re.compile(
    r"(?:代码|源码|函数|方法|类|引用|调用|依赖|实现|开发|修复|重构|调试|"
    r"测试|分析|检查|审查|定位|修改|优化|迁移|"
    r"code|source|symbol|reference|implementation|develop|fix|refactor|"
    r"debug|test|analy[sz]e|inspect|review|locate|modify|optimize|migrate)",
    re.IGNORECASE,
)
SERENA_PROJECT_MARKERS = (
    Path(".serena/project.yml"),
    Path("pyproject.toml"),
    Path("package.json"),
    Path("Cargo.toml"),
    Path("go.mod"),
    Path("CMakeLists.txt"),
    Path("settings.gradle"),
    Path("settings.gradle.kts"),
)


def read_event() -> dict[str, Any]:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def find_repo_root(cwd: str) -> Path:
    current = Path(cwd or os.getcwd()).resolve()
    for path in (current, *current.parents):
        if (path / STATE_RELATIVE).is_dir():
            return path
    return current


def load_checkpoint_module(root: Path):
    script = root / CHECKPOINT_SCRIPT_RELATIVE
    if not script.is_file():
        return None
    spec = importlib.util.spec_from_file_location("fin_context_checkpoint", script)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def task_prompt_relevance(state: dict[str, Any], prompt: str, root: Path) -> int:
    normalized_prompt = " ".join(prompt.split()).lower().replace("@", "")
    if not normalized_prompt:
        return 0

    scope = state.get("scope") or []
    if not isinstance(scope, list):
        scope = [scope]
    search_text = " ".join(
        [str(state.get("objective") or ""), *(str(item) for item in scope)]
    ).lower()
    root_prefix = f"{str(root).lower().rstrip('/')}/"
    search_text = search_text.replace(root_prefix, "")

    path_refs = [match.lower().rstrip(",") for match in PATH_REF_RE.findall(prompt)]
    if any(path_ref in search_text for path_ref in path_refs):
        return 1000
    return 0


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _clean_path_reference(value: str) -> str:
    cleaned = value.rstrip("`'\"，。；;、,:：)]}>")
    return re.sub(r":\d+(?::\d+)?$", "", cleaned)


def serena_project_for_prompt(prompt: str, root: Path) -> Path | None:
    """Resolve one concrete in-repo code project without selecting the repository root."""
    if not SERENA_CODE_INTENT_RE.search(prompt):
        return None

    root = root.resolve()
    for raw_reference in PATH_REF_RE.findall(prompt):
        reference = _clean_path_reference(raw_reference)
        if not reference.startswith("src/"):
            continue
        candidate = (root / reference).resolve()
        if not candidate.exists() or not _is_within(candidate, root):
            continue
        start = candidate if candidate.is_dir() else candidate.parent
        try:
            relative_parts = start.relative_to(root).parts
        except ValueError:
            continue
        if len(relative_parts) < 2:
            continue

        for current in (start, *start.parents):
            if current == root:
                break
            if any((current / marker).is_file() for marker in SERENA_PROJECT_MARKERS):
                return current
        return start
    return None


def is_stale_updated_at(value: str, now: datetime | None = None) -> bool:
    try:
        updated = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return True
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    reference = now or datetime.now(timezone.utc)
    return updated < reference - timedelta(days=STALE_TASK_DAYS)


def active_tasks(root: Path, prompt: str = "") -> tuple[list[dict[str, str]], int, int]:
    active_root = root / STATE_RELATIVE / "进行中"
    module = load_checkpoint_module(root)
    if module is None or not active_root.is_dir():
        return [], 0, 0

    tasks: list[dict[str, str]] = []
    invalid = 0
    stale = 0
    directed_match = DIRECTED_TASK_RE.search(prompt)
    directed_task_id = directed_match.group(1).lower() if directed_match else ""
    for task_dir in sorted(active_root.iterdir()):
        if not task_dir.is_dir():
            continue
        try:
            state = module.validate_bundle(task_dir)
            status = str(state.get("status") or "")
            if status not in {"active", "blocked"}:
                continue
            task_id = str(state["task_id"])
            task_is_stale = is_stale_updated_at(str(state["updated_at"]))
            if task_is_stale and task_id.lower() != directed_task_id:
                stale += 1
                continue
            tasks.append(
                {
                    "task_id": task_id,
                    "original_title": str(
                        state.get("original_title") or state.get("objective") or task_id
                    ).splitlines()[0][:160],
                    "phase": str(state["phase"]),
                    "next_action": str(state["next_action"]),
                    "updated_at": str(state["updated_at"]),
                    "recovery_file": str(
                        (task_dir / module.VIEW_FILES["recovery"]).resolve()
                    ),
                    "_relevance": str(task_prompt_relevance(state, prompt, root)),
                }
            )
        except Exception:
            invalid += 1
    if directed_match:
        tasks = [task for task in tasks if task["task_id"].lower() == directed_task_id]

    tasks.sort(
        key=lambda item: (int(item["_relevance"]), item["updated_at"]),
        reverse=True,
    )
    selected = tasks[:MAX_ACTIVE_TASKS]
    for task in selected:
        task.pop("_relevance", None)
    return selected, invalid, stale


def directed_task_is_completed(root: Path, prompt: str) -> bool:
    directed_match = DIRECTED_TASK_RE.search(prompt)
    if not directed_match:
        return False
    task_dir = root / STATE_RELATIVE / "已完成" / directed_match.group(1).lower()
    module = load_checkpoint_module(root)
    if module is None or not task_dir.is_dir():
        return False
    try:
        state = module.validate_bundle(task_dir)
    except Exception:
        return False
    return (
        str(state.get("status") or "") == "completed"
        and str(state.get("phase") or "") == "completed"
        and not state.get("pending")
        and not state.get("blockers")
    )


def likely_requires_continuity(prompt: str) -> bool:
    normalized = " ".join(prompt.split()).lower()
    if not normalized:
        return False
    if OVERFLOW_RECOVERY_RE.search(normalized):
        return True
    if any(signal.lower() in normalized for signal in EXPLICIT_SIGNALS):
        return True
    if not ACTION_RE.search(normalized):
        return False
    phase_hits = sum(1 for signal in PHASE_SIGNALS if signal in normalized)
    artifact_hits = sum(1 for signal in ARTIFACT_SIGNALS if signal in normalized)
    scope_hits = sum(1 for signal in SCOPE_SIGNALS if signal in normalized)
    numbered_steps = len(re.findall(r"(?:^|\s)(?:\d+[.)、]|[-*])\s*", prompt))
    substantial_artifact = (
        artifact_hits >= 1 and scope_hits >= 2 and len(normalized) >= 40
    )
    return (
        phase_hits >= 2
        or numbered_steps >= 3
        or len(normalized) >= 500
        or substantial_artifact
    )


def explicitly_requests_recovery(prompt: str) -> bool:
    normalized = " ".join(prompt.split()).lower()
    return bool(OVERFLOW_RECOVERY_RE.search(normalized)) or bool(
        DIRECTED_TASK_RE.search(normalized)
    ) or any(
        signal.lower() in normalized for signal in RECOVERY_SIGNALS
    )


def has_directed_authorization(prompt: str) -> bool:
    """Recognize an explicit authorization carried by a directed resume request."""
    return bool(DIRECTED_TASK_RE.search(prompt)) and bool(
        EXPLICIT_AUTHORIZATION_RE.search(prompt)
    )


def build_additional_context(event: dict[str, Any], root: Path) -> str:
    event_name = str(event.get("hook_event_name") or "SessionStart")
    session_source = str(event.get("source") or "")
    prompt = str(event.get("prompt") or "")
    explicit_recovery = event_name == "UserPromptSubmit" and explicitly_requests_recovery(prompt)
    should_scan = event_name == "SessionStart" or explicit_recovery
    tasks, invalid, stale = active_tasks(root, prompt) if should_scan else ([], 0, 0)
    lines: list[str] = []

    if event_name == "SessionStart" and session_source == "compact" and tasks:
        lines.append(
            "CONTEXT_CONTINUITY compaction_handoff=conditional; the first native compaction is advisory. Continue the current accepted phase when the summary preserves the objective, pending work, and decisive evidence. Hand off only after a second compaction under the same acceptance contract, lost required detail, or another circuit breaker."
        )
    elif event_name == "SessionStart" and tasks:
        lines.append(
            "CONTEXT_CONTINUITY active=yes; restore details only when the prompt names the task, path, or recovery intent."
        )
        for task in tasks:
            lines.append(f"- {task['task_id']} | original_title={task['original_title']}")
    elif explicit_recovery and tasks:
        lines.append(
            "Context Continuity: related work must validate its checkpoint and recovery package before continuing."
        )
        for task in tasks:
            lines.append(
                f"- {task['task_id']} | original_title={task['original_title']} | phase={task['phase']} | next={task['next_action'][:160]} | recovery={task['recovery_file']}"
            )
    if invalid:
        lines.append(
            f"Context Continuity warning: {invalid} active checkpoint bundle(s) failed validation and must be reviewed before use."
        )
    if stale and event_name == "SessionStart":
        lines.append(
            f"Context Continuity inventory: {stale} checkpoint(s) have been inactive for more than {STALE_TASK_DAYS} days; exclude them from generic recovery. Directed recovery by exact task id remains available."
        )

    if event_name == "UserPromptSubmit" and likely_requires_continuity(prompt):
        lines.append(
            "Context Continuity admission: this request likely needs $context-continuity. Initialize a checkpoint before the first material edit; if scope expanded during the conversation, initialize before further edits."
        )
        if not directed_task_is_completed(root, prompt):
            lines.append(DIRECTED_HANDOFF_POLICY)

    if event_name == "UserPromptSubmit" and has_directed_authorization(prompt):
        lines.append(DIRECTED_AUTHORIZATION_POLICY)

    if event_name == "UserPromptSubmit":
        serena_project = serena_project_for_prompt(prompt, root)
        if serena_project is not None:
            lines.append(
                f"CONTEXT_SERENA project={serena_project}; activate this exact path and use only "
                "configuration plus read-only symbols/references/patterns. Never activate the "
                "repository root or use Serena edit/shell/file/onboarding/memory tools."
            )

    return "\n".join(lines)


def hook_output(event_name: str, additional_context: str) -> dict[str, Any]:
    output: dict[str, Any] = {"continue": True, "suppressOutput": True}
    if additional_context:
        output["hookSpecificOutput"] = {
            "hookEventName": event_name,
            "additionalContext": additional_context,
        }
    return output


def main() -> int:
    event = read_event()
    event_name = str(event.get("hook_event_name") or "SessionStart")
    root = find_repo_root(str(event.get("cwd") or ""))
    context = build_additional_context(event, root)
    print(json.dumps(hook_output(event_name, context), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
