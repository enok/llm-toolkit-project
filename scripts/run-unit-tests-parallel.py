#!/usr/bin/env python3
"""Run the unittest suite with one process per test module, several at a time.

Same discovery as `python3 -m unittest discover -s tests` (files matching
`test*.py`), but each module runs in its own interpreter so modules execute in
parallel. Output of a module is printed whole, slowest modules are listed, and
the exit code is non-zero when any module fails, errors or runs no tests.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAN_RE = re.compile(r"^Ran (\d+) tests? in", re.MULTILINE)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start-dir", default="tests", help="Discovery directory. Default: tests")
    parser.add_argument("--pattern", default="test*.py", help="Module pattern. Default: test*.py")
    parser.add_argument(
        "--jobs",
        type=int,
        default=int(os.environ.get("UNIT_TEST_JOBS", "0") or 0),
        help="Modules run at once. Default: one per CPU (UNIT_TEST_JOBS).",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Print every module's output.")
    return parser.parse_args()


def run_module(start_dir: str, module_file: Path, verbose: bool) -> tuple[str, int, int, float, str]:
    command = [
        sys.executable, "-m", "unittest", "discover",
        "-s", start_dir, "-p", module_file.name,
    ]
    if verbose:
        command.append("-v")
    # No .pyc writes: a module importing a script would otherwise create a __pycache__
    # folder in the checkout while another module, running at the same time, compares
    # the checkout's files before and after its own work.
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    began = time.monotonic()
    result = subprocess.run(
        command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False, env=env
    )
    elapsed = time.monotonic() - began
    match = RAN_RE.search(result.stdout or "")
    ran = int(match.group(1)) if match else 0
    return module_file.stem, result.returncode, ran, elapsed, result.stdout or ""


def main() -> int:
    args = parse_args()
    start = Path(args.start_dir)
    modules = sorted(path for path in start.glob(args.pattern) if path.is_file())
    if not modules:
        print(f"FAIL: no test modules match {args.pattern} under {start}", file=sys.stderr)
        return 1
    jobs = args.jobs if args.jobs > 0 else (os.cpu_count() or 1)
    print(f"Unit tests: {len(modules)} modules, {jobs} at a time")

    began = time.monotonic()
    # Start the largest modules first so a long one does not start last and set the wall time.
    queue = sorted(modules, key=lambda path: (-path.stat().st_size, path.name))
    with ThreadPoolExecutor(max_workers=max(1, min(jobs, len(modules)))) as pool:
        results = list(pool.map(lambda path: run_module(args.start_dir, path, args.verbose), queue))
    wall = time.monotonic() - began

    failed: list[str] = []
    total = 0
    for name, code, ran, elapsed, output in results:
        total += ran
        if code != 0 or ran == 0:
            failed.append(name)
        if args.verbose or code != 0 or ran == 0:
            print(f"===== {name} (exit {code}, {ran} tests, {elapsed:.1f}s) =====")
            print(output.rstrip())

    print("Slowest modules:")
    for name, _code, ran, elapsed, _out in sorted(results, key=lambda item: -item[3])[:5]:
        print(f"  {elapsed:6.1f}s  {name} ({ran} tests)")

    if failed:
        print(f"FAIL: {len(failed)} module(s) failed: {', '.join(failed)}", file=sys.stderr)
        return 1
    print(f"OK: ran {total} tests in {len(modules)} modules in {wall:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
