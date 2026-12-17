# LLM Config Setup Prompt

Copy and paste the **Prompt** section below into a new IDE session for any consumer project.

---

## Prerequisites

Before running this prompt, ensure the following:

1. **Clone the shared toolkit repo** as a sibling of this repo (same parent directory):
   ```
   code/
   ├── <toolkit-repo>/       ← shared LLM toolkit
   ├── <reference-repo>/     ← optional reference implementation
   └── <your-project>/       ← the repo you are setting up
   ```
   If not cloned yet: `git clone <toolkit-repository-url>`

2. If your organization has a **reference consumer repo**, clone it as a sibling so you can compare expected `AGENTS.md`, `.gitignore`, and local scaffold sections.

3. **The project must already have an `AGENTS.md`** with project-specific content (architecture, stack, conventions). If it does not exist yet, create one describing the project before running this prompt.

4. **Tooling for ticket workflows** — the ticket workflows require all three:

   **a) Atlassian CLI (`acli`)** — Jira ticket fetching, search, and linked issue traversal:
   - macOS: `brew tap atlassian/homebrew-acli && brew install acli`
   - Linux: see [Install ACLI](https://developer.atlassian.com/cloud/acli/guides/install-acli/)
   - Windows: see [Install ACLI](https://developer.atlassian.com/cloud/acli/guides/install-acli/) (download binary or use Scoop/Chocolatey if available)
   - Authenticate: `acli jira auth login --web` (complete the browser flow)
   - Verify: `acli jira workitem view <TICKET-ID> --json --fields summary`

   **b) GitHub CLI (`gh`)** — PR search, branch checks, CI status:
   - macOS: `brew install gh`
   - Linux: `sudo apt install gh` (Debian/Ubuntu) or `sudo dnf install gh` (Fedora) — see [cli.github.com](https://cli.github.com/)
   - Windows: `winget install GitHub.cli`
   - Authenticate: `gh auth login` (follow prompts, select GitHub.com, HTTPS, browser)
   - Verify: `gh pr list --repo <org>/<repo> --limit 1`

   **c) Confluence MCP (`mcp-atlassian`)** — documentation search and page reading:
   - This is an MCP server configured in your IDE (Windsurf/Cursor), not a standalone CLI
   - Follow your IDE's MCP server setup to add `mcp-atlassian` with your Atlassian credentials
   - Verify: the IDE should show Confluence tools available (search, get_page, etc.)

5. **Toolkit knowledge base** (per machine, shared by every project; nothing to install per repo):
   - The toolkit bootstrap (`scripts/bootstrap-dev.sh` / `.ps1`) sets it up once per machine; opt out with `--no-kb` / `-NoKb`
   - Verify: `python3 <toolkit-repo>/scripts/kb.py status`
   - If it is not set up, print the init command for the developer and continue: `python3 <toolkit-repo>/scripts/kb.py init && python3 <toolkit-repo>/scripts/kb.py up --build && python3 <toolkit-repo>/scripts/kb.py index && python3 <toolkit-repo>/scripts/kb.py schedule install`
   - The prompt hook is an explicit opt-in (`kb.py hook install`); never install it from this prompt

6. **Directory links** (OS-specific — no manual action needed, the prompt handles it):
   - **Windows**: uses junctions (`New-Item -ItemType Junction`) — no admin or Developer Mode required
   - **macOS / Linux**: uses regular symlinks (`ln -s`) — no special permissions needed

7. **IDE**: open the target project as the active workspace in Windsurf (or Cursor) before pasting the prompt.

---

## Prompt

Clean up and re-setup all LLM tool configurations for this project:

1. **Prefer the scripts**: run `<toolkit-repo>/scripts/setup-repo.sh .` (PowerShell: `<toolkit-repo>\scripts\setup-repo.ps1 .`) from this repo, then stop here if it succeeds. Do the steps below by hand only when the scripts are blocked.

2. **Recreate the skill roots** as real directories holding one link per skill (layout in `<toolkit-repo>/docs/tool-compatibility-paths.md`):
   - For each selected root (`.agents/skills`, `.claude/skills`, and `.agent/skills`, `.gemini/skills`, `.opencode/skills` when those tools are used), create the directory and add one link `<root>/<name>` -> `<toolkit-repo>/skills/<name>` per toolkit skill; keep any local skill folders already there
   - Agents: `.claude/agents` and `.cursor/agents` link to `<toolkit-repo>/tool-subagents/`; `.codex/agents` links to `<toolkit-repo>/tool-subagents/.generated/codex/`
   - Windsurf: `.windsurf/rules` -> `<toolkit-repo>/rules/`, `.windsurf/workflows` -> `<toolkit-repo>/workflows/`
   - Remove the retired legacy `.setup` link if present
   - **Windows**: use `New-Item -ItemType Junction` (not symlinks — avoids admin/Developer Mode)
   - **macOS / Linux**: use `ln -s`

3. **Scaffold missing workspace artifacts** (repo-local and committed):
   - `docs/llm/` with `README.md`, `toolkit-selection.txt`, `rules/README.md`, `workflows/README.md`
   - `scripts/sync-llm-configs.sh` and `scripts/sync-llm-configs.ps1`
   - `.cursorignore` and `.cursorindexingignore`

4. **Update `.gitignore`**: ignore only the linked or generated paths and local output: the per-skill links under each skill root, `.windsurf/rules/`, `.windsurf/workflows/`, `.cursor/workflows/`, `.cursor/agents/`, `.codex/agents/`, `docs/jira/`, `node_modules/` and `.DS_Store`. Keep `docs/llm/`, `scripts/sync-llm-configs.*`, `.cursorignore` and `.cursorindexingignore` committed.

5. **Read `AGENTS.md`** and adjust:
   - Remove any ticket-specific content (`<TICKET-ID>`, Active Ticket, Changes applied, ticket-specific `docs/jira/` paths)
   - Update the LLM Dev Tools section to list junctioned directories, committed LLM files, repo-local docs, and sync script references
   - Keep all project-specific architecture, domain, stack, and convention sections intact

6. **Check the knowledge base**: run `kb.py status` from the toolkit repo; if it is not set up, print the init command from the prerequisites and move on (do not fail the setup, do not start Docker)

7. **Run full LLM config validation**: junction health, toolkit parity (skills/rules/workflows/agents counts match source), no broken symlinks, .gitignore coverage, no CRLF, no ticket refs in AGENTS.md, all scaffolded files present

Use your organization’s reference consumer repo, when available, as the template for `AGENTS.md` and `.gitignore` LLM Dev Tools section structure.
