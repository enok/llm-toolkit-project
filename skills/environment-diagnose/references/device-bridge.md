# Device bridge, cloud sandbox and Windows tool pitfalls

Detail for the Known pitfalls in `SKILL.md`. Covers a cloud session working with a user's PC through a device bridge (`device_bash`, Desktop Commander), the sandbox's limits, and diagnosing an unreachable site.

## Contents

- [Moving and refreshing files through the bridge mount](#moving-and-refreshing-files-through-the-bridge-mount)
- [Zero-context patch from sandbox to device worktree](#zero-context-patch-from-sandbox-to-device-worktree)
- [Cowork bridge hides skills/ and tool-subagents/](#cowork-bridge-hides-skills-and-tool-subagents)
- [gh in the cloud sandbox](#gh-in-the-cloud-sandbox)
- [Desktop Commander on Windows: long scans](#desktop-commander-on-windows-long-scans)
- [A site will not open for the user](#a-site-will-not-open-for-the-user)
- [Windows security gate](#windows-security-gate)
- [A command that reads standard input swallows the rest of a piped script](#a-command-that-reads-standard-input-swallows-the-rest-of-a-piped-script)
- [Git over SSH from an automation-started process on macOS](#git-over-ssh-from-an-automation-started-process-on-macos)
- [A here-document shell that starts a background job keeps repeating](#a-here-document-shell-that-starts-a-background-job-keeps-repeating)
- [Approvals a device session accepts](#approvals-a-device-session-accepts)
- [Docker Desktop crashes after an agent started it](#docker-desktop-crashes-after-an-agent-started-it)
- [A file looks missing from cloud storage: compare the accounts](#a-file-looks-missing-from-cloud-storage-compare-the-accounts)
- [Google connectors: limits of the Drive and Calendar tools](#google-connectors-limits-of-the-drive-and-calendar-tools)
- [Google Drive for desktop on Windows: errors that never clear](#google-drive-for-desktop-on-windows-errors-that-never-clear)
- [Google Drive for desktop on macOS: a folder link that never uploads](#google-drive-for-desktop-on-macos-a-folder-link-that-never-uploads)
- [Organizing Drive files the connector cannot change](#organizing-drive-files-the-connector-cannot-change)

## Moving and refreshing files through the bridge mount

- Refreshing files that already exist on the mount with `tar -xzf pkg.tgz -C existing_dir` or `cp new old` fails with `Cannot open: File exists`: the mount refuses unlink by default, so replace-by-recreate fails. Never unlink/recreate existing names there (no `tar -x`, `cp`, `mv` over them).
- Extract or copy to a NEW folder on the mount, then overwrite each existing file in place: `cat new/file > old/file` (truncate + write, no delete permission needed). Verify with `md5sum`.
- A command run through the bridge can hit its per-call timeout while the process keeps running: redirect output to a log file and poll the log.
- Keep transfer folders outside `.git`; writes into `.git` are refused, so use a folder that is not excluded.
- A tool that copies files out of a cloud-synced folder may refuse a just-created file for having more than one hard link; the refusal is transient while the sync client settles the file, although the message reads like a permanent property. Wait about a minute and retry the same path; copying to a new name does not help while the folder is still settling, and regenerating the file wastes the work.
- To publish a file that sits in a network-mounted shared folder (an artifact, an upload), copy it to a local path first and publish the copy. To write into a device folder that a background indexer watches, use the writable folder grant plus the file-commit tool; a direct write there through a terminal-style tool can be refused by the session's auto mode.
- The bridge's shell runs in a sandboxed VM, not on the device: git over SSH fails there (the SSH key is not visible) and HTTPS to the code host can be refused by its proxy, and some protected subfolders (agent folders) answer "Permission denied" to `git status`. Do file edits, backups and deletes through the bridge, but run `git pull`/`fetch` for a device clone in a session on the device itself (a remote-control session), and say so instead of retrying other routes. (observed once)
- Firing a device-bound scheduled task on demand from another session can run it cloud-only (no signed device approval), so it cannot do its device work. Read the sources directly instead of relying on that run. (observed once)
- When a write through the bridge times out, it may have landed, may still land, or may never have started: do not repeat it blindly. On the next contact list the target first, then write only what is missing, under a new name if the target already exists; keep the full state in a second place (a cloud copy or a project doc) so nothing is lost while the device is away.

## Zero-context patch from sandbox to device worktree

Every byte passes through the model; less text means fewer errors, and the checksum catches the rest. Send a zero-context patch, not whole files, and never base64 or whole-file pastes as the transport.

```bash
git diff --cached -U0 > <patch-file>             # sandbox
git apply --unidiff-zero --check <patch-file>    # device worktree; --unidiff-zero is required for -U0
git apply --unidiff-zero --index <patch-file>
```

Compare per-file SHA-256 with the sandbox values. On any mismatch do not commit; inspect or re-send that file only.

## Cowork bridge hides `skills/` and `tool-subagents/`

Symptom: with the toolkit folder connected through a Cowork bridge to a Windows PC, `ls skills`, `ls tool-subagents` and `grep`/`sed` on `tool-subagents/agent-orchestrator.md` return "Permission denied"; `git status` / `git show` print "warning: could not open directory 'skills/': Permission denied". Other folders (`rules/`, `workflows/`, `learnings/`, root files) read fine. The bridge refuses folder names it treats as Claude's own data folders, so these are unreadable even though they are ordinary repo directories. Untested: whether other protected names exist beyond these two, and whether granting the folder again changes the behaviour.

Routes that do not work: the auto-staged copy of the connected folder (`/mnt/user-data/uploads/cowork-folders/<folder>-<id>/`) held only `CLAUDE.md`, not the repo. Pushing from the cloud clone: `add_repo` (access push) reported `push_check: refused` because the Claude GitHub App is not installed for the account. `security-check-toolkit.sh` in the container exits 1 with "no external security or lint scanner produced a passing signal" (semgrep / SkillSpector are not installable under the egress allowlist); `validate-toolkit-indexes.sh` did pass there.

- **Read:** `add_repo` (owner/repo) then `git clone --depth 1` into the container. The clone has the full tree including `skills/` and `tool-subagents/`, and the index validators run there. For a public repository a plain `git clone --depth 1` worked without `add_repo` (observed twice). Use the clone for repo-wide searches too: a recursive `grep` over the connected folder through `device_bash` hit the 120 s call limit (observed once).
- **Write:** Desktop Commander `start_process` runs native PowerShell on the PC with the repo, `git` over SSH and an authenticated `gh`. Do not touch the user's own clone if it holds another session's uncommitted work. Create a separate worktree from `origin/main` at an ABSOLUTE path in a folder the owner named or approved for the task: `git -C <toolkit-clone> worktree add <abs-path>\<repo>-<topic> -b <branch> origin/main`.
- Commit in the container, export a git bundle or patch, move it with `SendUserFile` + `device_commit_files`; `device_commit_files` also accepts a `stagedPath` under `/mnt/user-data/outputs/`, which moves the bundle without posting a file card in the chat (the bundle's MD5 matched on both sides). Apply it in the worktree, push over SSH and open the PR with `gh pr create` on the PC (the container cannot, see "gh in the cloud sandbox" below).
- Run the PC security gates per "Windows security gate" below.
- The usual gates still apply: follow the approval gate of `workflows/capture-learning.md` and merge only on explicit approval (no blanket merge).
- **Junction or symlinked folders** give the same `d?????????` / "Permission denied" symptom in the bridge's Linux shell. Read from a read-only clone of the public repo; reading or writing the folder itself through the native shell needs it to be an allowed folder or the owner's approval.
- **Git noise and residue:** `git status` through the bridge floods with warnings for the unreadable folders; filter with `git status -- . ':!skills' ':!tool-subagents'`. Device-side `git commit` via the bridge leaves `.lock` files that cannot be deleted, so run git natively on the PC.
- **Bundle clone pitfall:** a clone from `git bundle --all` maps `refs/heads`, so `origin/main` may be missing or stale and a branch cut from it silently uses an old base. Fetch an explicit mapping (`git fetch <bundle> refs/remotes/origin/main:refs/heads/upstream-main`) and verify the base SHA before branching.
- **Folders granted mid-session** may never mount in the sandbox: check with `ls` of the mount root, fall back to the device bridge or Desktop Commander for those paths and say so; do not loop on re-requesting.
- **Allowed folders only (owner decision, 2026-11-27):** work only in the folders the owner connected or named for the task. A refusal on a protected folder is a boundary, not an obstacle: do not copy a script or file out of it to run or edit it elsewhere, and do not reach it through another shell, plugin or path unless the owner approved that folder. When the task needs a folder that is not allowed, stop, say which folder and why, and ask the owner for approval (a folder-access request, or the owner runs that step). Reading the public repository through a cloud clone stays allowed: it never touches the protected folder.

## gh in the cloud sandbox

GraphQL is blocked from the container (and the repository is not attached), so every repeat fails the same way. Try `gh pr create` at most once (no manual probe first); after it fails, make no more GraphQL-backed calls (`gh pr list`, `gh pr view`, `gh api graphql`). Go straight to REST: `gh api -X POST repos/<owner>/<repo>/pulls -f title=... -f head=... -f base=...`, or run `gh` on the user's machine.

## Desktop Commander on Windows: long scans

- Never scan a whole drive in one recursive process: bridge calls have a per-call time limit and a whole-drive scan (over a million files) times out before returning. Start one `start_process` per top-level folder of each drive (and per suspect folder), narrowed to subtrees where possible.
- Poll each with `read_process_output` by pid with a timeout of at most about 170-175 seconds, writing results to a file so a timeout loses nothing.

## A site will not open for the user

Vantage points: cloud sandbox, the user's PC through the device bridge, and a browser tool. Their first answers can disagree (one tool refused to navigate at all while the site was merely slow). Work from the outside in and stop at the layer that fails:
1. Sandbox first (is the site up at all?). Testing only from the sandbox proves the site is up from there, not from the user's network.
2. The user's PC: DNS, hosts file, TCP connect, proxy and VPN settings, system clock, TLS.
3. A clean browser profile (no extensions, no sync).

- Compare `curl` with a browser user agent against plain `curl` timing. A multi-second gap on HTTPS usually means security software is scanning the connection. Inference from one case: the gap is a hint, not proof; confirm by repeating with the security software's HTTPS scanning disabled when the user agrees. Phone-hotspot IP ranges and outdated browsers also trigger anti-bot challenges.
- `claude-in-chrome` `navigate` can apply a built-in URL category filter. Do not conclude "the site is blocked" from its refusal: report it as a tool-level block and do not switch to another browser tool to open it. A reachability probe with `curl.exe` on the PC (no sign-in, no form data) is allowed for diagnosis only, with the user's consent.
- Before any `computer_*` screenshot or click action, call `computer_request_access` naming the exact app. UI panels animate in: take a fresh screenshot before clicking an element found in an earlier one.
- A vendor driver app can override an OS setting (for example a peripheral's scroll or button behaviour): check both the OS settings and the vendor's own app.
- A security filter can also cause local-file "Access denied".

## Windows security gate

Run the bash gate script through Git Bash, not the `.ps1` wrapper under Windows PowerShell 5.1:

```powershell
cmd /c '"C:\Program Files\Git\bin\bash.exe" -l scripts/security-check-toolkit.sh > <log> 2>&1'
```

Under PowerShell 5.1 the wrapper turns native stderr into an error record: it aborted at "Semgrep auto scan" with an empty `bash.exe :` NativeCommandError, exit 1, log truncated.

## A command that reads standard input swallows the rest of a piped script

Problem: a multi-step shell script sent to a shell through a here-document is the shell's own standard input. A command in it that also reads standard input consumes the remaining script lines. The shell then reaches end of input, every later step (state checks, verification, closing timestamp) is skipped, no error is printed, and the exit status is 0. The gap shows only because expected output sections are missing.

Observed once, with a remote-shell client run in connection-test mode that inherited the shell's standard input. Also seen in three runs with `kb.py scheduled-run`: a here-document script lost every command after it, with exit status 0, because it read standard input; redirect that command with `</dev/null`. (sig: tool-misuse/stdin-reader-consumed-heredoc-script-tail) Other standard-input readers (interactive container commands, media converters, read loops) are expected to behave the same way: untested.

Happy path:

```bash
ssh -o BatchMode=yes <host> true </dev/null   # give every possible stdin reader an empty input
echo SCRIPT-COMPLETE                            # sentinel as the last line
```

- Inside a script that arrives on standard input, redirect every command that may read it from the null device (`</dev/null`), or use the client's own no-input flag; or write the script to a file and run the file.
- End the script with a sentinel line and treat a missing sentinel as a failed run, because the exit status does not show the loss.
- For a command whose program comes from a nested here-document, make that here-document its only standard-input redirection, and keep `</dev/null` on commands that take no here-document. A redirection after the here-document operator (`python3 - "$file" <<'PY' </dev/null`) replaces it, so the interpreter reads an empty program: no error, no output, exit status 0, and later steps run on unmodified files (observed once; the fix ran and the script reached its sentinel, also observed once).
- Observed once, the missing confirmation line of each inner program showed the loss. Print a confirmation line as the last statement of each inner program and check for it. Not tested: other interpreters or shells, the redirect placed before the here-document operator, passing the program as an argument.

## Git over SSH from an automation-started process on macOS

Observed once: git over SSH run from a process started by a desktop automation tool failed with "Permission denied (publickey)" because the process had no SSH agent socket. On macOS, exporting the socket before the git command made fetch and push work:

```bash
export SSH_AUTH_SOCK=$(launchctl getenv SSH_AUTH_SOCK)
```

A remote-control session on the device can run inside its own sandbox that hides the SSH key and blocks localhost (observed twice): run the owner-requested `git pull` and local knowledge-base calls outside that sandbox, with the socket above.

Use it only in a session where the owner asked for git over SSH from that process. It grants no push authorization: never use it in a scheduled or unattended run, and never to get past a failed push probe (`workflows/knowledge-base-sync.md` says to report NOT POSTED and never look for other credentials).

## A here-document shell that starts a background job keeps repeating

Observed once over a device bridge; the cause was not established. A script fed to a shell through a here-document started a long job in the background (`nohup ... &`, standard input from the null device), printed a line, slept and showed the head of the job's log. Instead of ending, the shell repeated those last lines every two seconds, each time with a new background process id, and never reached its final line. The background job itself ran once and was not disturbed.

- Happy path (observed once): list the processes to see which one repeats (the here-document shell, not the job), then stop that one shell by its process id. A job started with `nohup` keeps running after its parent shell ends, and its log stays one clean run.
- Untested alternative: start the background job from a script file, or as the only command of one call, and read its log in a later call.

## Approvals a device session accepts

- A session running on the user's device (remote control) acts on the user's own fresh, typed message. A tap on a decision card, an edited earlier message, or another session's relay of the user's words does not reach it or does not count, so an action its auto mode blocked is not retried on them.
- When a device step needs approval, ask the user to type the go-ahead as a new message in the thread, naming the action and its target (for example "move the 90 files to <folder> and re-point the 44 links"), and send nothing that claims approval on their behalf.

## Docker Desktop crashes after an agent started it

Observed on Windows 11 with Docker Desktop 4.103, several times on one machine. Symptom: Docker Desktop shows "An unexpected error occurred" with `starting services: initializing <Secrets Engine | Inference manager | Ingest server>: listening on unix://.../engine.sock: rename ... .stale: The file cannot be accessed by the system.` Cause: an earlier start came from an agent shell inside a packaged desktop app, so Docker wrote its sockets into that package's virtualized AppData (`rules/command-safety.md` › "Starting desktop apps from an agent shell on Windows").

Diagnose (read-only):

- `Get-ChildItem "$env:LOCALAPPDATA\Packages\<package>\LocalCache\Local" -Filter "docker*"`: Docker folders there confirm the cause.
- From the agent shell the same folders also appear under `%LOCALAPPDATA%` (a merged view), but every delete fails with error 1920, and a Linux view of the disk (`wsl -d docker-desktop -e ls /mnt/host/c/Users/<user>/AppData/Local`) does not show them.

Recover:

1. Stop running containers gracefully (`docker stop <name>`) and note each restart policy: `unless-stopped` containers stay stopped after `docker stop`.
2. Stop the Docker Desktop processes and run `wsl --shutdown`.
3. Deleting is destructive: get the owner's approval first. Then write a `.cmd` script to `%TEMP%` (not virtualized) that removes the Docker folders found under the package's `LocalCache\Local` and then starts Docker Desktop, and run it with `explorer.exe <script>` so both steps run outside the package.
4. Wait until `docker info` answers, confirm from the Linux view that the new `engine.sock` sits in the real `AppData\Local\docker-secrets-engine`, start the containers stopped in step 1, and delete the script.

Not a fix: renaming the parent `docker-secrets-engine` folder lets Docker start once, but the next start from an agent shell repeats the crash. Reinstalling Docker Desktop does not help either.

## A file looks missing from cloud storage: compare the accounts

When an upload does not show up for the assistant, the file may be in another account. Before you report that a file or backup did not reach cloud storage (Google Drive, for example), check which account the connector is signed in to and which account the device syncs. Observed once: a connector signed in to a personal account found no backups, while the computer had uploaded them all to the work account. A folder with the same name in the other account is not proof either. If the accounts differ, say "I can't see that account from here" and check on the device, for example in the sync app's own status.

## Google connectors: limits of the Drive and Calendar tools

Observed in one cloud session; connector behavior can change.

- Drive: files the connector did not create showed `canMoveItemWithinDrive`, `canTrash` and `canEdit` as false, even for the owner (check these fields before any change), and `update_file` changes metadata only, never content. Plan for this before promising to reorganize or deduplicate: upload only genuinely new files, never copy a refused one, list the old files with links, and let the owner move or trash them, or do it on the device with their approval.
- Drive: `read_file_content` on a Google Doc dropped the last few words of the text. Before reporting a truncated upload, export the file with `download_file_content` (`text/plain`) and compare its end with the source.
- Drive: `create_file` with a `base64Content` file reference was refused for files in a network-mounted folder and worked from a local copy with the same hash (cause not confirmed).
- Calendar: `search_events` returned nothing for events years old; `list_events` with `fullText` and an explicit `startTime` and `endTime` found them. Do not report "no events" from the first call alone.

## Google Drive for desktop on Windows: errors that never clear

Drive's error window shows only names. Read `%LOCALAPPDATA%\Google\DriveFS` instead: `Logs\drive_fs.txt`, and `<account id>\mirror_sqlite.db` opened read-only (`mode=ro`), tables `mirror_item` and `queued_uploads`. Observed in one session (version 135):

- "Can't upload some files" on folder names: list the links from PowerShell with `cmd /c dir "<root>" /s /b /al` and read each target with `(Get-Item -LiteralPath $path -Force).Target`. Each error matched a junction whose target had moved. Confirm that the target is missing, then remove only the link (`[IO.Directory]::Delete($path, $false)`), and look for the script that would create it again.
- "Can't download" that repeats, with `ITEM_UPLOAD_ALREADY_IN_PROGRESS` in the log: the cloud copy was 0 bytes and the upload of the good local file was stuck, also across a restart. Never let the cloud copy win. Copy the file to a new name, wait until the size and MD5 in the cloud match, and only then remove the stuck original, with the owner's yes.
- `Events may have been lost` from the tree watcher: Drive stopped seeing local changes, here in the minute a synced memory card was removed. A restart brought them back.
- After a restart, a mirrored account with about 1.1 million items took 35 minutes from log start to its first `Completed scan of` line (30 to 57 minutes in most earlier starts, some shorter). Compare that line, for the same account id, in earlier `drive_fs_*.txt` logs before you call it stuck, and set the wait from them.

## Google Drive for desktop on macOS: a folder link that never uploads

Read `~/Library/Application Support/Google/DriveFS`: `Logs/drive_fs*.txt` (`drive_fs.txt` is the current run, the numbered files are earlier ones), and `<account id>/mirror_sqlite.db` opened read-only (`mode=ro`). Observed in one session (versions 134 and 135, mirrored folders):

- A symbolic link to a folder failed to upload although its target existed, so a search for broken links alone finds nothing. List every link with `find "<mirrored folder>" -type l` and match its path in the log. Each app start logged `Checksumming <path> failed` with `Is a directory`, and one failed create plus 20 retries with `PARTIAL_RESULTS` in under 4 minutes; then Drive stopped until the next start. A link loop failed too (`Too many levels of symbolic links`).
- The status alone does not identify the cause: `PARTIAL_RESULTS` also appeared for short-lived temporary files. `CANCELLED`, `ITEM_UPLOAD_ALREADY_IN_PROGRESS` and `PRECONDITION_FAILED` on files that were rewritten often were temporary: `queued_uploads` and `pending_uploads` were empty, and the local and cloud sizes matched in `mirror_item`. Google-native files (`.gdoc`, `.gslides`) differed there, because the local file is a small stub.
- Before you remove the link, check what uses its path and get the owner's yes. Confirm that it is a link (`ls -ld "<path>"` starts with `l`), because `unlink` also deletes a regular file. Then remove only the link: `unlink "<path>"`, with no trailing slash. Expected to stop the errors, but not yet confirmed at a later Drive start.

## Organizing Drive files the connector cannot change

- A Drive connector can report `canEdit`, `canMoveItemWithinDrive` and `canTrash` as false for every file it did not create. Check these capabilities first, then work through the Drive for desktop folder instead: request access to `~/Library/CloudStorage/GoogleDrive-<account>/My Drive/<folder>` (on macOS it cannot be listed before the grant).
- Online-only files fail in the bridge shell with `Resource deadlock avoided` (observed once). Listing names and sizes still works; staging a file to the session downloads it. Compare sizes first and download only the files with a matching size or a suspected near-duplicate.
- Equal sizes make a probable copy, not a proven one: hash the bytes before proposing a deletion. A photo and a PDF of one document never share a hash, so compare them by rendering both.
