#!/usr/bin/env python3
"""Validate a TASKS_TABLE.md ledger against the Tasks table contract.

The contract lives in tool-subagents/agent-orchestrator.md, section "Tasks table
contract: columns, assets, tokens, prints, checkpoints (MANDATORY)". This script
is the mechanical guard for it: 14 exact columns, per-row cell rules, the three
footer rows with their arithmetic, and the assets manifest above the table.

Usage:
    python scripts/check_tasks_table.py <path> [--session <substring>] [--strict]

A file is split into one section per `## Session:` header; a file with no such
header is one anonymous section. Output is one line per finding
(`FAIL|WARN <session-label> row <#>: <message>`) and a summary line. Exit code
is 1 when any FAIL was reported, 2 when the file cannot be read, otherwise 0.

Pure standard library; runs unchanged on Windows, Linux, and macOS.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

COLUMNS = (
    "Wave", "Task", "Assets", "Complexity", "Model/Effort", "Status", "Validation",
    "Evidence", "PR/CI links", "Used vector DB", "Tokens", "% Complete", "SLA", "Remaining SLA",
)
# Earlier formats start with a `#` column: the short `| # | Task | Model/Effort |`
# table and the numbered `| # | Wave | Task |` one that preceded this contract.
LEGACY_PREFIXES = (("#", "task", "model/effort"), ("#", "wave", "task"))
STATUSES = frozenset({
    "pending", "running", "validating", "refining", "blocked", "paused",
    "completed", "failed", "escalated",
})
TERMINAL = frozenset({"completed", "failed", "escalated"})
FOOTERS = (
    "Total (all tasks)",
    "Total (remaining/not completed)",
    "Remaining SLA to complete all tasks (critical path)",
)
FOOTER_KEYS = tuple(f.casefold() for f in FOOTERS)
MAX_SLA_MINUTES = 30

C_WAVE, C_TASK, C_ASSETS, C_COMPLEXITY, C_MODEL, C_STATUS, C_VALIDATION = 0, 1, 2, 3, 4, 5, 6
C_KB, C_TOKENS, C_SLA, C_REMAINING = 9, 10, 12, 13

# Evidence labels of workflows/task-quality-loop.md, plus "pending" and the label of a validation row.
VALIDATIONS = (
    "pass", "fail", "reviewed, not re-run", "machine-verified", "self, at source", "unvalidated",
    "pending", "n/a (validator)",
)
OPEN_VALIDATIONS = frozenset({"pending", "fail"})
WEAK_VALIDATIONS = frozenset({"reviewed, not re-run", "self, at source", "unvalidated"})

COMPLEXITY_TIERS = ("light", "standard", "deep")
# Model/Effort names the exact model that ran and its effort: "<model name with version> / <effort>".
# A tier word, a bare family alias or a role ("root") is not a model.
EFFORTS = ("minimal", "low", "medium", "high", "xhigh", "max", "default", "unknown", "none")
MODEL_EFFORT_RE = re.compile(r"^(?P<model>[^/]*?\d[^/]*?)\s+/\s+(?P<effort>[A-Za-z][A-Za-z -]*?)\s*$")
NOT_A_MODEL = frozenset({
    "root", "inline", "haiku", "sonnet", "opus", "light", "standard", "deep",
    "small model", "mid model", "large model", "session model", "default model",
})

# Claude families in cost order; a row may run above its tier's family only with
# a recorded trigger in Complexity (text after the tier word).
FAMILY_RANK = {"haiku": 0, "sonnet": 1, "opus": 2, "fable": 3}
TIER_RANK = {"light": 0, "standard": 1, "deep": 2}
MIN_ROWS_FOR_DISTINCT_CHECK = 3
# A narrower table that starts with `Wave` is a plan or a note, not the tasks table.
MIN_TASKS_TABLE_COLUMNS = 10

SESSION_RE = re.compile(r"^##\s+Session:")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
WAVE_RE = re.compile(r"^W\d+$")
TASK_NUMBER_RE = re.compile(r"^0*(\d+)\.\s+\S")
HHMM_RE = re.compile(r"^(\d{2,3}):([0-5]\d)$")
TOKEN_RE = re.compile(r"^(~?)(\d+(?:\.\d)?)([KM])$")
EST_RE = re.compile(r"^est\.\s*\S")
SEPARATOR_CELL_RE = re.compile(r"^:?-+:?$")
MANIFEST_FIELDS = ("Route", "Rules in force", "Agents", "Helpers")
ASSET_KINDS = ("skill", "rule", "workflow", "wf", "agent", "script")
ASSET_SUFFIX_RE = re.compile(r"\.(md|py)$")


class Finding:
    def __init__(self, level: str, label: str, row: str, message: str) -> None:
        self.level = level
        self.label = label
        self.row = row
        self.message = message

    def render(self) -> str:
        return f"{self.level} {self.label} row {self.row}: {self.message}"


class Section:
    def __init__(self, header: str, label: str, lines: list) -> None:
        self.header = header  # the `## Session:` line, "" for an anonymous section
        self.label = label
        self.lines = lines


# --------------------------------------------------------------------------- parsing


def bare(cell: str) -> str:
    """Strip whitespace and markdown bold/code wrapping from a cell."""
    return cell.strip().strip("*`").strip()


def norm(cell: str) -> str:
    return cell.replace("*", "").replace("`", "").strip().casefold()


def split_cells(line: str) -> list:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", body)]


def is_separator(cells: list) -> bool:
    return bool(cells) and all(SEPARATOR_CELL_RE.match(c) for c in cells)


def session_label(header: str, fallback: str) -> str:
    text = header.split("Session:", 1)[1].strip() if "Session:" in header else ""
    for sep in (" — ", " – ", " -- "):
        text = text.split(sep, 1)[0]
    text = text.strip()
    if not text:
        return fallback
    return text if len(text) <= 60 else text[:57] + "..."


def split_sections(text: str, default_label: str) -> list:
    sections = []
    preamble = []
    current = None
    in_fence = False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
        if not in_fence and SESSION_RE.match(line):
            current = Section(line, session_label(line, "(unnamed session)"), [])
            sections.append(current)
        elif current is not None:
            current.lines.append(line)
        else:
            preamble.append(line)
    if not sections:
        return [Section("", default_label, preamble)]
    return sections


def find_table(lines: list):
    """Return (start_index, table_lines) of the first tasks table: a wide one starting with `Wave`, or the older `#` one."""
    runs = []
    run = []
    start = 0
    in_fence = False
    for i, line in enumerate(lines):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            if run:
                runs.append((start, run))
                run = []
            continue
        stripped = line.strip()
        if not in_fence and stripped.startswith("|"):
            if not run:
                start = i
            run.append(stripped)
        elif run:
            runs.append((start, run))
            run = []
    if run:
        runs.append((start, run))
    for start, run in runs:
        first = [norm(c) for c in split_cells(run[0])]
        if first[0] == "#" or (first[0] == "wave" and len(first) >= MIN_TASKS_TABLE_COLUMNS):
            return start, run
    return None


def parse_hhmm(cell: str):
    match = HHMM_RE.match(bare(cell))
    if not match:
        return None
    return int(match.group(1)) * 60 + int(match.group(2))


def fmt_hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def parse_status(cell: str):
    word = re.match(r"[a-z]+", bare(cell).strip("`_").casefold())
    if word and word.group(0) in STATUSES:
        return word.group(0)
    return None


def parse_task_number(cell: str):
    match = TASK_NUMBER_RE.match(cell.replace("*", "").strip())
    return match.group(1) if match else None


def parse_validation(cell: str):
    """Return the label a Validation cell starts with, or None."""
    text = norm(cell)
    for name in VALIDATIONS:
        if text == name or (text.startswith(name) and not text[len(name)].isalnum() and text[len(name)] != "-"):
            return name
    return None


def parse_tokens(cell: str):
    """Return (kind, thousands, approx); kind is num|dash|est|empty|invalid."""
    text = bare(cell)
    if text == "":
        return "empty", 0.0, False
    if text == "—":
        return "dash", 0.0, False
    if EST_RE.match(text):
        return "est", 0.0, False
    match = TOKEN_RE.match(text)
    if match:
        value = float(match.group(2)) * (1000.0 if match.group(3) == "M" else 1.0)
        return "num", value, bool(match.group(1))
    return "invalid", 0.0, False


def parse_count(cell: str):
    text = bare(cell)
    return int(text) if text.isdigit() else None


def short(value: str) -> str:
    value = value.strip()
    return value if len(value) <= 40 else value[:37] + "..."


# --------------------------------------------------------------------------- checks


def check_header(header: list, add) -> bool:
    if header == list(COLUMNS):
        return True
    missing = [c for c in COLUMNS if c not in header]
    extra = [c for c in header if c not in COLUMNS]
    if missing or extra or len(header) != len(COLUMNS):
        parts = []
        if missing:
            parts.append("missing " + ", ".join(missing))
        if extra:
            parts.append("unexpected " + ", ".join(extra))
        if len(header) != len(COLUMNS):
            parts.append(f"{len(header)} columns, expected {len(COLUMNS)}")
        add("FAIL", "header", "header columns: " + "; ".join(parts))
    else:
        add("FAIL", "header", "header columns are out of order (expected: " + " | ".join(COLUMNS) + ")")
    return False


def asset_items(cell: str) -> list:
    """Return (item, basename, stem) for each asset in an Assets cell; exempt items are skipped."""
    text = bare(cell)
    if text.casefold().startswith("none"):
        return []
    items = []
    for part in text.split("\u00b7"):
        item = part.strip().strip("*`").strip()
        if not item:
            continue
        kind, sep, rest = item.partition(":")
        name = rest.strip() if sep and kind.strip().casefold() in ASSET_KINDS else item
        base = re.split(r"[\\/]", name)[-1].strip().strip("*`").strip()
        stem = ASSET_SUFFIX_RE.sub("", base)
        if stem == "INTENTS" or not stem:
            continue
        items.append((item, base, stem))
    return items


def mentioned(manifest: str, name: str) -> bool:
    return bool(name) and re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", manifest) is not None


def check_model_effort(cell: str, label: str, add) -> None:
    """Model/Effort must be the exact model that ran plus its effort, e.g. 'Claude Opus 5.5 / medium'."""
    value = bare(cell)
    match = MODEL_EFFORT_RE.match(value)
    if not match:
        add("FAIL", label, f"Model/Effort '{short(cell)}' must be '<exact model name and version> / <effort>', "
            "for example 'Claude Opus 5.5 / medium' or 'GPT-5.5 / high'")
        return
    model = match.group("model").strip().casefold()
    effort = match.group("effort").strip().casefold()
    words = set(re.split(r"[\s:()-]+", model))
    if model in NOT_A_MODEL or words & {"light", "standard", "deep", "root", "inline"}:
        add("FAIL", label, f"Model/Effort '{short(cell)}' names a tier or role, not the model that ran; "
            "put the tier in Complexity and the exact model here (root rows too)")
    if effort.replace("effort ", "") not in EFFORTS:
        add("FAIL", label, f"Model/Effort effort '{match.group('effort').strip()}' is not one of: " + ", ".join(EFFORTS))


def model_family(cell: str):
    words = set(re.split(r"[\s:()/-]+", bare(cell).casefold()))
    found = [family for family in FAMILY_RANK if family in words]
    return found[0] if len(found) == 1 else None


def check_tier_fit(complexity: str, model_cell: str, tier: str, label: str, add) -> None:
    """A Claude model above the tier's family needs its trigger named in Complexity."""
    family = model_family(model_cell)
    if family is None or FAMILY_RANK[family] <= TIER_RANK[tier]:
        return
    reason = bare(complexity)[len(tier):].strip(" :,;-()")
    if not reason:
        add("FAIL", label, f"Model/Effort '{short(model_cell)}' runs above the {tier} tier with no trigger in Complexity; "
            "use the tier's model or name the escalation trigger, e.g. 'standard (escalated: 2 reasoning failures)'")


