#!/usr/bin/env python3
"""Count the tokens each lane of a Claude Code session really spent.

The tasks table's Tokens column needs the cumulative spend of every lane. Two
numbers that look right are wrong:

* The Agent tool's result reports ``totalTokens`` from the lane's LAST model
  call only (its final context size), not the sum over every call the lane made.
* A transcript repeats the same ``message.usage`` on one line per content block
  of a response, so summing every line counts a response two to four times.

This script reads the session transcript and its ``subagents/agent-*.jsonl``
files, keeps one record per API message id (the one with the most output
tokens, because streaming writes early partial records), and sums every call.

Usage:
    python scripts/token_usage.py [--session PATH|ID] [--agent ID ...]
                                  [--since ISO] [--until ISO] [--json]

Without --session the newest transcript of the current directory's Claude Code
project folder is used (``$CLAUDE_CONFIG_DIR`` or ``~/.claude``). ``--since`` and
``--until`` limit the root lane to a time window: that is how a root-inline row
measures its own spend. Exit code 0 on success, 2 when no transcript is found.

Pure standard library; runs unchanged on Windows, Linux, and macOS.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
LABELS = ("input", "cache_write", "cache_read", "output")


def config_dir() -> Path:
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(env).expanduser() if env else Path.home() / ".claude"


def project_slug(path: Path) -> str:
    """Claude Code names a project folder after the cwd with every non-alphanumeric character as '-'."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


def find_session(session: str | None, cwd: Path) -> Path | None:
    projects = config_dir() / "projects"
    if session:
        candidate = Path(session).expanduser()
        if candidate.is_file():
            return candidate
        stem = session[:-6] if session.endswith(".jsonl") else session
        matches = sorted(projects.glob(f"*/{stem}.jsonl")) if projects.is_dir() else []
        return matches[0] if matches else None
    folder = projects / project_slug(cwd.resolve())
    files = sorted(folder.glob("*.jsonl"), key=lambda p: p.stat().st_mtime) if folder.is_dir() else []
    return files[-1] if files else None


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip().replace("Z", "+00:00")
    stamp = datetime.fromisoformat(text)
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def read_jsonl(path: Path):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue  # a line cut off by a crash or a live write


def in_window(record: dict, since: datetime | None, until: datetime | None) -> bool:
    if since is None and until is None:
        return True
    stamp = parse_time(record.get("timestamp"))
    if stamp is None:
        return False
    return (since is None or stamp >= since) and (until is None or stamp <= until)


def collect(records, since=None, until=None) -> dict:
    """Sum usage over unique API messages; returns counts plus the models seen."""
    best: dict = {}
    anonymous = []
    for record in records:
        if record.get("type") != "assistant":
            continue
        message = record.get("message") or {}
        usage = message.get("usage")
        model = message.get("model") or ""
        if not isinstance(usage, dict) or model == "<synthetic>":
            continue
        if not in_window(record, since, until):
            continue
        entry = {field: int(usage.get(field) or 0) for field in FIELDS}
        entry["model"] = model
        key = message.get("id") or record.get("requestId")
        if not key:
            anonymous.append(entry)
            continue
        kept = best.get(key)
        if kept is None or entry["output_tokens"] > kept["output_tokens"]:
            best[key] = entry
    entries = list(best.values()) + anonymous
    totals = {label: sum(e[field] for e in entries) for field, label in zip(FIELDS, LABELS)}
    totals["total"] = sum(totals[label] for label in LABELS)
    totals["calls"] = len(entries)
    totals["models"] = sorted({e["model"] for e in entries if e["model"]})
    return totals


def cell(count: int) -> str:
    """Format for the tasks table's Tokens column: 12.4K or 1.2M, one decimal at most."""
    if count >= 999_950:  # would round to 1000.0K
        return f"{count / 1_000_000:.1f}M"
    return f"{count / 1000:.1f}K"


def read_meta(path: Path) -> dict:
    meta_path = path.with_name(path.name[: -len(".jsonl")] + ".meta.json")
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def lanes(session_path: Path, agents: list, since, until) -> list:
    rows = []
    root_records = list(read_jsonl(session_path))
    main = [r for r in root_records if not r.get("isSidechain")]
    legacy = [r for r in root_records if r.get("isSidechain")]
    if not agents:
        rows.append({"lane": "root", "type": "main", "description": "root session", **collect(main, since, until)})
        if legacy:
            rows.append({"lane": "sidechain", "type": "legacy", "description": "subagents logged in the main file",
                         **collect(legacy)})
    folder = session_path.with_suffix("") / "subagents"
    for path in sorted(folder.glob("agent-*.jsonl")) if folder.is_dir() else []:
        agent_id = path.stem[len("agent-"):]
        if agents and agent_id not in agents:
            continue
        meta = read_meta(path)
        rows.append({
            "lane": agent_id,
            "type": meta.get("agentType", ""),
            "description": meta.get("description", ""),
            "requested_model": meta.get("model", ""),
            **collect(read_jsonl(path)),
        })
    return rows


def grand_total(rows: list) -> dict:
    total = {label: sum(r[label] for r in rows) for label in LABELS}
    total["total"] = sum(r["total"] for r in rows)
    total["calls"] = sum(r["calls"] for r in rows)
    return total


def render(rows: list, total: dict) -> str:
    head = "| Lane | Type | Description | Model(s) | Calls | Input | Cache write | Cache read | Output | Total | Tokens cell |"
    lines = [head, "| " + " | ".join(["---"] * 11) + " |"]
    for r in rows:
        lines.append("| " + " | ".join([
            r["lane"], r["type"] or "—", (r["description"] or "—").replace("|", "/"),
            ", ".join(r["models"]) or "—", str(r["calls"]),
            *(f"{r[label]:,}" for label in LABELS), f"{r['total']:,}", cell(r["total"]),
        ]) + " |")
    lines.append("| " + " | ".join([
        "all lanes", "", "", "", str(total["calls"]),
        *(f"{total[label]:,}" for label in LABELS), f"{total['total']:,}", cell(total["total"]),
    ]) + " |")
    lines.append("")
    lines.append("Total = input + cache write + cache read + output, summed over unique API messages.")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--session", help="transcript path or session id (default: newest for this directory)")
    parser.add_argument("--cwd", default=".", help="project directory used to find the transcript (default: .)")
    parser.add_argument("--agent", action="append", default=[], help="only this subagent id (repeatable)")
    parser.add_argument("--since", help="root lane: only messages at or after this ISO time")
    parser.add_argument("--until", help="root lane: only messages at or before this ISO time")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a Markdown table")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    session_path = find_session(args.session, Path(args.cwd))
    if session_path is None:
        print("no Claude Code transcript found; pass --session", file=sys.stderr)
        return 2
    try:
        since, until = parse_time(args.since), parse_time(args.until)
    except ValueError as error:
        print(f"bad --since/--until: {error}", file=sys.stderr)
        return 2
    rows = lanes(session_path, args.agent, since, until)
    total = grand_total(rows)
    if args.json:
        print(json.dumps({"session": str(session_path), "lanes": rows, "total": total}, indent=2))
    else:
        print(f"Session: {session_path}")
        print(render(rows, total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
