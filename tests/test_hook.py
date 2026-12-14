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
