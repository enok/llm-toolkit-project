---
name: folder-reorganization
description: Use when reorganizing a folder tree (renames, moves, archiving old material) without breaking what reads it - scheduled automations, scripts with relative paths, spreadsheets or documents that hold paths, and cloud-sync links. Also keeps the automatic index of a Google Drive folder. Approval-first proposal, path map and edits plan, resumable scripted execution with a rollback script, and verification against the live consumers.
license: MIT
metadata:
  author: llm-toolkit-project
  version: "1.1.0"
---

# Folder reorganization

Restructure a folder tree and keep everything that reads it working. The tree is
the easy part. The risk is in the consumers: scheduled automations with folder
names in their prompts or attachments, scripts with relative paths, spreadsheets
and documents that store paths, and cloud-sync links that depend on file and
folder IDs.

- Run procedure: the contract, process, and phase gates below (`workflows/folder-reorganization.md` is only the entry point).
- Approval proposal and resume ledger skeletons: `references/proposal-template.md`.
- File formats, options, and a worked example for the scripts: `references/data-formats.md`.
- Automation pause and resume details: `workflows/automation-maintenance.md`.

## Drive folder index

One approach for every index of a Google Drive folder, in every project:
`scripts/drive_folder_index.js`, run by Google Apps Script every hour under the
owner's account. Do not hand-write or hand-update a second index, and do not
copy or rewrite the script: add the folder to the list.

1. Index document: a Google Doc named `INDEX - <folder>` or `00 - Índice - <folder>`
   inside the folder. Reuse the one that exists, or create an empty one. The
   script refuses any other name. A brand-new Doc may not be saved in Drive
   yet, and `install` then fails with "No item with the given ID": type one
   character, erase it, and check that the folder lists the Doc.
2. One Apps Script project per account, with two files: the script, unchanged,
   and `config.gs` with `const FOLDERS = [{ folderId, docId, title }];`. Folder
   and document ids stay in that project or the consumer repository, not here.
   Remove any older one-folder index script and its trigger first.
3. The owner authorizes it and runs `install`, which creates the hourly trigger.
   Granting the access is the owner's step
   (`rules/external-write-authorization.md`). After adding a folder, run
   `install` again. If the browser's default Google profile is another account,
   open the project with `?authuser=<owner email>`, confirm the account in the
   avatar menu, and never request access from the wrong one.
4. Only index documents are written. A document that already has its own text is
   refused until it has a `Notes (written by hand)` or `Notas (escritas à mão)`
   line, or its entry says `replaceExisting: true`. Everything from that line down
   stays. Above it, only plain text typed after a link on the same line stays;
   other lines, links inside notes and tables are replaced; two shortcuts with the
   same name and target share one note, so read the document
   before setting `replaceExisting`.
5. A session that adds or moves a file needs no index edit: the next run lists
   it. An unchanged folder is not rewritten. One run is limited by Apps Script to
   about six minutes, so list very large trees in a separate project.

To start this in another project, including what may be copied into a new folder,
paste [the setup prompt](references/drive-folder-index-prompt.md).

## Contract

1. **Nothing moves before approval.** Show the full proposal as its own plain
   message, then ask the question in a separate turn
   (`rules/external-write-authorization.md`). Read-only inspection, scans, and
   writing the proposal files are allowed before approval. Pausing automations
   is an external write, so it also waits for approval unless the owner's
   request explicitly asks for it.
2. **Move and rename in place. Never copy and recreate.** A same-volume move
   keeps cloud file IDs, folder IDs, and links. A new folder or a re-created
   file is a new object with a new ID and breaks every link to the old one.
3. **Never delete.** Old material goes to `archive/`. Things that should go
   away go to `_to_delete/` for the owner to empty. Deleting needs the owner's
   explicit ask.
4. **Historical files are not rewritten.** Past reports, sent-mail copies, run
   logs, and old digests record what was true then. List them in the proposal as
   not rewritten, with the reason.
5. **Resumable ledger, logs, and rollback.** Keep state in a meta folder
   (`--meta`). Put it outside the root when the tree is synced or shared: the
   log holds the hostname and absolute paths, and the backups hold file copies.
   `<root>/_meta` is acceptable for a private folder, and the scripts always
   skip it. The folder is created at inspection time (the inventory writes
   there); the tree itself stays read-only. Write the rollback script before
   any move. A context reset or a credit stop must be resumable from the ledger
   alone.
6. **Decide the naming convention in the proposal** (case, separators, date
   format, ordering prefixes) and apply it uniformly. Do not improvise names
   during execution.
