from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate-skills-with-skillspector.py"
SPEC = importlib.util.spec_from_file_location("validate_skills_with_skillspector_risk", SCRIPT)
assert SPEC and SPEC.loader
mod = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = mod
SPEC.loader.exec_module(mod)

FAIL = {"CRITICAL", "HIGH"}


def findings(report: dict, allowlist: list | None = None):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "r.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        return mod.report_findings("s", path, FAIL, allowlist or [])


def issue(severity: str, issue_id: str = "X1") -> dict:
    return {"id": issue_id, "severity": severity, "pattern": "p", "location": {"file": "SKILL.md", "start_line": 1}}


class RiskSeverityTests(unittest.TestCase):
    def test_critical_risk_with_no_issue_blocks(self) -> None:
        _, blockers, _, warnings = findings({"risk_assessment": {"severity": "CRITICAL", "score": 99}, "issues": []})
        self.assertEqual(blockers, 1)
        self.assertTrue(any(w.startswith("RISK CRITICAL") for w in warnings))

    def test_risk_above_every_issue_blocks(self) -> None:
        allow = [{"skill": "s", "id": "X1", "file": "SKILL.md", "pattern": "p"}]
        report = {"risk_assessment": {"severity": "CRITICAL"}, "issues": [issue("HIGH")]}
        self.assertEqual(findings(report, allow)[1], 1)

    def test_risk_explained_by_an_allowlisted_issue_passes(self) -> None:
        allow = [{"skill": "s", "id": "X1", "file": "SKILL.md", "pattern": "p"}]
        report = {"risk_assessment": {"severity": "HIGH"}, "issues": [issue("HIGH")]}
        self.assertEqual(findings(report, allow)[1:3], (0, 1))

    def test_risk_accepted_by_the_allowlist_passes(self) -> None:
        allow = [{"skill": "s", "id": "RISK", "severity": "CRITICAL", "reason": "reviewed"}]
        report = {"risk_assessment": {"severity": "CRITICAL"}, "issues": []}
        self.assertEqual(findings(report, allow)[1:3], (0, 1))

    def test_risk_below_the_fail_set_never_blocks(self) -> None:
        self.assertEqual(findings({"risk_assessment": {"severity": "MEDIUM"}, "issues": []})[1], 0)


if __name__ == "__main__":
    unittest.main()
