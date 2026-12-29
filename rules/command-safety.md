---
trigger: model_decision
description: Load when about to run a shell command that downloads, pipes, installs, deletes, rewrites Git history, touches secrets or uses sudo, starts a desktop app such as Docker Desktop from an agent shell on Windows, when quoting regex patterns or PowerShell and bash arguments, or when giving the user commands to run on another machine.
---

# Command safety

Before running a local command that has side effects, review it for safety first.

## Always review

- Commands with network access, downloads, or uploads
- Commands with pipes, shell substitution, or inline interpreter execution
- Commands whose literal search patterns or regexes contain shell-active characters such as backticks, `$()`, `;`, `&`, `|`, `<`, or `>`
- Installers and dependency-management commands
  - Before adding a package, detect the project's dependency manager with a single command that checks for lock and manifest files (uv lock or tool config, Poetry section, Pipfile, conda environment file, requirements.txt) and use that tool's add and sync commands; never override an existing manager with another. If none exists, default to a project-local venv, call its interpreter and pip by explicit path, and re-freeze requirements after installing; never run a bare global `pip install`. Probe reactively: skip proactive availability checks before writing code, run them only on an ImportError or explicit install request, and bundle all probes into one command rather than many one-line calls. Inside a notebook, check and install in cells so the kernel's environment is the one changed. (external guidance, untested here)
- Destructive file operations or Git history rewrites
  - Data stores are stop-and-ask too: dropping tables, views, schemas, or databases; truncating; DELETE with no WHERE or a tautological one; recursive removal of object-store prefixes or buckets; deleting projects, secrets, or datasets; destroying encryption keys. Before running one, tell the user the impact (what and how much is lost, whether backups or time-travel exist) and why it is needed, ask for explicit approval, and proceed only on a clear yes in the conversation. Consent is per operation: an earlier approval of a different statement does not cover this one. If it is unclear whether an operation is destructive, treat it as destructive. (external guidance, untested here)
- Commands touching secrets, auth files, or system-managed paths
- Privileged commands such as `sudo` or `su`

## Review flow

1. Split chained commands into independent segments.
2. If the repository provides a command-assessment script or policy, follow it.
3. Block critical-risk commands by default until the user explicitly reconfirms.
4. Ask for confirmation on high-risk commands and propose a safer alternative.
5. Quote literal patterns so the shell does not execute them. Prefer single-quoted literals for `rg`, `sed`, and similar; escape backticks or `$` when single quotes are not possible.
6. Keep the final command as narrow as possible.

## Windows command reliability

On Windows, command correctness includes the shell boundary.

- Prefer PowerShell-native commands for Windows filesystem and Git work unless a
  script specifically requires Git Bash.
- Keep Git Bash invocations narrow. Avoid broad pipelines that enumerate many
  Git metadata files or spawn a new shell per path when a scoped filesystem scan
  gives the same answer.
- Do not assume bare `bash` resolves to Git for Windows; it may invoke a WSL
  shim with different paths, repository state, credentials, and tools. Prefer
  the repository's PowerShell wrapper or resolve Git-for-Windows `bash.exe`
  explicitly. Before trusting a gate that reports no changed work, compare its
  discovery output with a host-side changed-file inventory and require every
  expected path.
- If a command times out, verify the resulting state before retrying or
  reporting failure. Some Git and filesystem commands finish after the tool
  timeout window.
- When passing PowerShell through Bash, quote or escape `$` so PowerShell
  variables such as `$_` are not expanded by Bash first.
- When passing paths to `cmd.exe` built-ins such as `mklink`, convert them to
  backslashed Windows form first (`cygpath -w` in Git Bash). `cmd.exe` parses
  forward-slash paths like `C:/Users/...` as switches and fails.
- Batch validation work into one script or one shell session when possible; many
  tiny cross-shell calls are slower and harder to reason about.

## Starting desktop apps from an agent shell on Windows

A shell or plugin started by a packaged (MSIX) desktop app, such as the agent shell of Claude Desktop, can inherit that package's AppData virtualization even without a package identity. An app it launches then writes under `%LOCALAPPDATA%\Packages\<package>\LocalCache\` instead of the real profile, and Windows AF_UNIX socket files created there later fail to open, rename or delete with error 1920 ("The file cannot be accessed by the system").

