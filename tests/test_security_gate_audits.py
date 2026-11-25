"""Pins how scripts/security-check-toolkit.sh calls pip-audit and the commit secrets scanners.

Fake scanners on PATH log their arguments, so the test checks the calls without network access.
"""

from datetime import datetime, timezone
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "security-check-toolkit.sh"
FAKE_TOOL = '#!/bin/sh\nprintf "%s %s\\n" "$(basename "$0")" "$*" >> "$FAKE_TOOL_LOG"\nexit 0\n'
# grype gets its accepted advisories in a temporary config file, so its fake logs that file too.
FAKE_GRYPE = FAKE_TOOL.replace("exit 0", '[ "$2" = "--config" ] && cat "$3" >> "$FAKE_TOOL_LOG"\nexit 0')


@unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "needs bash on a POSIX system")
class SecurityGateAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        bin_dir = tmp / "bin"
        bin_dir.mkdir()
        for tool in ("pip-audit", "gitleaks", "trufflehog", "clamscan"):
            fake = bin_dir / tool
            fake.write_text(FAKE_TOOL, encoding="utf-8")
            fake.chmod(0o755)
        # A docker without a daemon: no secret scan may depend on it.
        docker = bin_dir / "docker"
        docker.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        docker.chmod(0o755)
        grype = bin_dir / "grype"
        grype.write_text(FAKE_GRYPE, encoding="utf-8")
        grype.chmod(0o755)
        cls.log = tmp / "calls.log"
        env = dict(os.environ)
        env["PATH"] = f"{bin_dir}:/usr/bin:/bin"
        env["FAKE_TOOL_LOG"] = str(cls.log)
        env["SECURITY_ALLOW_ALL_SKIPPED"] = "1"
        env["SECURITY_ALLOW_NO_SCANNER_SIGNAL"] = "1"
        env["SECURITY_GIT_BASE"] = "HEAD"
        env["SECURITY_REQUIRED_CHECKS"] = (
            "KB image dependency audit with pip-audit, Python requirements audit with pip-audit, "
            "Commit secrets scan with gitleaks, Commit secrets scan with trufflehog, "
            "Vulnerability match with grype, Secrets scan with trufflehog, "
            "Git history secrets scan with trufflehog, Malware scan with ClamAV"
        )
        cls.result = subprocess.run(
            ["bash", str(SCRIPT)], cwd=REPO_ROOT, env=env,
            capture_output=True, text=True, timeout=600,
        )
        cls.out = cls.result.stdout + cls.result.stderr
        cls.calls = cls.log.read_text(encoding="utf-8").splitlines() if cls.log.exists() else []

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def call_for(self, tool, needle):
        matches = [c for c in self.calls if c.startswith(tool + " ") and needle in c]
        self.assertTrue(matches, f"no {tool} call with {needle!r}; calls: {self.calls}")
        return matches[0]

    def test_required_audits_and_commit_scans_pass(self):
        self.assertIn("All required checks passed (SECURITY_REQUIRED_CHECKS).", self.out, self.out[-3000:])

    def test_trufflehog_needs_no_docker_and_fails_on_findings(self):
        self.assertIn("--fail", self.call_for("trufflehog filesystem", "scripts"))
        history = [c for c in self.calls if c.startswith("trufflehog git ") and "--since-commit" not in c]
        self.assertEqual(1, len(history), self.calls)
        self.assertIn("--fail", history[0])

    def test_clamav_scans_the_scoped_paths(self):
        self.assertIn("scripts", self.call_for("clamscan", "--recursive --infected"))

    def test_hash_lock_is_audited_as_locked_with_its_ignore_list(self):
        call = self.call_for("pip-audit", "kb/service/requirements.lock")
        self.assertIn("--disable-pip --require-hashes", call)
        self.assertIn("--ignore-vuln PYSEC-2026-311", call)

    def test_ci_tool_locks_use_their_own_ignore_list(self):
        call = self.call_for("pip-audit", ".github/requirements/semgrep.lock")
        self.assertIn("--require-hashes", call)
        self.assertIn("--ignore-vuln CVE-2026-132276", call)
        self.assertNotIn("PYSEC-2026-311", call)

    def test_fully_pinned_file_is_audited_pin_by_pin(self):
        call = self.call_for("pip-audit", "skills/document-conversion/scripts/requirements.txt")
        self.assertIn("--disable-pip --no-deps", call)
        self.assertIn("--ignore-vuln CVE-2026-137940", call)

    def test_grype_reads_the_accepted_advisories(self):
        # grype rejects a config file whose extension is not .yaml.
        self.assertRegex(self.call_for("grype", "--config"), r"dir:\. --config \S+\.yaml --fail-on medium")
        today = datetime.now(timezone.utc).date().isoformat()
        accepted = set()
        for folder in ("kb/service", ".github/requirements", "skills/document-conversion/scripts"):
            text = (REPO_ROOT / folder / "audit-ignore.txt").read_text(encoding="utf-8")
            accepted.update(i for i, day in re.findall(r"^([A-Z]\S+) .*review by (\S+)$", text, re.M) if day > today)
        listed = {c.split(": ")[1] for c in self.calls if c.startswith("  - vulnerability: ")}
        self.assertEqual(accepted, listed)

    def test_range_requirements_are_resolved(self):
        call = self.call_for("pip-audit", "scripts/pdf-verify-requirements.txt")
        self.assertNotIn("--disable-pip", call)

    def test_commit_scans_cover_base_to_head(self):
        base = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
        self.assertIn(f"--log-opts={base}..HEAD", self.call_for("gitleaks git", "--log-opts"))
        self.assertIn(f"--since-commit {base} --branch HEAD", self.call_for("trufflehog git", "--since-commit"))


@unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "needs bash on a POSIX system")
class CommitScanWithoutBaseTests(unittest.TestCase):
    def test_commit_scans_skip_without_a_base(self):
        env = dict(os.environ)
        env["PATH"] = "/usr/bin:/bin"
        env["SECURITY_ALLOW_ALL_SKIPPED"] = "1"
        env["SECURITY_ALLOW_NO_SCANNER_SIGNAL"] = "1"
        env.pop("SECURITY_GIT_BASE", None)
        env.pop("SECURITY_REQUIRED_CHECKS", None)
        result = subprocess.run(
            ["bash", str(SCRIPT)], cwd=REPO_ROOT, env=env,
            capture_output=True, text=True, timeout=600,
        )
        out = result.stdout + result.stderr
        self.assertEqual(0, result.returncode, out[-2000:])
        self.assertIn("==> Commit secrets scan with gitleaks\nSKIP: SECURITY_GIT_BASE is unset", out)


if __name__ == "__main__":
    unittest.main()
