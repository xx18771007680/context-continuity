from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPOSITORY_ROOT / "src" / "context_continuity" / "config.py"
SPEC = importlib.util.spec_from_file_location("context_continuity_config", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ContextConfigTests(unittest.TestCase):
    def test_applies_context_policy_without_changing_other_settings(self) -> None:
        original = """model_context_window = 1000000
model_reasoning_effort = "low"

[features]
hooks = true
"""

        updated, changed = MODULE.apply_policy(original)

        self.assertTrue(changed)
        self.assertIn("model_auto_compact_token_limit = 600000", updated)
        self.assertIn('model_auto_compact_token_limit_scope = "total"', updated)
        self.assertIn('model_reasoning_effort = "low"', updated)
        self.assertIn("[features]\nhooks = true", updated)


    def test_context_policy_is_idempotent_and_replaces_drift(self) -> None:
        drifted = """model_context_window = 1000000
model_auto_compact_token_limit = 900000
model_auto_compact_token_limit_scope = "input"
"""

        updated, changed = MODULE.apply_policy(drifted)
        repeated, changed_again = MODULE.apply_policy(updated)

        self.assertTrue(changed)
        self.assertIn("model_auto_compact_token_limit = 600000", updated)
        self.assertIn('model_auto_compact_token_limit_scope = "total"', updated)
        self.assertFalse(changed_again)
        self.assertEqual(repeated, updated)
