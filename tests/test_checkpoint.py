from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPOSITORY_ROOT / "src" / "context_continuity" / "checkpoint.py"


class ContextCheckpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "state"

    def run_cli(self, *arguments: str, expected: int = 0) -> subprocess.CompletedProcess[str]:
        command = [sys.executable, str(SCRIPT), "--root", str(self.root), *arguments]
        result = subprocess.run(command, text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, expected, result.stderr or result.stdout)
        return result

    def init_task(self, task_id: str = "task-20261001-test01") -> dict[str, object]:
        result = self.run_cli(
            "init",
            "--task-id",
            task_id,
            "--title",
            "Keep the original fixture title",
            "--objective",
            "Deliver a verified fixture result",
            "--acceptance",
            "Targeted checks pass",
            "--scope",
            "Only the isolated fixture",
            "--constraint",
            "Do not broaden permissions",
            "--pending",
            "Inspect the fixture",
            "--next-action",
            "Inspect the fixture",
        )
        return json.loads(result.stdout)

    def test_init_creates_valid_private_bundle(self) -> None:
        payload = self.init_task()
        task_dir = Path(str(payload["task_dir"]))
        self.assertEqual(
            {"任务卡.md", "进度.md", "证据.md", "恢复包.md", "state.json"},
            {path.name for path in task_dir.iterdir()},
        )
        for path in task_dir.iterdir():
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.run_cli("validate", "--task-id", str(payload["task_id"]))
        state = json.loads((task_dir / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["original_title"], "Keep the original fixture title")
        self.assertIn(
            "原始任务标题：Keep the original fixture title",
            (task_dir / "恢复包.md").read_text(encoding="utf-8"),
        )

    def test_original_title_is_immutable_across_checkpoints(self) -> None:
        payload = self.init_task("task-20261001-title01")
        task_id = str(payload["task_id"])
        self.run_cli(
            "checkpoint",
            "--task-id",
            task_id,
            "--phase",
            "verification",
            "--next-action",
            "Run the renamed phase",
        )
        state_path = self.root / "进行中" / task_id / "state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(state["original_title"], "Keep the original fixture title")

    def test_agent_assignment_survives_recovery_and_reconciliation(self) -> None:
        payload = self.init_task("task-20261001-team01")
        task_id = str(payload["task_id"])
        self.run_cli(
            "team", "--task-id", task_id, "--agent-id", "researcher",
            "--role", "Research", "--assignment", "Inspect the fixture",
            "--status", "running", "--next-action", "Check the fixture",
            "--evidence", "none recorded",
        )
        task_dir = Path(str(payload["task_dir"]))
        recovery = (task_dir / "恢复包.md").read_text(encoding="utf-8")
        self.assertIn("researcher", recovery)
        self.assertIn("上次记录，不代表当前仍在运行", recovery)
        self.assertIn("Check the fixture", recovery)
        self.run_cli("validate", "--task-id", task_id)
        self.run_cli(
            "team", "--task-id", task_id, "--agent-id", "researcher",
            "--status", "completed", "--next-action", "No remaining work",
            "--evidence", "Fixture inspection verified",
        )
        state = json.loads((task_dir / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["team"][0]["status"], "completed")
        self.assertEqual(state["team"][0]["assignment"], "Inspect the fixture")
        self.run_cli("validate", "--task-id", task_id)

    def test_checkpoint_evidence_and_completion(self) -> None:
        payload = self.init_task("task-20261001-test02")
        task_id = str(payload["task_id"])
        self.run_cli(
            "checkpoint",
            "--task-id",
            task_id,
            "--phase",
            "verification",
            "--complete",
            "Inspect the fixture",
            "--set-pending",
            "Run checks",
            "--next-action",
            "Run checks",
        )
        self.run_cli(
            "evidence",
            "--task-id",
            task_id,
            "--kind",
            "test",
            "--summary",
            "Fixture checks passed: 3 cases",
        )
        self.run_cli(
            "checkpoint",
            "--task-id",
            task_id,
            "--complete",
            "Run checks",
            "--clear-pending",
            "--clear-blockers",
            "--status",
            "completed",
            "--next-action",
            "Archive the completed checkpoint",
        )
        archive = self.run_cli("archive", "--task-id", task_id)
        archive_payload = json.loads(archive.stdout)
        self.assertIn("已完成", str(archive_payload["task_dir"]))
        self.run_cli("validate", "--task-id", task_id)

    def test_completed_state_rejects_pending_work(self) -> None:
        payload = self.init_task("task-20261001-test03")
        self.run_cli(
            "checkpoint",
            "--task-id",
            str(payload["task_id"]),
            "--status",
            "completed",
            expected=2,
        )

    def test_secret_pattern_is_rejected_before_write(self) -> None:
        result = self.run_cli(
            "init",
            "--task-id",
            "task-20261001-test04",
            "--objective",
            "Use api_key=abcd1234secretvalue",
            "--acceptance",
            "Checks pass",
            "--next-action",
            "Inspect fixture",
            expected=2,
        )
        self.assertIn("credential material", result.stderr)
        self.assertFalse((self.root / "进行中" / "task-20261001-test04").exists())

    def test_tampered_view_fails_validation(self) -> None:
        payload = self.init_task("task-20261001-test05")
        task_dir = Path(str(payload["task_dir"]))
        with (task_dir / "进度.md").open("a", encoding="utf-8") as handle:
            handle.write("\nmodified\n")
        result = self.run_cli(
            "validate", "--task-id", str(payload["task_id"]), expected=2
        )
        self.assertIn("hash mismatch", result.stderr)

    def test_path_traversal_task_id_is_rejected(self) -> None:
        self.run_cli(
            "init",
            "--task-id",
            "../escape",
            "--objective",
            "Deliver a fixture",
            "--acceptance",
            "Checks pass",
            "--next-action",
            "Inspect fixture",
            expected=2,
        )
        self.assertFalse((Path(self.temp.name) / "escape").exists())

    def test_concurrent_evidence_updates_do_not_lose_state(self) -> None:
        payload = self.init_task("task-20261001-test06")
        task_id = str(payload["task_id"])
        processes = []
        for index in range(8):
            command = [
                sys.executable,
                str(SCRIPT),
                "--root",
                str(self.root),
                "evidence",
                "--task-id",
                task_id,
                "--kind",
                "concurrency",
                "--summary",
                f"Concurrent evidence entry {index}",
            ]
            processes.append(
                subprocess.Popen(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            )
        for process in processes:
            stdout, stderr = process.communicate(timeout=10)
            self.assertEqual(process.returncode, 0, stderr or stdout)
        state_path = self.root / "进行中" / task_id / "state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(len(state["evidence"]), 8)
        self.assertEqual(state["revision"], 9)
        self.run_cli("validate", "--task-id", task_id)

    def test_invalid_metadata_is_rejected_safely(self) -> None:
        payload = self.init_task("task-20261001-test07")
        task_id = str(payload["task_id"])
        state_path = self.root / "进行中" / task_id / "state.json"
        original = json.loads(state_path.read_text(encoding="utf-8"))

        invalid_time = dict(original)
        invalid_time["created_at"] = "not-a-timestamp"
        state_path.write_text(json.dumps(invalid_time), encoding="utf-8")
        result = self.run_cli("validate", "--task-id", task_id, expected=2)
        self.assertIn("absolute UTC timestamp", result.stderr)

        invalid_files = dict(original)
        invalid_files["files"] = {"task_card": "unexpected.md"}
        state_path.write_text(json.dumps(invalid_files), encoding="utf-8")
        result = self.run_cli("validate", "--task-id", task_id, expected=2)
        self.assertIn("file mapping is invalid", result.stderr)


if __name__ == "__main__":
    unittest.main()
