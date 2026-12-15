from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPOSITORY_ROOT / "hooks" / "continuity_guard.py"
SPEC = importlib.util.spec_from_file_location("continuity_guard", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ContinuityHookTests(unittest.TestCase):
    def test_large_multiphase_request_is_admitted(self) -> None:
        prompt = "Implement the feature, run tests, verify it in a browser, and document recovery."
        self.assertTrue(MODULE.likely_requires_continuity(prompt))


    def test_short_question_is_not_admitted(self) -> None:
        self.assertFalse(MODULE.likely_requires_continuity("What does this function return?"))


    def test_hook_output_is_bounded_and_structured(self) -> None:
        result = MODULE.hook_output("SessionStart", "CONTEXT_CONTINUITY active=yes")
        self.assertTrue(result["continue"])
        self.assertTrue(result["suppressOutput"])
        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertIn("CONTEXT_CONTINUITY", result["hookSpecificOutput"]["additionalContext"])

    def test_directed_resume_with_explicit_authorization_is_recognized(self) -> None:
        prompt = (
            "I explicitly authorize exactly one run and no retries.\n"
            "继续指定任务：task-20261215-example"
        )
        self.assertTrue(MODULE.has_directed_authorization(prompt))

        context = MODULE.build_additional_context(
            {"hook_event_name": "UserPromptSubmit", "prompt": prompt},
            REPOSITORY_ROOT,
        )
        self.assertIn("authorization candidate", context)
        self.assertIn("continue without asking again", context)

    def test_resume_without_explicit_authorization_is_not_authorized(self) -> None:
        self.assertFalse(
            MODULE.has_directed_authorization(
                "继续指定任务：task-20261215-example\nValidate and continue."
            )
        )

    def test_handoff_policy_prevents_authorization_request_loop(self) -> None:
        context = MODULE.build_additional_context(
            {
                "hook_event_name": "UserPromptSubmit",
                "prompt": "Implement authorization recovery, test it, and document verification.",
            },
            REPOSITORY_ROOT,
        )
        self.assertIn("do not emit a /clear handoff", context)
        self.assertIn("Never invent authorization text", context)
