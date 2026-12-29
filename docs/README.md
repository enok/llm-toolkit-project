# Docs

Guides for setting up and running the toolkit. Catalogs of rules, workflows, skills and subagents live beside the assets they list; this folder holds the guides that span them.

| Guide | Read it when |
| --- | --- |
| [`global-install.md`](global-install.md) | Making the toolkit the default for every LLM tool on a machine (user-level links and managed instruction blocks) |
| [`personal-instructions-template.md`](personal-instructions-template.md) | Writing the personal instructions of an assistant that reads no file on the machine (Claude app, claude.ai) |
| [`tool-compatibility-paths.md`](tool-compatibility-paths.md) | Finding which path each tool (Claude Code, Codex, Cursor, Windsurf, Copilot, Gemini CLI, OpenCode, Antigravity) reads, and how the toolkit links or exports into it |
| [`repo-setup-prompt.md`](repo-setup-prompt.md) | Setting up or repairing a consumer repository when the setup scripts cannot run |
| [`knowledge-base.md`](knowledge-base.md) | Running the local vector knowledge base: setup, CLI, per-project databases, backups and the scheduled sync |
| [`ci-pipeline-practices.md`](ci-pipeline-practices.md) | Adding a cache to a CI pipeline, changing branch protection, wiring a check to a GitHub Actions or GitLab CI event, or sorting the first run of the real scanners |
| [`security-tooling-catalog.md`](security-tooling-catalog.md) | Choosing a security scanner or review tool: what each one covers, its status here, and the rules for adopting one |
| [`github-repository-settings.md`](github-repository-settings.md) | Setting up GitHub for this repository or a copy of it: security features, Dependabot, CodeQL, secret scanning and the `main` ruleset with its required checks |
| [`meeting-attendance-and-roles.md`](meeting-attendance-and-roles.md) | Reporting who attended a meeting from a screenshot, or what each person does, from a chat workspace and the team's documents |
| [`plugins.md`](plugins.md) | Cataloguing, scanning and choosing plugins, skills and MCP servers (`scripts/plugins.py`) |
| [`jira-setup.md`](jira-setup.md) | Connecting the ticket workflows to Jira |
| [`catalog/workflows.md`](catalog/workflows.md) | Finding a workflow by area; the one catalog of all workflows |
| [`diagrams/README.md`](diagrams/README.md) | Viewing or re-rendering the architecture figures |
| [`llm/README.md`](llm/README.md) | This repository's own repo-local LLM configuration (`toolkit-selection.txt`, value-check register, resource metrics, tasks-table example) |

Elsewhere: [`INTENTS.md`](../INTENTS.md) maps plain-English asks to capabilities, [`rules/README.md`](../rules/README.md), [`skills/README.md`](../skills/README.md) and [`tool-subagents/README.md`](../tool-subagents/README.md) are the other catalogs, and [`integrations/README.md`](../integrations/README.md) indexes the Jira, Confluence, AWS CLI, Slack CLI and monday.com guides.