def check_model_spread(facts: list, add) -> None:
    """Distinct-value check: three or more rows on one Model/Effort means tiering never happened."""
    rows = [f for f in facts if f.get("model")]
    if len(rows) < MIN_ROWS_FOR_DISTINCT_CHECK:
        return
    if len({f["model"] for f in rows}) == 1 and any(f.get("tier") != "light" for f in rows):
        add("FAIL", "-", f"all {len(rows)} rows share one Model/Effort ('{short(rows[0]['model'])}'); "
            "assign each row its own tier and model (distinct-value check)")


def check_validation(cell: str, status, label: str, add) -> None:
    """Validation holds a known evidence label, and a completed row has a verdict."""
    validation = parse_validation(cell)
    empty = bare(cell) in ("", "\u2014", "-")
    if validation is None and not empty:
        add("FAIL", label, f"Validation '{short(cell)}' must start with one of: " + "; ".join(VALIDATIONS))
    elif status == "completed" and (empty or validation in OPEN_VALIDATIONS):
        add("FAIL", label, f"Status completed requires a Validation verdict, got '{short(cell) or 'empty'}'")
    elif status == "completed" and validation in WEAK_VALIDATIONS:
        add("WARN", label, f"Validation '{short(cell)}' does not complete a task (workflows/task-quality-loop.md)")


