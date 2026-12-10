from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("task_cache", ROOT / "scripts" / "task_cache.py")
assert SPEC and SPEC.loader
task_cache = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = task_cache
SPEC.loader.exec_module(task_cache)


class TaskCacheTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.project = base / "project"
        (self.project / "src" / ".git").mkdir(parents=True)
        (self.project / "src" / "a.py").write_text("print(1)\n", encoding="utf-8")
        (self.project / "src" / ".git" / "HEAD").write_text("ref\n", encoding="utf-8")
        self.brief = base / "brief.md"
        self.brief.write_text("Review src for bugs.\n", encoding="utf-8")
        self.result = base / "result.md"
        self.result.write_text("outcome: no bugs\n", encoding="utf-8")
        self.env = mock.patch.dict(os.environ, {"LLM_TOOLKIT_CACHE_DIR": str(base / "cache")})
        self.env.start()

    def tearDown(self) -> None:
        self.env.stop()
        self.tmp.cleanup()

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = task_cache.main(["--project-root", str(self.project), *args])
        return code, out.getvalue(), err.getvalue()

    def key_args(self, brief=None):
        return ["--kind", "review", "--brief", str(brief or self.brief), "--input", str(self.project / "src")]

    def store(self, *extra):
        return self.cli("store", *self.key_args(), "--result", str(self.result), "--verdict", "pass",
                        "--tokens", "12.4K", *extra)

    def test_miss_then_store_then_hit(self) -> None:
        self.assertEqual(self.cli("lookup", *self.key_args())[0], 1)
        code, key, _ = self.store()
        self.assertEqual(code, 0)
        code, out, err = self.cli("lookup", *self.key_args())
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "outcome: no bugs\n")
        self.assertIn(key.strip(), err)

    def test_changed_input_is_a_miss(self) -> None:
        self.store()
        (self.project / "src" / "a.py").write_text("print(2)\n", encoding="utf-8")
        self.assertEqual(self.cli("lookup", *self.key_args())[0], 1)

    def test_whitespace_in_brief_does_not_change_key(self) -> None:
        other = Path(self.tmp.name) / "brief2.md"
        other.write_text("  Review   src for bugs.\r\n\n", encoding="utf-8")
        self.assertEqual(self.cli("key", *self.key_args())[1], self.cli("key", *self.key_args(other))[1])

    def test_git_folder_is_not_an_input(self) -> None:
        before = self.cli("key", *self.key_args())[1]
        (self.project / "src" / ".git" / "HEAD").write_text("changed\n", encoding="utf-8")
        self.assertEqual(before, self.cli("key", *self.key_args())[1])

    def test_only_passing_results_are_stored(self) -> None:
        code, _, err = self.cli("store", *self.key_args(), "--result", str(self.result), "--verdict", "fail")
        self.assertEqual(code, 2)
        self.assertIn("only a result", err)

    def test_secret_in_result_is_refused(self) -> None:
        self.result.write_text("token ghp_" + "a" * 36 + "\n", encoding="utf-8")
        code, _, err = self.store()
        self.assertEqual(code, 2)
        self.assertIn("secret", err)

    def test_password_assignment_is_refused(self) -> None:
        self.result.write_text("db password = hunter2hunter2\n", encoding="utf-8")
        self.assertEqual(self.store()[0], 2)

    def test_non_utf8_result_is_an_error_not_a_crash(self) -> None:
        self.result.write_bytes(b"\xff\xfe bad")
        code, _, err = self.store()
        self.assertEqual(code, 2)
        self.assertIn("not UTF-8", err)

    def test_verdict_is_case_insensitive(self) -> None:
        code, _, _ = self.cli("store", *self.key_args(), "--result", str(self.result), "--verdict", "PASS")
        self.assertEqual(code, 0)

    def test_expired_entry_is_a_miss_and_pruned(self) -> None:
        self.store()
        with mock.patch.object(task_cache.time, "time", return_value=time.time() + 8 * 86400):
            self.assertEqual(self.cli("lookup", *self.key_args())[0], 1)
            self.assertIn("removed 1", self.cli("prune")[1])

    def test_stats_counts_saved_tokens(self) -> None:
        self.store()
        self.cli("lookup", *self.key_args())
        self.cli("lookup", *self.key_args())
        code, out, _ = self.cli("stats", "--json")
        stats = json.loads(out)
        self.assertEqual((stats["entries"], stats["hits"], stats["tokens_saved_k"]), (1, 2, 24.8))

    def test_invalidate_rejects_a_path_as_key(self) -> None:
        code, _, err = self.cli("invalidate", "../../etc/passwd")
        self.assertEqual(code, 2)
        self.assertIn("not a cache key", err)

    def test_missing_input_is_an_error(self) -> None:
        code, _, err = self.cli("key", "--kind", "review", "--brief", str(self.brief), "--input", "nope")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
