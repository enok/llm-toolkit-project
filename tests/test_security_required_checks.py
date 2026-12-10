"""Pins SECURITY_REQUIRED_CHECKS in scripts/security-check-toolkit.sh: a required check that did not pass fails the gate."""

from pathlib import Path
import os
import shutil
import subprocess
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "security-check-toolkit.sh"


@unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "needs bash on a POSIX system")
class RequiredChecksTests(unittest.TestCase):
    def test_a_required_check_that_did_not_pass_fails_the_gate(self):
        env = dict(os.environ)
        # Keep external scanners off PATH so the run is quick and their checks are skipped.
        env["PATH"] = "/usr/bin:/bin"
        env["SECURITY_ALLOW_ALL_SKIPPED"] = "1"
        env["SECURITY_ALLOW_NO_SCANNER_SIGNAL"] = "1"
        env["SECURITY_REQUIRED_CHECKS"] = "Cloud-sync duplicate file check, No such check"
        result = subprocess.run(
            ["bash", str(SCRIPT)], cwd=REPO_ROOT, env=env,
            capture_output=True, text=True, timeout=600,
        )
        out = result.stdout + result.stderr
        self.assertEqual(1, result.returncode, out[-2000:])
        self.assertIn("required check did not pass (skipped, failed, or unknown name): No such check", out)
        self.assertNotIn("unknown name): Cloud-sync duplicate file check", out)
        self.assertIn("FAILED: 1 required check(s) did not pass", out)


if __name__ == "__main__":
    unittest.main()