def check_task_row(cells: list, label: str, manifest: str, add):
    """Check one 14-cell task row; return its parsed facts for the footer arithmetic."""
    facts = {"status": None, "tokens": None, "sla": None, "rem": None,
             "tier": None, "model": bare(cells[C_MODEL]).casefold()}
    if not WAVE_RE.match(cells[C_WAVE]):
        add("FAIL", label, f"Wave '{short(cells[C_WAVE])}' does not match W<number>")
    if cells[C_ASSETS] in ("", "—", "-"):
        add("FAIL", label, "Assets is empty (name the assets, or write 'none (inline)')")
    else:
        for item, base, stem in asset_items(cells[C_ASSETS]):
            if not any(mentioned(manifest, name) for name in {base, stem}):
                add("FAIL", label, f"Assets item '{short(item)}' is not mentioned in the manifest above the table")

    kb = norm(cells[C_KB])
    if not (kb.startswith("yes") or kb.startswith("no")):
        add("FAIL", label, f"Used vector DB '{short(cells[C_KB])}' must start with 'yes' (what was used) or 'no'")
    tier = norm(cells[C_COMPLEXITY]).split(" ", 1)[0].rstrip(":,;")
    if tier not in COMPLEXITY_TIERS:
        add("FAIL", label, f"Complexity '{short(cells[C_COMPLEXITY])}' must start with one of: " + ", ".join(COMPLEXITY_TIERS))
    check_model_effort(cells[C_MODEL], label, add)
    if tier in COMPLEXITY_TIERS:
        facts["tier"] = tier
        check_tier_fit(cells[C_COMPLEXITY], cells[C_MODEL], tier, label, add)

    status = parse_status(cells[C_STATUS])
    facts["status"] = status
    if status is None:
        add("FAIL", label, f"Status '{short(cells[C_STATUS])}' is not one of: " + ", ".join(sorted(STATUSES)))
    terminal = status in TERMINAL
    check_validation(cells[C_VALIDATION], status, label, add)

    sla = parse_hhmm(cells[C_SLA])
    rem = parse_hhmm(cells[C_REMAINING])
    facts["sla"], facts["rem"] = sla, rem
    if sla is None:
        add("FAIL", label, f"SLA '{short(cells[C_SLA])}' is not HH:MM")
    elif sla > MAX_SLA_MINUTES:
        add("FAIL", label, f"SLA {fmt_hhmm(sla)} exceeds the 00:30 cap; split the task")
    if rem is None:
        add("FAIL", label, f"Remaining SLA '{short(cells[C_REMAINING])}' is not HH:MM")
    else:
        if terminal and rem != 0:
            add("FAIL", label, f"Status {status} requires Remaining SLA 00:00, got {fmt_hhmm(rem)}")
        if sla is not None and rem > sla:
            add("WARN", label, f"Remaining SLA {fmt_hhmm(rem)} exceeds baseline SLA {fmt_hhmm(sla)} (possible breach)")

    kind, value, approx = parse_tokens(cells[C_TOKENS])
    facts["tokens"] = (kind, value, approx)
    if kind == "invalid":
        add("FAIL", label, f"Tokens '{short(cells[C_TOKENS])}' is not 12.3K, ~12.3K, 1.2M, est. <band>, or —")
    elif terminal and kind in ("empty", "dash", "est"):
        add("FAIL", label, f"Status {status} requires Tokens (actual usage or a ~estimate), got '{short(cells[C_TOKENS]) or 'empty'}'")
    return facts


