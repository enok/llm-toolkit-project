from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKIP = shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".tmp-lane")
TIER_MODEL = {"light": "haiku", "standard": "sonnet", "deep": "opus"}


def frontmatter(path: Path) -> dict:
    block = path.read_text(encoding="utf-8").split("---", 2)[1]
    return {k.strip(): v.strip() for k, _, v in (line.partition(":") for line in block.splitlines()) if k.strip()}


class SubagentModelPinningTests(unittest.TestCase):
    """A specialist never inherits the session model: its model is the one of its tier."""

    def test_every_specialist_pins_its_tier_model(self) -> None:
        for path in sorted((REPO_ROOT / "tool-subagents").glob("*.md")):
            if path.name == "README.md":
                continue
            meta = frontmatter(path)
            with self.subTest(agent=path.stem):
                if path.stem == "agent-orchestrator":
                    self.assertEqual(meta.get("model"), "inherit")
                    continue
                self.assertIn(meta.get("tier"), TIER_MODEL)
                self.assertEqual(meta.get("model"), TIER_MODEL[meta["tier"]])
                self.assertIn(meta.get("effort"), {"low", "medium", "high"})

    @unittest.skipUnless(shutil.which("node"), "node is required to run the validator")
    def test_validator_rejects_inherit_and_tier_mismatch(self) -> None:
        cases = {
            "model: inherit": "runs the agent on the session model",
            "model: opus": "does not match tier",
        }
        for replacement, needle in cases.items():
            with self.subTest(replacement=replacement), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "repo"
                shutil.copytree(REPO_ROOT, root, ignore=SKIP)
                target = root / "tool-subagents" / "verifier.md"
                target.write_text(re.sub(r"(?m)^model:.*$", replacement, target.read_text(encoding="utf-8"), count=1),
                                  encoding="utf-8")
                env = dict(os.environ, SKIP_SECURITY_CHECK_TOOLKIT="1")
                result = subprocess.run(["node", str(root / "scripts" / "validate-specialist-agent.js"),
                                         "--subagents-check"], cwd=root, capture_output=True, text=True,
                                        timeout=300, env=env)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(needle, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
