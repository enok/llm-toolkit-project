---
trigger: model_decision
description: Load when creating or editing a script, wrapper, hook or CLI helper that must run on Windows, Linux and macOS, including PowerShell sources, line endings, SHA256 pins or Git Bash quirks.
---

# Cross-platform scripts

Scripts created or modified by agents should run on Windows, Linux, and macOS.

## Requirements

- Prefer portable logic and avoid OS-specific assumptions in paths, quoting, line endings, filesystem operations, and shell features.
- Put shared behavior in a portable implementation such as Python, Node, or a small compiled CLI when practical. This applies to toolkit scripts, consumer-repo scripts, shared skills, CLI helpers, automation, setup, validation scripts, and executable examples.
- When shell-specific wrappers are needed, provide equivalent Windows PowerShell and POSIX shell entrypoints that call the same underlying logic; wrappers must not be the only way to run a shared capability unless the task is explicitly OS-specific.
- Avoid hardcoded absolute user paths, drive letters, `/tmp`-only assumptions, GNU-only flags, or shell features that break on another supported OS. Use `pathlib`, environment variables, `mktemp`, or documented OS-specific fallbacks.
- Document prerequisites and example commands for Windows, Linux, and macOS when quoting or path syntax differs.
- Validate on the current platform and structure the script so the other platforms are easy to validate. Verify at least syntax and a dry-run path for the portable entrypoint; when possible, test from a different working directory so scripts do not depend on the repo root.
- A command run through a remote device bridge can hit the bridge's per-call timeout while the process keeps running; redirect its output to a log file and poll the log (`skills/environment-diagnose/references/device-bridge.md`).

## Content hashes and byte pins

Checksums used as contract pins (SHA256 of a shipped file, fixture, or template) must be computed against the canonical LF form, not the working-tree copy. Git normalizes line endings in its object database, but a raw byte read returns whatever the checkout produced — so a pin computed on Windows with CRLF fails on every Linux and macOS checkout of the identical file, and vice versa.

- Normalize CRLF to LF before hashing, and write the normalized bytes back when the file is being added.
- Back this with `.gitattributes` (`text=auto eol=lf`) so the stored form matches the pinned form.
- Treat a hash mismatch that appears only in CI as a line-ending problem first; the file content is usually identical.

## Windows notes

- Keep PowerShell sources ASCII-only, or save them as UTF-8 with a BOM: Windows PowerShell 5.1 reads a BOM-less file in the ANSI code page, where an em dash decodes to a typographic quote that ends the string literal.
- Use PowerShell-safe quoting for Maven, Git, AWS CLI, and path arguments. Windows PowerShell 5 strips embedded double quotes from arguments passed to native executables (for example `bash.exe`); pass them after `--%` or through a script file.
- Git Bash can resolve `python` to the WindowsApps store stub; put the real interpreter directory first on `PATH`.
- Avoid destructive filesystem operations composed across shells.
- Do not assume symlink privileges; Windows may require Developer Mode, elevation, or NTFS junction fallbacks.

## POSIX notes

- Use `#!/usr/bin/env bash` only when Bash features are required.
- Keep scripts executable when committed from POSIX environments.
- Quote paths and variables because workspace paths may contain spaces.
- Under zsh (the macOS default shell) quote glob patterns and do not rely on unquoted command variables splitting into words; put multi-step logic in a bash or python script. A variable that holds several options or a command with its arguments (`H='-c a=1 -c b=2'` used as `git $H fetch`, or `K='python3 tool.py'` used as `$K add`) reaches zsh as one word and fails with 'unknown option' or 'no such file or directory': use an array, write the command inline, or run the line with bash. After such a failure check what it left behind: a failed fetch leaves old remote refs, so later comparisons use stale data; in one case a loop over an unsplit list of names moved the files but skipped re-pointing their links, which left installed skills broken until the step was re-run under bash.
- After `cmd | tee file`, `$?` is tee's status, so a failed `cmd` looks successful: record the command's own status inside the pipe (`{ cmd; echo $? > rcfile; } | tee file`). The same holds for any pipeline, since `$?` is the status of its last command: take the status from the command itself with `set -o pipefail`, with `PIPESTATUS` index zero read immediately after the pipeline, or by redirecting the output to a file and checking the status before reading the file.
- Anchor `sed` capture patterns at the start of the line: a greedy `s/.*sec = \([0-9]*\).*/` captured the `usec` field of the boot-time output instead of `sec`.
- A variable assignment placed before a command (`VAR=x cmd`) can persist in the current shell when `cmd` is a POSIX special builtin (such as `:` or `export`), and some shells also persist it for functions. Do not rely on it being temporary: use `env VAR=x cmd` or a subshell.
- A health check or backup that asks the container runtime whether a database exists must tell "absent" from "cannot be reached": run a cheap runtime probe first (for example `docker info`) and report UNKNOWN or FAIL with a non-zero exit when it fails. Otherwise "Docker is down" reads as "no database here" and the check prints SKIP and exits 0.
- Before calling a script with a selection in an environment variable, read how it takes the selection: a script that does `ONLY="$*"` overwrites any `ONLY` set in the environment with its arguments, so an empty argument list silently selects everything. Pass the selection the way the script reads it, and check the first lines of its output to confirm the selection took effect.
- Make a tool-availability check test what the code will really use: a wrapper that runs a Python script needing an importable module is not satisfied by an executable of the same name on PATH, so `command -v` reports success while every run fails. Probe the way the code loads the tool, with the same interpreter the wrapper selects, and make the not-available path return one exit code everywhere (a probe that exits 0 on one scope and 127 on another gives callers no consistent signal); name that interpreter in the failure message, with the install command and which interpreter it must install into.
