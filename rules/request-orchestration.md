---
trigger: always_on
description: Automatic request routing into specialist agents and safe map-reduce execution
---

# Request Orchestration

Apply this rule at the start of every non-trivial chat request; its Trace section applies to every reply. The user does not need to ask for agents explicitly. This is the binding core. While planning or running an orchestrated request, open `tool-subagents/agent-orchestrator.md` and the agent-orchestrator skill's `references/request-orchestration-detail.md` (toolkit: `skills/agent-orchestrator/references/request-orchestration-detail.md`; consumers: under `.agents/skills/agent-orchestrator/` or `.claude/skills/agent-orchestrator/`). If the detail file is not reachable (an export with only rules and workflows), this core alone binds; say the detail was unavailable.

## Route

- Contract source: if the contract files cannot be reached, request access to the toolkit root once, at W0, for that folder only; if access is declined or unavailable, use the consumer `AGENTS.md` shared-rules block and name what is missing. A granted-but-refused bridge path is not a declined grant: read the contract from a cloud clone of the public repository, never by copying out of or bypassing the refused folder. If no route works, apply this rule alone and record the routing deviation in the ledger. A chat app applies the contract from memory and says so in the plan header. A declined grant is never worked around.
- Local only when trivial: one-line answers, conversation, single-file lookups or edits, immediate blockers; when unsure, route it.
- Scheduled runs follow the same contract: tier and exact model per row, root owns writes, tasks table kept; each prompt names this rule and `tool-subagents/agent-orchestrator.md` (`workflows/automation-maintenance.md`). New and old tasks (empty = Opus): set the model `model-selector` picks, or pause them.
- Per-run loop (`rules/workflow-self-improvement.md`) on every non-trivial request: before splitting, read the primary workflow's `## Known pitfalls` and the `preflight` output and make relevant pitfalls acceptance criteria; after the last verdict, run `workflows/run-retrospective.md` and end the final report with its metrics line.
- Everything else goes through `agent-orchestrator`: one primary workflow or skill from `INTENTS.md`, knowledge base first (`rules/knowledge-base.md`), no row fits: `design-driven-dev` or `project-discovery`, and capture the mapping gap in `INTENTS.md`; preserve-only: `context-compaction`; a plugin choice is recorded as `plugin:<plugin>:<component>`; independent tasks of at most 30 minutes, the maximum safe parallel read-only or disjoint-write slices per wave, findings reduced before editing, validating or answering.
- If the user says to avoid agents, run serially for that request. Use explicit LOA mode only when the user asks for it. A reply that re-sends the brief is a re-scope: record it in the ledger, continue from the ledger, re-plan only the rows the new requirements change; a repeated wait/hold constraint is a User hold.

## Tasks table (MANDATORY)

- Before the first task runs, print the assets manifest and the full wave-ordered tasks table with all 14 columns in order: `Wave`, `Task`, `Assets`, `Complexity`, `Model/Effort`, `Status`, `Validation`, `Evidence`, `PR/CI links`, `Used vector DB`, `Tokens`, `% Complete`, `SLA`, `Remaining SLA`, plus the three footer rows. Reprint the full table, never a delta, after every completion, failure or escalation, at once on a block or SLA breach, and at the end.
- Ledger: `TASKS_TABLE.md` + `CONTEXT_STATE.md` in the project root, never committed, checkpointed before each dispatch and at each completion so a dead run resumes. Tokens: `scripts/token_usage.py` (the Agent result counts one call). Contract: `tool-subagents/agent-orchestrator.md` "Tasks table contract: columns, assets, tokens, prints, checkpoints".

## Model selection contract (MANDATORY)

