#!/bin/bash
# =============================================================================
# LLM Toolkit Enablement Script
# =============================================================================
# This script enables LLM support for a target project by creating symlinks
# or copying LLM configuration files locally.
#
# Compatible with: Linux, macOS, Git Bash on Windows
# Windows prerequisite: Developer Mode must be enabled (Settings > For developers)
# or Git Bash must be run as Administrator, otherwise directory symlinks will fail.
#
# Usage:
#   ./scripts/enable-llm.sh [TARGET_PROJECT_PATH] [OPTIONS]
#
# Arguments:
#   TARGET_PROJECT_PATH  Path to the project where LLM support should be enabled
#                        (default: current directory)
#
# Options:
#   --clean      Remove toolkit links from target project (real files and docs/llm are kept)
#   --dirs-only  Only link directories, skip AGENTS.md and CLAUDE.md
#               (use when project keeps these files locally)
#   --relative   Use relative paths for symlinks when toolkit and project share
#               the same parent directory (e.g., ../llm-toolkit/.windsurf)
#
# Examples:
#   ./scripts/enable-llm.sh /path/to/my/project
#   ./scripts/enable-llm.sh /path/to/my/project --clean
#   ./scripts/enable-llm.sh /path/to/my/project --dirs-only  # Skip AGENTS.md/CLAUDE.md
#   ./scripts/enable-llm.sh ../my-project --relative        # Use relative paths
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LLM_TOOLKIT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

# Detect OS
is_windows() {
    case "$(uname -s)" in
        MINGW*|MSYS*|CYGWIN*) return 0 ;;
        *) return 1 ;;
    esac
}

is_macos() {
    [ "$(uname -s)" = "Darwin" ]
}

# Portable sed -i: GNU (Linux/Git Bash) needs sed -i; BSD (macOS) needs sed -i ''
sed_inplace() {
    if is_macos; then
        sed -i '' "$@"
    else
        sed -i "$@"
    fi
}

# Convert a Windows-style path to Unix style if running under Git Bash
to_unix_path() {
    local p="$1"
    if is_windows && command -v cygpath &>/dev/null; then
        cygpath -u "$p"
    else
        echo "$p"
    fi
}

# Colors — disable when terminal doesn't support them (e.g. Windows Git Bash without TERM)
if [ "${NO_COLOR:-}" != "" ] || (is_windows && [ "${TERM:-}" = "" ]); then
    RED='' GREEN='' YELLOW='' BLUE='' NC=''
else
    RED='\033[0;31m'
    GREEN='\033[0;32m'
    YELLOW='\033[1;33m'
    BLUE='\033[0;34m'
    NC='\033[0m'
fi

# On Windows, warn if Developer Mode cannot be confirmed
check_windows_symlink_prereq() {
    if ! is_windows; then return 0; fi
    # Developer Mode registry key (readable without elevation)
    local reg_key="HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\AppModelUnlock"
    local val
    val="$(reg query "$reg_key" /v AllowDevelopmentWithoutDevLicense 2>/dev/null | grep -i AllowDevelopment || true)"
    if [[ $val == *0x1* ]]; then
        return 0  # Developer Mode is on
    fi
    echo -e "${YELLOW}Warning: Windows Developer Mode not detected.${NC}"
    echo "  Directory symlinks may fail. Either:"
    echo "    1. Enable Developer Mode: Settings > System > For developers"
    echo "    2. Run Git Bash as Administrator"
    echo ""
}

# Parse arguments (flags may come before or after the path)
TARGET_PATH=""
MODE="symlink"
ITEMS_SET="all"  # all or dirs-only
USE_RELATIVE=false  # use relative paths for symlinks

for arg in "$@"; do
    case "$arg" in
        --clean) MODE="clean" ;;
        --dirs-only) ITEMS_SET="dirs-only" ;;
        --relative) USE_RELATIVE=true ;;
        -*) echo "Unknown option: $arg" >&2; exit 2 ;;
        *)
            if [ -n "$TARGET_PATH" ]; then
                echo "Only one target path is accepted (got '$TARGET_PATH' and '$arg')" >&2
                exit 2
            fi
            TARGET_PATH="$arg"
            ;;
    esac
