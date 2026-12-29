# Learnings

**Closed to new files.** Every session writes what it learned into the knowledge base and into the skill, rule, workflow, agent or script that owns it (`workflows/capture-learning.md`, `rules/error-driven-learning.md`), where it is loaded and used. This directory normally holds only this README and [`INDEX.md`](./INDEX.md).

An item that still turns up here (for example from an older branch) is migrated into its owner and deleted, together with its `INDEX.md` line, by the next pull request to the toolkit, whatever its topic (`workflows/pre-pr-check.md` step 3). CI fails while an item is pending. Nothing may reference a learning file that does not exist. The format below is kept so the validators can check such leftovers.

## Intake file format

Each intake item is a standalone markdown file with YAML frontmatter:

```markdown
---
title: Short descriptive title
category: environment | build | api | architecture | testing | toolchain | deployment | security | data-pipeline | monitoring
created: YYYY-MM-DD
tags: [searchable, terms, for, this, learning]
---

# Problem
What was being attempted and what went wrong.

# Failed Approaches
What was tried and why it didn't work.

# Solution
The correct approach — the happy path.

# Why
Root cause explanation.
```

## Naming

Use lowercase kebab-case that summarizes the topic, for example `example-tool-flag-order` (a made-up name) as `learnings/<kebab-topic>.md`.

## Rules

- **One problem per file.** Keep each item focused.
- **Include failed approaches.** This prevents LLMs from repeating the same dead ends.
- **Explain the root cause.** Solutions without context break when conditions change.
- **Keep it concise.** Target 20–60 lines per file.
- **No ticket IDs, customer names, hostnames or credentials.**
- **Short-lived.** Migrate and delete; git history keeps the record.