def check_tokens_total(cell: str, facts: list, add) -> None:
    """Sum the numeric rows (a dash or est. row counts 0) and compare with the total.

    Planned bands are never summed, so the total must equal the numeric sum
    within max(0.2K, 1%), and it carries a leading ~ exactly when at least one
    summed value does. Values are in K.
    """
    total_kind, total_value, total_approx = parse_tokens(cell)
    kinds = [f["tokens"] for f in facts if f["tokens"] is not None]
    if any(k[0] == "invalid" for k in kinds):
        return  # already reported on the row; the sum would be meaningless
    numeric = sum(k[1] for k in kinds if k[0] == "num")
    label = "footer"
    if total_kind == "invalid":
        add("FAIL", label, f"Total (all tasks) Tokens '{short(cell)}' is not 12.3K, ~12.3K, 1.2M, est. <band>, or \u2014")
        return
    if total_kind != "num":
        if numeric > 0:
            add("FAIL", label, f"Total (all tasks) Tokens is '{short(cell) or 'empty'}' but the rows sum to {numeric:.1f}K")
        elif total_kind == "est":
            add("FAIL", label, f"Total (all tasks) Tokens '{short(cell)}' is a band; with nothing spent the total is \u2014 or 0.0K")
        return
    has_approx = any(k[0] == "num" and k[2] for k in kinds)
    if has_approx and not total_approx:
        add("FAIL", label, "Total (all tasks) Tokens must carry a leading ~ because a summed row is a ~ estimate")
    elif total_approx and not has_approx:
        add("FAIL", label, "Total (all tasks) Tokens carries ~ but no summed row is a ~ estimate")
    tolerance = max(0.2, 0.01 * numeric)
    if abs(total_value - numeric) > tolerance:
        add("FAIL", label, f"Total (all tasks) Tokens {cell.strip()} != sum of rows {numeric:.1f}K")


