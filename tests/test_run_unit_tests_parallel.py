from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run-unit-tests-parallel.py"

PASSING = """import unittest

class T(unittest.TestCase):
    def test_a(self):
        self.assertTrue(True)

    def test_b(self):
        self.assertTrue(True)
"""

FAILING = """import unittest

class T(unittest.TestCase):
    def test_fails(self):
        self.assertEqual(1, 2, "deliberate failure marker")
"""

EMPTY = "VALUE = 1\n"


class RunUnitTestsParallelTests(unittest.TestCase):
    def run_suite(self, files: dict[str, str]) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            for name, body in files.items():
                (Path(tmp) / name).write_text(body, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(SCRIPT), "--start-dir", tmp, "--jobs", "2"],
                text=True, capture_output=True, check=False, timeout=120,
            )

    def test_counts_tests_across_modules(self):
        result = self.run_suite({"test_one.py": PASSING, "test_two.py": PASSING})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK: ran 4 tests in 2 modules", result.stdout)

    def test_failing_module_fails_run_and_shows_its_output(self):
        result = self.run_suite({"test_one.py": PASSING, "test_bad.py": FAILING})
        self.assertEqual(result.returncode, 1)
        self.assertIn("deliberate failure marker", result.stdout)
        self.assertIn("test_bad", result.stderr)

    def test_module_without_tests_fails_run(self):
        result = self.run_suite({"test_one.py": PASSING, "test_empty.py": EMPTY})
        self.assertEqual(result.returncode, 1)
        self.assertIn("test_empty", result.stderr)

    def test_no_modules_fails(self):
        result = self.run_suite({})
        self.assertEqual(result.returncode, 1)


if __name__ == "__main__":
    unittest.main()
