#!/usr/bin/env bash
# Shared functions for toolkit scripts.
# Source this file: source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

_IS_WINDOWS=""
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) _IS_WINDOWS=1 ;;
esac

to_windows_path() {
  local path="$1"
  # Git Bash/MSYS/Cygwin always ship cygpath; it handles unix, mixed, and
  # Windows-style inputs and returns backslashed paths cmd.exe accepts.
  if command -v cygpath >/dev/null 2>&1; then
    cygpath -w "$path" 2>/dev/null && return 0
  fi
  # Already a Windows-style path; normalize any forward slashes so cmd.exe
  # does not read path segments as switches (e.g. C:/Users -> C:\Users).
  if [[ "$path" =~ ^[A-Za-z]: ]]; then
    echo "${path//\//\\}"
    return 0
  fi
  # Pure-bash fallback: /c/Users/... -> C:\Users\...
  if [[ "$path" =~ ^/([a-zA-Z])(/.*) ]]; then
    echo "${BASH_REMATCH[1]^^}:${BASH_REMATCH[2]}" | sed 's|/|\\|g'
    return 0
  fi
  echo "$path"
}

create_link() {
  local target="$1" link_name="$2" actual_src="$3"

  if [[ -n "$_IS_WINDOWS" ]]; then
    local win_target win_link
    win_target="$(to_windows_path "$actual_src")"
    win_link="$(to_windows_path "$link_name")"

    if [[ -d "$actual_src" ]]; then
      # Junctions first: no symlink privilege required and same ordering as
      # sync-tool-configs.sh; directory symlink is the fallback.
      cmd.exe //D //C mklink //J "$win_link" "$win_target" > /dev/null 2>&1 && return 0
      cmd.exe //D //C mklink //D "$win_link" "$win_target" > /dev/null 2>&1 && return 0
    else
      cmd.exe //D //C mklink "$win_link" "$win_target" > /dev/null 2>&1 && return 0
    fi
  fi

  if ln -s "$target" "$link_name" 2>/dev/null; then
    return 0
  fi

  echo "Error: could not create a live link for $link_name -> $actual_src." >&2
  echo "Enable Developer Mode or run as administrator on Windows; use a local filesystem that supports symlinks." >&2
  return 1
}

compute_relative_path() {
  local from_dir="$1" to_dir="$2"
  # GNU realpath first: native and present in Git Bash; python3 may be a
  # non-functional Windows Store stub, so try it (then python) only as fallback.
  realpath --relative-to="$from_dir" "$to_dir" 2>/dev/null && return 0

  local py
  for py in python3 python; do
    "$py" -c "
import os, sys
c = os.path.abspath(sys.argv[1])
d = os.path.abspath(sys.argv[2])
os.chdir(c)
print(os.path.relpath(d))
" "$from_dir" "$to_dir" 2>/dev/null && return 0
  done
  echo "Error: could not compute relative path (need GNU realpath or Python)" >&2
  return 1
}

safe_remove_path() {
  local target="$1"
  if [[ -z "$target" || "$target" == "/" || "$target" == "." || "$target" == ".." || "$target" == "~" || "$target" =~ ^[A-Za-z]:[\\/]*$ ]]; then
    echo "Error: refusing to remove unsafe path: '$target'" >&2
    return 1
  fi
  rm -rf -- "$target"
}

ensure_dir_link() {
  local link_path="$1"
  local actual_src="$2"
  local allow_repair="${3:-}"
  local link_parent rel_target resolved expected

  if [[ ! -d "$actual_src" ]]; then
    echo "Error: toolkit directory missing: $actual_src" >&2
    return 1
  fi

  expected="$(cd "$actual_src" && pwd -P)" || return 1

  if [[ -L "$link_path" && ! -e "$link_path" ]]; then
    # A dangling link (e.g. the toolkit moved) holds nothing: replace it without needing --force.
    echo "Warning: replacing dangling link: $link_path" >&2
    rm -f "$link_path" || return 1
  fi

  if [[ -e "$link_path" ]]; then
    resolved="$(cd "$link_path" 2>/dev/null && pwd -P)" || resolved=""
    if [[ -n "$resolved" && "$resolved" == "$expected" ]]; then
      return 0
    fi
    if [[ -z "$allow_repair" ]]; then
      echo "Error: blocking path exists at $link_path and does not point at the expected toolkit directory." >&2
      echo "Remove it manually, or rerun with --force if you want the toolkit to repair it." >&2
      return 1
    fi
    echo "Warning: removing blocking path (not a symlink to expected target): $link_path" >&2
    safe_remove_path "$link_path" || return 1
  fi

  link_parent="$(dirname "$link_path")"
  mkdir -p "$link_parent"
  rel_target="$(compute_relative_path "$link_parent" "$actual_src")" || return 1
  create_link "$rel_target" "$link_path" "$actual_src" || return 1

  resolved="$(cd "$link_path" && pwd -P)" || true
  if [[ -z "$resolved" || "$resolved" != "$expected" ]]; then
    echo "Error: $link_path did not become a link to $actual_src (check link permissions)." >&2
    safe_remove_path "$link_path" 2>/dev/null || true
    return 1
  fi
  return 0
}

