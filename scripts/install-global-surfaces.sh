#!/usr/bin/env bash
# Install the shared LLM toolkit as the global (home-directory) skills,
# agents, and instruction surface for every LLM tool on this machine.
#
# Canonical sources stay in this repository (skills/, tool-subagents/);
# this script only links user-level tool directories back to them and
# writes a managed instruction block into each tool's global instruction
# file. It never copies shared content and never edits files outside the
# managed block markers.
#
# Usage:
#   ./scripts/install-global-surfaces.sh [--apply] [--tools <list>]
#       [--force] [--toolkit-root <path>] [--home <path>]
#       [--claude-skill-budget <chars>]
#
# Default mode is a dry-run: it prints the plan and changes nothing on
# disk. Pass --apply to create/update the links and managed blocks.
#
#   --tools <list>   Comma-separated: claude,codex,cursor,windsurf,gemini,
#                     opencode,antigravity,all. Default "auto": only tools
#                     whose home directory already exists.
#   --force          Replace a blocking non-link path after backing it up
#                     to <path>.bak-<yyyyMMddHHmmss>.
#   --toolkit-root   Toolkit repository root (default: the repo root that
#                     contains this script).
#   --home           Home directory to install into (default: $HOME).
#                     Use this to test against a scratch directory.
#   --claude-skill-budget <chars>
#                     Opt-in: set env.SLASH_COMMAND_TOOL_CHAR_BUDGET in
#                     ~/.claude/settings.json so Claude Code lists every
#                     skill with its description (backed up first; needs
#                     python3). Without it settings.json is never touched.
#
# Exit status: non-zero only when --apply hits at least one blocked path
# (an existing non-link path with --force not given). A dry-run always
# exits 0 so it is safe to run for inspection.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_TOOLKIT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

BEGIN_MARK="<!-- BEGIN LLM-TOOLKIT GLOBAL -->"
END_MARK="<!-- END LLM-TOOLKIT GLOBAL -->"
TOOLS_ALL_LIST="claude codex cursor windsurf gemini opencode antigravity"

APPLY=0
FORCE=0
TOOLS_ARG="auto"
TOOLKIT_ROOT=""
HOME_DIR="${HOME:-}"
SKILL_BUDGET=""
BACKUP_TS="$(date +%Y%m%d%H%M%S)"

usage() {
  cat <<'USAGE'
Usage: ./scripts/install-global-surfaces.sh [--apply] [--tools <list>] [--force] [--toolkit-root <path>] [--home <path>]

  --apply            Apply changes (default: print the plan only).
  --tools <list>     claude,codex,cursor,windsurf,gemini,opencode,antigravity,all
                      Default: auto (only tools whose home dir already exists).
  --force            Replace a blocking non-link path (backed up first).
  --toolkit-root     Toolkit repository root (default: this script's repo root).
  --home             Home directory to install into (default: $HOME).
  --claude-skill-budget <chars>
                     Opt-in: set SLASH_COMMAND_TOOL_CHAR_BUDGET in ~/.claude/settings.json (needs python3).
  -h, --help         Show this help.
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --apply) APPLY=1; shift ;;
    --tools) TOOLS_ARG="${2:?--tools requires a value}"; shift 2 ;;
    --tools=*) TOOLS_ARG="${1#*=}"; shift ;;
    --force) FORCE=1; shift ;;
    --toolkit-root) TOOLKIT_ROOT="${2:?--toolkit-root requires a value}"; shift 2 ;;
    --toolkit-root=*) TOOLKIT_ROOT="${1#*=}"; shift ;;
    --home) HOME_DIR="${2:?--home requires a value}"; shift 2 ;;
    --home=*) HOME_DIR="${1#*=}"; shift ;;
    --claude-skill-budget) SKILL_BUDGET="${2:?--claude-skill-budget requires a value}"; shift 2 ;;
    --claude-skill-budget=*) SKILL_BUDGET="${1#*=}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *)
      echo "Error: unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ -n "$SKILL_BUDGET" && ! "$SKILL_BUDGET" =~ ^[1-9][0-9]*$ ]]; then
  echo "Error: --claude-skill-budget must be a positive integer: $SKILL_BUDGET" >&2
  exit 2
fi

if [[ -z "$TOOLKIT_ROOT" ]]; then
  TOOLKIT_ROOT="$DEFAULT_TOOLKIT_ROOT"
