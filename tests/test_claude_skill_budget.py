"""install-global-surfaces.sh --claude-skill-budget: opt-in edit of ~/.claude/settings.json.

Runs the real script against a scratch HOME, never the real one.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALL = ROOT / "scripts" / "install-global-surfaces.sh"
KEY = "SLASH_COMMAND_TOOL_CHAR_BUDGET"


@unittest.skipUnless(shutil.which("bash") and shutil.which("python3"), "bash and python3 are required")
class ClaudeSkillBudgetTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        (self.home / ".claude").mkdir()
        self.settings = self.home / ".claude" / "settings.json"

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["bash", str(INSTALL), "--home", str(self.home), "--tools", "claude", *args],
            capture_output=True, text=True, check=False,
        )

    def test_without_the_flag_settings_are_never_touched(self) -> None:
        self.assertEqual(self._run("--apply").returncode, 0)
        self.assertFalse(self.settings.exists())

    def test_plan_changes_nothing(self) -> None:
        self.settings.write_text('{"hooks": {}}\n', encoding="utf-8")
        out = self._run("--claude-skill-budget", "60000")
        self.assertEqual(out.returncode, 0)
        self.assertIn("updated", out.stdout)
        self.assertEqual(self.settings.read_text(encoding="utf-8"), '{"hooks": {}}\n')

    def test_apply_keeps_other_keys_backs_up_and_is_idempotent(self) -> None:
        self.settings.write_text('{"hooks": {"x": 1}, "env": {"A": "b"}}\n', encoding="utf-8")
        self.assertEqual(self._run("--claude-skill-budget", "60000", "--apply").returncode, 0)
        data = json.loads(self.settings.read_text(encoding="utf-8"))
        self.assertEqual(data, {"hooks": {"x": 1}, "env": {"A": "b", KEY: "60000"}})
        self.assertEqual(len(list(self.settings.parent.glob("settings.json.bak-*"))), 1)
        again = self._run("--claude-skill-budget", "60000", "--apply")
        self.assertIn("unchanged", again.stdout)

    def test_invalid_json_is_blocked_and_left_alone(self) -> None:
        self.settings.write_text("not json", encoding="utf-8")
        out = self._run("--claude-skill-budget", "5", "--apply")
        self.assertEqual(out.returncode, 1)
        self.assertIn("blocked", out.stdout)
        self.assertEqual(self.settings.read_text(encoding="utf-8"), "not json")

    def test_rejects_a_non_number(self) -> None:
        self.assertEqual(self._run("--claude-skill-budget", "abc").returncode, 2)


if __name__ == "__main__":
    unittest.main()