# Codex agent TOML is generated from tool-subagents/*.md (never committed).
# Renders into <root>/tool-subagents/.generated/codex; returns non-zero (and
# warns) when node is missing or an agent cannot be rendered.
render_codex_agents() {
  local root="$1"
  if ! command -v node >/dev/null 2>&1; then
    echo "Warning: node not found; cannot render Codex agent TOML (skipping .codex/agents)." >&2
    return 1
  fi
  node "$root/scripts/create-specialist-agent.js" --render-codex >/dev/null || {
    echo "Warning: Codex agent TOML render failed (skipping .codex/agents)." >&2
    return 1
  }
  [[ -d "$root/tool-subagents/.generated/codex" ]]
}

# One-release compatibility: a link that still points at tool-subagents/ keeps
# working until the installer runs; then only the link itself is re-pointed
# (never the directory it points at, never a plain directory).
repoint_legacy_agents_link() {
  local link_path="$1" root="$2" resolved legacy
  [[ -L "$link_path" ]] || return 0
  resolved="$(cd "$link_path" 2>/dev/null && pwd -P)" || return 0
  legacy="$(cd "$root/tool-subagents" 2>/dev/null && pwd -P)" || return 0
  if [[ "$resolved" == "$legacy" ]]; then
    echo "WARNING: $link_path still points at tool-subagents/, which no longer holds .toml files; Codex sees no agents until it is re-pointed to tool-subagents/.generated/codex." >&2
    echo "Re-pointing legacy $link_path (tool-subagents/ -> tool-subagents/.generated/codex)" >&2
    rm -f -- "$link_path"
  fi
}

ensure_toolkit_windsurf_layout() {
  local root="$1"
  local allow_repair="${2:-}"
  [[ -d "$root/rules" ]] || { echo "Error: toolkit rules/ missing at $root" >&2; return 1; }
  [[ -d "$root/workflows" ]] || { echo "Error: toolkit workflows/ missing at $root" >&2; return 1; }
  mkdir -p "$root/.windsurf"
  ensure_dir_link "$root/.windsurf/rules" "$root/rules" "$allow_repair" || return 1
  ensure_dir_link "$root/.windsurf/workflows" "$root/workflows" "$allow_repair" || return 1
}

resolve_absolute_path() {
  # Physical path (pwd -P) for relative and POSIX absolute paths alike, so a trailing slash,
  # `..` or a symlinked spelling of the same folder compares equal. Drive-letter paths
  # (Git Bash) are returned as given.
  local path="$1"
  if [[ "$path" =~ ^[A-Za-z]: ]]; then
    echo "$path"
  else
    (cd "$path" && pwd -P)
  fi
}

is_windows() {
  [[ -n "$_IS_WINDOWS" ]]
}

is_macos() {
  [ "$(uname -s)" = "Darwin" ]
}

# Portable sed -i: GNU (Linux/Git Bash) needs `sed -i`; BSD (macOS) needs `sed -i ''`.
sed_inplace() {
  if is_macos; then
    sed -i '' "$@"
  else
    sed -i "$@"
  fi
}

# Convert a Windows-style path to Unix style when running under Git Bash.
to_unix_path() {
  local path="$1"
  if is_windows && command -v cygpath >/dev/null 2>&1; then
    cygpath -u "$path"
  else
    printf '%s\n' "$path"
  fi
}