7. **Find every consumer before proposing.** List the related automations
   (read-only), then scan for absolute, relative, mounted-path, and cloud-ID
   references. Pause the automations right after approval, before the first
   move; pause earlier only when the owner's request explicitly asks for it.
   A consumer found after the move is a defect.
8. **Edits overwrite in place** and are planned in full, with a backup per file,
   before the first write.

## When to use

- The user asks to reorganize, restructure, clean up, rename, or archive a
  folder tree that automations, scripts, or documents depend on.
- A cloud-synced folder (for example Google Drive for desktop) must change shape
  while external links keep working.

Skip it for a single file rename with no consumers, or a tree nothing reads.

## Process at a glance

LIST automations (read-only), INSPECT (inventory, reference scan, parallel
read-only lanes), PROPOSE (tree, path map, edits, the pause with its recovery
record, new automation prompts, independent validation against the scan), STOP
for approval, EXECUTE (pause automations, preflight, snapshot, run, edits),
VERIFY (including the live consumers), RESUME automations, REPORT.

## Phase gates

- **Propose:** a read-only lane that did not write the proposal re-derives the
  consumer list from the reference scan, confirms each hit is edited,
  whitelisted with a reason, or listed as an owner action, and rechecks the
  counts before approval.
- **Verify:** run the live consumers against scratch outputs (each script,
  query, or prompt command that used the old paths, output redirected to a
  temporary location); a grep alone does not prove a path resolves. Confirm
  cloud folder and file IDs are unchanged when the cloud API is reachable.
- **Rollback after resume:** if automations were already resumed, pause them
  again and revert their prompts to the old paths before rolling back.
- **Resume:** update each paused automation's prompt through the scheduling API
  and re-read it; re-enable it only when every path it uses resolves.

## Scripts

Both scripts need Python 3.9 or newer and the standard library only. Run them
with the platform's launcher (`python`, `python3`, or `py -3`). Folders and files
are moved with `os.rename` on one volume; `run` never deletes anything. Exit
codes: 0 ok, 1 problem or failure, 2 usage error. Every option, every file
format, and a worked example are in `references/data-formats.md`.

| Command | Purpose |
| --- | --- |
| `reorg_scan.py inventory` (`--root --out-dir --label`, `--ignore`, `--skip-dir`) | Write `<label>-inventory.tsv` (path, bytes, mtime per file) and `<label>-area-totals.tsv` (files and bytes per top-level folder); run it before and after |
| `reorg_scan.py refscan` (`--root`, `--pathmap` and/or `--pattern`, `--out`, `--historical`, `--ignore`, `--skip-dir`) | Write a TSV of every text line and Office XML member that mentions an old path; hits in `--historical` files are classed historical |
| `reorg_exec.py plan-check` | Simulate the path map against the inventory: collisions, missing sources or parents, totals per top-level folder |
| `reorg_exec.py preflight` | Read-only check against the real tree: sources, destinations, locks, path length, inventory drift, and a dry run of every edit |
| `reorg_exec.py snapshot` | Write `<tag>-tree-before.txt` and the `<tag>-rollback.ps1` script under `--meta` (pass `--edits` so the script restores edited files) |
| `reorg_exec.py run` | Execute the path map in order; resumable; stops at the first failure; refuses to start without the snapshot files; `--stop-after OP` runs part of it |
| `reorg_exec.py edits` | Plan every edit, verify backups, then overwrite files in place; resumable |
| `reorg_exec.py verify` | Compare inventory with the final tree (sizes, xlsx deep check) and scan for old paths outside the whitelist |
| `reorg_exec.py tree-after` | Write the tree-after listing |
| `reorg_exec.py rollback` | Restore edited files from backups, then reverse the moves; `--prune-empty` removes the directories mkdir ops created, when empty |

`run` requires the snapshot files on every OS: `<tag>-tree-before.txt` and
`<tag>-rollback.ps1` (the `.ps1` is written on Linux and macOS too, but only
`pwsh` can run it). On Linux and macOS roll back with `reorg_exec.py rollback`.
Once `run` has started, do not re-run `preflight`: after a partial run it
reports missing sources and existing destinations by design. Re-run `run` (it
skips ops already done), then `edits` (it skips edits already applied).

Common arguments: `--root`, `--meta`, `--pathmap`, `--edits`, `--inventory`,
`--tag` (prefix of every file under `--meta`, default `reorg`). Options:
`--ignore`, `--no-default-ignore`, `--allow-new`, `--old-pattern`, `--skip-dir`,
`--case-insensitive`, `--strict-inventory`, `--force-snapshot`, `--no-guard`,
`--stop-after`, `--prune-empty`, `--whitelist-extra`. Client-managed files such
as `desktop.ini`, `Thumbs.db`, and `.DS_Store` are ignored by default by both
scripts.

