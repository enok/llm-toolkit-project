# Global Install

Installs this toolkit's skills, agents, rules, and workflows as the
**global (home-directory)** surface for every LLM tool on this machine,
so any session in any project uses the shared toolkit by default -- not
just repos that link or clone it. It also writes a managed instruction
block into each tool's global instruction file that tells the tool to
read `AGENTS.md`, route every non-trivial prompt through
`rules/request-orchestration.md` and `tool-subagents/agent-orchestrator.md`,
and route by `INTENTS.md`.

The installer scripts are `scripts/install-global-surfaces.sh` (bash --
Linux/macOS/Git Bash) and `scripts/install-global-surfaces.ps1`
(PowerShell 5.1+/7 -- Windows, and cross-platform pwsh). Canonical content
never leaves this repository; the scripts only create links back to it
and write a clearly delimited managed block, never touching the rest of
a target file.

## Quick start

Default mode is a **plan** (dry-run): it prints what would change and
touches nothing on disk.

```bash
./scripts/install-global-surfaces.sh
```

```powershell
.\scripts\install-global-surfaces.ps1
```

Once the plan looks right, apply it:

```bash
./scripts/install-global-surfaces.sh --apply
```

```powershell
.\scripts\install-global-surfaces.ps1 -Apply
```

Both scripts print a summary table (`tool | surface | action`) where
`action` is one of `created`, `updated`, `unchanged`, `blocked`, or
`skipped`. Running apply again after a clean run reports everything
`unchanged` -- the scripts are idempotent.

## Options

| bash | PowerShell | Meaning |
| --- | --- | --- |
| `--apply` | `-Apply` | Make the changes. Omit for a dry-run plan. |
| `--tools <list>` | `-Tools <list>` | Comma-separated: `claude,codex,cursor,windsurf,gemini,opencode,antigravity`, or `all`. Default `auto`: only tools whose home directory already exists (see detection paths below). |
| `--force` | `-Force` | Replace a blocking non-link path (a real file or directory already at the link location) after backing it up to `<path>.bak-<yyyyMMddHHmmss>`. Without it, a blocking path is reported `blocked` and left untouched. |
| `--toolkit-root <path>` | `-ToolkitRoot <path>` | Toolkit repository root. Default: the repo root containing the script. |
| `--home <path>` | `-Home <path>` (alias for `-HomeDir`) | Home directory to install into. Default: the current user's home directory. Mainly for testing against a scratch directory. |
| `--claude-skill-budget <chars>` | `-ClaudeSkillBudget <chars>` | Opt-in. Sets `env.SLASH_COMMAND_TOOL_CHAR_BUDGET` in `~/.claude/settings.json` (backed up first, other keys kept; the bash script needs `python3`). Without it the installer never touches `settings.json`. See "Skill descriptions in Claude Code" below. |

`auto` detection checks: `~/.claude`, `~/.codex`, `~/.cursor`,
`~/.codeium/windsurf`, `~/.gemini`, `~/.config/opencode`, and
`~/.gemini/antigravity`. A tool with no home directory yet is skipped
under `auto` -- pass `--tools all` (or name it explicitly) to install for
a tool before you've ever run it.

**Exit status:** non-zero only when `-Apply`/`--apply` hits at least one
`blocked` path. A plan run always exits `0`, so it is safe to run for
inspection at any time (for example in a script or CI step).

## What gets installed, per tool

| Tool | Skills | Agents | Global instruction file |
| --- | --- | --- | --- |
| Claude Code | `~/.claude/skills/<name>` -- one link per skill directory inside a real `~/.claude/skills` directory | `~/.claude/agents` -> `tool-subagents/` | `~/.claude/CLAUDE.md` (managed block) |
| Codex | `~/.agents/skills/<name>` -- one link per skill directory (shared with Cursor and Windsurf) | `~/.codex/agents` -> `tool-subagents/.generated/codex/` (rendered from the `.md` by the installer; a legacy link to `tool-subagents/` is re-pointed) | `~/.codex/AGENTS.md` (managed block; created if missing or empty) |
| Cursor | `~/.agents/skills/<name>` (shared; no `~/.cursor/skills` link) | `~/.cursor/agents` -> `tool-subagents/` | None -- Cursor has no global rules file. The script prints the directive text to paste into **Cursor Settings > Rules > User Rules**. |
| Windsurf | `~/.agents/skills/<name>` (shared; no `~/.codeium/windsurf/skills` link) | -- | `~/.codeium/windsurf/memories/global_rules.md` (managed block; directories created if missing) |
| Gemini CLI | `~/.gemini/skills/<name>` -- one link per skill directory inside a real `~/.gemini/skills` directory | -- | `~/.gemini/GEMINI.md` (managed block) |
| OpenCode | `~/.config/opencode/skills` -> `skills/` | -- | -- |
| Antigravity | `~/.gemini/antigravity/skills` -> `skills/` | -- | -- |

