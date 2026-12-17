#!/usr/bin/env python3
"""Inventory, weekly audit plan and value metrics for toolkit resources.

The weekly resource audit (workflows/weekly-resource-audit.md) uses three
subcommands:

  inventory  list every current resource (skill, workflow, rule, agent,
             integration, rubric) with its latest value-check row, if any
  plan       pick this week's batch: never-checked first, then resources with
             usage mistakes since their last check, then checks made on another
             model, then the oldest checks
  metrics    write docs/llm/resource-metrics.md: how much the resources lift
             results over the plain model, from docs/llm/value-checks.csv, plus
             usage mistakes per resource from the run log when one is given

Usage:
  resource_audit.py inventory [--json]
  resource_audit.py plan --model NAME [--budget 5] [--stale-days 90]
                         [--today YYYY-MM-DD] [--log PATH] [--json]
  resource_audit.py metrics --model NAME [--out PATH] [--today YYYY-MM-DD]
                         [--stale-days 90] [--log PATH] [--check]

All paths are relative to --repo (default: the toolkit root that holds this
script). Exit codes: 0 ok, 1 --check found the metrics file out of date,
2 usage or IO error. Python 3.9+, standard library only; runs unchanged on
Windows, Linux and macOS.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
import re
import sys
from datetime import date as _date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_LEDGER = "docs/llm/value-checks.csv"
DEFAULT_OUT = "docs/llm/resource-metrics.md"
DEFAULT_BUDGET = 5
DEFAULT_STALE_DAYS = 90
MIN_KIND_SAMPLE = 10  # raced resources below which a per-kind figure is marked low confidence
RETRO = Path("skills/run-retrospective/scripts/run_retro.py")

# (kind, glob); README.md files are excluded
KINDS: Tuple[Tuple[str, str], ...] = (
    ("skill", "skills/*/SKILL.md"),
    ("workflow", "workflows/*.md"),
    ("rule", "rules/*.md"),
    ("agent", "tool-subagents/*.md"),
    ("integration", "integrations/*.md"),
    ("rubric", "rubrics/*.md"),
)
EXCLUDED_NAMES = frozenset({"README.md"})

Row = Dict[str, str]


# --------------------------------------------------------------------------- data


def resource_key(path: str) -> str:
    """Ledger key: skills are keyed by folder (skills/<name>), others by file path."""
    segs = path.split("/")
    if len(segs) == 3 and segs[0] == "skills" and segs[2] == "SKILL.md":
        return "skills/%s" % segs[1]
    return path


def inventory(repo: Path) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    for kind, pattern in KINDS:
        for path in sorted(repo.glob(pattern)):
            if path.name in EXCLUDED_NAMES or not path.is_file():
                continue
            rel = path.relative_to(repo).as_posix()
            items.append({"resource": resource_key(rel), "path": rel, "kind": kind})
    return items


def load_ledger(path: Path) -> List[Row]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def latest_rows(rows: List[Row]) -> Dict[str, Row]:
    """Latest row per resource key: highest date, ties broken by file order."""
    best: Dict[str, Tuple[Tuple[str, int], Row]] = {}
    for index, row in enumerate(rows):
        key = resource_key(row.get("resource", ""))
        rank = (row.get("date", ""), index)
        if key not in best or rank >= best[key][0]:
            best[key] = (rank, row)
    return {key: pair[1] for key, pair in best.items()}


def _int(value: Optional[str]) -> Optional[int]:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def raced(row: Optional[Row]) -> bool:
    """A row from a real with-vs-plain race (not exempt, has pass counts)."""
    if not row or row.get("winner") not in ("with", "plain", "tie"):
        return False
    of = _int(row.get("of"))
    return of is not None and of > 0 and _int(row.get("with_passed")) is not None and _int(row.get("plain_passed")) is not None


def days_between(earlier: str, later: str) -> Optional[int]:
    try:
        return (_date.fromisoformat(later) - _date.fromisoformat(earlier)).days
    except (TypeError, ValueError):
        return None


def load_usage(repo: Path, log: Optional[str]) -> Optional[List[Dict[str, Any]]]:
    """Per-resource usage stats from the run log, or None when no log is given or found."""
    if not log:
        return None
    log_path = Path(log).expanduser()
    if not log_path.is_file():
        return None
    script = repo / RETRO
    spec = importlib.util.spec_from_file_location("run_retro", script)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("run_retro", module)
    spec.loader.exec_module(module)
    records, _errors = module.load_records(log_path)
    stats = module.resource_stats(records)
    for item in stats:
        item["resource"] = resource_key(item["resource"])
    return stats


# --------------------------------------------------------------------------- plan


def plan(repo: Path, rows: List[Row], model: str, today: str, budget: int, stale_days: int,
         usage: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    latest = latest_rows(rows)
    mistakes = {u["resource"]: u for u in (usage or [])}
    candidates: List[Tuple[Tuple[Any, ...], Dict[str, Any]]] = []
    for item in inventory(repo):
        row = latest.get(item["resource"])
        last = row.get("date", "") if row else ""
        age = days_between(last, today) if last else None
        exempt = bool(row) and row.get("decision") == "exempt"
        used = mistakes.get(item["resource"])
        new_mistakes = 0
        if used and used.get("last_seen") and (not last or used["last_seen"] >= last):
            new_mistakes = used.get("mistakes", 0)
        if row is None:
            tier, reason = 0, "never value-checked"
        elif not exempt and not raced(row):
            tier, reason = 0, "no full with-versus-plain race on record (plain-arm probe only)"
        elif new_mistakes:
            tier, reason = 1, "%d usage mistake(s) recorded, latest %s" % (new_mistakes, used["last_seen"])
        elif not exempt and (row.get("model") or "").strip().lower() != model.strip().lower():
            tier, reason = 2, "last race on model '%s', current is '%s'" % (row.get("model") or "unknown", model)
        elif age is not None and age >= stale_days:
            tier, reason = 3, "last check %d days ago" % age
        else:
            tier, reason = 4, "rotation (last check %s)" % (last or "never")
        entry = {
            "resource": item["resource"],
            "path": item["path"],
            "kind": item["kind"],
            "last_check": last or None,
            "last_decision": row.get("decision") if row else None,
            "action": "improve-only" if exempt else "race-and-improve",
            "reason": reason,
        }
        severe = used.get("severe", 0) if used else 0
        # Within a tier: severe and more mistakes first, then the weakest past margin
        # (ties and plain wins before clear wins), then the oldest check.
        margin = ((_int(row.get("with_passed")) or 0) - (_int(row.get("plain_passed")) or 0)) if raced(row) else 0
        oldest = -(age if age is not None else 10 ** 6)
        candidates.append(((tier, -severe, -new_mistakes, margin, oldest, item["resource"]), entry))
    candidates.sort(key=lambda pair: pair[0])
    return [entry for _key, entry in candidates[:budget]]


# --------------------------------------------------------------------------- metrics


def wilson(successes: int, total: int, z: float = 1.96) -> Tuple[float, float]:
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def sign_test_p(wins: int, losses: int) -> Optional[float]:
    """Exact two-sided sign test on with-wins versus plain-wins (ties dropped)."""
    n = wins + losses
    if n == 0:
        return None
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def summarize(raced_rows: List[Row]) -> Dict[str, Any]:
    with_sum = sum(_int(r["with_passed"]) or 0 for r in raced_rows)
    plain_sum = sum(_int(r["plain_passed"]) or 0 for r in raced_rows)
    of_sum = sum(_int(r["of"]) or 0 for r in raced_rows)
    wins = sum(1 for r in raced_rows if r["winner"] == "with")
    losses = sum(1 for r in raced_rows if r["winner"] == "plain")
    ties = sum(1 for r in raced_rows if r["winner"] == "tie")
    with_rate = with_sum / of_sum if of_sum else None
    plain_rate = plain_sum / of_sum if of_sum else None
    lift = (with_rate - plain_rate) if with_rate is not None and plain_rate is not None else None
    rel = (lift / plain_rate) if lift is not None and plain_rate else None
    return {
        "resources": len(raced_rows), "expectations": of_sum,
        "with_rate": with_rate, "plain_rate": plain_rate,
        "with_ci": wilson(with_sum, of_sum), "plain_ci": wilson(plain_sum, of_sum),
        "lift_pp": lift, "relative_lift": rel,
        "wins": wins, "ties": ties, "losses": losses,
        "sign_p": sign_test_p(wins, losses),
    }


def _pct(value: Optional[float], signed: bool = False) -> str:
    if value is None:
        return "-"
    return ("%+.1f%%" if signed else "%.1f%%") % (value * 100)


def _pp(value: Optional[float]) -> str:
    return "-" if value is None else "%+.1f pp" % (value * 100)


def _p(value: Optional[float]) -> str:
    if value is None:
        return "-"
    return "< 0.001" if value < 0.001 else "= %.3f" % value


def build_metrics(repo: Path, rows: List[Row], model: str, today: str, stale_days: int,
                  usage: Optional[List[Dict[str, Any]]], log_given: bool) -> str:
    latest = latest_rows(rows)
    items = inventory(repo)
    current_keys = {i["resource"] for i in items}
    current = [(i, latest.get(i["resource"])) for i in items]
    raced_current = [row for _i, row in current if raced(row)]
    exempt = [i for i, row in current if row and row.get("decision") == "exempt"]
    probed = [i for i, row in current if row and row.get("decision") != "exempt" and not raced(row)]
    unchecked = [i for i, row in current if row is None]
    stale = [
        i for i, row in current
        if raced(row) and (
            (row.get("model") or "").strip().lower() != model.strip().lower()
            or (days_between(row.get("date", ""), today) or 0) >= stale_days
        )
    ]
    all_raced = [row for row in latest.values() if raced(row)]
    removed = [key for key, row in latest.items() if key not in current_keys and row.get("decision") == "remove"]
    overall = summarize(raced_current)
    history = summarize(all_raced)

    lines: List[str] = []
    add = lines.append
    add("# Toolkit resource metrics")
    add("")
    add("Generated by `python3 scripts/resource_audit.py metrics` on %s for model `%s`." % (today, model))
    add("Do not edit by hand: the weekly resource audit (`workflows/weekly-resource-audit.md`) regenerates it.")
    add("Source: the latest row per resource in `docs/llm/value-checks.csv` (blind with-versus-plain races,")
    add("`workflows/resource-value-check.md`) and, when given, the run log's per-resource mistakes.")
    add("")
    add("## Headline")
    add("")
    add("| Measure | With the resource | Plain model | Difference |")
    add("| --- | --- | --- | --- |")
    add("| Expectations passed (current resources) | %s (95%% CI %s to %s) | %s (95%% CI %s to %s) | %s, %s relative |" % (
        _pct(overall["with_rate"]), _pct(overall["with_ci"][0]), _pct(overall["with_ci"][1]),
        _pct(overall["plain_rate"]), _pct(overall["plain_ci"][0]), _pct(overall["plain_ci"][1]),
        _pp(overall["lift_pp"]), _pct(overall["relative_lift"], signed=True)))
    decided = overall["wins"] + overall["losses"] + overall["ties"]
    add("| Races won (current resources) | %d of %d (%s) | %d of %d (%s) | %d ties; sign test p %s |" % (
        overall["wins"], decided, _pct(overall["wins"] / decided if decided else None),
        overall["losses"], decided, _pct(overall["losses"] / decided if decided else None),
        overall["ties"], _p(overall["sign_p"])))
    add("| Expectations passed (every resource ever raced) | %s | %s | %s, %s relative |" % (
        _pct(history["with_rate"]), _pct(history["plain_rate"]), _pp(history["lift_pp"]),
        _pct(history["relative_lift"], signed=True)))
    add("")
    add("How to read it:")
    add("")
    add("- \"Expectations passed\" pools every hidden expectation of every race: %d expectations over %d current resources." % (
        overall["expectations"], overall["resources"]))
    add("- Each resource was raced on one case, so a single resource's result is low confidence; the pooled figures are the useful signal.")
    add("- Expectations inside one case are not independent, so the confidence intervals are narrower than the truth.")
    add("- The current set survived earlier races (losers were removed), so its lift is biased upward;")
    add("  the \"every resource ever raced\" row is the less biased view of what the toolkit adds over the plain model.")
    add("")
    add("## Coverage and freshness")
    add("")
    add("| Item | Count |")
    add("| --- | --- |")
    add("| Current resources | %d |" % len(items))
    add("| Raced at least once | %d |" % len(raced_current))
    add("| Exempt (owner-mandated, measured but not raced) | %d |" % len(exempt))
    add("| Probed only (plain arm graded, no with-arm count) | %d |" % len(probed))
    add("| Never value-checked | %d |" % len(unchecked))
    add("| Stale (raced on another model, or %d+ days ago) | %d |" % (stale_days, len(stale)))
    add("| Removed after a race (no longer in the tree) | %d |" % len(removed))
    add("")
    add("## By kind (current resources)")
    add("")
    add("| Kind | Raced | With pass rate | Plain pass rate | Lift | Wins / ties / losses | Confidence |")
    add("| --- | --- | --- | --- | --- | --- | --- |")
    for kind, _pattern in KINDS:
        kind_rows = [row for i, row in current if i["kind"] == kind and raced(row)]
        if not kind_rows:
            add("| %s | 0 | - | - | - | - | no data |" % kind)
            continue
        s = summarize(kind_rows)
        conf = "low (fewer than %d raced)" % MIN_KIND_SAMPLE if s["resources"] < MIN_KIND_SAMPLE else "moderate"
        add("| %s | %d | %s | %s | %s (%s) | %d / %d / %d | %s |" % (
            kind, s["resources"], _pct(s["with_rate"]), _pct(s["plain_rate"]), _pp(s["lift_pp"]),
            _pct(s["relative_lift"], signed=True), s["wins"], s["ties"], s["losses"], conf))
    add("")
    add("## Usage mistakes per resource")
    add("")
    if usage is None:
        add("No run log was read for this report%s. Usage mistakes come from `run_retro.py resources`;" % (
            " (the log path was not found)" if log_given else ""))
        add("runs attribute them through the `resources` field and each mistake's `resource` field.")
    elif not usage:
        add("The run log has no runs with resource attribution yet.")
    else:
        add("| Resource | Runs | First-pass yield | Mistakes (severe) | Top signature | Last seen |")
        add("| --- | --- | --- | --- | --- | --- |")
        for item in usage[:15]:
            top = item["signatures"][0]["signature"] if item["signatures"] else "-"
            add("| `%s` | %d | %s | %d (%d) | `%s` | %s |" % (
                item["resource"], item["runs"], _pct(item["fpy"]), item["mistakes"], item["severe"], top,
                item["last_seen"] or "-"))
    add("")
    add("## Lowest-margin current resources")
    add("")
    add("Ties and plain-model wins that are still in the tree (candidates for the next audit's race or removal proposal).")
    add("")
    weak = sorted(
        ((i, row) for i, row in current if raced(row) and row["winner"] in ("tie", "plain")),
        key=lambda pair: ((_int(pair[1]["with_passed"]) or 0) - (_int(pair[1]["plain_passed"]) or 0), pair[0]["resource"]),
    )
    if not weak:
        add("None.")
    else:
        add("| Resource | Winner | With / plain / of | Decision | Date |")
        add("| --- | --- | --- | --- | --- |")
        for i, row in weak[:20]:
            add("| `%s` | %s | %s / %s / %s | %s | %s |" % (
                i["resource"], row["winner"], row["with_passed"], row["plain_passed"], row["of"],
                row.get("decision", ""), row.get("date", "")))
    add("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- cli


GENERATED_ON_RE = re.compile(r"^Generated by `python3 scripts/resource_audit\.py metrics` on (\d{4}-\d{2}-\d{2}) ", re.M)


def _today(value: Optional[str]) -> str:
    if value is None:
        return _date.today().isoformat()
    _date.fromisoformat(value)
    return value


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="resource_audit.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parents[1]), help="toolkit root")
    parser.add_argument("--ledger", default=DEFAULT_LEDGER, help="value-check CSV, relative to --repo")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("inventory", help="list current resources and their latest check")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("plan", help="pick this week's audit batch")
    p.add_argument("--model", required=True, help="model the races run on this week")
    p.add_argument("--budget", type=int, default=DEFAULT_BUDGET, help="resources to audit (default %d)" % DEFAULT_BUDGET)
    p.add_argument("--stale-days", type=int, default=DEFAULT_STALE_DAYS)
    p.add_argument("--today", help="YYYY-MM-DD (default: today)")
    p.add_argument("--log", help="run log for usage mistakes (run_retro.py format)")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("metrics", help="write the resource metrics document")
    p.add_argument("--model", required=True, help="current model; checks on another model count as stale")
    p.add_argument("--out", default=DEFAULT_OUT, help="output path, relative to --repo")
    p.add_argument("--stale-days", type=int, default=DEFAULT_STALE_DAYS)
    p.add_argument("--today", help="YYYY-MM-DD (default: today)")
    p.add_argument("--log", help="run log for usage mistakes (run_retro.py format)")
    p.add_argument("--check", action="store_true", help="exit 1 if the output file differs, write nothing")

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    repo = Path(args.repo)
    try:
        rows = load_ledger(repo / args.ledger)
        if args.command == "inventory":
            latest = latest_rows(rows)
            items = []
            for item in inventory(repo):
                row = latest.get(item["resource"])
                items.append(dict(item, last_check=row.get("date") if row else None,
                                  winner=row.get("winner") if row else None,
                                  decision=row.get("decision") if row else None))
            if args.json:
                print(json.dumps({"resources": items}, indent=2))
            else:
                for item in items:
                    print("%-11s %-70s %s %s" % (item["kind"], item["resource"], item["last_check"] or "never",
                                                 item["decision"] or "-"))
            return 0
        today = _today(args.today)
        out = repo / args.out if args.command == "metrics" else None
        if args.command == "metrics" and args.check and not args.today and out.is_file():
            # --check compares against the committed file: rebuild it as of the date that file was generated,
            # or every check after the generation day reports "out of date" for the date line alone.
            stamp = GENERATED_ON_RE.search(out.read_text(encoding="utf-8"))
            if stamp:
                today = stamp.group(1)
        if args.command == "plan":
            if args.budget < 1:
                print("error: --budget must be >= 1", file=sys.stderr)
                return 2
            batch = plan(repo, rows, args.model, today, args.budget, args.stale_days, load_usage(repo, args.log))
            if args.json:
                print(json.dumps({"batch": batch}, indent=2))
            else:
                for entry in batch:
                    print("%-16s %-60s %s" % (entry["action"], entry["resource"], entry["reason"]))
            return 0
        text = build_metrics(repo, rows, args.model, today, args.stale_days, load_usage(repo, args.log), bool(args.log))
        if args.check:
            current = out.read_text(encoding="utf-8") if out.is_file() else ""
            if current != text:
                print("out of date: %s" % args.out, file=sys.stderr)
                return 1
            print("ok: %s" % args.out)
            return 0
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
        print("wrote %s" % args.out)
        return 0
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