done
TARGET_PATH="${TARGET_PATH:-$(pwd)}"

# Normalise TARGET_PATH to an absolute Unix path
TARGET_PATH="$(to_unix_path "$TARGET_PATH")"
TARGET_PATH="$(cd "$TARGET_PATH" && pwd)"

# Determine if we can use relative paths (LLM toolkit and target share same parent)
use_relative_paths() {
    if [ "$USE_RELATIVE" = false ]; then
        return 1  # User didn't request relative paths
    fi
    
    local llm_parent
    llm_parent="$(cd "$LLM_TOOLKIT_DIR/.." && pwd)"
    local target_parent
    target_parent="$(cd "$TARGET_PATH/.." && pwd)"
    
    if [ "$llm_parent" = "$target_parent" ]; then
        return 0  # Same parent, can use relative
    else
        return 1  # Different locations
    fi
}

echo "============================================================"
echo "LLM Toolkit Enablement"
echo "============================================================"
echo "LLM Toolkit:    $LLM_TOOLKIT_DIR"
echo "Target Project: $TARGET_PATH"
echo "Mode:           $MODE"
if is_windows; then
    echo "Platform:       Windows (Git Bash)"
fi
echo "============================================================"
check_windows_symlink_prereq
echo ""

# Verify target is a git repository
if [ ! -d "$TARGET_PATH/.git" ]; then
    echo -e "${YELLOW}⚠️  Warning: Target does not appear to be a git repository${NC}"
    echo "   LLM files should only be added to version-controlled projects."
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Files and directories to enable (by default, includes all)
# Use --dirs-only to skip AGENTS.md and CLAUDE.md (for projects that keep them locally)
# Note: Only include items that exist in the LLM toolkit
LLM_ITEMS=(
    ".windsurf"
    ".cursor"
    ".agents"
    ".claude"
    ".codex"
    "rubrics"
    ".cursorignore"
    ".cursorindexingignore"
    "AGENTS.md"
    "CLAUDE.md"
)

# Directories only (when using --dirs-only)
LLM_DIRS_ONLY=(
    ".windsurf"
    ".cursor"
    ".agents"
    ".claude"
    ".codex"
    "rubrics"
    ".cursorignore"
    ".cursorindexingignore"
)

# Select the item set (after both lists exist)
if [ "$ITEMS_SET" = "dirs-only" ]; then
    LLM_ITEMS=("${LLM_DIRS_ONLY[@]}")
fi

enable_item() {
    local item="$1"
    local source="$LLM_TOOLKIT_DIR/$item"
    local target="$TARGET_PATH/$item"
    local link_source="$source"
    
    # Use relative path for symlinks if requested and possible
    if [ "$MODE" = "symlink" ] && use_relative_paths; then
        local llm_dirname
        llm_dirname="$(basename "$LLM_TOOLKIT_DIR")"
        link_source="../$llm_dirname/$item"
    fi
    
    if [ ! -e "$source" ]; then
        echo -e "${YELLOW}⚠️  Source not found: $item${NC}"
        return 1
    fi
    
    # Replace only an existing link; a real file or directory is the project's own and is never deleted.
    if [ -L "$target" ]; then
        echo -e "${YELLOW}   Replacing existing link: $item${NC}"
        rm -f "$target"
    elif [ -e "$target" ]; then
        echo -e "${YELLOW}   Skipped: $item exists in the project and is not a link (left unchanged)${NC}"
        return 0
    fi
    
    if ln -s "$link_source" "$target"; then
        if use_relative_paths; then
            echo -e "${GREEN}✓ Linked: $item (relative: $link_source)${NC}"
        else
            echo -e "${GREEN}✓ Linked: $item${NC}"
        fi
    else
        echo -e "${RED}✗ Failed to link: $item${NC}"
        if is_windows; then
            echo "  Ensure Developer Mode is on or run Git Bash as Administrator."
        fi
        return 1
    fi
}

disable_item() {
    local item="$1"
    local target="$TARGET_PATH/$item"
    
    if [ -L "$target" ]; then
        rm -f "$target"
        echo -e "${GREEN}✓ Removed link: $item${NC}"
    elif [ -e "$target" ]; then
        echo -e "${YELLOW}   Kept: $item is the project's own file or directory, not a toolkit link${NC}"
    else
        echo -e "${YELLOW}   Not found: $item${NC}"
    fi
}