## Quick start

```bash
S=skills/folder-reorganization/scripts
M=<meta-dir>   # outside <root> when the tree is synced or shared; <root>/_meta is fine for a private folder
python $S/reorg_scan.py inventory --root <root> --out-dir $M --label before --skip-dir .git
python $S/reorg_scan.py refscan --root <consumer-root> --pathmap pathmap.csv --out $M/refscan.tsv --historical <glob> --skip-dir _meta
python $S/reorg_exec.py plan-check --pathmap pathmap.csv --inventory $M/before-inventory.tsv --edits edits.json
# stop here: show the proposal and wait for approval
python $S/reorg_exec.py preflight --root <root> --meta $M --pathmap pathmap.csv --inventory $M/before-inventory.tsv --edits edits.json
python $S/reorg_exec.py snapshot  --root <root> --meta $M --pathmap pathmap.csv --edits edits.json
python $S/reorg_exec.py run       --root <root> --meta $M --pathmap pathmap.csv
python $S/reorg_exec.py edits     --root <root> --meta $M --edits edits.json
python $S/reorg_exec.py verify    --root <root> --meta $M --pathmap pathmap.csv --inventory $M/before-inventory.tsv --edits edits.json
python $S/reorg_exec.py tree-after --root <root> --meta $M
python $S/reorg_scan.py inventory --root <root> --out-dir $M --label after
# undo: python $S/reorg_exec.py rollback --root <root> --meta $M --pathmap pathmap.csv --edits edits.json [--prune-empty]
```

`inventory` does not skip `.git` on its own (`refscan` does), so name it with
`--skip-dir .git`; whatever the inventory skips must also be passed as
`--ignore NAME` to `preflight`, `snapshot`, `verify`, `tree-after`, and
`rollback`. `inventory` writes `before-inventory.tsv` and
`before-area-totals.tsv` under `--out-dir`; `reorg_exec.py` writes its log, snapshots, rollback script, edit
backups, and `reorg-verify.txt` under `--meta`. `pathmap.csv` (header
`op,wave,action,old_path,new_path`) and `edits.json` (keys `edits` and
`whitelist`) are written during the proposal phase; keep them under `$M` or
outside `<root>`, or `verify` reports them as new files. The `whitelist` lists
the historical files that may keep old paths, each with a reason; `verify`
reads it through `--edits`. Pass `--edits` to `snapshot` too, so the rollback
script restores the edited files. In PowerShell set
`$S = 'skills\folder-reorganization\scripts'` and `$M = '<root>\_meta'`, and
call `python "$S\reorg_exec.py" ...`. When the tree is reached through a remote
or mounted shell, run the scripts natively on the machine that owns the files
and read only their output files (see the pitfalls below).

## Known pitfalls

- A cloud-synced folder keeps file and folder IDs only for in-place renames and
  moves. Do not plan "new folder, move contents out", keep the renamed folder as
  the one external links point to, move pointer files (`.gsheet`, `.gdoc`)
  instead of recreating them, and ignore client-managed `desktop.ini` churn when
  comparing counts. A file saved through a temp file and `os.replace` in the same
  folder was observed to keep its ID, but overwrite in place for one-off edits.
  Verify per file, not by count: each pre-move file exists at its mapped path with
  the same size. Ignore hidden `desktop.ini` files (Hidden+System, about 106
  bytes) that appear or disappear in moved/new folders and report them as
  Drive-managed noise (observed: 20 added, 6 removed).
- When a cloud session reaches the files through a device bridge, move files with
  the file-transfer tools (never large pasted base64), refresh mounted files with
  `cat new > old` because the mount refuses unlink, run whole-tree scans
  natively, and write multi-line Python to a temp file instead of `python -c`.
  `tar -x` or `cp` over existing names fails with `Cannot open: File exists`:
  extract to a NEW folder, then `cat new/file > old/file` and verify with
  `md5sum`. Details: `skills/environment-diagnose/references/device-bridge.md`.
- A computer-bound scheduled task's attached folder cannot be changed through the
  scheduling API. Pause the task with a recovery record before the move, update
  the prompt through the API, and give the owner the settings change; do not work
  around a permission denial. See `workflows/automation-maintenance.md` ("Moving folders that automations use").
- A scheduled run that ended FAILED on a usage limit may resume later and overlap
  a catch-up (overlap observed, cause inferred from timing). Check the run history before firing, fire at most once, and audit
  shared files afterwards. See `workflows/automation-maintenance.md` ("Catch-up runs and overlapping sessions").