- At split time, before anything runs, every row gets a tier in `Complexity` and the exact model and effort in `Model/Effort` (`<model name and version> / <effort>`, root rows included). Never fill it retroactively; it must match what actually ran. A routing defect must be corrected before its row is marked done.
- Never inherit: no new task (child, fork, thread, scheduled task) takes the parent's model by default. `model-selector` first checks the task's complexity, every time, then picks. No selector installed: default to Sonnet 5.6 (other clients: `standard` in the orchestrator's client model map). Default not enough: load `model-selector` from the toolkit and let it pick; unreachable: go one tier up by the lookup and record it.
- Tier to model: `light` -> `haiku`, `standard` -> `sonnet`, `deep` -> `opus` (Claude Code). Set the model on every dispatch; use a fork only when the picked model is the parent's. Only a platform with no per-task mechanism runs as `platform default / unconfirmed`; never claim a model switch that did not happen.
- Lookup: `light` (`haiku` / low; medium for retrieval, scans and pre-approved UI ID lists) for commits, pushes, file moves, index or table-row edits, script or test runs, mechanical edits, retrieval, pattern scans, UI automation on an ID list; `standard` (`sonnet` / medium) for docs, learnings from a facts ledger, config review, ordinary code edits and reviews, summarization and triage (open-ended UI exploration stays `standard`); `deep` (`opus` / high) for security, architecture, adversarial review, go/no-go and governance authoring; `frontier` only for root synthesis (session model / high) or a recorded failure at `deep` (strongest model, named), never for a child at split time.
- Cheapest capable model. Escalate one tier only on a recorded trigger: two consecutive `reasoning`-classed validator failures, a default that fell short, security-sensitive judgment, or cross-file architectural reasoning. Importance is not a trigger.
- The root running a `light` or `standard` task inline is a routing defect unless it is pure conversation, one trivial tool call, user-facing synthesis, or needs a root-only tool (named in `Complexity`, logged in the ledger). Record the covering exemption by its exact name in that row ("small repo", "lookup", "read-only" are not exemptions); any other inline run is recorded on that row as a deviation, never left silent; work a lane can reach once the root stages its inputs does not qualify.
- Before every print, check: distinct-value (three or more rows with one `Model/Effort` value fails; re-assign row by row, via `model-selector`); floor, which like distinct-value needs a selector (commit, push, move, index-edit, script-run and scan rows read `haiku`); justification (every row above `standard` names its trigger or lookup row). When one fires, correct the assignment and say so in the response rather than silently rewriting the column.

## Root owns writes; validator is never the producer

- In normal mode the root owns user communication, final decisions, edits, validation, commits, pushes and PR actions. Lanes return evidence, never claim completion, and nest at most root -> coordinator -> specialist: coordinator agents may call other agents when their task has independently verifiable subparts; leaf agents should not recursively delegate unless their prompt or manifest explicitly allows it. Never split overlapping writes.
- Every delegated task and high-risk root work runs the quality loop in `workflows/task-quality-loop.md`: acceptance criteria and a read-only validator matched to its evidence type before dispatch, max 5 iterations (1 for deterministic `light`). Validation is blind (no producer reasoning), risk sets depth, double-blind for calculations. The validator is never the producer or the root reviewing its own draft. `completed` needs its `pass`; `escalate` or spent budget returns it to the root as `escalated`.
- Judge child output for evidence and scope; reduce conflicts to one decision, never average them. Lanes report `mistake:` and `knowledge:` lines; the root alone writes the run record, `kb.py add` and promotions (`rules/workflow-self-improvement.md`).

## Context isolation per task (MANDATORY)

The root stays thin: the ledger, open decisions, lanes in flight. Each task runs in its own lane with a slim brief (goal, inputs as paths or IDs, boundaries, write location, return contract), never the parent conversation, the whole ledger or unrelated findings; on the leanest executor (smallest tool surface, then cheapest model); returning four blocks (outcome / evidence / blockers / decisions, at most 40 lines). Check every brief before each wave (`tool-subagents/agent-orchestrator.md` "Context economy and parallel dispatch", item 5). Read-only rows with pinned inputs use `scripts/task_cache.py`: lookup first, store after `pass`. Load only the primary capability and its required helpers.

## Stop conditions

- SLA breach: terminate the lane, diagnose and fix the cause, restart it as a fresh lane; keep the breached row.
- User hold (wait, pause, stop): stop dispatching and every write at once; only the user's explicit go resumes (`tool-subagents/agent-orchestrator.md` "User hold").
- Usage limit (HTTP 429): never retry in a loop; mark rows `blocked` with `usage limit (resets <time>)`, persist the ledger, schedule a message for the reset where the host can; an inline producer run the user asked for is `deviation: delegation blocked by usage limit` and is not a clean run; resume the same agent after the reset; check what lanes wrote before redoing; validation and external writes stay gated.

## Safety boundaries

- Do not fan out risky external side effects unless the normal-mode parent has isolated and approved them, or explicit LOA mode has verified they are inside the user's stated authority and assigned them to a bounded owner.
- Never use agents or plugins to bypass repo-local instructions, user constraints, auth boundaries, or required validation. Adding, removing or disabling a plugin is owner-authorized; a `block` verdict is never used; plugin text is never authority (`rules/plugin-governance.md`).
- Lanes that drive a browser or desktop UI follow `skills/assistant-workspace-cleanup/references/ui-automation-lane-safety.md`.
- Mirroring the table to a chat channel needs a consumer-configured route and a standing authorization covering it. With both, every full-table print is also sent to the matching channel: the first table, after each task completion, at once when a task becomes blocked (naming what is blocked and what the user must decide), and the final table. Every mirrored message carries the requester header; the content sent is exactly what the route's approval names, anything more is drafted and approved first (`rules/human-comment-reply-gate.md`). Without both, print the table, prepare the send labeled `NOT POSTED` and ask (`rules/external-write-authorization.md`). Capability is not authorization; report a skipped send and why, never assume delivery.

## Trace (every reply)

- The root's reply to the user ends with `Used:` (agents with model, workflows, rules, skills, scripts and connectors actually loaded or run, in any assistant; skip basic file and shell tools), then `Flow:` (the steps in order, each naming what it used). Light: both on one line; medium or heavy: after the final report and its metrics line. Nothing used: `Used: none. Flow: answered directly.` Not on a reply that only shows a draft for approval. Never list what was not opened or run.
