#!/usr/bin/env python3
"""Run SkillSpector static scans across toolkit skills.

The scanner is optional at the repository level. When installed, this script
validates every `skills/<name>/` directory that contains a SKILL.md file and
fails on HIGH/CRITICAL findings by default.

Scans run in parallel (`--jobs`). With `--cache-dir`, a skill whose files,
scanner version and scan mode are unchanged reuses its earlier report instead
of being scanned again. Only reports that passed the gate are cached, entries
expire after `--cache-max-age-hours`, and the allowlist and severity gate are
re-applied to every cached report, so the verdict never comes from the cache.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


DEFAULT_FAIL_SEVERITIES = "CRITICAL,HIGH"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate toolkit skills with SkillSpector static analysis."
    )
    parser.add_argument(
        "--skills-dir",
        default="skills",
        help="Directory containing one subdirectory per skill. Default: skills",
    )
    parser.add_argument(
        "--report-dir",
        default=None,
        help="Directory for per-skill JSON reports. Default: temporary directory",
    )
    parser.add_argument(
        "--allowlist",
        default="scripts/skillspector-allowlist.json",
        help=(
            "JSON file of reviewed findings to ignore. "
            "Default: scripts/skillspector-allowlist.json when present"
        ),
    )
    parser.add_argument(
        "--fail-severities",
        default=os.environ.get("SKILLSPECTOR_FAIL_SEVERITIES", DEFAULT_FAIL_SEVERITIES),
        help=(
            "Comma-separated issue/risk severities that fail validation. "
            "Default: CRITICAL,HIGH. An overall risk at one of these fails unless an issue "
            "at the same or higher severity explains it or the allowlist accepts it (id RISK)."
        ),
    )
    parser.add_argument(
        "--with-llm",
        action="store_true",
        help="Enable SkillSpector semantic LLM analysis. Default is static-only.",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=int(os.environ.get("SKILLSPECTOR_JOBS", "0") or 0),
        help="Skills scanned in parallel. Default: one per CPU (SKILLSPECTOR_JOBS).",
    )
    parser.add_argument(
        "--cache-dir",
        default=os.environ.get("SKILLSPECTOR_CACHE_DIR") or None,
        help=(
            "Reuse reports of skills whose content, scanner version and mode are "
            "unchanged (SKILLSPECTOR_CACHE_DIR). Default: no cache."
        ),
    )
    parser.add_argument(
        "--cache-max-age-hours",
        type=float,
        default=float(os.environ.get("SKILLSPECTOR_CACHE_MAX_AGE_HOURS", "24") or 24),
        help="Rescan a skill whose cached report is older than this. Default: 24",
    )
    parser.add_argument(
        "--keep-temp-reports",
        action="store_true",
        help="Keep the temporary report directory when --report-dir is not set.",
    )
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument(
        "--all",
        action="store_true",
        help="Scan every skill under --skills-dir (default when no scope flag is given).",
    )
    scope.add_argument(
        "--changed",
        action="store_true",
        help=(
            "Scan only skills whose files are added/modified/untracked in the git "
            "worktree (staged, unstaged, or new). Exits 0 when nothing changed."
        ),
    )
    parser.add_argument(
        "--skill",
        action="append",
        default=[],
        help="Scan a specific skill directory (name or path). Repeatable.",
    )
    return parser.parse_args()


def has_skillspector() -> bool:
    return importlib.util.find_spec("skillspector") is not None


def normalize_severities(value: str) -> set[str]:
    return {item.strip().upper() for item in value.split(",") if item.strip()}


def is_git_ignored(path: Path) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "-q", str(path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return result.returncode == 0


def skill_dirs(root: Path) -> list[Path]:
    skills: list[Path] = []
    for path in sorted(root.iterdir()):
        skill_file = path / "SKILL.md"
        if not skill_file.is_file():
            continue
        if is_git_ignored(skill_file):
            print(f"SKIP: {path.name} (git-ignored)")
            continue
        skills.append(path)
    return skills


def git_lines(command: list[str], cwd: Path) -> list[str]:
    result = subprocess.run(
        command, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False
    )
    if result.returncode != 0:
        # Never read a git failure as "nothing changed": that would skip the scan and report OK.
        detail = (result.stderr or "").strip().splitlines()
        raise RuntimeError(f"{' '.join(command)} failed: {detail[-1] if detail else f'exit {result.returncode}'}")
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def changed_skill_dirs(repo_root: Path, skills_root: Path) -> list[Path]:
    """Skill directories with added, modified, staged, or untracked files."""
    rel = skills_root.relative_to(repo_root).as_posix()
    commands = [
        ["git", "diff", "--name-only", "--diff-filter=ACMR", "HEAD", "--", rel],
        ["git", "diff", "--name-only", "--diff-filter=ACMR", "--cached", "HEAD", "--", rel],
        ["git", "ls-files", "--others", "--exclude-standard", "--", rel],
    ]
    dirs: set[Path] = set()
    for command in commands:
        for line in git_lines(command, repo_root):
            path = (repo_root / line).resolve()
            try:
                skill_name = path.relative_to(skills_root).parts[0]
            except (ValueError, IndexError):
                continue
            skill_dir = skills_root / skill_name
            if (skill_dir / "SKILL.md").is_file():
                dirs.add(skill_dir)
    return sorted(dirs)


def explicit_skill_dirs(repo_root: Path, skills_root: Path, names: list[str]) -> list[Path]:
    dirs: list[Path] = []
    for name in names:
        candidate = Path(name)
        if not candidate.is_absolute():
            candidate = (repo_root / candidate) if (repo_root / candidate).exists() else (skills_root / name)
        candidate = candidate.resolve()
        if candidate.name == "SKILL.md":
            candidate = candidate.parent
        if not (candidate / "SKILL.md").is_file():
            print(f"FAIL: not a skill directory: {name}", file=sys.stderr)
            return []
        dirs.append(candidate)
    return sorted(set(dirs))


UNSUPPORTED_OUTPUT_MARKER = "Safe file output is unsupported"


def scanner_command(
    skill_dir: Path, report_path: Path, with_llm: bool, use_output_flag: bool = True
) -> list[str]:
    command = [
        sys.executable,
        "-c",
        "from skillspector.cli import app; app()",
        "scan",
        str(skill_dir),
        "--format",
        "json",
    ]
    if use_output_flag:
        command += ["--output", str(report_path)]
    if not with_llm:
        command.append("--no-llm")
    return command


def extract_json_document(text: str) -> str | None:
    """Return the JSON object embedded in text (first "{" to last "}"), or None."""
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        return None
    candidate = text[start : end + 1]
    try:
        json.loads(candidate)
    except ValueError:
        return None
    return candidate


class ScanState:
    """Remembers across skills whether `--output` must be avoided."""

    def __init__(self) -> None:
        self.stdout_mode = False


def run_scan(
    skill_dir: Path,
    report_path: Path,
    with_llm: bool,
    runner,
    state: ScanState,
) -> tuple[int, str, str | None]:
    """Scan one skill. Returns (returncode, output, error).

    runner(command, capture_separately) -> (returncode, stdout, stderr); when
    capture_separately is False, stderr is merged into stdout. error is a
    one-line failure reason, or None when a report file is ready (or the
    scanner exited non-zero with a report, left for the caller to parse).
    """
    if not state.stdout_mode:
        code, out, _ = runner(scanner_command(skill_dir, report_path, with_llm), False)
        if code == 0 or report_path.is_file() or UNSUPPORTED_OUTPUT_MARKER not in out:
            return code, out, None
        state.stdout_mode = True

    code, out, err = runner(
        scanner_command(skill_dir, report_path, with_llm, use_output_flag=False), True
    )
    document = extract_json_document(out)
    if document is None:
        detail = f"exit {code}" if code else "exit 0"
        return code or 1, (err or out), (
            f"scanner stdout fallback produced no valid JSON ({detail})"
        )
    report_path.write_text(document, encoding="utf-8")
    return 0, out, None


def subprocess_runner(command: list[str], capture_separately: bool) -> tuple[int, str, str]:
    result = subprocess.run(
        command,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE if capture_separately else subprocess.STDOUT,
        timeout=180,
    )
    return result.returncode, result.stdout or "", result.stderr or ""


CACHE_FORMAT = "1"


def scanner_version() -> str:
    try:
        return importlib.metadata.version("skillspector")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def skill_content_key(skill_dir: Path, version: str, with_llm: bool) -> str:
    """SHA-256 over every file in the skill (path and bytes), the scanner version and mode."""
    digest = hashlib.sha256()
    digest.update(f"format={CACHE_FORMAT}\0version={version}\0llm={with_llm}\0".encode())
    entries: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(skill_dir, followlinks=False):
        dirnames.sort()
        base = Path(dirpath)
        entries.extend(base / name for name in filenames)
        # A directory symlink is not walked; record its target so a change still counts.
        entries.extend(base / name for name in dirnames if (base / name).is_symlink())
    for path in sorted(entries, key=lambda item: item.relative_to(skill_dir).as_posix()):
        rel = path.relative_to(skill_dir).as_posix()
        if path.is_symlink():
            digest.update(f"L\0{rel}\0{os.readlink(path)}\0".encode())
            continue
        digest.update(f"F\0{rel}\0".encode())
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 16), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()


def cache_lookup(
    cache_dir: Path | None, key: str, report_path: Path, max_age_hours: float
) -> int | None:
    """Copy a fresh cached report to report_path and return the scanner exit code it had.

    None when there is no entry, it is older than max_age_hours (the scanner can
    consult online advisories, so a report must not outlive them), or it is damaged.
    """
    if cache_dir is None:
        return None
    cached = cache_dir / f"{key}.json"
    try:
        if time.time() - cached.stat().st_mtime > max_age_hours * 3600:
            return None
        entry = json.loads(cached.read_text(encoding="utf-8"))
        returncode = entry["returncode"]
        report = entry["report"]
        if not isinstance(returncode, int) or not isinstance(report, dict):
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    report_path.write_text(json.dumps(report), encoding="utf-8")
    return returncode


def cache_store(cache_dir: Path | None, key: str, report_path: Path, returncode: int) -> None:
    """Save a scan's report with its exit code; a failed write only costs a rescan next time."""
    if cache_dir is None:
        return
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = cache_dir / f".{key}.{os.getpid()}.{threading.get_ident()}.tmp"
        tmp.write_text(json.dumps({"returncode": returncode, "report": report}), encoding="utf-8")
        os.replace(tmp, cache_dir / f"{key}.json")
    except (OSError, ValueError):
        pass


