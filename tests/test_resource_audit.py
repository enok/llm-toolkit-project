from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "resource_audit.py"
SPEC = importlib.util.spec_from_file_location("resource_audit", SCRIPT)
assert SPEC and SPEC.loader
audit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audit
SPEC.loader.exec_module(audit)

HEADER = "resource,kind,date,model,winner,margin,with_passed,plain_passed,of,decision,evidence,note\n"
TODAY = "2026-12-13"


class AuditCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        for rel in (
            "skills/alpha/SKILL.md",
            "skills/beta/SKILL.md",
            "workflows/flow-one.md",
            "workflows/README.md",
            "rules/rule-one.md",
            "rules/README.md",
            "tool-subagents/agent-one.md",
            "integrations/tool-one.md",
        ):
            path = self.repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# x\n", encoding="utf-8")
        retro_dst = self.repo / audit.RETRO
        retro_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / audit.RETRO, retro_dst)

    def write_ledger(self, lines):
        path = self.repo / audit.DEFAULT_LEDGER
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(HEADER + "".join(line + "\n" for line in lines), encoding="utf-8")

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = audit.main(["--repo", str(self.repo), *args])
        return code, out.getvalue(), err.getvalue()

    def standard_ledger(self):
        self.write_ledger([
            "skills/alpha,skill,2026-11-27,opus,with,clear,8,5,8,keep,b1,",
            "skills/beta/SKILL.md,skill,2026-11-27,claude-opus-5-5,tie,none,7,7,8,keep-slim,b1,",
            "workflows/flow-one.md,workflow,2026-12-01,claude-opus-5-5,plain,slight,6,7,8,keep-slim,b1,",
            "workflows/flow-one.md,workflow,2026-11-01,opus,with,clear,8,4,8,keep,b0,older row",
            "rules/rule-one.md,rule,2026-11-26,,exempt,,,,,exempt,owner,",
            "integrations/tool-one.md,integration,2026-11-27,opus,plain,clear,,5,5,remove,probe,",
            "skills/gone,skill,2026-11-27,opus,plain,clear,6,8,8,remove,b1,removed later",
        ])


class InventoryTests(AuditCase):
    def test_inventory_lists_kinds_and_skips_readmes(self):
        items = {i["resource"]: i["kind"] for i in audit.inventory(self.repo)}
        self.assertEqual(items["skills/alpha"], "skill")
        self.assertEqual(items["tool-subagents/agent-one.md"], "agent")
        self.assertNotIn("workflows/README.md", items)
        self.assertNotIn("rules/README.md", items)
        self.assertEqual(len(items), 6)

    def test_latest_row_wins_and_skill_keys_are_normalised(self):
        self.standard_ledger()
        latest = audit.latest_rows(audit.load_ledger(self.repo / audit.DEFAULT_LEDGER))
        self.assertEqual(latest["workflows/flow-one.md"]["date"], "2026-12-01")
        self.assertIn("skills/beta", latest)


class PlanTests(AuditCase):
    def test_plan_orders_unchecked_then_mistakes_then_model_then_age(self):
        self.standard_ledger()
        rows = audit.load_ledger(self.repo / audit.DEFAULT_LEDGER)
        usage = [{"resource": "workflows/flow-one.md", "mistakes": 2, "severe": 1, "last_seen": "2026-12-05"}]
        batch = audit.plan(self.repo, rows, "claude-opus-5-5", TODAY, 10, 90, usage)
        order = [b["resource"] for b in batch]
        self.assertEqual(order[0], "tool-subagents/agent-one.md")  # never checked
        self.assertEqual(order[1], "integrations/tool-one.md")  # probe only
        self.assertEqual(order[2], "workflows/flow-one.md")  # usage mistakes
        self.assertEqual(order[3], "skills/alpha")  # raced on another model
        exempt = [b for b in batch if b["resource"] == "rules/rule-one.md"][0]
        self.assertEqual(exempt["action"], "improve-only")

    def test_mistakes_older_than_the_last_check_do_not_raise_priority(self):
        self.standard_ledger()
        rows = audit.load_ledger(self.repo / audit.DEFAULT_LEDGER)
        usage = [{"resource": "workflows/flow-one.md", "mistakes": 2, "severe": 0, "last_seen": "2026-11-15"}]
        batch = audit.plan(self.repo, rows, "claude-opus-5-5", TODAY, 10, 90, usage)
        flow = [b for b in batch if b["resource"] == "workflows/flow-one.md"][0]
        self.assertTrue(flow["reason"].startswith("rotation"))

    def test_budget_limits_the_batch_and_cli_rejects_zero(self):
        self.standard_ledger()
        code, out, _err = self.run_cli("plan", "--model", "claude-opus-5-5", "--today", TODAY, "--budget", "2", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)["batch"]), 2)
        code, _out, err = self.run_cli("plan", "--model", "m", "--budget", "0")
        self.assertEqual(code, 2)
        self.assertIn("--budget", err)