def check_footers(footer_cells: dict, facts: list, task_count: int, rows_ok: bool, add) -> None:
    label = "footer"
    total = footer_cells.get(FOOTERS[0])
    if total:
        count = parse_count(total[C_TASK])
        if count is None:
            add("FAIL", label, f"{FOOTERS[0]}: count '{short(total[C_TASK])}' (Task cell) is not a number")
        elif count != task_count:
            add("FAIL", label, f"{FOOTERS[0]}: count {count} != {task_count} task rows")
        if rows_ok:
            check_tokens_total(total[C_TOKENS], facts, add)
        slas = [f["sla"] for f in facts]
        total_sla = parse_hhmm(total[C_SLA])
        if total_sla is None:
            add("FAIL", label, f"{FOOTERS[0]}: SLA '{short(total[C_SLA])}' is not HH:MM")
        elif rows_ok and None not in slas and total_sla != sum(slas):
            add("FAIL", label, f"{FOOTERS[0]}: SLA {fmt_hhmm(total_sla)} != sum of baselines {fmt_hhmm(sum(slas))}")

    remaining_sum = None
    rems = [f["rem"] for f in facts]
    if rows_ok and None not in rems:
        remaining_sum = sum(rems)

    remaining = footer_cells.get(FOOTERS[1])
    if remaining:
        count = parse_count(remaining[C_TASK])
        open_rows = sum(1 for f in facts if f["status"] != "completed")
        if count is None:
            add("FAIL", label, f"{FOOTERS[1]}: count '{short(remaining[C_TASK])}' (Task cell) is not a number")
        elif rows_ok and count != open_rows:
            add("FAIL", label, f"{FOOTERS[1]}: count {count} != {open_rows} non-completed rows")
        rem_total = parse_hhmm(remaining[C_REMAINING])
        if rem_total is None:
            add("FAIL", label, f"{FOOTERS[1]}: Remaining SLA '{short(remaining[C_REMAINING])}' is not HH:MM")
        elif remaining_sum is not None and rem_total != remaining_sum:
            add("FAIL", label, f"{FOOTERS[1]}: Remaining SLA {fmt_hhmm(rem_total)} != sum of row Remaining SLA {fmt_hhmm(remaining_sum)}")

    path = footer_cells.get(FOOTERS[2])
    if path:
        path_sla = parse_hhmm(path[C_REMAINING])
        if path_sla is None:
            add("FAIL", label, f"{FOOTERS[2]}: Remaining SLA '{short(path[C_REMAINING])}' is not HH:MM")
        elif remaining_sum is not None and path_sla > remaining_sum:
            add("FAIL", label, f"{FOOTERS[2]}: {fmt_hhmm(path_sla)} exceeds the remaining sum {fmt_hhmm(remaining_sum)}")


