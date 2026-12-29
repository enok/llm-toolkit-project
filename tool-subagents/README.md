# Tool Subagents

This directory is the canonical source for shared subagent prompts rendered into provider compatibility surfaces such as `.cursor/agents/`, `.claude/agents/`, and optional `.codex/agents/`. Codex primarily uses `AGENTS.md` plus direct file paths; `.codex/agents/` is optional when the local setup supports it.

Every agent is one source file, `<name>.md` (YAML frontmatter: `name`, `description`, `model`, and a `readonly` / `is_background` contract, plus the prompt body). The Codex TOML (`name`, `description`, `developer_instructions`, plus `readonly` only when the `.md` declares `codex_readonly`) is generated from that `.md` by `npm run subagents:render` into `tool-subagents/.generated/codex/` (gitignored, never committed). `.codex/agents` links there; the setup, sync, ensure-symlinks, and global-install scripts render it before linking and re-point a legacy `.codex/agents` link that still targets `tool-subagents/`. `npm run subagents:check` renders every agent in a temp dir, fails when an `.md` cannot be rendered or lacks a required TOML field, and warns while a stale `.codex/agents` link is present.

**One-time step after updating the toolkit:** run the sync or installer once so the Codex agents link is re-pointed to `tool-subagents/.generated/codex/` (see the upgrade note in `README.md` for the exact commands).

`agent-orchestrator` is the default coordinator for non-trivial requests. It classifies the request, chooses specialists, splits safe parallel work, scores each delegated task's complexity tier (`light`/`standard`/`deep`), runs every delegated task as a bounded produce->validate->refine quality loop (max 5 iterations, see `workflows/task-quality-loop.md`), presents the fanout as the wave-ordered tasks table defined in `agent-orchestrator.md` "Tasks table contract" (14 columns including assets, tokens, SLA, and remaining SLA; reprinted in full after every task completion; ledger checkpointed for resume), and reduces child findings. In normal mode the root then edits, validates, commits, or answers. Explicit LOA (long-running autonomous orchestration) mode changes this only when requested: the parent reconciles final results while the coordinator dispatches separately owned authorized async execution, maintains an excluded state checkpoint, and reports auditable SLA/milestones.

## Catalog

| Agent | Role |
| --- | --- |
| `agent-orchestrator` | Automatic request router and map-reduce coordinator with per-task complexity tiering, bounded quality loops, and explicit LOA mode for authorized async execution, state checkpoints, and SLA rollups |
| `model-selector` | Read-only per-task model selection and overspend auditor: assigns tier, model, effort, and token band at split time and flags tasks that ran above their cheapest capable tier |
| `task-quality-judge` | Per-task quality-loop validator: judges one delegated task's output against its acceptance criteria and returns a pass/fail verdict with a targeted defect list |
| `test-runner` | Test selection and failure triage |
| `java-change-validator` | Read-only Java change validation across code, tests, wiring, docs, build evidence, and reviewer drafts |
| `pr-validator` | Read-only live-head PR/ticket readiness, comments, CI, docs, and approve/block validation |
| `log-analyst` | Read-only operational log evidence reduction |
| `aws-alarm-investigator` | Read-only AWS CloudWatch alarm root-cause investigator with confidence-rated hypotheses and reviewable possible fixes |
| `diagram-creation-specialist` | Read-only source-grounded diagram planning, notation, export, and image-quality validation |
| `documentation-sync` | Docs and changelog drift |
| `documentation-reviewer` | Read-only review for documentation created or changed by agents, chats, automations, scripts, or humans |
| `prod-doc-promoter` | Read-only production documentation promotion planning for deployed-ticket wiki cleanup and canonical doc updates |
| `release-coordinator` | Release order, verification, and rollback |
| `workspace-hygiene-auditor` | Read-only auditor that classifies every item of an AI-assistant workspace inventory into a cleanup plan and flags stale-state, coverage-gap, and run-duration risks |
| `verifier` | Final skeptical completion check and in-loop quality-loop validator |

## Delegation contract

- Parent agents pass objective, scope, constraints, relevant paths, allowed tools, write ownership, expected output, acceptance criteria, a validator assignment, a loop budget (max 5; 1 for deterministic `light` tasks), and a complexity tier (`light`/`standard`/`deep`, see `tool-subagents/agent-orchestrator.md` and `workflows/task-quality-loop.md`).
- Child agents return evidence, touched paths, findings, risks, validation commands, and recommended next steps; a delegated task is done only when its assigned validator returns `pass`.
- In normal mode, root agents own final communication, edits, validation,
  commits, pushes, and PR actions. Explicit LOA mode instead keeps the parent as
  reconciliation/final checker while separately owned async agents perform
  user-authorized execution and LOA alone checkpoints a state file (for example
  `LLM-STATE.md` at the consumer repo root).
- A task's complexity tier is applied through the platform's per-task mechanism (model/effort parameter, IDE picker, per-agent override), and doing so is mandatory whenever such a mechanism exists: every dispatch sets the model explicitly from the client model map in `tool-subagents/agent-orchestrator.md` (Claude Code Agent tool: `light` -> `haiku`, `standard` -> `sonnet`, `deep` -> `opus`). `model-selector` checks the task's complexity first; without it the default is the map's `standard` model (Sonnet 5.6 on Claude Code). Omitting an available parameter so the child inherits the session default is a routing defect. Only when the platform has no mechanism does the task run at platform default, and that fact is stated, not silently assumed.
- `readonly` in agent frontmatter is an advisory contract, not platform-enforced
  everywhere. A mode-capable coordinator may declare writable authority, but
  its prompt must restrict writes and external effects to explicit LOA mode;
  ordinary specialists and normal coordinator mode remain read-only.
- Human-facing output produced by a subagent (PR comments, review replies, wiki
  comments, chat messages) stays a draft until the user approves it, per
  `rules/human-comment-reply-gate.md`.
- Canonical `tool-subagents/*.md` frontmatter always carries a portable
  `model:` value (`haiku`/`sonnet`/`opus`, never `inherit` and never a
  provider-specific ID) and the matching `tier:` (`light`/`standard`/`deep`),
  a cost hint independent of the complexity tier a parent
  agent assigns at dispatch time. `scripts/create-specialist-agent.js
  --apply-subagents` renders that hint per provider instead of copying it
  verbatim: `tier: light` becomes `model: haiku` in `.claude/agents` renders,
  `model: claude-haiku-5-5` in `.cursor/agents` renders and
  `model = "gpt-6-luna"` in the Codex TOML. An agent with no tier gets the
  `standard` model, never the session's. The toolkit-only `readonly`/`tier` keys
  are dropped.

Regenerate compatibility surfaces with:

```bash
./scripts/sync-tool-configs.sh . --skip-agents-md --skip-github
```

In PowerShell:

```powershell
./scripts/sync-tool-configs.ps1 . -SkipAgentsMd -SkipGithub
```