def load_allowlist(path: Path) -> list[dict[str, object]]:
    if not path.is_file():
        return []

    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)

    entries = data if isinstance(data, list) else data.get("findings", []) if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise ValueError(f"allowlist must contain a findings array: {path}")
    return [entry for entry in entries if isinstance(entry, dict)]


def issue_is_allowlisted(
    skill_name: str,
    issue: dict[str, object],
    allowlist: list[dict[str, object]],
) -> bool:
    location = issue.get("location") or {}
    if not isinstance(location, dict):
        location = {}

    issue_file = location.get("file")
    issue_line = location.get("start_line")

    for entry in allowlist:
        if entry.get("skill") != skill_name:
            continue
        if entry.get("id") != issue.get("id"):
            continue
        if entry.get("file") != issue_file:
            continue
        if entry.get("pattern") != issue.get("pattern"):
            continue

        allow_line = entry.get("line")
        if allow_line is not None and allow_line != issue_line:
            continue
        return True

    return False


def report_findings(
    skill_name: str,
    report_path: Path,
    fail_severities: set[str],
    allowlist: list[dict[str, object]],
) -> tuple[int, int, int, list[str]]:
    with report_path.open(encoding="utf-8") as handle:
        report = json.load(handle)

    risk = report.get("risk_assessment") or {}
    risk_severity = str(risk.get("severity", "")).upper()
    issues = report.get("issues") or []

    fail_count = 0
    allowlisted_count = 0
    warnings: list[str] = []

    if risk_severity:
        warnings.append(
            f"risk severity {risk_severity} score={risk.get('score', 'unknown')}"
        )

    # The overall risk blocks too, unless a reported issue at the same or a higher severity explains it
    # (that issue then blocks or is allowlisted on its own), or the allowlist accepts the risk itself
    # with an entry {"skill": ..., "id": "RISK", "severity": ...}. A CRITICAL risk with no issue, or
    # with only lower ones, no longer passes.
    rank = {"INFO": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
    if risk_severity in fail_severities:
        explained = any(
            rank.get(str(issue.get("severity", "")).upper(), -1) >= rank.get(risk_severity, 99)
            for issue in issues
        )
        accepted = any(
            entry.get("skill") == skill_name and entry.get("id") == "RISK"
            and str(entry.get("severity", "")).upper() == risk_severity
            for entry in allowlist
        )
        if accepted:
            allowlisted_count += 1
        elif not explained:
            fail_count += 1
            warnings.append(f"RISK {risk_severity} overall risk with no issue at that severity to explain it")

    for issue in issues:
        severity = str(issue.get("severity", "")).upper()
        if severity not in fail_severities:
            continue

        if issue_is_allowlisted(skill_name, issue, allowlist):
            allowlisted_count += 1
            continue

        fail_count += 1
        location = issue.get("location") or {}
        file_name = location.get("file", "<unknown>")
        line = location.get("start_line")
        suffix = f":{line}" if line else ""
        warnings.append(
            f"{issue.get('id', '<no-id>')} {severity} {file_name}{suffix} "
            f"{issue.get('pattern', '<no-pattern>')}"
        )

    return len(issues), fail_count, allowlisted_count, warnings


def main() -> int:
    args = parse_args()

    if not has_skillspector():
        print(
            "SKIP: SkillSpector is not installed. Install from "
            "https://github.com/NVIDIA/SkillSpector and re-run this script."
        )
        return 127

    repo_root = Path.cwd()
    skills_root = (repo_root / args.skills_dir).resolve()
    if not skills_root.is_dir():
        print(f"FAIL: skills directory not found: {skills_root}", file=sys.stderr)
        return 1

    fail_severities = normalize_severities(args.fail_severities)
    if not fail_severities:
        print("FAIL: --fail-severities must include at least one severity", file=sys.stderr)
        return 1

    allowlist_path = (repo_root / args.allowlist).resolve()
    allowlist = load_allowlist(allowlist_path)
    if allowlist:
        print(f"Allowlist: {allowlist_path} ({len(allowlist)} reviewed finding(s))")

    temp_dir: Path | None = None
    if args.report_dir:
        report_dir = Path(args.report_dir).resolve()
        report_dir.mkdir(parents=True, exist_ok=True)
    else:
        temp_dir = Path(tempfile.mkdtemp(prefix="skillspector-"))
        report_dir = temp_dir

    if args.skill:
        skills = explicit_skill_dirs(repo_root, skills_root, args.skill)
        if not skills:
            return 1
    elif args.changed:
        try:
            skills = changed_skill_dirs(repo_root, skills_root)
        except RuntimeError as exc:
            print(f"FAIL: cannot list changed skills: {exc}", file=sys.stderr)
            return 1
        if not skills:
            print("OK: no added or modified skills to scan.")
            return 0
    else:
        skills = skill_dirs(skills_root)
    if not skills:
        print(f"FAIL: no skills with SKILL.md found under {skills_root}", file=sys.stderr)
        return 1

    total_issues = 0
    total_failures = 0
    total_allowlisted = 0
    failed_scans: list[str] = []
    scan_state = ScanState()

    print(
        "SkillSpector validation: "
        f"{len(skills)} skills, mode={'llm' if args.with_llm else 'static-only'}, "
        f"fail_severities={','.join(sorted(fail_severities))}"
    )
    print(f"Reports: {report_dir}")

    jobs = args.jobs if args.jobs > 0 else (os.cpu_count() or 1)
    cache_dir = Path(args.cache_dir).resolve() if args.cache_dir else None
    version = scanner_version()
    if cache_dir:
        print(f"Cache: {cache_dir} (skillspector {version})")

    def scan_one(skill: Path) -> tuple[Path, Path, int, str, str | None, bool]:
        report_path = report_dir / f"{skill.name}.json"
        key = skill_content_key(skill, version, args.with_llm) if cache_dir else ""
        if cache_dir:
            cached_code = cache_lookup(cache_dir, key, report_path, args.cache_max_age_hours)
            if cached_code is not None:
                return skill, report_path, cached_code, "", None, True
        # A report left by an earlier run in a reused --report-dir must never stand in for this scan.
        report_path.unlink(missing_ok=True)
        returncode, output, error = run_scan(
            skill, report_path, args.with_llm, subprocess_runner, scan_state
        )
        # Cache only a report that passes the gate: a crash, a timeout or a blocker (which
        # can come from a transient lookup failure) is scanned again on the next run.
        if cache_dir and error is None and report_path.is_file():
            try:
                blockers = report_findings(skill.name, report_path, fail_severities, allowlist)[1]
            except (OSError, ValueError):
                blockers = 1
            if blockers == 0:
                cache_store(cache_dir, key, report_path, returncode)
        return skill, report_path, returncode, output, error, False

    try:
        cached_count = 0
        with ThreadPoolExecutor(max_workers=max(1, min(jobs, len(skills)))) as pool:
            results = list(pool.map(scan_one, skills))
        for skill, report_path, returncode, output, error, from_cache in results:
            cached_count += int(from_cache)
            if error:
                failed_scans.append(f"{skill.name}: {error}")
                print(output.rstrip())
                continue
            if returncode != 0:
                if not report_path.is_file():
                    failed_scans.append(f"{skill.name}: scanner exited {returncode}")
                    print(output.rstrip())
                    continue
                print(f"NOTE: {skill.name} scanner exited {returncode}; parsing report")

            issue_count, fail_count, allowlisted_count, warnings = report_findings(
                skill.name, report_path, fail_severities, allowlist
            )
            total_issues += issue_count
            total_failures += fail_count
            total_allowlisted += allowlisted_count

            status = "FAIL" if fail_count else "OK"
            print(
                f"{status}: {skill.name} "
                f"({issue_count} issue(s), {fail_count} blocker(s), "
                f"{allowlisted_count} allowlisted{', cached report' if from_cache else ''})"
            )
            for warning in warnings[:8]:
                print(f"  - {warning}")
            if len(warnings) > 8:
                print(f"  - ... {len(warnings) - 8} more blocker(s)")
        if cache_dir:
            print(f"Cache: {cached_count} reused, {len(skills) - cached_count} scanned.")

        if failed_scans:
            print("FAIL: SkillSpector scan failures:", file=sys.stderr)
            for failure in failed_scans:
                print(f"  - {failure}", file=sys.stderr)
            return 1

        if total_failures:
            print(
                f"FAIL: SkillSpector found {total_failures} blocker(s) "
                f"across {total_issues} total issue(s).",
                file=sys.stderr,
            )
            return 1

        print(
            f"OK: SkillSpector scanned {len(skills)} skill(s); "
            f"{total_issues} total issue(s), 0 blocker(s), "
            f"{total_allowlisted} allowlisted."
        )
        return 0
    finally:
        if temp_dir and not args.keep_temp_reports:
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
