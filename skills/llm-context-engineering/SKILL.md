---
name: llm-context-engineering
description: Design lean, provider-agnostic LLM context surfaces. Use when editing AGENTS.md, rules, workflows, skills, memories, MCP/tool docs, or when reducing prompt bloat and moving knowledge to on-demand loading.
license: MIT
metadata:
  author: dev-tools
  version: "1.1.0"
---

# LLM Context Engineering

## Core model

Use progressive disclosure:

1. **Root instructions** — small, always-loaded operating rules and indexes.
2. **Rules** — short behavioral constraints that apply broadly.
3. **Workflows** — manually invoked step-by-step procedures.
4. **Skills** — automatically matched capabilities with optional references/templates/scripts.
5. **Known pitfalls** — trial-and-error lessons in the owning asset; `learnings/` holds only short-lived intake whose owner is not yet clear.

## Decisions

| Need | Prefer |
| --- | --- |
| Always applies to every task | Rule or short AGENTS entry |
| Specialized repeatable task | Skill |
| Human-triggered runbook | Workflow |
| One-off project detail | Consumer repo docs or `docs/llm/` |
| Failed attempts and happy path | `## Known pitfalls` of the owning asset (intake in `learnings/` until the owner is clear) |
| Provider-specific discovery | Thin compatibility pointer or symlink |

## Checklist

- Keep `AGENTS.md`, `README.md`, and `INTENTS.md` as indexes, not full manuals.
- Keep each catalog in exactly one file and point to it from the others; a list copied into a second file drifts.
- Point to a rule from a skill instead of copying the rule into `references/`; copies drift from the source.
- Put provider-specific content behind thin compatibility layers: `.cursor/`, `.windsurf/`, `.claude/`, `.codex/`.
- Use generic names and descriptions; avoid customer, branch, ticket, environment, or repo-specific names in shared toolkit files.
- Ensure skill folder name equals `SKILL.md` frontmatter `name`.
- Front-load trigger words in skill descriptions so tools can match them from metadata alone.
- Keep supporting references out of the always-loaded surface.
- If a skill includes scripts, make the primary executable path work on Windows, Linux, and macOS. Prefer portable Python/Node/compiled CLIs; keep OS-specific shell or PowerShell files as wrappers only.
- Include cross-platform usage examples in skill references when path syntax, quoting, or interpreter names differ.
- Give every skill reference over 100 lines a `## Contents` list at the top.
- Validate indexes after adding, renaming, or deleting rules/workflows/skills.
- Before restructuring a context surface, read `references/current-practices.md` (published guidance on context files, skills, evaluation and subagents, with sources).

## When not to use shared toolkit files

If guidance contains real internal hostnames, Jira ticket IDs, customer data, repo-specific commands, or product-specific business rules, place it in the consumer repository or in a learning with enough context to remain evidence rather than policy.

## Known pitfalls

- Keep the always-loaded skill surface to each skill's name and one-line description and load the full `SKILL.md` only when the skill is invoked; let each consumer list only the skills it needs in `docs/llm/toolkit-selection.txt` so unlisted skills are never surfaced. Do not embed skill content in rules files or inline all skills in `AGENTS.md`.
- Counts of skills, workflows, or learnings in README and catalog files drift from the directories they describe: recompute any count from disk before quoting it, and update the catalog count in the change that adds or removes an item. (sig: validation-gap/catalog-counts-drift-from-disk)

## Sources

- `references/current-practices.md` and the sources it cites
- <https://platform.openai.com/docs/guides/prompt-engineering>
- <https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/overview>
