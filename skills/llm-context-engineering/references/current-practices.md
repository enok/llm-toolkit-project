---
title: Current practices for context files, skills and subagents
tags: [context-engineering, agents-md, skills, subagents, evaluation]
---

# Current practices for context files, skills and subagents

What published guidance recommended as of December 2026, reduced to checks an author can apply. Each section names its sources. Re-check the sources before relying on a number: the guidance moves.

## Always-loaded context files (AGENTS.md, CLAUDE.md)

- Test each line: if knowing it would not change what the agent does, cut it or move it to an on-demand file.
- Keep what the agent cannot infer: non-obvious commands and the folder to run them in, generated paths and what to edit instead, dependency-direction rules, and the validation that defines "done".
- Leave out directory listings the agent can read, generic advice ("write clean code"), style rules a linter enforces, task-specific steps, and copies of other docs. Point to the doc instead, so two sources cannot disagree.
- Keep the file short. Published guidance puts the comfortable range under about 300 lines; frontier models reliably follow a bounded number of instructions, and the harness spends part of that budget.
- Hand-written files beat generated ones: generated context files were measured to lower task success and raise cost.
- Scale validation to the change: focused tests while iterating, broader checks before finishing, the full suite when shared code changes.
- In a monorepo, put a nested file next to the code it governs; the closest file wins, and an explicit user instruction wins over both.
- Remove instructions that went stale; treat repeated agent confusion as the signal to add one.

Sources: <https://aaif.io/blog/writing-an-effective-agents-md>, <https://www.philschmid.de/writing-good-agents>

## Skills

- Only `name` and `description` load at startup; the body loads when the skill triggers, and other files only when read. Script source costs nothing until run, and then only its output counts.
- `name`: up to 64 characters, lowercase letters, digits and hyphens, matching the folder name; avoid vague names such as `helper` or `utils`.
- `description`: up to 1,024 characters, third person, saying both what the skill does and when to use it, with the trigger words a request would contain.
- Keep the `SKILL.md` body under about 500 lines (or about 5,000 tokens); move depth into `references/`.
- Keep references one level deep from `SKILL.md`, and list every bundled file in `SKILL.md`, or the agent will not know it exists.
- Give every reference over 100 lines a contents list at the top, so a partial read still shows the whole scope (`scripts/validate-toolkit-indexes.sh` enforces this here).
- Match specificity to fragility: prose for judgment calls, exact scripts with fixed flags for operations that must not vary.
- Prefer a script for deterministic work. Scripts are non-interactive, take input from flags, environment or stdin, print results to stdout and diagnostics to stderr, and handle their own errors.
- Keep a gotchas (known pitfalls) section: it is the highest-value content in most skills.
- Use plan-validate-execute with an intermediate plan file for batch or destructive operations.

Sources: <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices>, <https://agentskills.io/specification>

## Evaluating a skill

- Write at least three evaluation cases before writing extensive documentation, and measure a baseline without the skill (this toolkit's `workflows/resource-value-check.md` is that race).
- Tune the description with about 20 queries, half that should trigger the skill and half that should not, run several times each, with a held-out split.
- Test with each model tier that will use the skill; smaller models need more explicit steps.
- Iterate with two instances: one edits the skill, a fresh one uses it on real tasks; watch what it reads, skips or misreads.

Sources: <https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices>, <https://agentskills.io/specification>

## Subagents and multi-agent work

- Start with one agent and add subagents when evidence supports them. Multi-agent runs typically spend several times the tokens of a single agent on the same task.
- Three cases pay off: context isolation (a subtask that would flood the main context with material it does not need), truly parallel independent work, and specialization that sharpens tool choice.
- Split by context boundary, not by job title. A planner-implementer-tester-reviewer chain over one feature loses detail at every handoff.
- Good splits: independent research paths, components with clean interfaces, black-box verification. Bad splits: sequential phases of one change, tightly coupled parts, shared mutable state.
- A verifier gets the artifact, concrete success criteria and the tools to re-check; require it to run the real checks, including negative cases, so it cannot declare an early victory.
- With many tools, try tool search before adding agents.

How this toolkit applies it: `rules/request-orchestration.md` and `tool-subagents/agent-orchestrator.md` own the routing, model-tier and validation contract; change behavior there, not here.

Open question (2026-12, undecided): this toolkit fans out independent lanes in parallel by default (`AGENTS.md` principle 6), while the guidance above says to start with one agent and add subagents when evidence supports them. The two have not been reconciled. Until the owner decides, keep the toolkit's default and record per run what the fan-out cost in tokens (`scripts/token_usage.py`), so the decision can rest on measured runs.

Source: <https://claude.com/blog/building-multi-agent-systems-when-and-how-to-use-them>