fi
if [[ ! -d "$TOOLKIT_ROOT" ]]; then
  echo "Error: toolkit root not found: $TOOLKIT_ROOT" >&2
  exit 1
fi
TOOLKIT_ROOT="$(cd "$TOOLKIT_ROOT" && pwd)"

if [[ -z "$HOME_DIR" ]]; then
  echo "Error: could not determine a home directory; pass --home <path>" >&2
  exit 1
fi
if [[ ! -d "$HOME_DIR" ]]; then
  echo "Error: --home path not found: $HOME_DIR" >&2
  exit 1
fi
HOME_DIR="$(cd "$HOME_DIR" && pwd)"

TEMPLATE_FILE="$TOOLKIT_ROOT/scripts/templates/global-agent-directive.md"
if [[ ! -f "$TEMPLATE_FILE" ]]; then
  echo "Error: missing directive template: $TEMPLATE_FILE" >&2
  exit 1
fi

is_valid_tool() {
  local needle="$1" candidate
  for candidate in $TOOLS_ALL_LIST; do
    [[ "$candidate" == "$needle" ]] && return 0
  done
  return 1
}

result_contains_tool() {
  local haystack="$1" needle="$2" candidate
  for candidate in $haystack; do
    [[ "$candidate" == "$needle" ]] && return 0
  done
  return 1
}

compute_selected_tools() {
  local arg="$1"
  local result=""

  case "$arg" in
    all)
      result="$TOOLS_ALL_LIST"
      ;;
    auto)
      [[ -d "$HOME_DIR/.claude" ]] && result="$result claude"
      [[ -d "$HOME_DIR/.codex" ]] && result="$result codex"
      [[ -d "$HOME_DIR/.cursor" ]] && result="$result cursor"
      [[ -d "$HOME_DIR/.codeium/windsurf" ]] && result="$result windsurf"
      [[ -d "$HOME_DIR/.gemini" ]] && result="$result gemini"
      [[ -d "$HOME_DIR/.config/opencode" ]] && result="$result opencode"
      [[ -d "$HOME_DIR/.gemini/antigravity" ]] && result="$result antigravity"
      ;;
    *)
      local normalized tool
      normalized="$(printf '%s' "$arg" | tr ',' ' ')"
      for tool in $normalized; do
        tool="$(printf '%s' "$tool" | tr -d '[:space:]')"
        [[ -z "$tool" ]] && continue
        if ! is_valid_tool "$tool"; then
          echo "Error: unknown tool '$tool' (expected one of: $TOOLS_ALL_LIST, or auto/all)" >&2
          exit 2
        fi
        if ! result_contains_tool "$result" "$tool"; then
          result="$result $tool"
        fi
      done
      ;;
  esac

  result="${result# }"
  printf '%s\n' "$result"
}

SELECTED_TOOLS="$(compute_selected_tools "$TOOLS_ARG")"

# ---------------------------------------------------------------------------
# Result tracking / summary table
# ---------------------------------------------------------------------------

RESULT_ROWS=()
BLOCKED_COUNT=0

add_row() {
  local tool="$1" surface="$2" action="$3" detail="${4:-}"
  RESULT_ROWS+=("$tool"$'\t'"$surface"$'\t'"$action"$'\t'"$detail")
  if [[ "$action" == "blocked" ]]; then
    BLOCKED_COUNT=$((BLOCKED_COUNT + 1))
  fi
}

