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
- For multi-lane work, print the assets manifest and the 14-column task
  table (`Wave`, `Task`, `Assets`, `Complexity`, `Model/Effort`, `Status`, `Validation`,
  `Evidence`, `PR/CI links`, `Used vector DB`, `Tokens`, `% Complete`,
  `SLA`, `Remaining SLA`, plus three footer rows) before any task runs, and
  reprint the FULL table after every task completion, per the "Tasks table
  contract" section of
  `{{TOOLKIT_ROOT}}/tool-subagents/agent-orchestrator.md`.
- Give every task a complexity tier AND an explicit model; a task never
  inherits the parent session's model. `model-selector` checks the task's
  complexity first, every time, then picks: `light` -> the cheapest capable
  model, `standard` -> the mid-tier model, `deep` -> the strongest model
  available (e.g. Claude Code: haiku / sonnet / opus). No selector
  installed: use Sonnet 5.6, or the comparable model of another client. If
  that is not enough, load `model-selector` from the toolkit and let it pick.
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
`python3 {{TOOLKIT_ROOT}}/scripts/kb.py search "<topic>"`; record reusable
knowledge with `python3 {{TOOLKIT_ROOT}}/scripts/kb.py add`. If the knowledge
base is unreachable, fall back to the owning assets' `## Known pitfalls` and say so.

## Every session saves and loads what it learned

After each validated task and before the final reply, without being asked
(`{{TOOLKIT_ROOT}}/rules/error-driven-learning.md`):

- Save all new reusable knowledge in the knowledge base and in the toolkit
  skill, rule, workflow, agent or script that owns it, on a branch with a pull
  request (`{{TOOLKIT_ROOT}}/workflows/capture-learning.md`). Never add a file
  to `learnings/`. Merging needs the owner's explicit yes.
- Before opening any new pull request to the toolkit, whatever its topic,
  check its `learnings/` folder (base branch, your branch, uncommitted files).
  Process everything pending into the owning assets in that same pull request,
  delete the processed files and their `INDEX.md` lines, and load the result.
  Only `README.md` and an empty `INDEX.md` may remain, except another
  session's uncommitted file: process its content and report its path.
- Load it at once: re-read the changed asset and use it in this session.
- After every toolkit merge, whatever its topic, and its final validations,
  update every LLM client on Windows, Linux and macOS: run the update yourself
  first and verify it; for each machine or client you cannot reach, say so and
  give the owner the commands to run there
  (`{{TOOLKIT_ROOT}}/docs/global-install.md`, "After every toolkit merge").
- Project or company facts go to that project's own store, never to the
  toolkit. Never save secrets.
- Report what was saved and where, and what could not be reached. Nothing
  new: say so.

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