- Never start Docker Desktop, or another app that keeps Unix-domain sockets under AppData, by running its executable from an agent shell. Ask the user to start it, rely on its sign-in auto-start, or launch it through the desktop shell: `explorer.exe "<path to Docker Desktop.exe>"`.
- Resolve the install path from the uninstall registry entry instead of assuming `C:\Program Files`; per-user installs live under `%LOCALAPPDATA%\Programs\`.
- A Docker Desktop crash at startup that names a `.sock` or `dockerInference` path with that error is this problem. Reinstalling does not fix it, and restarts from the agent shell recreate it. Recovery: `skills/environment-diagnose/references/device-bridge.md` › "Docker Desktop crashes after an agent started it".

## Shell state does not reliably persist across tool calls

Exported environment variables can silently reset between separate command-execution tool calls, even when the working directory persists. Treating "the shell" as one continuous session across calls is the natural mental model but is wrong for at least some tool implementations. Export and consume a credential or dynamic value in the **same** call:

```bash
export API_TOKEN="..."
curl -u "user:${API_TOKEN}" "https://.../api/json"
```

Never split the export and the use across two separate tool invocations when the value matters (credentials, tokens, dynamic config). If a credential independently verified as correct still fails when used from inside a tool call, decode the literal bytes actually sent (e.g. `curl -v`, inspect the `Authorization` header) before assuming the credential itself is wrong — compare what was actually transmitted to what was intended.

`/tmp` in a device shell can be shared between sessions. Write a helper script to a fresh `mktemp -d` folder and run it only with `&&` after the write: with a fixed name such as `/tmp/e.py` owned by another session, the write failed with "Permission denied" and the other session's script ran instead.

## Commands handed to the user

Before you give the user a block to run on a machine you cannot reach:

- Look up what is already known about that machine (project notes, earlier
  output). A state kept there on purpose must not stop the block: in one case a
  `set -e` block quit at a folder recorded as `blocked` weeks earlier, and the
  steps after it never ran.
- Use stop-on-first-error only for steps that depend on each other. Give
  independent steps as separate commands.
- End with a command whose output proves the result, and say what it should
  print.

## Encoded commands and tool folder access

- Write files as plain text through the file tool or a quoted heredoc, never
  through encoded one-liners (gzip plus base64, `FromBase64String`): antivirus
  and security filters flag them as malicious command lines, and such a filter
  can fail closed on a mislabelled file too.
- Grant a tool folder access from evidence: allow only the folders its log
  shows were actually used, and deliberately exclude credential and config
  folders and the tool's own config folder (a session that can write there can
  lift its own limits).

## Credential handoff and discovery

When a task needs a credential the session does not already have:

- **Never enumerate, probe, or guess** at a credential's identity, username pairing, or shape — looping plausible usernames against one token, listing OS credential-manager entries, or printing even a masked prefix/length "to sanity check" are all in scope for this, not just literal secret reads. Ask the human for it directly instead.
- **Never delegate** a task to a sub-agent or tool whose prompt would need to embed literal credential commands or values; do that specific step inline in the current session instead.
- **Relay the credential through a scratch file**, not chat text: ask the human to write it to a temp file, read the file once, use the value immediately (same call, per the section above), then delete the temp file before doing anything else. This avoids a secret persisting in plaintext conversation history.
- Cross-check a handed-over credential's shape against the target system before spending time debugging apparent auth failures — different providers' tokens have recognizably different shapes, and being handed the wrong credential (pointed at the wrong system) is an easy-to-miss failure mode when multiple tokens are in flight.
- A safety classifier may block credential-adjacent actions beyond literal secret reads (env enumeration, username guessing, credential-store listing, credential-bearing delegation) while still allowing use of a credential once it is legitimately in hand. Treat a block here as a boundary to respect, not a puzzle to route around with a cleverer masked command.

## RTK command-output optimization

RTK (an open-source command-output compactor) may be used only where a
specific version and platform build has passed a privacy and provenance review
for your environment. On such a reviewed deployment, invoke the `rtk` binary
explicitly for high-output, non-interactive read/build/test commands whose
compact form preserves the evidence needed for the task. Good candidates
include Git status/log/diff, repository searches, dependency listings, and test
or lint runs. Other operating systems and RTK versions require their own
review before use.

- Do not route commands that mutate repository/history, remote services,
  infrastructure, privileges, approvals, or release/deployment state through
  RTK. Keep Git writes and history changes, Terraform/OpenTofu
  apply/destroy/import/state operations, cloud API mutations, and PR state
  changes on their raw command paths. Ordinary local compilation, tests, lint,
  and their disposable artifacts remain valid RTK candidates.
- Use the raw command when byte-exact output, full security evidence, complete
  Terraform plans, release evidence, or production diagnostics are required.
  Treat compact output as an optimization, not as the only source of truth.
- Preserve and check the wrapped command's exit status. If filtering fails or
  omits required evidence, rerun only the narrow command with RTK disabled.
- Never put secrets, tokens, credentials, or signed URLs in command arguments.
- Keep RTK telemetry, recall store, raw-output tee, hook audit, and command
  history off, and verify the effective environment plus the absence of any
  history/recall database, tee directory, or audit log after a smoke test.
  `[tracking] enabled = false` is parsed but not honoured, so
  `RTK_DB_PATH` is the only tracking control. RTK 1.x adds a recall store,
  switched off by `RTK_TEE=0`, `RTK_RECALL=0` and `[retriever] mode = "disabled"`.
- Never run `rtk init`, `rtk trust`, `rtk telemetry enable`, `rtk llm-proxy`,
  `rtk claude`, `rtk pipeline add` or `rtk plugins`.
- The reviewed deployment (version, install, environment, config, smoke test)
  is in `skills/token-efficiency/references/rtk-reviewed-deployment.md`.
- Report RTK reduction statistics only as approximate command-output savings;
  they are not exact tokenizer counts or total model/billing reductions.

## Link and generated-surface repair

Repair scripts that manage symlinks, junctions, or generated LLM surfaces must
preserve working links until a replacement is ready.

- Before a generator, mirror, sync, cleanup, or repair mutates a worktree,
  enumerate symlinks, junctions, and other reparse points in scope. Resolve
  each final target and prove it is contained by an explicitly approved
  writable root. A separate worktree is not an isolation boundary when a link
  resolves into another checkout; exclude unresolved or out-of-root targets
  and fail closed.
- Create the replacement link in a temporary path first, then verify target,
  type, and readability before replacing the existing link.
- Do not delete a healthy existing symlink or junction before the replacement
  has been verified.
- If an expected link path contains a regular file or directory, stop unless the
  user or script flag explicitly requested replacement.
- Treat optional compatibility links as warnings when canonical generated
  surfaces can still be refreshed safely.
- If Windows privileges, ACLs, or synced-folder behavior block link creation, report
  the exact path and command; do not leave the repo with a broken generated
  surface.
- If a command crossed a link boundary and mutated an external target, stop
  related writers before recovery. Inventory the affected paths, Git state,
  file modes, and link metadata; preserve the current affected bytes and dirty
  tracked state in a contained quarantine; and diff the proposed restore.
  Require explicit approval of the exact paths and trusted pre-incident ref
  before overwriting them, then compare restored bytes and link targets. Never
  use broad reset, recursive cleanup, or unvalidated archive extraction as
  recovery, and retain untracked evidence until review confirms the tracked
  surface is whole.

## Local artifact and preview boundaries

Generated artifact helpers still need explicit trust boundaries even when they
only run on a developer machine.

- For cleanup or overwrite paths, require a relative child path, resolve the
  parent and child to absolute paths, and verify the child is strictly under the
  expected parent before recursive delete, move, or overwrite operations.
- Do not trust string concatenation such as `Join-Path $outDir $userInput`
  without a resolved-path containment check.
- For temporary preview servers, bind explicitly to loopback, such as
  `127.0.0.1`, not only a loopback browser URL.
- Add focused validation for traversal inputs like `..` and for loopback-only
  listeners when a script starts a server.

This is guidance for the agent, not kernel-level enforcement.