class MetricsTests(AuditCase):
    def test_summary_pools_expectations_and_counts_races(self):
        rows = [
            {"winner": "with", "with_passed": "8", "plain_passed": "4", "of": "8"},
            {"winner": "plain", "with_passed": "6", "plain_passed": "8", "of": "8"},
        ]
        s = audit.summarize(rows)
        self.assertAlmostEqual(s["with_rate"], 14 / 16)
        self.assertAlmostEqual(s["plain_rate"], 12 / 16)
        self.assertAlmostEqual(s["relative_lift"], (14 - 12) / 12)
        self.assertEqual((s["wins"], s["ties"], s["losses"]), (1, 0, 1))
        self.assertEqual(s["sign_p"], 1.0)

    def test_wilson_and_sign_test_edges(self):
        self.assertEqual(audit.wilson(0, 0), (0.0, 0.0))
        low, high = audit.wilson(9, 10)
        self.assertTrue(0.5 < low < 0.9 < high <= 1.0)
        self.assertIsNone(audit.sign_test_p(0, 0))
        self.assertAlmostEqual(audit.sign_test_p(10, 0), 2 / 1024)

    def test_metrics_document_counts_coverage_and_marks_low_confidence(self):
        self.standard_ledger()
        code, _out, _err = self.run_cli("metrics", "--model", "claude-opus-5-5", "--today", TODAY)
        self.assertEqual(code, 0)
        text = (self.repo / audit.DEFAULT_OUT).read_text(encoding="utf-8")
        self.assertIn("| Current resources | 6 |", text)
        self.assertIn("| Raced at least once | 3 |", text)
        self.assertIn("| Exempt (owner-mandated, measured but not raced) | 1 |", text)
        self.assertIn("| Probed only (plain arm graded, no with-arm count) | 1 |", text)
        self.assertIn("| Never value-checked | 1 |", text)
        self.assertIn("| Stale (raced on another model, or 90+ days ago) | 1 |", text)
        self.assertIn("| Removed after a race (no longer in the tree) | 1 |", text)
        self.assertIn("low (fewer than", text)
        self.assertIn("No run log was read", text)
        self.assertIn("`workflows/flow-one.md` | plain", text)

    def test_metrics_reads_usage_from_the_run_log(self):
        self.standard_ledger()
        log = self.repo / "run-log.jsonl"
        record = {
            "schema": 1, "date": "2026-12-10", "workflow": "flow-one", "outcome": "success",
            "metrics": {"tasks": 2, "first_pass": 1, "iterations": 3, "user_corrections": 0, "escaped_defects": 0, "tool_errors": 0},
            "mistakes": [{"signature": "spec-gap/missed-step", "category": "spec-gap", "severity": "medium",
                          "source": "validator", "summary": "skipped a step", "fix": "added it", "prevented_by": None,
                          "resource": "skills/alpha/SKILL.md"}],
            "promotions": [], "resources": ["skills/alpha/SKILL.md"],
        }
        log.write_text(json.dumps(record) + "\n", encoding="utf-8")
        code, _out, _err = self.run_cli("metrics", "--model", "m", "--today", TODAY, "--log", str(log))
        self.assertEqual(code, 0)
        text = (self.repo / audit.DEFAULT_OUT).read_text(encoding="utf-8")
        self.assertIn("| `skills/alpha` | 1 | 50.0% | 1 (0) | `spec-gap/missed-step` | 2026-12-10 |", text)

    def test_check_mode_detects_drift(self):
        self.standard_ledger()
        args = ("metrics", "--model", "m", "--today", TODAY)
        self.assertEqual(self.run_cli(*args)[0], 0)
        self.assertEqual(self.run_cli(*args, "--check")[0], 0)
        self.assertEqual(self.run_cli("metrics", "--model", "other", "--today", TODAY, "--check")[0], 1)

    def test_check_without_today_uses_the_generation_date_of_the_file(self):
        self.standard_ledger()
        self.assertEqual(self.run_cli("metrics", "--model", "m", "--today", TODAY)[0], 0)
        # A later day with nothing else changed is still up to date.
        self.assertEqual(self.run_cli("metrics", "--model", "m", "--check")[0], 0)
        self.assertEqual(self.run_cli("metrics", "--model", "other", "--check")[0], 1)

    def test_missing_ledger_is_an_io_error(self):
        code, _out, err = self.run_cli("inventory")
        self.assertEqual(code, 2)
        self.assertIn("error:", err)


if __name__ == "__main__":
    unittest.main()
