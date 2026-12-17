from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "scan-llm-surface-security.py"


def scan(root: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(SCRIPT), "--root", root],
                          capture_output=True, text=True, check=False)


class ScanRootTests(unittest.TestCase):
    def test_missing_root_is_an_error_not_a_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = scan(str(Path(tmp) / "missing"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("not a directory", result.stderr)

    def test_root_without_llm_surfaces_is_an_error_not_a_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = scan(tmp)
        self.assertEqual(result.returncode, 2)
        self.assertIn("no LLM surface files", result.stderr)

    def test_clean_surface_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "docs").mkdir()
            (Path(tmp) / "docs" / "note.md").write_text("# Note\n\nPlain guidance.\n", encoding="utf-8")
            result = scan(tmp)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
