from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("token_usage", ROOT / "scripts" / "token_usage.py")
assert SPEC and SPEC.loader
token_usage = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = token_usage
SPEC.loader.exec_module(token_usage)


def assistant(msg_id, model, inp, write, read, out, stamp="2026-12-10T05:00:00Z", sidechain=False):
    return {
        "type": "assistant", "timestamp": stamp, "isSidechain": sidechain,
        "message": {"id": msg_id, "model": model, "usage": {
            "input_tokens": inp, "cache_creation_input_tokens": write,
            "cache_read_input_tokens": read, "output_tokens": out}},
    }


def write_jsonl(path: Path, records) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")


class TokenUsageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.session = self.dir / "s1.jsonl"
        # Root: msg a written on three lines (one per content block), msg b once.
        write_jsonl(self.session, [
            {"type": "user", "timestamp": "2026-12-10T04:59:00Z"},
            assistant("a", "claude-opus-5-5", 2, 100, 1000, 50, "2026-12-10T05:00:00Z"),
            assistant("a", "claude-opus-5-5", 2, 100, 1000, 50, "2026-12-10T05:00:00Z"),
            assistant("a", "claude-opus-5-5", 2, 100, 1000, 50, "2026-12-10T05:00:00Z"),
            assistant("b", "claude-opus-5-5", 3, 10, 2000, 20, "2026-12-10T06:00:00Z"),
            assistant("z", "<synthetic>", 0, 0, 0, 0),
        ])
        # Lane: a partial streaming record (output 5) then the final one (output 400).
        lane = self.dir / "s1" / "subagents" / "agent-x1.jsonl"
        write_jsonl(lane, [
            assistant("c", "claude-haiku-5-5", 2, 40000, 0, 5),
            assistant("c", "claude-haiku-5-5", 2, 40000, 0, 400),
            assistant("d", "claude-haiku-5-5", 2, 14000, 40000, 426),
        ])
        lane.with_name("agent-x1.meta.json").write_text(
            json.dumps({"agentType": "Explore", "description": "probe", "model": "haiku"}), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_json(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = token_usage.main(["--session", str(self.session), "--json", *args])
        return code, json.loads(buf.getvalue())

    def test_counts_each_message_once_and_keeps_final_record(self) -> None:
        code, data = self.run_json()
        self.assertEqual(code, 0)
        lanes = {lane["lane"]: lane for lane in data["lanes"]}
        root, sub = lanes["root"], lanes["x1"]
        self.assertEqual(root["calls"], 2)
        self.assertEqual(root["total"], (2 + 100 + 1000 + 50) + (3 + 10 + 2000 + 20))
        self.assertEqual(sub["calls"], 2)
        self.assertEqual(sub["output"], 400 + 426)
        self.assertEqual(sub["total"], (2 + 40000 + 0 + 400) + (2 + 14000 + 40000 + 426))
        self.assertEqual(sub["type"], "Explore")
        self.assertEqual(sub["models"], ["claude-haiku-5-5"])
        self.assertEqual(data["total"]["total"], root["total"] + sub["total"])

    def test_window_limits_root_lane(self) -> None:
        code, data = self.run_json("--since", "2026-12-10T05:30:00Z")
        root = next(lane for lane in data["lanes"] if lane["lane"] == "root")
        self.assertEqual(root["calls"], 1)
        self.assertEqual(root["total"], 3 + 10 + 2000 + 20)

    def test_agent_filter_returns_only_that_lane(self) -> None:
        code, data = self.run_json("--agent", "x1")
        self.assertEqual([lane["lane"] for lane in data["lanes"]], ["x1"])

    def test_cell_format_matches_tasks_table(self) -> None:
        self.assertEqual(token_usage.cell(96657), "96.7K")
        self.assertEqual(token_usage.cell(3423046), "3.4M")
        self.assertEqual(token_usage.cell(0), "0.0K")
        self.assertEqual(token_usage.cell(999_950), "1.0M")
        self.assertEqual(token_usage.cell(999_949), "999.9K")

    def test_missing_session_exits_2(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(token_usage.main(["--session", str(self.dir / "nope.jsonl")]), 2)

    def test_project_slug_replaces_every_separator(self) -> None:
        self.assertEqual(token_usage.project_slug(Path("/home/user/my.repo")), "-home-user-my-repo")


if __name__ == "__main__":
    unittest.main()