print_table() {
  if [[ "${#RESULT_ROWS[@]}" -eq 0 ]]; then
    echo "(no surfaces processed)"
    return 0
  fi

  local w_tool=4 w_surface=7 w_action=6 w_detail=6
  local row tool surface action detail
  for row in "${RESULT_ROWS[@]}"; do
    IFS=$'\t' read -r tool surface action detail <<<"$row"
    [[ ${#tool} -gt $w_tool ]] && w_tool=${#tool}
    [[ ${#surface} -gt $w_surface ]] && w_surface=${#surface}
    [[ ${#action} -gt $w_action ]] && w_action=${#action}
    [[ ${#detail} -gt $w_detail ]] && w_detail=${#detail}
  done

  printf '%-*s  %-*s  %-*s  %-*s\n' "$w_tool" "TOOL" "$w_surface" "SURFACE" "$w_action" "ACTION" "$w_detail" "DETAIL"
  printf '%-*s  %-*s  %-*s  %-*s\n' "$w_tool" "----" "$w_surface" "-------" "$w_action" "------" "$w_detail" "------"
  for row in "${RESULT_ROWS[@]}"; do
    IFS=$'\t' read -r tool surface action detail <<<"$row"
    printf '%-*s  %-*s  %-*s  %-*s\n' "$w_tool" "$tool" "$w_surface" "$surface" "$w_action" "$action" "$w_detail" "$detail"
  done
}

# ---------------------------------------------------------------------------
# Link surfaces (directory junction/symlink equivalents)
# ---------------------------------------------------------------------------

link_points_to() {
  local link="$1" target="$2"
  [[ -L "$link" ]] || return 1

  local link_dir raw resolved resolved_canon target_canon
  link_dir="$(cd "$(dirname "$link")" && pwd -P)" || return 1
  raw="$(readlink "$link")"
  case "$raw" in
    /*) resolved="$raw" ;;
    *) resolved="$link_dir/$raw" ;;
  esac

  if [[ -d "$resolved" ]]; then
    resolved_canon="$(cd "$resolved" && pwd -P)"
  else
    resolved_canon="$resolved"
  fi
  target_canon="$(cd "$target" && pwd -P)"
  [[ "$resolved_canon" == "$target_canon" ]]
}

plan_link_surface() {
  local tool="$1" surface_label="$2" link_path="$3" target_path="$4" backup_root="${5:-}"
  local parent
  parent="$(dirname "$link_path")"

  if [[ -L "$link_path" ]]; then
    if link_points_to "$link_path" "$target_path"; then
      add_row "$tool" "$surface_label" "unchanged" "$link_path -> $target_path"
      return 0
    fi
    if (( APPLY )); then
      mkdir -p "$parent"
      ln -sfn "$target_path" "$link_path"
    fi
    add_row "$tool" "$surface_label" "updated" "$link_path -> $target_path"
    return 0
  fi

  if [[ -e "$link_path" ]]; then
    if (( FORCE )); then
      local backup="${link_path}.bak-${BACKUP_TS}"
      # A backup folder outside a skills root keeps the tool from loading it as a duplicate skill.
      [[ -n "$backup_root" ]] && backup="$backup_root/$(basename "$link_path")-${BACKUP_TS}"
      if (( APPLY )); then
        [[ -n "$backup_root" ]] && mkdir -p "$backup_root"
        mv "$link_path" "$backup"
        mkdir -p "$parent"
        ln -sfn "$target_path" "$link_path"
      fi
      add_row "$tool" "$surface_label" "updated" "backed up to $backup, then linked"
    else
      add_row "$tool" "$surface_label" "blocked" "existing non-link path at $link_path; rerun with --force"
    fi
    return 0
  fi

  if (( APPLY )); then
    mkdir -p "$parent"
    ln -sfn "$target_path" "$link_path"
  fi
  add_row "$tool" "$surface_label" "created" "$link_path -> $target_path"
}

# ---------------------------------------------------------------------------
# Managed-block instruction files
# ---------------------------------------------------------------------------

render_template() {
  sed "s|{{TOOLKIT_ROOT}}|$TOOLKIT_ROOT|g" "$TEMPLATE_FILE"
}

extract_block() {
  local file="$1"
  awk -v start="$BEGIN_MARK" -v end="$END_MARK" '
    { sub(/\r$/, "") }
    $0 == start { inb=1; next }
    $0 == end { inb=0; next }
    inb { print }
  ' "$file"
}

replace_block_in_place() {
  local file="$1" block="$2"
  local tmp="$file.tmp-install-global-surfaces.$$"
  _BLOCK="$block" awk -v start="$BEGIN_MARK" -v end="$END_MARK" '
    BEGIN { blk = ENVIRON["_BLOCK"] }
    { sub(/\r$/, "") }
    $0 == start { print blk; skip=1; next }
    $0 == end { skip=0; next }
    !skip { print }
  ' "$file" > "$tmp"
  mv "$tmp" "$file"
}

file_is_effectively_empty() {
  local file="$1"
  [[ -f "$file" ]] || return 0
  [[ -z "$(tr -d '[:space:]' < "$file" 2>/dev/null)" ]]
}

managed_block_apply() {
  local tool="$1" surface_label="$2" file="$3"
  local rendered block parent
  rendered="$(render_template)"
  block="$(printf '%s\n%s\n%s' "$BEGIN_MARK" "$rendered" "$END_MARK")"
  parent="$(dirname "$file")"

  if [[ -f "$file" ]] && grep -qF "$BEGIN_MARK" "$file" 2>/dev/null && grep -qF "$END_MARK" "$file" 2>/dev/null; then
    local current current_norm rendered_norm
    current="$(extract_block "$file")"
    current_norm="$(printf '%s' "$current" | sed 's/\r$//')"
    rendered_norm="$(printf '%s' "$rendered" | sed 's/\r$//')"
    if [[ "$current_norm" == "$rendered_norm" ]]; then
      add_row "$tool" "$surface_label" "unchanged" "$file"
    else
      (( APPLY )) && replace_block_in_place "$file" "$block"
      add_row "$tool" "$surface_label" "updated" "$file"
    fi
    return 0
  fi

  if file_is_effectively_empty "$file"; then
    if (( APPLY )); then
      mkdir -p "$parent"
      printf '%s\n' "$block" > "$file"
    fi
    add_row "$tool" "$surface_label" "created" "$file"
    return 0
  fi

  # Existing non-empty file without our markers: append, preserving content.
  if (( APPLY )); then
    mkdir -p "$parent"
    printf '\n%s\n' "$block" >> "$file"
  fi
  add_row "$tool" "$surface_label" "created" "$file (appended)"
}

# ---------------------------------------------------------------------------
# Per-tool installers
# ---------------------------------------------------------------------------

CURSOR_SELECTED=0
CURSOR_RULES_TEXT=""
AGENTS_SKILLS_DONE=0

# User-level skill roots that hold one link per skill inside a real directory
# (~/.agents/skills, read by Codex, Cursor and Windsurf, and ~/.claude/skills):
# never a link to the whole catalog, so anything another tool writes into the
# root lands in the home directory and not in the toolkit checkout. Entries that
# are not links into the toolkit's skills/ are left alone; an old directory link
# to the whole catalog is replaced by the real directory (only the link is
# removed, never its target's contents); links into the toolkit's skills/ whose
# skill no longer exists are removed.
install_skill_dir() {
  local tool="$1" dir="$2" label_prefix="$3"
  local skills_src="$TOOLKIT_ROOT/skills"
  [[ -d "$skills_src" ]] || return 0
  local migrating=0 skill_dir name entry raw

  if [[ -L "$dir" ]]; then
    if link_points_to "$dir" "$skills_src" || (( FORCE )); then
      migrating=1
      local previous="the whole catalog"
      link_points_to "$dir" "$skills_src" || previous="$(readlink "$dir")"
      if (( APPLY )); then
        rm -f "$dir"
        mkdir -p "$dir"
      fi
      add_row "$tool" "${label_prefix}skills" "updated" "$dir was a link to $previous; now a real directory with one link per skill"
    else
      add_row "$tool" "${label_prefix}skills" "blocked" "existing link at $dir does not point to the toolkit; rerun with --force"
      return 0
    fi
  elif [[ -e "$dir" && ! -d "$dir" ]]; then
    if (( FORCE )); then
      local backup="${dir}.bak-${BACKUP_TS}"
      (( APPLY )) && { mv "$dir" "$backup"; mkdir -p "$dir"; }
      add_row "$tool" "${label_prefix}skills" "updated" "backed up to $backup, then created a directory"
      migrating=1
    else
      add_row "$tool" "${label_prefix}skills" "blocked" "existing non-directory path at $dir; rerun with --force"
      return 0
    fi
  fi

  for skill_dir in "$skills_src"/*/; do
    [[ -f "${skill_dir}SKILL.md" ]] || continue
    name="$(basename "$skill_dir")"
    if (( migrating && ! APPLY )); then
      add_row "$tool" "${label_prefix}skills/$name" "created" "$dir/$name -> $skills_src/$name"
      continue
    fi
    if [[ -L "$dir/$name" ]]; then
      raw="$(readlink "$dir/$name")"
      case "$raw" in
        "$skills_src/"*) ;;
        */skills/"$name")
          # Left by an earlier toolkit location (moved or renamed clone): re-point it only when it
          # dangles. A working link into another checkout is someone's deliberate choice.
          if [[ -e "$dir/$name" ]]; then
            add_row "$tool" "${label_prefix}skills/$name" "skipped" "$dir/$name is a link outside the toolkit; left alone"
            continue
          fi
          ;;
        *)
          add_row "$tool" "${label_prefix}skills/$name" "skipped" "$dir/$name is a link outside the toolkit; left alone"
          continue
          ;;
      esac
    fi
    plan_link_surface "$tool" "${label_prefix}skills/$name" "$dir/$name" "$skills_src/$name" "${dir}.backup"
  done

  # Stale per-skill links: only links into the toolkit's skills/ whose skill is gone.
  if [[ -d "$dir" && ! -L "$dir" ]]; then
    for entry in "$dir"/*; do
      [[ -L "$entry" ]] || continue
      raw="$(readlink "$entry")"
      case "$raw" in
        "$skills_src/"*)
          name="$(basename "$entry")"
          if [[ ! -f "$skills_src/$name/SKILL.md" ]]; then
            (( APPLY )) && rm -f "$entry"
            add_row "$tool" "${label_prefix}skills/$name" "removed" "stale link; $name is no longer a toolkit skill"
          fi
          ;;
      esac
    done
  fi
}

# Shared by Codex, Cursor and Windsurf.
install_agents_skills() {
  (( AGENTS_SKILLS_DONE )) && return 0
  AGENTS_SKILLS_DONE=1
  install_skill_dir "agents" "$HOME_DIR/.agents/skills" ""
}

# Old per-tool skill roots are no longer created. Existing links are never
# removed here; one row says each one can be removed by hand.
note_legacy_skill_root() {
  local tool="$1" root="$2" entry found=0
  if [[ -L "$root" ]]; then
    found=1
  elif [[ -d "$root" ]]; then
    for entry in "$root"/*; do
      [[ -L "$entry" ]] && { found=1; break; }
    done
  fi
  if (( found )); then
    add_row "$tool" "legacy skills" "unchanged" "$root still holds links; no longer created, can be removed (~/.agents/skills is used)"
  fi
}

install_claude() {
  local base="$HOME_DIR/.claude"
  install_skill_dir "claude" "$base/skills" ""
  plan_link_surface "claude" "agents" "$base/agents" "$TOOLKIT_ROOT/tool-subagents"
  managed_block_apply "claude" "CLAUDE.md" "$base/CLAUDE.md"
  [[ -n "$SKILL_BUDGET" ]] && claude_skill_budget "$base/settings.json"
  return 0
}

# Claude Code trims skill descriptions to a shared listing budget; with many
# skills the toolkit's lose their descriptions and stop auto-triggering.
claude_skill_budget() {
  local file="$1" action
  if ! command -v python3 >/dev/null 2>&1; then
    add_row "claude" "settings.json" "skipped" "python3 not found; set env.SLASH_COMMAND_TOOL_CHAR_BUDGET by hand"
    return 0
  fi
  if ! action="$(python3 - "$file" "$SKILL_BUDGET" "$APPLY" "$BACKUP_TS" <<'PY'
import json, os, shutil, sys
path, budget, apply, stamp = sys.argv[1], sys.argv[2], sys.argv[3] == "1", sys.argv[4]
data = {}
if os.path.exists(path):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    try:
        data = json.loads(text) if text.strip() else {}
    except ValueError:
        raise SystemExit(1)
    if not isinstance(data, dict) or not isinstance(data.get("env", {}), dict):
        raise SystemExit("settings.json is not a JSON object with an env object")
env = data.setdefault("env", {})
if env.get("SLASH_COMMAND_TOOL_CHAR_BUDGET") == budget:
    print("unchanged")
    raise SystemExit(0)
action = "updated" if os.path.exists(path) else "created"
if apply:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        shutil.copy2(path, f"{path}.bak-{stamp}")
    env["SLASH_COMMAND_TOOL_CHAR_BUDGET"] = budget
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")
    os.replace(tmp, path)
print(action)
PY
)"; then
    add_row "claude" "settings.json" "blocked" "could not read $file as JSON; left unchanged"
    return 0
  fi
  add_row "claude" "settings.json" "$action" "env.SLASH_COMMAND_TOOL_CHAR_BUDGET=$SKILL_BUDGET"
}

install_codex() {
  local base="$HOME_DIR/.codex"

  install_agents_skills
  note_legacy_skill_root "codex" "$base/skills"

  # Codex reads generated TOML (rendered from tool-subagents/*.md, never committed).
  local codex_agents="$TOOLKIT_ROOT/tool-subagents/.generated/codex"
  if (( APPLY )); then
    if command -v node >/dev/null 2>&1 && node "$TOOLKIT_ROOT/scripts/create-specialist-agent.js" --render-codex >/dev/null; then
      :
    else
      add_row "codex" "agents" "skipped" "could not render Codex agent TOML (needs node); existing link left unchanged"
      codex_agents=""
    fi
  fi
  if [[ -n "$codex_agents" ]]; then
    if [[ -L "$base/agents" && -d "$base/agents" && -d "$TOOLKIT_ROOT/tool-subagents" ]] \
      && [[ "$(cd "$base/agents" && pwd -P)" == "$(cd "$TOOLKIT_ROOT/tool-subagents" && pwd -P)" ]]; then
      echo "WARNING: $base/agents still points at tool-subagents/, which no longer holds .toml files; Codex sees no agents until it is re-pointed to tool-subagents/.generated/codex (re-pointing now when applying)." >&2
    fi
    plan_link_surface "codex" "agents" "$base/agents" "$codex_agents"
  fi
  managed_block_apply "codex" "AGENTS.md" "$base/AGENTS.md"
}

install_cursor() {
  local base="$HOME_DIR/.cursor"
  install_agents_skills
  note_legacy_skill_root "cursor" "$base/skills"
  plan_link_surface "cursor" "agents" "$base/agents" "$TOOLKIT_ROOT/tool-subagents"
  add_row "cursor" "user-rules (manual)" "skipped" "no global rules file; paste text below into Cursor Settings > Rules"
  CURSOR_SELECTED=1
  CURSOR_RULES_TEXT="$(render_template)"
}

install_windsurf() {
  local base="$HOME_DIR/.codeium/windsurf"
  install_agents_skills
  note_legacy_skill_root "windsurf" "$base/skills"
  managed_block_apply "windsurf" "memories/global_rules.md" "$base/memories/global_rules.md"
}

install_gemini() {
  local base="$HOME_DIR/.gemini"
  plan_link_surface "gemini" "skills" "$base/skills" "$TOOLKIT_ROOT/skills"
  managed_block_apply "gemini" "GEMINI.md" "$base/GEMINI.md"
}

install_opencode() {
  local base="$HOME_DIR/.config/opencode"
  plan_link_surface "opencode" "skills" "$base/skills" "$TOOLKIT_ROOT/skills"
}

install_antigravity() {
  local base="$HOME_DIR/.gemini/antigravity"
  plan_link_surface "antigravity" "skills" "$base/skills" "$TOOLKIT_ROOT/skills"
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

echo "LLM toolkit global install"
echo "  Mode:         $([[ $APPLY -eq 1 ]] && echo APPLY || echo "PLAN (dry-run, no changes)")"
echo "  Toolkit root: $TOOLKIT_ROOT"
echo "  Home:         $HOME_DIR"
echo "  Tools:        ${SELECTED_TOOLS:-(none)}"
echo

if [[ -z "$SELECTED_TOOLS" ]]; then
  echo "No tool home directories were found under $HOME_DIR."
  echo "Pass --tools all (or a specific list) to install anyway."
  exit 0
fi

for tool in $SELECTED_TOOLS; do
  case "$tool" in
    claude) install_claude ;;
    codex) install_codex ;;
    cursor) install_cursor ;;
    windsurf) install_windsurf ;;
    gemini) install_gemini ;;
    opencode) install_opencode ;;
    antigravity) install_antigravity ;;
  esac
done

print_table

if [[ "$CURSOR_SELECTED" -eq 1 ]]; then
  echo
  echo "Cursor has no global rules file; paste the following into Cursor Settings > Rules (User Rules):"
  echo "--------------------------------------------------------------------------------"
  printf '%s\n' "$CURSOR_RULES_TEXT"
  echo "--------------------------------------------------------------------------------"
fi

echo
if (( APPLY )); then
  if (( BLOCKED_COUNT > 0 )); then
    echo "Done with $BLOCKED_COUNT blocked path(s). Re-run with --force after checking the backups it would take."
    exit 1
  fi
  echo "Done. Global surfaces installed for: $SELECTED_TOOLS"
else
  echo "This was a plan only; nothing was changed. Re-run with --apply to make these changes."
fi