Codex, Cursor and Windsurf share one user-level root, `~/.agents/skills`.
It gets one link per skill (`~/.agents/skills/<name>` -> `skills/<name>`)
instead of a single `skills/` link, because Codex enumerates skill
directories directly rather than following a nested link. The installer no
longer creates `~/.codex/skills`, `~/.cursor/skills` or
`~/.codeium/windsurf/skills`; it never deletes them, and prints one
`legacy skills` row per old one it finds saying it can be removed. An existing real
(non-symlink) directory with the same name as a toolkit skill is
preserved unless `--force`/`-Force` is given, and entries under
`~/.agents/skills/` that are not links into the toolkit's `skills/` are never
touched or removed; a link into the toolkit's `skills/` whose skill no longer
exists is removed.

`~/.claude/skills` works the same way (one link per skill in a real
directory), so a tool or skill that writes into `~/.claude/skills` writes into
your home directory and not into the toolkit checkout. An older install left
`~/.claude/skills` as one directory link to `skills/`: the installer replaces
that link with a real directory plus per-skill links (only the link is
removed; the toolkit's `skills/` is untouched). An existing real
`~/.claude/skills` directory keeps all its contents and only gains the links.
`~/.gemini/skills` works the same way. Other tools install their own skills
there, so the folder is often a real one: never replace it as a whole, which
would hide those skills from Gemini. OpenCode and Antigravity still use one
directory link to `skills/`.

On Windows, a link is a directory junction (`New-Item -ItemType
Junction`) -- no admin rights or Developer Mode required. On non-Windows
PowerShell and in the bash script, it's a directory symbolic link
(`New-Item -ItemType SymbolicLink` / `ln -sfn`).

The managed instruction block is delimited by
`<!-- BEGIN LLM-TOOLKIT GLOBAL -->` and `<!-- END LLM-TOOLKIT GLOBAL -->`
markers. Its content is rendered from
`scripts/templates/global-agent-directive.md`
(`{{TOOLKIT_ROOT}}` substituted with this repo's absolute path). A
re-run replaces only the text between the markers -- any of your own
notes above or below the block are left exactly as they were.

## Skill descriptions in Claude Code

Claude Code fits every skill description (toolkit, plugins and your own)
into one shared listing budget. Once there are more skills than fit, later
skills are listed by name only, and Claude rarely picks those on its own.
The toolkit's descriptions alone are about 27,000 characters
(`python3 scripts/measure-always-on.py` prints the current figure), so a
machine with many plugins loses descriptions for part of the toolkit.

To check, start a session in any folder and ask it which skills it sees
with no description. To fix it, raise the budget once per machine:

```bash
./scripts/install-global-surfaces.sh --tools claude --claude-skill-budget 60000 --apply
```

```powershell
.\scripts\install-global-surfaces.ps1 -Tools claude -ClaudeSkillBudget 60000 -Apply
```

The value is in characters and applies from the next session. A higher
budget loads more text into every session: 60,000 characters is roughly
15,000 tokens of listing. Turning off plugins you don't use frees room too.
To undo it, remove the `SLASH_COMMAND_TOOL_CHAR_BUDGET` line from the `env`
section of `~/.claude/settings.json`.

## Knowledge base (recommended)

After the surfaces are installed, set up the local knowledge base so agents
can query the toolkit instead of re-reading it. It needs Docker with
compose, Python 3 and git. Details, configuration and troubleshooting are
in `docs/knowledge-base.md`.

```bash
./scripts/kb.sh init
./scripts/kb.sh up --build
./scripts/kb.sh index
./scripts/kb.sh schedule install
```

```powershell
.\scripts\kb.ps1 init
.\scripts\kb.ps1 up --build
.\scripts\kb.ps1 index
.\scripts\kb.ps1 schedule install
```

Pass `--data-dir <data-folder>` to `init` to keep the index outside the
default `~/.llm-toolkit/kb-data`. Run these once per machine. To remove it
later, run `schedule remove`, `hook remove` and `down` (see
`docs/knowledge-base.md`).

If a CLI session does not see the app-level global instructions, copy the
directive into the user-level instruction file.

## Refreshing after `git pull`

The links point at paths inside this repository, not at specific file
contents, so pulling toolkit updates (new skills, an updated
`tool-subagents/agent-orchestrator.md`, and so on) is visible to every
tool immediately for the linked agents directories and for edits to an
existing skill. A skill added or removed in the toolkit is NOT visible to
Claude Code, Codex, Cursor, Windsurf or Gemini CLI until the installer runs
again, because `~/.claude/skills`, `~/.agents/skills` and `~/.gemini/skills`
hold one link per skill:
run `scripts/install-global-surfaces.sh --apply` (PowerShell:
`scripts/install-global-surfaces.ps1 -Apply`).

Re-run with `--apply`/`-Apply` when:

- A new tool's home directory now exists and you want it picked up
  (`auto` mode only re-scans on each run).
- A skill was added or removed in the toolkit (the user-level roots
  `~/.claude/skills`, `~/.agents/skills` and `~/.gemini/skills` need one link
  per skill).
- `scripts/templates/global-agent-directive.md` changed and you want the
  managed block in each global instruction file to reflect it.

Each of these re-runs is idempotent: anything already correct reports
`unchanged`, and your own notes outside the markers are never touched. Text
inside the markers is replaced; see "Load new knowledge on every machine"
before you re-render it.

To make this automatic, set `LLM_KB_REFRESH_SURFACES=1` in the knowledge
base configuration (`docs/knowledge-base.md`): the scheduled index refresh
then re-runs this installer in apply mode, never forced, whenever the
checkout's HEAD changed. `python3 scripts/kb.py surfaces refresh` does the
same on demand; blocked paths are reported and left alone.

## After every toolkit merge

This applies to every merged toolkit change, whatever its topic, once the final
validations are complete. The update is part of the task: the task is not
finished until each machine is updated or handed over.

1. **Run it first.** On every machine the session can reach, run the block for
   its system below. It stops unless the checkout is a clean `main` equal to
   `origin/main`, backs up the global instruction files, updates the clients,
   and prints what changed in those files. If the owner has put the global
   instructions on hold, ask before running it: the installer rewrites them.
2. **Read the printed changes.** A line marked `<` (PowerShell: `<=`) was
   removed. If the new template does not replace it and an open pull request
   adds it, put it back from the `.bak-` file (see the end of the next section).
   Until that pull request merges, the installer reports that file as `updated`
   and removes the line again.
3. **Verify.** The last installer run lists at least one row for each client in
   use on that machine, and no `created`, `updated` or `blocked` row. Report a
   `skipped` row as not updated; Cursor's manual row is step 5.
4. **Hand over the rest.** Tell the owner which machines and clients were not
   reached and why, and give the matching block with the real checkout path
   filled in, plus the re-index command below it where the knowledge base runs.
   Never report a machine as updated without its output.
5. **Reload the clients.** Open sessions keep the text they started with: start
   a new session, or restart the app, in each client. The installer does not
   reach these, so update them or hand them over by name:
   - Cursor: paste the printed text by hand ("Cursor's manual step").
   - Claude app and claude.ai: saved instructions, memory and project docs
     ("Cowork / Claude.ai note").
   - Claude Code cloud sessions: run the setup script's commands in each open
     session; a new session can start from a cached older copy ("Load the skills
     with the cloud environment's setup script").
   - Copilot and other tools set up per repository: from that repository, run
     `bash "<toolkit-root>/scripts/ensure-symlinks.sh" .` (needs bash 4.4 or
     newer, which stock macOS does not have) or
     `& '<toolkit-root>\scripts\ensure-symlinks.ps1' .`. It rewrites that
     repository's `CLAUDE.md`, `.github/copilot-instructions.md`, the
     generated block in `AGENTS.md`, and the toolkit selection block in
     `.cursorignore` and `.cursorindexingignore` without a backup, so commit or
     copy your own edits to them first. It links every tool, not only those picked at setup:
     check `git status` before staging, and do not commit the new links.

The final report has one row per machine (Windows, Linux, macOS) and client
with its result: updated and verified, commands handed over, or not in use.

Linux and macOS (the block stops at the first failure):

```bash
(
  set -e
  cd "<toolkit-root>"
  if [ -n "$(git status --porcelain --untracked-files=no)" ]; then echo "STOP: uncommitted changes"; exit 1; fi
  git switch main
  git pull --ff-only
  if [ "$(git rev-parse HEAD)" != "$(git rev-parse origin/main)" ]; then echo "STOP: main differs from origin/main"; exit 1; fi
  stamp=$(date +%Y%m%d%H%M%S)
  for f in .claude/CLAUDE.md .codex/AGENTS.md .codeium/windsurf/memories/global_rules.md .gemini/GEMINI.md; do
    if [ -f "$HOME/$f" ]; then cp -p "$HOME/$f" "$HOME/$f.bak-$stamp"; fi
  done
  rc=0
  ./scripts/install-global-surfaces.sh --apply || rc=$?
  for f in .claude/CLAUDE.md .codex/AGENTS.md .codeium/windsurf/memories/global_rules.md .gemini/GEMINI.md; do
    if [ -f "$HOME/$f.bak-$stamp" ]; then echo "== changes in $f"; diff "$HOME/$f.bak-$stamp" "$HOME/$f" || true; fi
  done
  if [ "$rc" -ne 0 ]; then echo "STOP: installer failed or reported blocked paths"; exit "$rc"; fi
  ./scripts/install-global-surfaces.sh
  git log --oneline -1
)
```

Windows PowerShell:

```powershell
& {
  $ErrorActionPreference = 'Stop'
  Set-Location -LiteralPath '<toolkit-root>'
  if (git status --porcelain --untracked-files=no) { throw 'uncommitted changes' }
  git switch main
  if ($LASTEXITCODE) { throw 'git switch failed' }
  git pull --ff-only
  if ($LASTEXITCODE) { throw 'git pull failed' }
  if ((git rev-parse HEAD) -ne (git rev-parse origin/main)) { throw 'main differs from origin/main' }
  $stamp = Get-Date -Format 'yyyyMMddHHmmss'
  $files = '.claude/CLAUDE.md', '.codex/AGENTS.md', '.codeium/windsurf/memories/global_rules.md', '.gemini/GEMINI.md' |
    ForEach-Object { Join-Path $HOME $_ } | Where-Object { Test-Path -LiteralPath $_ }
  foreach ($f in $files) { Copy-Item -LiteralPath $f -Destination "$f.bak-$stamp" }
  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\install-global-surfaces.ps1 -Apply
  $rc = $LASTEXITCODE
  foreach ($f in $files) {
    "== changes in $f"
    Compare-Object -CaseSensitive @(Get-Content -LiteralPath "$f.bak-$stamp" -Encoding UTF8) @(Get-Content -LiteralPath $f -Encoding UTF8) |
      ForEach-Object { "$($_.SideIndicator) $($_.InputObject)" }
  }
  if ($rc) { throw 'installer failed or reported blocked paths' }
  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\install-global-surfaces.ps1
  if ($LASTEXITCODE) { throw 'installer plan run failed' }
  git log --oneline -1
}
```

Where the knowledge base runs, also re-index it from the checkout:
`python3 scripts/kb.py index` (Windows: `python scripts\kb.py index`). If the
merge changed `kb/service/`, first back up and run `kb.py up --build`
(`docs/knowledge-base.md`, "Move to new chunk settings"): without the rebuild
the old image keeps running the old code.

## Load new knowledge on every machine

Knowledge saved by a session (`workflows/capture-learning.md`) is in use on a
machine only after these steps, so run them on each one after the merge:

1. Update the checkout: `git pull --ff-only` on a clean `main`.
2. Run the installer in apply mode (see "Refreshing after `git pull`").
3. Where the knowledge base runs: `python3 scripts/kb.py index`, then confirm
   with a `kb.py search` for the new lesson. After a change in `kb/service/`,
   back up and run `kb.py up --build` before `index`.

With `LLM_KB_REFRESH_SURFACES=1` and the schedule installed, all three happen
at the next scheduled refresh, except the image rebuild, which stays a manual
step, also while the owner has the global instructions
on hold: say so, and let the owner decide whether to switch it off. A machine without the knowledge base has no such
refresh: in one case its managed block had fallen behind the template with no
warning, so run the installer there by hand. Sessions that were already open
keep the text they started with; they read the new text when they re-read the
file or in the next session.

Before you re-render the managed block, compare it with the template you are
about to install. Another session may have loaded a rule there whose pull
request is not merged yet, and a re-render replaces everything between the
markers: in one case it removed six such lines. Keep a backup of the file, and
put back every line that the new template lacks and an open pull request adds.

## Uninstalling

There is no built-in uninstall subcommand; remove the links and the
managed block manually. Only remove a link if it's a symlink/junction --
never `rm -rf` in case a real directory landed at that path.

Skill roots such as `~/.agents/skills` and `~/.claude/skills` are shared with
other tools, so delete only the links that point into this toolkit's
`skills/` folder, never every link in the root. In both blocks replace
`<toolkit-root>` with the absolute path of this checkout.

**Links** (bash):

```bash
TK=<toolkit-root>
for p in ~/.claude/agents ~/.codex/agents ~/.cursor/agents; do
  find "$p" -maxdepth 0 -type l -lname "$TK/*" -delete 2>/dev/null
done
for d in ~/.claude/skills ~/.agents/skills ~/.codex/skills ~/.cursor/skills \
         ~/.codeium/windsurf/skills ~/.gemini/skills ~/.config/opencode/skills \
         ~/.gemini/antigravity/skills; do
  # older install: the root itself is one directory link into the toolkit
  find "$d" -maxdepth 0 -type l -lname "$TK/*" -delete 2>/dev/null
  # per-skill links into the toolkit (the root and other tools' entries stay)
  find "$d" -mindepth 1 -maxdepth 1 -type l -lname "$TK/skills/*" -delete 2>/dev/null
done
```

**Links** (PowerShell): a junction/symlink is safe to remove with
`[IO.Directory]::Delete($path, $false)` (never `Remove-Item -Recurse`, which
on older PowerShell versions recurses into -- and deletes -- the link's
target). The helper removes a path only when it is a link whose target is
inside the toolkit (the trailing separator keeps a sibling folder such as
`<toolkit-root>-other` from matching):

```powershell
$toolkit = '<toolkit-root>'.TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar
function Remove-ToolkitLink([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if ($item -and $item.LinkType) {
        $target = [string]($item.Target | Select-Object -First 1)
        $target = $target.Replace('/', [IO.Path]::DirectorySeparatorChar)
        if ($target.StartsWith($toolkit, [System.StringComparison]::OrdinalIgnoreCase)) {
            if ($item.PSIsContainer) { [IO.Directory]::Delete($Path, $false) }
            else { Remove-Item -LiteralPath $Path -Force }
        }
    }
}
foreach ($rel in '.claude\agents', '.codex\agents', '.cursor\agents') {
    Remove-ToolkitLink (Join-Path $HOME $rel)
}
foreach ($rel in '.claude\skills', '.agents\skills', '.codex\skills', '.cursor\skills',
                 '.codeium\windsurf\skills', '.gemini\skills', '.config\opencode\skills',
                 '.gemini\antigravity\skills') {
    $root = Join-Path $HOME $rel
    Remove-ToolkitLink $root   # older install: the root itself was one link
    Get-ChildItem -LiteralPath $root -Force -ErrorAction SilentlyContinue |
        ForEach-Object { Remove-ToolkitLink $_.FullName }
}
```

**Managed instruction blocks** -- strip the block from each file the
installer touched (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`,
`~/.codeium/windsurf/memories/global_rules.md`, `~/.gemini/GEMINI.md`);
this preserves any other content in the file:

```bash
for f in ~/.claude/CLAUDE.md ~/.codex/AGENTS.md \
         ~/.codeium/windsurf/memories/global_rules.md ~/.gemini/GEMINI.md; do
  [ -f "$f" ] || continue
  awk '/<!-- BEGIN LLM-TOOLKIT GLOBAL -->/{skip=1} /<!-- END LLM-TOOLKIT GLOBAL -->/{skip=0; next} !skip' \
    "$f" > "$f.tmp" && mv "$f.tmp" "$f"
done
```

Cursor has no file to clean up -- remove the pasted text from **Cursor
Settings > Rules > User Rules** by hand.

## Cursor's manual step

Cursor has no global rules file, so it can't get a managed block the way
the other tools do. Whenever Cursor is in the selected `--tools`/`-Tools`
list, the script prints the rendered directive text after the summary
table -- copy it into **Cursor Settings > Rules > User Rules**. Re-run
the script (in either mode) any time you want the current text to copy
again, for example after `scripts/templates/global-agent-directive.md`
changes.

## Cowork / Claude.ai note

Cowork and Claude.ai sessions run in their own environment and only see
this repository's files when a folder containing it is linked to the
session, or the repo itself is cloned/checked out into it -- there is no
home directory on this machine for them to read a global instruction
file from. For those surfaces, the standing "route through the
orchestrator" directive instead lives in the user's Claude memory
(a saved preference) and in the relevant Claude Projects' project docs,
so it travels with the user across chats rather than with a machine.
[`personal-instructions-template.md`](personal-instructions-template.md) is a
ready text to adapt for them.

## Toolkit skills not showing in a Claude Code cloud session

When a Claude Code cloud session or cloud thread does not list the toolkit's
skills, attaching the repository to it is not enough. A clone brings
`CLAUDE.md` and `AGENTS.md`, but not the skills or agents: `.claude/skills` and
`.claude/agents` are gitignored links that the installer creates. Run the
installer in the cloud container with the setup script below.

### Load the skills with the cloud environment's setup script

Save this as the cloud environment's setup script, so that every new session
starts with the skills and agents loaded:

```bash
#!/bin/bash
set -o pipefail
T="$HOME/llm/llm-toolkit-project"
if [ -d "$T/.git" ]; then
  git -C "$T" pull --ff-only -q || echo "toolkit: pull failed, using the existing copy"
else
  mkdir -p "$HOME/llm" && git clone -q --depth 1 https://github.com/enok/llm-toolkit-project "$T" || echo "toolkit: clone failed"
fi
if [ -x "$T/scripts/install-global-surfaces.sh" ]; then
  "$T/scripts/install-global-surfaces.sh" --tools claude --apply | tail -n 1 || echo "toolkit: install failed"
fi
exit 0
```

- The script runs when a container is built, not when a session resumes, and
  its result can be cached. After a toolkit merge, a session can therefore
  hold an older copy: run the same commands in the session to update it.
- The local knowledge base (`scripts/kb.py`) is not reachable from the
  container; sessions there read the files directly.
- Checked on 2026-12-29 by running the script in a cloud session: a new
  `claude -p` process listed the toolkit's skills.

## Optional: provider-rendered agent copies

The installer links `~/.claude/agents` and `~/.cursor/agents` straight to
`tool-subagents/`, so updates are live. If you prefer provider-rendered copies
instead (light-tier agents get `model: haiku` for Claude Code and
`model: claude-haiku-5-5` for Cursor, and the `tier:`/`readonly:` keys are
stripped), remove the link and render explicitly; re-run after every toolkit
update. Do this for Cursor if you use it: its docs list only `inherit` and full
model IDs, not the Claude aliases (`sonnet`) in the linked files, so a linked
agent may run on another model than its tier's:

```bash
node scripts/create-specialist-agent.js --apply-subagents claude --target ~/.claude/agents
node scripts/create-specialist-agent.js --apply-subagents cursor --target ~/.cursor/agents
```

