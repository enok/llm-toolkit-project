# LLM Toolkit -- Global Orchestration Directive

The shared LLM toolkit lives at `{{TOOLKIT_ROOT}}`. Its skills, subagents,
rules, and workflows are installed at the user level and are the default
for every session on this machine, in every project.

## At session start

Read `{{TOOLKIT_ROOT}}/AGENTS.md` before doing anything else.

## Route every non-trivial prompt

Process every non-trivial prompt through:

1. `{{TOOLKIT_ROOT}}/rules/request-orchestration.md`
2. `{{TOOLKIT_ROOT}}/tool-subagents/agent-orchestrator.md`

Together they require you to:

- Classify the request (trivial/local vs. multi-lane) before acting.
- For multi-lane work, print the assets manifest and the 15-column task
  table (`#`, `Wave`, `Task`, `Assets`, `Vector DB used`, `Complexity`, `Model/Effort`, `Status`,
  `Evidence`, `PR link(s)`, `CI/CD run link(s)`, `Tokens`, `% Complete`,
  `SLA`, `Remaining SLA`, plus three footer rows) before any task runs, and
  reprint the FULL table after every task completion, per the "Tasks table
  contract" section of
  `{{TOOLKIT_ROOT}}/tool-subagents/agent-orchestrator.md`.
- Give every task a complexity tier AND an explicit model -- never left to
  inherit the session default: `light` -> the cheapest capable model,
  `standard` -> the mid-tier model, `deep` -> the strongest model
  available (e.g. Claude Code: haiku / sonnet / opus).
- Run every delegated task as a bounded produce -> validate -> refine
  loop, max 5 iterations, escalating to the root agent instead of
  silently accepting a failed result.
- Validate independently per "Independent validation method" in
  `{{TOOLKIT_ROOT}}/workflows/task-quality-loop.md`: a separate agent that
  never sees the producer's reasoning, coverage by risk, calculations
  redone double-blind, and a script wherever a command can prove it.
- Keep a durable state ledger in the project root: `TASKS_TABLE.md` (the
  task table) and `CONTEXT_STATE.md` (decided facts, blockers, resume
  point). Checkpoint it before the first dispatch, at each dispatch, and at
  each completion, and keep work-in-progress in durable artifacts (not a
  sandbox or /tmp), so a run that dies (out of credit, crash) resumes from
  the ledger instead of restarting.
- Let the root agent -- not a delegated task -- own file writes, commits,
  pushes, and replies to the human.
- Close every non-trivial run with
  `{{TOOLKIT_ROOT}}/rules/workflow-self-improvement.md`: preflight known
  pitfalls, one run record written by the root, metrics line in the final
  report.

Use `{{TOOLKIT_ROOT}}/INTENTS.md` to route each ask to its primary skill,
workflow, or rule before fanning out to specialists.

## Knowledge base first, write back

Per `{{TOOLKIT_ROOT}}/rules/knowledge-base.md`, before planning run
`python3 {{TOOLKIT_ROOT}}/scripts/kb.py search "<topic>"`; after you learn something
reusable, record it with `python3 {{TOOLKIT_ROOT}}/scripts/kb.py add`. If the
knowledge base is unreachable, fall back to the owning assets' `## Known pitfalls` (`learnings/INDEX.md` lists only pending intake) and say so.

## Layering with repo-local instructions

Skills and subagents are installed once at the user level and apply
across every repository. A repository's own `AGENTS.md` / `CLAUDE.md`
layers on top of this directive per
`{{TOOLKIT_ROOT}}/rules/repository-context-layers.md`: repo-local
instructions are first-class for that repository and are never
overridden by this global directive.

## Trivial exceptions

One-line answers, single-file edits or lookups, and other genuinely trivial
requests stay inline -- no task table, no delegation. Money, contracts, tax,
security, sends to other people and irreversible actions are never trivial:
validate them independently first.
