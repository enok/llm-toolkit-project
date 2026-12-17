from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate-skills-with-skillspector.py"
SPEC = importlib.util.spec_from_file_location("validate_skills_with_skillspector", SCRIPT)
assert SPEC and SPEC.loader
mod = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = mod
SPEC.loader.exec_module(mod)

UNSUPPORTED = "Error: Safe file output is unsupported on this platform. omit --output"
REPORT = {"issues": [], "risk_assessment": {"severity": "low", "score": 1}}


class FakeRunner:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, command, capture_separately):
        self.calls.append((command, capture_separately))
        return self.responses.pop(0)


class CommandBuilderTests(unittest.TestCase):
    def test_with_output_flag_by_default(self):
        cmd = mod.scanner_command(Path("s"), Path("r.json"), False)
        self.assertEqual(cmd[cmd.index("--output") + 1], "r.json")
        self.assertIn("--no-llm", cmd)

    def test_without_output_flag(self):
        cmd = mod.scanner_command(Path("s"), Path("r.json"), True, use_output_flag=False)
        self.assertNotIn("--output", cmd)
        self.assertNotIn("r.json", cmd)
        self.assertNotIn("--no-llm", cmd)


class ExtractJsonTests(unittest.TestCase):
    def test_clean_json(self):
        self.assertEqual(json.loads(mod.extract_json_document('{"a": 1}')), {"a": 1})

    def test_noise_around_json(self):
        text = 'INFO start\n{"a": {"b": 2}}\nINFO done }\n'
        self.assertIsNone(mod.extract_json_document(text))  # trailing "}" breaks parse
        text = 'INFO start\n{"a": {"b": 2}}\nINFO done\n'
        self.assertEqual(json.loads(mod.extract_json_document(text)), {"a": {"b": 2}})

    def test_invalid_text(self):
        self.assertIsNone(mod.extract_json_document("no json here"))
        self.assertIsNone(mod.extract_json_document("{not json}"))
        self.assertIsNone(mod.extract_json_document("} {"))


class RunScanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def test_fallback_then_remembered(self):
        runner = FakeRunner([
            (1, UNSUPPORTED, ""),
            (0, "log\n" + json.dumps(REPORT) + "\n", "warn"),
            (0, json.dumps(REPORT), ""),
        ])
        state = mod.ScanState()
        first = self.dir / "a.json"
        code, _, err = mod.run_scan(Path("a"), first, False, runner, state)
        self.assertEqual((code, err), (0, None))
        self.assertEqual(json.loads(first.read_text()), REPORT)
        self.assertIn("--output", runner.calls[0][0])
        self.assertNotIn("--output", runner.calls[1][0])
        self.assertTrue(runner.calls[1][1])

        second = self.dir / "b.json"
        code, _, err = mod.run_scan(Path("b"), second, False, runner, state)
        self.assertEqual((code, err), (0, None))
        self.assertEqual(len(runner.calls), 3)  # no --output attempt for 2nd skill
        self.assertNotIn("--output", runner.calls[2][0])
        self.assertTrue(second.is_file())

    def test_fallback_invalid_json_is_failure(self):
        runner = FakeRunner([(1, UNSUPPORTED, ""), (0, "garbage", "")])
        code, _, err = mod.run_scan(
            Path("a"), self.dir / "a.json", False, runner, mod.ScanState()
        )
        self.assertNotEqual(code, 0)
        self.assertIn("no valid JSON", err)
        self.assertNotIn("\n", err)
        self.assertFalse((self.dir / "a.json").exists())

    def test_other_error_is_failed_scan_without_fallback(self):
        runner = FakeRunner([(2, "Error: boom", "")])
        state = mod.ScanState()
        code, out, err = mod.run_scan(Path("a"), self.dir / "a.json", False, runner, state)
        self.assertEqual((code, err), (2, None))
        self.assertEqual(out, "Error: boom")
        self.assertEqual(len(runner.calls), 1)
        self.assertFalse(state.stdout_mode)

    def test_success_with_output_flag_unchanged(self):
        runner = FakeRunner([(0, "", "")])
        code, _, err = mod.run_scan(
            Path("a"), self.dir / "a.json", False, runner, mod.ScanState()
        )
        self.assertEqual((code, err), (0, None))
        self.assertEqual(len(runner.calls), 1)


class ReportCacheTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.skill = self.dir / "skills" / "demo"
        (self.skill / "scripts").mkdir(parents=True)
        (self.skill / "SKILL.md").write_text("# demo\n", encoding="utf-8")
        (self.skill / "scripts" / "run.py").write_text("print(1)\n", encoding="utf-8")
        self.cache = self.dir / "cache"
        self.report = self.dir / "demo.json"

    def tearDown(self):
        self._tmp.cleanup()

    def key(self, version="1.0", with_llm=False):
        return mod.skill_content_key(self.skill, version, with_llm)

    def test_key_is_stable(self):
        self.assertEqual(self.key(), self.key())

    def test_key_changes_with_content_new_file_version_and_mode(self):
        base = self.key()
        self.assertNotEqual(base, self.key(version="1.1"))
        self.assertNotEqual(base, self.key(with_llm=True))
        (self.skill / "scripts" / "run.py").write_text("print(2)\n", encoding="utf-8")
        edited = self.key()
        self.assertNotEqual(base, edited)
        (self.skill / "scripts" / "__pycache__").mkdir()
        (self.skill / "scripts" / "__pycache__" / "run.pyc").write_bytes(b"x")
        self.assertNotEqual(edited, self.key())

    def test_key_changes_when_a_file_is_renamed(self):
        base = self.key()
        (self.skill / "scripts" / "run.py").rename(self.skill / "scripts" / "go.py")
        self.assertNotEqual(base, self.key())

    def test_store_then_lookup_restores_report_and_exit_code(self):
        self.report.write_text(json.dumps(REPORT), encoding="utf-8")
        mod.cache_store(self.cache, "k", self.report, 1)
        self.report.unlink()
        self.assertEqual(mod.cache_lookup(self.cache, "k", self.report, 24), 1)
        self.assertEqual(json.loads(self.report.read_text(encoding="utf-8")), REPORT)

    def test_lookup_misses_absent_expired_and_damaged_entries(self):
        self.assertIsNone(mod.cache_lookup(self.cache, "k", self.report, 24))
        self.report.write_text(json.dumps(REPORT), encoding="utf-8")
        mod.cache_store(self.cache, "k", self.report, 0)
        self.assertIsNone(mod.cache_lookup(self.cache, "k", self.report, 0))
        (self.cache / "k.json").write_text("{not json", encoding="utf-8")
        self.assertIsNone(mod.cache_lookup(self.cache, "k", self.report, 24))
        (self.cache / "k.json").write_text(json.dumps({"report": REPORT}), encoding="utf-8")
        self.assertIsNone(mod.cache_lookup(self.cache, "k", self.report, 24))

    def test_no_cache_dir_is_a_no_op(self):
        self.report.write_text(json.dumps(REPORT), encoding="utf-8")
        mod.cache_store(None, "k", self.report, 0)
        self.assertIsNone(mod.cache_lookup(None, "k", self.report, 24))


class ChangedAndAllowlistTests(unittest.TestCase):
    def git(self, root, *args):
        import subprocess
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

    def test_renamed_file_marks_its_skill_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skills" / "a"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("---\nname: a\n---\n", encoding="utf-8")
            (skill / "s.py").write_text("x = 1\n", encoding="utf-8")
            self.git(root, "init", "-q")
            self.git(root, "add", ".")
            self.git(root, "-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-qm", "init")
            self.git(root, "mv", "skills/a/s.py", "skills/a/t.py")
            self.assertEqual(mod.changed_skill_dirs(root, root / "skills"), [root / "skills" / "a"])

    def test_git_failure_is_an_error_not_no_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "skills").mkdir()
            with self.assertRaises(RuntimeError):
                mod.changed_skill_dirs(root, root / "skills")  # not a git repository

    def test_allowlist_accepts_a_top_level_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "allow.json"
            path.write_text(json.dumps([{"skill": "a"}]), encoding="utf-8")
            self.assertEqual(mod.load_allowlist(path), [{"skill": "a"}])
            path.write_text(json.dumps({"findings": [{"skill": "b"}]}), encoding="utf-8")
            self.assertEqual(mod.load_allowlist(path), [{"skill": "b"}])
            path.write_text('"x"', encoding="utf-8")
            with self.assertRaises(ValueError):
                mod.load_allowlist(path)


if __name__ == "__main__":
    unittest.main()