def check_section(section: Section, strict: bool) -> list:
    findings = []

    def add(level: str, row: str, message: str) -> None:
        findings.append(Finding(level, section.label, row, message))

    found = find_table(section.lines)
    if found is None:
        add("FAIL", "-", "no tasks table found")
        return findings
    start, run = found
    header = split_cells(run[0])
    header_norm = [norm(c) for c in header]

    if tuple(header_norm[:3]) in LEGACY_PREFIXES:
        add("FAIL" if strict else "WARN", "header",
            f"legacy schema (| {' | '.join(header[:3])} | ...); migrate to the 14-column Tasks table contract")
        return findings
    if header_norm[:2] != ["wave", "task"]:
        add("FAIL", "header", "unrecognised table header (expected '| Wave | Task | Assets | ...')")
        return findings

    above = "\n".join([section.header] + section.lines[:start])
    for field in MANIFEST_FIELDS:
        if not re.search(r"\b" + re.escape(field) + r"\b", above):
            add("FAIL", "-", f"assets manifest above the table does not mention '{field}'")

    header_ok = check_header(header, add)

    body = run[1:]
    if body and is_separator(split_cells(body[0])):
        body = body[1:]
    else:
        add("FAIL", "header", "header is not followed by a separator row")

    facts = []
    footer_seen = []
    footer_cells = {}
    task_count = 0
    seen_numbers = set()
    rows_ok = header_ok
    for raw in body:
        cells = split_cells(raw)
        if all(c == "" for c in cells):
            continue
        first = bare(cells[0])
        key = norm(cells[0])
        if key in FOOTER_KEYS:
            name = FOOTERS[FOOTER_KEYS.index(key)]
            if name in footer_seen:
                add("FAIL", "footer", f"duplicate footer row '{name}'")
            footer_seen.append(name)
            if len(cells) != len(COLUMNS):
                add("FAIL", "footer", f"'{name}' has {len(cells)} cells, expected {len(COLUMNS)}")
            elif header_ok:
                footer_cells.setdefault(name, cells)
            continue
        if key.startswith("total") or key.startswith("remaining sla to complete"):
            add("FAIL", "footer", f"unrecognised footer row '{short(first)}'")
            continue
        task_count += 1
        number = parse_task_number(cells[C_TASK]) if len(cells) > C_TASK else None
        label = number or f"(table line {task_count})"
        if footer_seen:
            add("FAIL", label, "task row appears after the footer rows")
        if len(cells) != len(COLUMNS):
            add("FAIL", label, f"has {len(cells)} cells, expected {len(COLUMNS)}")
            rows_ok = False
            continue
        if not header_ok:
            continue
        if number is None:
            add("FAIL", label, f"Task '{short(cells[C_TASK])}' must start with the row number, e.g. '4. Implement module B'")
        elif number in seen_numbers:
            add("FAIL", label, f"duplicate row number {number}")
        seen_numbers.add(number)
        facts.append(check_task_row(cells, label, above, add))

    for name in FOOTERS:
        if name not in footer_seen:
            add("FAIL", "footer", f"missing footer row '{name}'")
    in_order = [n for n in footer_seen if n in FOOTERS]
    if len(set(in_order)) == len(FOOTERS) and in_order[:3] != list(FOOTERS):
        add("FAIL", "footer", "footer rows are out of order (expected: " + " -> ".join(FOOTERS) + ")")

    if header_ok:
        check_footers(footer_cells, facts, task_count, rows_ok, add)
        check_model_spread(facts, add)
    return findings


# --------------------------------------------------------------------------- CLI


def run_check(text: str, default_label: str, session: str, strict: bool):
    sections = split_sections(text, default_label)
    if session:
        wanted = session.casefold()
        sections = [s for s in sections if wanted in s.header.casefold()]
    findings = []
    if session and not sections:
        findings.append(Finding("FAIL", f"--session '{session}'", "-", "no section header contains the given text"))
    for section in sections:
        findings.extend(check_section(section, strict))
    return len(sections), findings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_tasks_table.py",
        description="Validate a TASKS_TABLE.md ledger against the Tasks table contract "
                    "(tool-subagents/agent-orchestrator.md).",
        epilog="Exit codes: 0 no FAIL, 1 at least one FAIL, 2 file unreadable.",
    )
    parser.add_argument("path", help="ledger file (TASKS_TABLE.md) or a file holding one tasks table")
    parser.add_argument("--session", default="",
                        help="check only sections whose '## Session:' header line contains this text (case-insensitive)")
    parser.add_argument("--strict", action="store_true",
                        help="treat a table in an earlier format (first column '#') as FAIL instead of WARN")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    path = Path(args.path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, ValueError) as exc:
        print(f"error: cannot read {args.path}: {exc}", file=sys.stderr)
        return 2
    count, findings = run_check(text, path.name, args.session, args.strict)
    for finding in findings:
        print(finding.render())
    fails = sum(1 for f in findings if f.level == "FAIL")
    warns = sum(1 for f in findings if f.level == "WARN")
    print(f"checked {count} section(s): {fails} fail, {warns} warn")
    return 1 if fails else 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(errors="replace")
        except (AttributeError, ValueError, OSError):
            pass
    sys.exit(main())