# Also need to create docs/llm directory structure
create_docs_structure() {
    local docs_llm="$TARGET_PATH/docs/llm"
    
    if [ "$MODE" = "clean" ]; then
        # docs/llm holds the project's own selections and notes: never deleted here.
        if [ -d "$docs_llm" ]; then
            echo -e "${YELLOW}   Kept: docs/llm (project-owned; delete it yourself if you no longer need it)${NC}"
        fi
        return
    fi
    
    mkdir -p "$docs_llm/workflows"
    mkdir -p "$docs_llm/rules"
    mkdir -p "$docs_llm/references"
    
    # Copy docs/llm content without overwriting files the project already has (-n: no clobber)
    if [ -d "$LLM_TOOLKIT_DIR/docs/llm" ]; then
        cp -Rn "$LLM_TOOLKIT_DIR/docs/llm/"* "$docs_llm/" 2>/dev/null || true
        echo -e "${GREEN}✓ Installed: docs/llm (existing files kept)${NC}"
    fi
}

# Main execution
echo "Processing LLM configuration..."
echo ""

if [ "$MODE" = "clean" ]; then
    echo -e "${YELLOW}Cleaning LLM files from target project...${NC}"
    for item in "${LLM_ITEMS[@]}"; do
        disable_item "$item"
    done
    # Legacy link retired from the toolkit; explicit --clean still removes it.
    if [ -e "$TARGET_PATH/.setup" ] || [ -L "$TARGET_PATH/.setup" ]; then
        disable_item ".setup"
    fi
    create_docs_structure

    # Update .gitignore
    if [ -f "$TARGET_PATH/.gitignore" ]; then
        sed_inplace '/# LLM Tooling/d' "$TARGET_PATH/.gitignore"
        sed_inplace '/\.windsurf/d' "$TARGET_PATH/.gitignore"
        sed_inplace '/\.cursor/d' "$TARGET_PATH/.gitignore"
        sed_inplace '/\.agents/d' "$TARGET_PATH/.gitignore"
        sed_inplace '/AGENTS\.md/d' "$TARGET_PATH/.gitignore"
        echo -e "${GREEN}OK Cleaned .gitignore${NC}"
    fi

    echo ""
    echo -e "${GREEN}Done: LLM files removed from target project.${NC}"
else
    echo -e "${BLUE}Installing LLM configuration...${NC}"
    for item in "${LLM_ITEMS[@]}"; do
        enable_item "$item"
    done
    create_docs_structure
    
    # Update .gitignore if needed
    if [ -f "$TARGET_PATH/.gitignore" ]; then
        if ! grep -q "# LLM Tooling" "$TARGET_PATH/.gitignore" 2>/dev/null; then
            echo "" >> "$TARGET_PATH/.gitignore"
            echo "# LLM Tooling (local-only, do not commit)" >> "$TARGET_PATH/.gitignore"
            echo ".windsurf/" >> "$TARGET_PATH/.gitignore"
            echo ".cursor/" >> "$TARGET_PATH/.gitignore"
            echo ".agents/" >> "$TARGET_PATH/.gitignore"
            if [ "$ITEMS_SET" = "all" ]; then
                echo "AGENTS.md" >> "$TARGET_PATH/.gitignore"
                echo "CLAUDE.md" >> "$TARGET_PATH/.gitignore"
            fi
            echo -e "${GREEN}✓ Updated .gitignore${NC}"
        fi
    fi
    
    echo ""
    echo -e "${GREEN}Done: LLM support enabled for: $TARGET_PATH${NC}"
    if [ "$ITEMS_SET" = "dirs-only" ]; then
        echo ""
        echo "Note: AGENTS.md and CLAUDE.md were NOT linked (--dirs-only mode)"
        echo "      These files should be managed locally in your project."
    fi
    echo ""
    echo "Next steps:"
    echo "  1. Review the linked/copied LLM configuration files"
    echo "  2. Start using LLM assistance with your project"
    echo "  3. To disable: ./scripts/enable-llm.sh $TARGET_PATH --clean"
fi

echo ""
echo "============================================================"
