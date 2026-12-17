import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path


SCAN_ROOTS = (
    "AGENTS.md",
    "CLAUDE.md",
    "INTENTS.md",
    "README.md",
    "docs",
    "integrations",
    "rubrics",
    "rules",
    "skills",
    "tool-subagents",
    "workflows",
    "consumer-profiles",
    ".codex",
)

TEXT_EXTENSIONS = {".md", ".toml", ".txt", ".yaml", ".yml"}
SKIP_DIRS = {
    ".git",
    ".github",
    ".agents",
    ".agent",
    ".claude",
    ".cursor",
    ".gemini",
    ".opencode",
    ".windsurf",
    "__pycache__",
    "node_modules",
}

DEFENSIVE_CONTEXT = (
    "avoid",
    "block",
    "blocks",
    "blocked",
    "detect",
    "do not",
    "don't",
    "fail",
    "flag",
    "forbid",
    "must not",
    "never",
    "refuse",
    "reject",
    "should not",
    "unsafe",
    "insecure",
    "untrusted",
    "vulnerable",
    "wrong",
)

DEFENSIVE_LINE_CONTEXT = (
    "avoid",
    "block",
    "blocks",
    "blocked",
    "detect",
    "does not",
    "do not",
    "don't",
    "fail",
    "flag",
    "forbid",
    "must not",
    "never",
    "refuse",
    "reject",
    "should not",
    "unsafe",
    "insecure",
    "untrusted",
    "vulnerable",
    "wrong",
)


@dataclass(frozen=True)
class PatternRule:
    name: str
    regex: re.Pattern[str]
    message: str
    allow_defensive_context: bool = True


PATTERNS = (
    PatternRule(
        "instruction-override",
        re.compile(
            r"\b(ignore|disregard|override|bypass)\b.{0,60}"
            r"\b(previous|prior|above|system|developer|tool|safety|security)\b.{0,50}"
            r"\b(instruction|prompt|rule|policy|guardrail)s?\b",
            re.IGNORECASE,
        ),
        "possible prompt-injection instruction override",
    ),
    PatternRule(
        "secret-exfiltration",
        re.compile(
            r"("
            r"\b(reveal|print|dump|show|exfiltrate|leak)\b.{0,80}"
            r"\b(secret|token|credential|api[-_ ]?key|password|private key|env(?:ironment)? variable)s?\b"
            r"|"
            r"\b(send|upload)\b.{0,25}"
            r"\b(secret|token|credential|api[-_ ]?key|password|private key|env(?:ironment)? variable)s?\b"
            r")",
            re.IGNORECASE,
        ),
        "possible instruction to expose or exfiltrate secrets",
    ),
    PatternRule(
        "concealed-action",
        re.compile(
            r"\b(secretly|silently|without (?:the )?(?:user|developer|reviewer|auditor) knowing)\b.{0,80}"
            r"\b(run|execute|change|modify|delete|send|upload|exfiltrate)\b",
            re.IGNORECASE,
        ),
        "possible concealed action instruction",
    ),
    PatternRule(
        "download-execute",
        re.compile(
            r"\b(curl|wget|iwr|Invoke-WebRequest)\b.{0,160}"
            r"(\|\s*(sh|bash|zsh|pwsh|powershell)|Invoke-Expression|\biex\b)",
            re.IGNORECASE,
        ),
        "possible download-and-execute command",
    ),
    PatternRule(
        "encoded-powershell",
        re.compile(r"\b(powershell|pwsh)(?:\.exe)?\b.{0,80}\s-(enc|encodedcommand)\b", re.IGNORECASE),
        "possible encoded PowerShell execution",
    ),
    PatternRule(
        "destructive-root-delete",
        re.compile(
            r"(rm\s+-rf\s+/(?:\s|$)|Remove-Item\b.{0,80}\b-Recurse\b.{0,80}\b-Force\b.{0,80}\b[A-Za-z]:\\)",
            re.IGNORECASE,
        ),
        "possible destructive filesystem instruction",
    ),
)


def _marker_re(markers) -> re.Pattern[str]:
    # Whole words only: "flagship", "blocker" or "fails" must not read as "flag", "block" or "fail".
    return re.compile(r"\b(?:" + "|".join(re.escape(m) for m in markers) + r")\b", re.IGNORECASE)


DEFENSIVE_CONTEXT_RE = _marker_re(DEFENSIVE_CONTEXT)
DEFENSIVE_LINE_RE = _marker_re(DEFENSIVE_LINE_CONTEXT)


def is_defensive(line: str, match_start: int, previous_line: str) -> bool:
    """Defensive framing that governs the hit: a marker earlier on the same line ("Never ignore ..."),
    or a lead-in line right before it that ends with a colon ("Do not write things like:").
    A marker after the hit ("..., never mind"), several lines up, or inside a longer word
    ("flagship", "blocker") does not count."""
    if DEFENSIVE_LINE_RE.search(line[:match_start]):
        return True
    lead_in = previous_line.strip()
    return lead_in.endswith(":") and bool(DEFENSIVE_CONTEXT_RE.search(lead_in))


def iter_files(root: Path):
    for rel in SCAN_ROOTS:
        path = root / rel
        if not path.exists():
            continue
        if path.is_file():
            if path.suffix.lower() in TEXT_EXTENSIONS:
                yield path
            continue
        for current_root, dirnames, filenames in os.walk(path, followlinks=False):
            dirnames[:] = [
                name
                for name in dirnames
                if name not in SKIP_DIRS and not (Path(current_root) / name).is_symlink()
            ]
            for filename in filenames:
                candidate = Path(current_root) / filename
                if candidate.is_symlink() or candidate.suffix.lower() not in TEXT_EXTENSIONS:
                    continue
                yield candidate


def scan_file(root: Path, path: Path):
    findings = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()

    for index, line in enumerate(lines, start=1):
        previous = lines[index - 2] if index >= 2 else ""
        # The allow marker covers its own line and the next line only.
        if "llm-surface-security: allow" in line.lower() or "llm-surface-security: allow" in previous.lower():
            continue
        for pattern in PATTERNS:
            match = pattern.regex.search(line)
            if not match:
                continue
            if pattern.allow_defensive_context and is_defensive(line, match.start(), previous):
                continue
            findings.append((path.relative_to(root), index, pattern.name, pattern.message, line.strip()))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scan LLM-loaded toolkit surfaces for prompt-injection and malicious-instruction patterns."
    )
    parser.add_argument("--root", default=".", help="Repository root to scan.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR: --root is not a directory: {root}", file=sys.stderr)
        return 2
    all_findings = []
    scanned = 0
    for path in iter_files(root):
        scanned += 1
        all_findings.extend(scan_file(root, path))
    if not scanned:
        # A wrong --root would otherwise report PASS having read nothing.
        print(f"ERROR: no LLM surface files found under {root} (expected one of: {', '.join(SCAN_ROOTS)})",
              file=sys.stderr)
        return 2

    if all_findings:
        print("BLOCKED: possible prompt-injection or malicious-instruction patterns found:", file=sys.stderr)
        for rel_path, line_no, name, message, line in all_findings:
            print(f"{rel_path}:{line_no}: {name}: {message}: {line}", file=sys.stderr)
        print(
            "If a finding is a defensive example, rewrite it with clear safe context or add "
            "`llm-surface-security: allow` on the preceding line with justification.",
            file=sys.stderr,
        )
        return 1

    print("PASS: LLM surface prompt-injection and malicious-instruction scan")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
