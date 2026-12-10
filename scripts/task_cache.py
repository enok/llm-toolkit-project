#!/usr/bin/env python3
"""Content-addressed cache of validated lane results, kept beside the orchestrator.

The orchestrator dispatches the same read-only work again and again: the same
review of an unchanged file, the same scan of the same folder, the same research
brief in a later session. This cache lets the root skip a lane whose exact
inputs it has already processed and validated.

A key is the SHA-256 of: the task kind, the brief (whitespace-normalised), the
acceptance criteria, the content of every input file (a folder is walked), and
any external reference the lane read (a commit SHA, a URL with its version).
Change one byte of any of these and the key changes, so a hit is never stale by
construction. Entries also expire after --max-age-days (default 7).

Only results whose validator returned pass are stored, and a result that looks
like it carries a secret is refused. The cache lives outside the repository, one
folder per project:
``$LLM_TOOLKIT_CACHE_DIR`` or the user cache dir (``$XDG_CACHE_HOME`` or
``~/.cache``; ``%LOCALAPPDATA%`` on Windows) / ``llm-toolkit/task-cache/<project>``.

Usage:
    python scripts/task_cache.py key    --kind K --brief FILE [--criteria FILE] [--input PATH ...] [--ref TEXT ...]
    python scripts/task_cache.py lookup  (same key options) [--max-age-days N] [--json]
    python scripts/task_cache.py store   (same key options) --result FILE --verdict pass
                                          [--validator NAME] [--model TEXT] [--tokens 12.4K]
    python scripts/task_cache.py stats  [--json]
    python scripts/task_cache.py prune  [--max-age-days N]
    python scripts/task_cache.py invalidate (KEY | --all)

``lookup`` exits 0 and prints the cached result on a hit, 1 on a miss; every
command exits 2 on a usage or input error. Pure standard library; runs
unchanged on Windows, Linux, and macOS.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCHEMA = "task-cache/1"
DEFAULT_MAX_AGE_DAYS = 7
KEY_RE = re.compile(r"^[0-9a-f]{64}$")
SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv", "venv", ".generated"})
MAX_INPUT_FILES = 5000
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}\b"),
    re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)\s*[:=]\s*['\"]?[^\s'\"]{8,}"),
)


class CacheError(Exception):
    """A usage or input problem; reported with exit code 2."""


# --------------------------------------------------------------------------- location


def project_root(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).resolve()
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True)
        return Path(out.stdout.strip()).resolve()
    except (OSError, subprocess.CalledProcessError):
        return Path.cwd().resolve()


def cache_dir(root: Path) -> Path:
    base = os.environ.get("LLM_TOOLKIT_CACHE_DIR")
    if base:
        parent = Path(base).expanduser()
    elif os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        parent = Path(os.environ["LOCALAPPDATA"]) / "llm-toolkit" / "task-cache"
    else:
        parent = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "llm-toolkit" / "task-cache"
    digest = hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:10]
    name = re.sub(r"[^A-Za-z0-9._-]", "-", root.name) or "project"
    return parent / f"{name}-{digest}"


# --------------------------------------------------------------------------- key


def normalise(text: str) -> str:
    return "\n".join(" ".join(line.split()) for line in text.replace("\r\n", "\n").strip().split("\n"))


def read_text(path: str | None) -> str:
    if not path:
        return ""
    if path == "-":
        return sys.stdin.read()
    try:
        return Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise CacheError(f"{path} is not UTF-8 text: {error.reason}") from error
    except OSError as error:
        raise CacheError(f"cannot read {path}: {error}") from error


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def walk_files(folder: Path) -> list:
    files = []
    for current, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        files.extend(Path(current) / name for name in names)
    return sorted(files)


def input_digests(paths: list, root: Path) -> dict:
    """Map each input file (relative to the project root when inside it) to its SHA-256."""
    result = {}
    for raw in paths:
        path = Path(raw).expanduser()
        path = path if path.is_absolute() else (Path.cwd() / path)
        if not path.exists():
            raise CacheError(f"input does not exist: {raw}")
        for item in [path] if path.is_file() else walk_files(path):
            if len(result) >= MAX_INPUT_FILES:
                raise CacheError(f"more than {MAX_INPUT_FILES} input files; narrow the inputs")
            resolved = item.resolve()
            try:
                label = resolved.relative_to(root).as_posix()
            except ValueError:
                label = resolved.as_posix()
            result[label] = file_digest(resolved)
    return dict(sorted(result.items()))


def build_spec(args, root: Path) -> dict:
    if not args.kind or not args.kind.strip():
        raise CacheError("--kind is required")
    brief = normalise(read_text(args.brief))
    if not brief:
        raise CacheError("--brief is required and must not be empty")
    return {
        "schema": SCHEMA,
        "kind": args.kind.strip(),
        "brief_sha256": hashlib.sha256(brief.encode("utf-8")).hexdigest(),
        "criteria_sha256": hashlib.sha256(normalise(read_text(args.criteria)).encode("utf-8")).hexdigest(),
        "inputs": input_digests(args.input, root),
        "refs": sorted(r.strip() for r in args.ref if r.strip()),
    }


def spec_key(spec: dict) -> str:
    return hashlib.sha256(json.dumps(spec, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- storage


def entry_path(folder: Path, key: str) -> Path:
    if not KEY_RE.match(key):
        raise CacheError(f"not a cache key: {key!r}")
    return folder / f"{key}.json"


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def save(path: Path, entry: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp") as handle:
        json.dump(entry, handle, indent=2, sort_keys=True)
        temp = Path(handle.name)
    try:
        os.chmod(temp, 0o600)
    except OSError:
        pass
    os.replace(temp, path)


def expired(entry: dict, max_age_days: float, now: float) -> bool:
    return now - float(entry.get("created", 0)) > max_age_days * 86400


def parse_tokens(text: str | None) -> float:
    match = re.match(r"^~?(\d+(?:\.\d+)?)([KM])$", (text or "").strip())
    if not match:
        return 0.0
    return float(match.group(1)) * (1000 if match.group(2) == "M" else 1)


# --------------------------------------------------------------------------- commands


def cmd_key(args, root, folder) -> int:
    print(spec_key(build_spec(args, root)))
    return 0


def cmd_lookup(args, root, folder) -> int:
    spec = build_spec(args, root)
    key = spec_key(spec)
    path = entry_path(folder, key)
    entry = load(path)
    now = time.time()
    if entry is None or entry.get("spec") != spec or expired(entry, args.max_age_days, now):
        print(f"miss {key}", file=sys.stderr)
        return 1
    entry["hits"] = int(entry.get("hits", 0)) + 1
    entry["last_hit"] = now
    save(path, entry)
    if args.json:
        print(json.dumps({k: entry[k] for k in entry if k != "spec"}, indent=2, sort_keys=True))
    else:
        print(f"hit {key} (validated by {entry.get('validator') or 'unknown'}, model {entry.get('model') or 'unknown'}, "
              f"saved {entry.get('tokens') or 'unknown'})", file=sys.stderr)
        sys.stdout.write(entry["result"] if entry["result"].endswith("\n") else entry["result"] + "\n")
    return 0


def cmd_store(args, root, folder) -> int:
    if args.verdict.strip().casefold() != "pass":
        raise CacheError("only a result whose validator returned pass is cached")
    result = read_text(args.result)
    if not result.strip():
        raise CacheError("--result is empty")
    for pattern in SECRET_PATTERNS:
        if pattern.search(result):
            raise CacheError("result looks like it contains a secret; not cached")
    spec = build_spec(args, root)
    key = spec_key(spec)
    save(entry_path(folder, key), {
        "key": key, "spec": spec, "result": result, "verdict": "pass",
        "validator": args.validator or "", "model": args.model or "", "tokens": args.tokens or "",
        "created": time.time(), "hits": 0,
    })
    print(key)
    return 0


def entries(folder: Path):
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        entry = load(path)
        if isinstance(entry, dict):
            yield path, entry


def cmd_stats(args, root, folder) -> int:
    rows = [entry for _, entry in entries(folder)]
    saved = sum(parse_tokens(e.get("tokens")) * int(e.get("hits", 0)) for e in rows)
    stats = {"folder": str(folder), "entries": len(rows), "hits": sum(int(e.get("hits", 0)) for e in rows),
             "tokens_saved_k": round(saved, 1)}
    print(json.dumps(stats, indent=2) if args.json else
          f"{stats['entries']} entries, {stats['hits']} hits, ~{stats['tokens_saved_k']}K tokens saved ({folder})")
    return 0


def cmd_prune(args, root, folder) -> int:
    now, removed = time.time(), 0
    for path, entry in entries(folder):
        if expired(entry, args.max_age_days, now) or entry.get("spec", {}).get("schema") != SCHEMA:
            path.unlink(missing_ok=True)
            removed += 1
    print(f"removed {removed} entries")
    return 0


def cmd_invalidate(args, root, folder) -> int:
    if args.all == bool(args.key):
        raise CacheError("give one KEY or --all")
    if args.all:
        targets = [path for path, _ in entries(folder)]
    else:
        targets = [entry_path(folder, args.key)]
    removed = 0
    for path in targets:
        if path.exists():
            path.unlink()
            removed += 1
    print(f"removed {removed} entries")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--project-root", help="project whose cache to use (default: git top level, else cwd)")
    sub = parser.add_subparsers(dest="command", required=True)

    def key_options(p):
        p.add_argument("--kind", required=True, help="task kind, e.g. review, scan, research, test-run")
        p.add_argument("--brief", required=True, help="file holding the lane brief ('-' for stdin)")
        p.add_argument("--criteria", help="file holding the acceptance criteria")
        p.add_argument("--input", action="append", default=[], help="input file or folder (repeatable)")
        p.add_argument("--ref", action="append", default=[], help="external input version, e.g. a SHA (repeatable)")

    p = sub.add_parser("key", help="print the cache key")
    key_options(p)
    p = sub.add_parser("lookup", help="print the cached result on a hit (exit 0), exit 1 on a miss")
    key_options(p)
    p.add_argument("--max-age-days", type=float, default=DEFAULT_MAX_AGE_DAYS)
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("store", help="cache a validated result")
    key_options(p)
    p.add_argument("--result", required=True, help="file holding the lane's validated return")
    p.add_argument("--verdict", required=True, help="the validator's verdict; only 'pass' (any case) is stored")
    p.add_argument("--validator", help="validator that passed the result")
    p.add_argument("--model", help="model and effort that produced it")
    p.add_argument("--tokens", help="tokens the lane spent, e.g. 12.4K (counted as saved on each hit)")
    p = sub.add_parser("stats", help="entries, hits and tokens saved")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("prune", help="remove expired entries")
    p.add_argument("--max-age-days", type=float, default=DEFAULT_MAX_AGE_DAYS)
    p = sub.add_parser("invalidate", help="remove one entry or all")
    p.add_argument("key", nargs="?")
    p.add_argument("--all", action="store_true")
    return parser


COMMANDS = {"key": cmd_key, "lookup": cmd_lookup, "store": cmd_store, "stats": cmd_stats,
            "prune": cmd_prune, "invalidate": cmd_invalidate}


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    root = project_root(args.project_root)
    try:
        return COMMANDS[args.command](args, root, cache_dir(root))
    except CacheError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