- When moving a folder that tools or agents reference, search references read-only first, back up the tool's config file next to the moved data, and update only live pointers, including symlinks for agent and skill directories. Leave dated backups and web URLs as they are, and report stored memory paths that belong to another machine instead of editing them. Repoint every occurrence (`g` flag) in every kind of file found (`CLAUDE.md`, shell rc, other tools' configs, launch-agent plists, compose files); macOS: `sed -i '' 's|<old>|<new>|g' <file>`. A line can hold the path twice. Tell the user that already-open sessions keep the old `CLAUDE.md` until restarted.
- When the user suspects files were deleted, list the folder from the device first, compare with the last saved listing or ledger and hash the files, then report facts only (nothing deleted, N files renamed at time T, content byte-identical, actor unknown) without speculating. Flag when a new name now collides with a different file that must not be sent and say which copy to attach.
- Keep separate spreadsheet ledgers separate and link by cell reference; write a new version and keep the old as a backup. For a bulk rename, derive the new period from the data (month to quarter), apply it to the whole set, and list the gaps found (missing documents).
- `rollback` restores edited files from their backups, so it overwrites any
  change made to those files after the edit. Check them first. If automations
  were already resumed, pause them again and revert their prompts before rolling
  back.
- In a duplicate sweep of a cloud-synced folder, leave `desktop.ini` and pointer
  files (`.gsheet`, `.gdoc`, `.gslides`) out of the hashing: every client-managed
  `desktop.ini` can be byte-identical (observed: 16 copies, one SHA-256), so a
  keep-one rule would delete them, and a pointer's bytes say nothing about its
  document.
- Pair a password-protected PDF with its unlocked copy by name, not by text hash:
  without the password the text is empty (observed: 11 of 11 pairs). Confirm the
  lock with `pikepdf.open` (`PasswordError`) before deleting the locked one.
- Before a rename or delete that the brief justifies by content ("these two names
  are swapped"), read each file's title and date and act only when they match the
  claim. Observed once: both "swapped" files already matched their names.
- Before planning a reorganization through a cloud-drive connector, check on a
  sample file that it may edit (`canEdit`). In one case it was false for all of
  about 126 files the connector had not created, so no rename or move was
  possible; work in the locally synced folder instead. If a later automation must
  update an index file through the connector, create that file through it.
- Removing a file from a synced folder is not a full removal: the cloud copy was
  seen in the drive's online trash about a minute later, where it stays
  recoverable (Google Drive: 30 days). For files that hold secrets, check the
  local recycle bin and the online trash too. A connector may offer no permanent
  delete (the Drive connector offered only trash, and reported `canTrash` false
  for these files). Only when the owner explicitly asks for permanent deletion
  (contract item 3), confirm the exact list, say it cannot be undone, and delete
  only those items in the web page (never "Empty trash"). Then search again with
  `trashed = true` and confirm none of the listed items is returned. Tell the
  owner that deleting a file does not revoke the passwords in it: rotate them.
- Before copying files into a Drive folder that must hold no duplicates, search
  the whole drive by file name as well as comparing hashes. Comparing hashes
  only inside the target folder misses copies elsewhere, and another version of
  a file has a different hash, so only the name search finds it (observed: one
  of 16 copied files was an older version of a file already in the drive). Do
  not copy such a file without asking the owner which version stays.
- Bulk trash through a synced Google Drive folder, only when the owner explicitly
  asks to trash the items (contract item 3) and has seen the list: save each item's
  original path and cloud ID, move the items into one new holding folder that keeps
  their paths (the items keep their IDs), and wait until the holding folder and its
  subfolders have an ID too. On macOS, `xattr -p 'com.google.drivefs.item-id#S'`
  must print a value that does not start with `local`. Only then move the holding
  folder to the mount's `.Trash`. Observed: a holding folder trashed before it had
  an ID never got one, and Google still listed its file as not trashed about 15
  minutes later. Confirm `trashed: true` by ID, because a title search can miss new
  items; it can take several minutes. If an ID stays untrashed, report it and do not
  call the cleanup done.
- Before calling a folder disposable build output, check its content and not its
  name: folders named `build`, `_build` or `classes` held scripts, a downloaded
  distribution and real source, and one `build` held the only copy of a config
  file. A dependency folder counts as re-creatable only with a lock file or a
  package list that pins what is installed.
- Numbered copies (`name (1).ext`) that match an original by name and size can still
  differ (observed: 125 of 46,560), so hash both before proposing them; hashing an
  online-only file downloads it. Propose copies that sit beside their original
  first; numbered folders can be Git repositories with their own history and need a
  decision each.
