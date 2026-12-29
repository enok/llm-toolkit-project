# LLM Toolkit for Data Science Projects

A generic, IDE-agnostic toolkit for LLM-assisted development: **rules** (always-on or loaded on demand), step-by-step **workflows**, on-demand **skills**, reusable **tool subagents**, review **rubrics**, integration guides, captured **learnings**, and cross-platform setup/validation **scripts**. It works with Codex, Cursor, Claude Code, Windsurf, GitHub Copilot, Gemini CLI, OpenCode, Antigravity, and generic agents.

The toolkit is the single source of truth. Consumer projects link to it (symlinks or junctions) plus a few generated pointer files; they never copy canonical content. Keep generic guidance here and repository-specific details in the consumer's own `AGENTS.md` and `docs/llm/`. A small set of assets is scoped to this toolkit's own data-science/thesis context and is labelled as such.

**Start here**

| You want to | Go to |
| --- | --- |
| Use the toolkit in every LLM session on your machine | [Quick Start](#quick-start), then [`docs/global-install.md`](docs/global-install.md) |
| Add the toolkit to another repository | [Use in another repo](#use-in-another-repo) |
| Find the rule, workflow or skill for a task | [`INTENTS.md`](INTENTS.md), then the [catalogs](#catalogs) |
| See how a request is split across agents and models | [Orchestration architecture](#orchestration-architecture) |
| Change the toolkit and get it merged | [Validation](#validation) and [`AGENTS.md`](AGENTS.md) |

## What Is Included

| Area | Path | Purpose |
| --- | --- | --- |
| Rules | `rules/` | 23 short constraints (15 always-on, 8 loaded on demand): git, security gates, knowledge base first, request orchestration, model selection, human-reply gate, external-write authorization, CLI-over-MCP, cross-platform scripts, workflow authoring, workflow self-improvement |
| Workflows | `workflows/` | 72 sequenced procedures: review, knowledge-base sync, PR/ticket validation, releases, specialist validation/evolution pairs, docs and diagrams, study-to-publication and run retrospectives, infrastructure and log investigation, data-science and thesis work |
| Skills | `skills/` | 66 on-demand capabilities with progressive disclosure (`SKILL.md` + `references/`, `rules/`, `scripts/`, `agents/`) |
| Tool subagents | `tool-subagents/` | 15 shared subagent prompts (`.md`) rendered into `.cursor/agents`, `.claude/agents`, and `.codex/agents` (generated TOML), led by `agent-orchestrator` |
| Rubrics | `rubrics/` | Architecture severity calls and the technical-content scoring rubric |
| Integrations | `integrations/` | Jira, Confluence, AWS CLI, Slack CLI and monday.com setup guides |
| Clients | `clients/` | Provider overlay guidance and client sync commands |
| Learnings | `learnings/` | Closed to new files: lessons go into the skill, rule or workflow that owns them |
| Scripts | `scripts/` | Setup, link repair, sync, machine bootstrap, security gate, index validation, changed-code quality gate, LLM-surface scan, PDF export, plugin catalog and scan (`scripts/plugins.py`, guide `docs/plugins.md`) |
| Tests and CI | `tests/`, `.github/workflows/` | Unit tests for the validators and scripts, and GitHub Actions that run the full gate on every pull request and on `main` |
| Knowledge base | `kb/`, `scripts/kb.py` | Local vector index of this toolkit plus a pending inbox; agents search it first and write reusable knowledge back (`rules/knowledge-base.md`) |
| Docs | `docs/` | Guides indexed in [`docs/README.md`](docs/README.md): provider path map, user-level install, knowledge base, plugins, consumer setup prompt, Jira setup, the workflow catalog and diagrams |

## Architecture

Canonical content lives in one place; provider directories are thin compatibility surfaces:

```text
rules/             broad always-relevant guidance (always loaded)
workflows/         manually invoked procedures (<= 12,000 characters each)
skills/            on-demand capabilities
tool-subagents/    reusable subagent prompts (.md; Codex TOML generated, not committed)
rubrics/           review scoring and checklists
learnings/         closed to new files; lessons go into the owning asset

.agents/skills .claude/skills                                                 -> skills/
.agent/skills .gemini/skills .opencode/skills                                 -> skills/
.windsurf/rules                                                               -> rules/
.windsurf/workflows                                                            -> workflows/
.cursor/rules/*.mdc                                                           generated from rules/ (git-ignored per file)
.cursor/agents .claude/agents                                                -> tool-subagents/
.codex/agents                                                                 -> tool-subagents/.generated/codex/ (generated TOML)
```

`docs/tool-compatibility-paths.md` is the single path map. Repair links and refresh generated surfaces from the toolkit root with:

```bash
./scripts/sync-tool-configs.sh . --skip-agents-md --skip-github
```

```powershell
.\scripts\sync-tool-configs.ps1 . -SkipAgentsMd -SkipGithub
```

The same source reaches eight tools, per repo through links or thin exports and per machine through the user-level install:

![One source, many tools. The canonical source (rules, workflows, skills, learnings and tool subagents) feeds two sets of scripts. Per repo, setup-repo, ensure-symlinks and sync-tool-configs write links or thin exports. Per machine, install-global-surfaces links skills and agents and adds a managed block. A table lists what each of eight tools gets in the repo and in the home folder: Claude Code, Codex, Cursor, Windsurf, GitHub Copilot (one generated instructions file in the repo, nothing per machine), Gemini CLI, OpenCode and Antigravity.](docs/diagrams/fig3-one-source-many-tools.png)

### Orchestration architecture

![Agent-orchestrator flow, top to bottom: a user prompt passes the rules and router to a thin root orchestrator, which splits the work and gives each task a tier and model. The task result cache checks whether the same task was already done: a hit reuses the validated result, and a miss is dispatched to a light, standard or deep lane on haiku, sonnet or opus. A validator that is never the producer checks each return, and results that pass are stored in the cache. The root then reduces and judges, measures real token spend, records the ledger (TASKS_TABLE.md, CONTEXT_STATE.md), sends external writes through the write gate, and feeds the retrospective.](docs/diagrams/fig1-orchestrator-architecture.png)

A thin root routes each non-trivial request and gives every task a tier: light runs on haiku, standard on sonnet, deep on opus. The model selector checks each task's complexity before it picks a model, every agent file names its tier's model, and the default without a selector is Sonnet 5.6 (or another client's comparable model). No task may inherit the session model. Before dispatching a task, the root looks it up in the task result cache (`scripts/task_cache.py`). The cache key is a hash of the brief, the acceptance criteria and the bytes of every input, so a hit is never stale, and only results a validator passed are stored. A validator that is never the producer checks each return before the root accepts it. The root alone writes the ledger (`TASKS_TABLE.md` + `CONTEXT_STATE.md`), fills its Tokens column from the lanes' transcripts with `scripts/token_usage.py`, and performs external writes, which stay behind the write gate. The other figures and how to regenerate them are in [`docs/diagrams/README.md`](docs/diagrams/README.md).

### How agents use it

1. **Rules** travel with every request (`rules/request-orchestration.md` routes non-trivial work; `rules/security-check-required.md`, `rules/human-comment-reply-gate.md`, and `rules/external-write-authorization.md` gate side effects).
2. **`agent-orchestrator`** (`tool-subagents/agent-orchestrator.md`) splits multi-lane work into a wave-ordered task table, assigns each task a complexity tier and concrete model through `model-selector`, reuses validated results from the task result cache instead of redoing the work, runs every delegated task as a bounded produce-validate-refine loop (`workflows/task-quality-loop.md`, max 5 iterations), keeps a durable state ledger (`CONTEXT_STATE.md` + `TASKS_TABLE.md`), records the real token spend per task, and enforces a 30-minute SLA per task.
3. **Read-only specialists** (`pr-validator`, `java-change-validator`, `documentation-reviewer`, `aws-alarm-investigator`, `log-analyst`, `diagram-creation-specialist`, `prod-doc-promoter`, ...) and the judges (`task-quality-judge`, `verifier`) return evidence, findings, and draft replies; the root agent owns edits, commits, pushes, and human-facing replies.
4. Most specialists ship as a **skill** entrypoint plus a **validation** workflow and an **evolution** workflow; `workflows/specialist-agent-factory.md` creates new ones.

## Quick Start

### First time on a machine

```bash
./INFRA.sh              # plan only: git, node, python, jq, ripgrep, gh, aws, mvn, ast-grep, repomix, agent CLIs
./INFRA.sh --apply      # install the full profile
```

Windows PowerShell: `.\INFRA.ps1` plans, `.\INFRA.ps1 -Apply` installs. Both wrap `scripts/bootstrap-dev.sh|.ps1`, are idempotent, print installed/missing tools, and leave every authentication step (`gh auth login`, `aws configure sso`, Atlassian CLI) interactive. The Bash scripts need bash 4.4 or newer; macOS ships 3.2, so the bootstrap installs Homebrew's `bash` there.

### Use the toolkit in every session (user-level install)

To make this toolkit the default source of skills, subagents, rules, and workflows for every LLM tool on the machine, in every project, install it at the user level:

```bash
./scripts/install-global-surfaces.sh            # plan: shows what would be linked/written
./scripts/install-global-surfaces.sh --apply    # links ~/.claude, ~/.codex, ~/.cursor, ~/.codeium/windsurf, ~/.gemini, ... to this toolkit
```

```powershell
.\scripts\install-global-surfaces.ps1 -Apply
```

It links each tool's home-directory skill path to `skills/` (one link per skill for Claude Code, Codex, Cursor, Windsurf and Gemini CLI; one link to the whole folder for OpenCode and Antigravity) (and, for Claude Code and Cursor, the agent path to `tool-subagents/`; for Codex, `~/.codex/agents` to the generated `tool-subagents/.generated/codex/`), and writes a managed block into each tool's global instruction file (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/GEMINI.md`, Windsurf `global_rules.md`) that routes every non-trivial prompt through `rules/request-orchestration.md` and `tool-subagents/agent-orchestrator.md`. Re-run after `git pull`; see `docs/global-install.md` for the per-tool table, the Cursor manual step, and uninstall.

**Upgrade note (one-time step).** After updating the toolkit, run the sync or installer once so the Codex agents link is re-pointed to `tool-subagents/.generated/codex/`: an existing `.codex/agents` or `~/.codex/agents` link that still targets `tool-subagents/` shows no `.toml` (the committed copies are gone) until then. Project level: `./scripts/sync-tool-configs.sh . --skip-agents-md --skip-github` (in the toolkit) or `../llm-toolkit-project/scripts/setup-repo.sh .` / `ensure-symlinks.sh .` (in a consumer); Windows: `.\scripts\sync-tool-configs.ps1 . -SkipAgentsMd -SkipGithub` or `..\llm-toolkit-project\scripts\setup-repo.ps1 .`. User level: `./scripts/install-global-surfaces.sh --apply` or `.\scripts\install-global-surfaces.ps1 -Apply`. The scripts and `npm run subagents:check` print a WARNING while the old link is still in place.

### Knowledge base (optional, per machine)

A local vector knowledge base (Docker) indexes this toolkit so agents search it before reading source and save new knowledge to a pending inbox that the agent sync workflow promotes through a pull request. Setup, configuration, and security: `docs/knowledge-base.md`; commands: `skills/knowledge-base/SKILL.md`.

### Use in another repo

Clone this toolkit next to a consumer project, then run the setup script from the consumer repo:

```bash
../llm-toolkit-project/scripts/setup-repo.sh .
```

```powershell
..\llm-toolkit-project\scripts\setup-repo.ps1 .
```

The setup scripts create or repair toolkit links for every supported provider, scaffold `docs/llm/` (README, `toolkit-selection.txt`, rules and workflows folders), generate local `scripts/sync-llm-configs.*` wrappers, `.cursorignore`/`.cursorindexingignore`, a `CLAUDE.md` that imports `AGENTS.md`, Copilot instructions, and the managed `AGENTS.md` toolkit block, and update `.gitignore`. On Windows the PowerShell scripts create junctions, which need no admin rights or Developer Mode; only `setup-repo.cmd` requires an Administrator prompt (it uses `mklink /d`). If scripted setup is blocked, use `docs/repo-setup-prompt.md` as an LLM-guided repair prompt.

After setup, hand this prompt to the agent inside the consumer repo:

> I just ran `setup-repo` from our shared LLM toolkit. Walk me through the configuration steps in AGENTS.md, help me curate `docs/llm/toolkit-selection.txt`, and add repo-local context under `docs/llm/`.

### Selecting context

Consumer repos curate shared context in `docs/llm/toolkit-selection.txt`:

```text
rules/security-check-required.md
rules/request-orchestration.md
workflows/pre-pr-check.md
workflows/run-tests.md
```

Then refresh generated exports from the consumer repo with `scripts/sync-llm-configs.sh` (Bash) or `scripts\sync-llm-configs.ps1` (PowerShell). Refresh links after toolkit updates with `../llm-toolkit-project/scripts/ensure-symlinks.sh . --pull` (add `--force` to replace blocking local paths).

## Catalogs

Each catalog lives in exactly one file, so the lists cannot disagree. This README only points to them.

| Catalog | File | What it lists |
| --- | --- | --- |
| Rules | [`rules/README.md`](rules/README.md) | All 23 rules with their scope: 15 always-on, 8 loaded on demand, plus consumer templates in `rules/examples/` |
| Workflows | [`docs/catalog/workflows.md`](docs/catalog/workflows.md) | All 72 workflows by area, with a one-line "use when" for each |
| Skills | [`skills/README.md`](skills/README.md) | All 66 skills by area, with their purpose and authoring conventions |
| Tool subagents | [`tool-subagents/README.md`](tool-subagents/README.md) | All 15 subagents and the delegation contract |
| Intents | [`INTENTS.md`](INTENTS.md) | Plain-English asks mapped to the workflow, skill and rules that handle them |

The workflows most agents reach for first:

| Workflow | Use when |
| --- | --- |
| `workflows/task-quality-loop.md` | Every delegated task: produce, validate with a read-only validator, refine (max 5 iterations) |
| `workflows/pre-pr-check.md`, `workflows/changed-code-quality-gate.md`, `workflows/commit-and-push.md` | Validation gate, changed-code static analysis, semantic commit regrouping and safe push |
| `workflows/run-retrospective.md` | End-of-run retrospective: classify mistakes, record the run, promote recurring lessons |
| `workflows/knowledge-base-sync.md` | Scheduled sync: intake-gate new knowledge and promote it on one rolling pull request |
| `workflows/resource-value-check.md` | Mandatory gate before adding a skill, workflow, agent or rule |

## Tool Subagents

`tool-subagents/README.md` lists all 15 shared subagents and the delegation contract (objective, scope, constraints, allowed tools, write ownership, acceptance criteria, validator, loop budget, complexity tier). `agent-orchestrator` is the default coordinator; `model-selector` assigns tiers; `task-quality-judge` and `verifier` judge results; the read-only specialists cover PRs, Java, docs, wiki promotion, diagrams, alarms, logs, tests, releases, and workspace hygiene.

## Integrations

| Integration | File | Purpose |
| --- | --- | --- |
| **Jira** | `integrations/jira.md` | Ticket details, search, issue management (CLI + MCP); getting-started walkthrough in `docs/jira-setup.md` |
| **Confluence** | `integrations/confluence.md` | Documentation, wikis, architecture pages (CLI + MCP) |
| **AWS CLI** | `integrations/aws-cli.md` | Cloud infrastructure, deployment, logs |
| **Slack CLI** | `integrations/slack-cli.md` | Slack application development with pinned installation |
| **monday.com** | `integrations/monday-com.md` | Boards, items and updates (`mcli` CLI first, then MCP connector or API) |

## Validation

Before committing toolkit changes, run the gate (Bash / Git Bash):

```bash
./scripts/validate-toolkit-indexes.sh          # indexes, frontmatter, path references, workflow sizes, genericity
./scripts/security-check-toolkit.sh            # secrets, static analysis, LLM-surface scan, skill scanners, lint
./scripts/validate-skills-with-skillspector.sh --changed
npm run validate                               # node validators (skills index, rules redirects, sizes, subagents) + always-on size check + python tests
```

PowerShell:

```powershell
.\scripts\validate-toolkit-indexes.ps1
.\scripts\security-check-toolkit.ps1
.\scripts\validate-skills-with-skillspector.ps1
npm run validate
```

![Validation pipeline: before commit, three checks run on your machine: index validation, the security check, and npm run validate. After a push, CI runs on every pull request (the figure shows the two toolkit workflows; CodeQL and dependency review also run, see below). validate.yml installs pinned scanners, runs the index and security checks, scans every skill with SkillSpector in parallel, runs the value-check and duplicate-file gates and the node validators, and runs the unit tests once. changed-code-quality-gate.yml runs semgrep on the changed lines. When all required checks are green the pull request is ready for the owner's review; otherwise fix the root cause and push again.](docs/diagrams/fig4-validation-pipeline.png)

The gate checks skill frontmatter, referenced paths, the 12,000-character workflow limit, subagent `.md` renderability to the Codex TOML (`name`, `description`, `developer_instructions`), cloud-sync duplicates, project-specific leak patterns (`FORBIDDEN_PROJECT_PATTERNS`), prompt-injection patterns in LLM surfaces (`scripts/scan-llm-surface-security.py`), and runs every installed scanner (gitleaks, trufflehog, semgrep, shellcheck, PSScriptAnalyzer, yamllint, actionlint, zizmor, hadolint, pip-audit, osv-scanner, bandit, syft/grype/trivy (including trivy misconfiguration), ClamAV, SkillSpector); `docs/security-tooling-catalog.md` covers the optional and on-demand tools. Missing scanners are skipped with a reason; for local runs on a machine without scanners, `SECURITY_ALLOW_ALL_SKIPPED=1` accepts a run where every check skipped and `SECURITY_ALLOW_NO_SCANNER_SIGNAL=1` accepts a run where only the internal hygiene checks passed (never set either in CI). `SECURITY_REQUIRED_CHECKS` (comma-separated check names) turns named checks into must-pass: a skipped, failed or misspelled one fails the gate. In CI:

- `.github/workflows/validate.yml` runs on every pull request and every push to `main`; a new push to a pull request cancels that pull request's run still in progress.
- It installs every scanner (binaries pinned by SHA-256, semgrep by hash lock, Python tools by version) and sets `SECURITY_REQUIRED_CHECKS`, so no scanner can be silently skipped.
- It audits every tracked Python requirements file and CI tool lock with pip-audit (accepted advisories sit in an `audit-ignore.txt` beside the file, each with a reason and a review date), audits the workflows with zizmor, and scans the commits of the change (`SECURITY_GIT_BASE..HEAD`) for secrets with gitleaks and trufflehog; trufflehog also scans the full git history.
- It runs the Snyk Agent Scan on new or changed skills. The scan blocks once the `SNYK_TOKEN` repository secret exists; until then it only reports, with a warning, and SkillSpector still blocks.
- It scans every skill with SkillSpector in parallel. A skill whose files, scanner version and scan mode are unchanged reuses that day's passing report; the allowlist and severity gate are re-applied to it, and a skill that failed is always rescanned.
- It runs the resource value-check gate, the duplicate-file gate, the node validators and the always-on size check, then the unit tests once, one process per test module (`scripts/run-unit-tests-parallel.py`).
- It caches pip downloads (7 days), scanner archives (30 days, SHA-256 re-checked every run) and the trivy and grype databases (1 day).
- `.github/workflows/changed-code-quality-gate.yml` runs semgrep on the lines a pull request adds or changes.
- `.github/workflows/codeql.yml` runs CodeQL (`security-extended` queries) on the Python, JavaScript and workflow code of every pull request, every push to `main` and once a week.
- `.github/workflows/dependency-review.yml` fails a pull request that adds a dependency with a known moderate or worse vulnerability.
- `.github/workflows/kb-image.yml` runs when `kb/` changes: it builds the KB service image and checks that an unrelated non-root uid can write its home, model cache and `/state`.
- The GitHub settings that enforce these checks (security features, CodeQL, secret scanning, the `main` ruleset and its required checks) are not applied from Git; `docs/github-repository-settings.md` lists them and how to apply them to a fork or copy.

## Safety

- Do not commit secrets, credentials, private hostnames, ticket-specific content, real customer or organization names, or copied consumer payloads.
- Do not commit cloud-sync duplicates such as `file (1).md`.
- Keep generated consumer exports local unless they are intentionally part of this toolkit.
- Prefer links and generated compatibility surfaces over duplicated tool-specific copies.
- Read-only specialists never edit or post; human-facing replies and external writes need explicit approval (`rules/human-comment-reply-gate.md`, `rules/external-write-authorization.md`).

## Useful Entry Points

- `AGENTS.md` - agent guidance, core principles, and the always-loaded routing index
- `INTENTS.md` - phrase-to-capability map
- `docs/catalog/workflows.md`, `skills/README.md`, `rules/README.md`, `tool-subagents/README.md` - catalogs
- `docs/README.md` - index of the guides in `docs/`
- `docs/diagrams/README.md` - the architecture figures, their alt text and how to re-render them
- `learnings/INDEX.md` - leftover learning items awaiting migration (normally none)
- `docs/knowledge-base.md` - local vector knowledge base: setup, CLI, scheduled sync
- `docs/plugins.md` - plugin catalog, security scan, recommend, and decision register (`scripts/plugins.py`)
- `docs/tool-compatibility-paths.md` - provider path map
- `docs/repo-setup-prompt.md` - LLM-guided consumer setup
