# Architecture diagrams

Diagrams of the agent orchestrator and of the toolkit around it. Each figure is committed as a vector `.svg` and a high-resolution `.png`. The `.svg` is the source: plain markup written by hand on a fixed grid, so it diffs like text. The `.png` is rendered from it; edit the `.svg` and re-render, never the `.png`.

The figures are laid out by hand because automatic layout crossed lines, ran labels over edges and made the text too small at README width. The rules they follow are in `skills/diagram-authoring/references/publication-diagram-style.md` (section 10).

Sizes: Fig 1 full, Fig 2, Fig 3 and Fig 4 are sized for README width (about 880 px or more), where their smallest text is 14.7 px. In a 700 px article column their detail lines fall to about 12 px, so show them at full width there or use the summary figure, whose text stays at 14 px or more at 700 px.

| Figure | Files | What it shows | Used in |
| --- | --- | --- | --- |
| Fig 1, full | `fig1-orchestrator-architecture.{svg,png}` | The whole orchestrator: rules and router, thin root, task result cache, three pinned model tiers, validator, token accounting, ledger, write gate, retrospective | Root `README.md` (Orchestration architecture), long-form articles |
| Fig 1, summary | `fig1-orchestrator-hero.{svg,png}` | Nine-card summary of Fig 1 at 1200x630, the usual link-preview size (leaves out the cache and token accounting) | Social and preview images |
| Fig 2 | `fig2-daily-job-scan.{svg,png}` | A scheduled job-search scan: lanes search and check, the root writes the tracker, rows are submitted only after the owner approves them | Long-form articles |
| Fig 3 | `fig3-one-source-many-tools.{svg,png}` | One canonical source linked or exported to the paths of eight tools, per repo and per machine | Root `README.md` (Architecture), long-form articles |
| Fig 4 | `fig4-validation-pipeline.{svg,png}` | The validation gate: local checks before commit, then `validate.yml` and the changed-code quality gate on every pull request | Root `README.md` (Validation) |

## Fig 1, full

Alt text: Agent-orchestrator flow, top to bottom: a user prompt passes the rules and router to a thin root orchestrator, which splits the work and gives each task a tier and model. The task result cache checks whether the same task was already done: a hit reuses the validated result, and a miss is dispatched to a light, standard or deep lane on haiku, sonnet or opus. A validator that is never the producer checks each return, and results that pass are stored in the cache. The root then reduces and judges, measures real token spend, records the ledger (TASKS_TABLE.md, CONTEXT_STATE.md), sends external writes through the write gate, and feeds the retrospective.

Caption: Figure 1. The orchestrator: one thin root routes and tiers tasks, the task result cache answers work already done and validated, lanes on pinned models do the rest, a validator checks every return, and the root records token spend and owns every write. Green = root, light orange = rules and the retrospective, orange = lanes and validator, blue = cache and ledger, white dashed = write gate; blue dashed lines = cache hit and store.

## Fig 1, summary

Alt text: Orchestrator summary in three rows. Top: the prompt and rules (AGENTS.md rules, INTENTS.md router) lead to the root orchestrator, which splits the work, tiers each task, and reads and updates the ledger (TASKS_TABLE.md, CONTEXT_STATE.md). Middle: three lanes, light on haiku, standard on sonnet and deep on opus. Bottom: a validator that is never the producer checks the lanes in at most 5 rounds, the root reduces and judges the results and owns every write, and external writes pass the write gate only on your exact instruction.

Caption: Figure 1 (summary). Prompt and rules, root orchestrator, three model tiers, validator, root reduce and the write gate; the ledger sits beside the root. Light orange = rules, green = root, orange = lanes and validator, blue = ledger, white dashed = write gate; the dashed line = the root reads and updates the ledger.

## Fig 2, daily job scan

Alt text: Daily job scan, top to bottom: a scheduled trigger starts the root, which prints the tasks table and runs tracker_ops known and approvals. Three read-only lanes run in parallel: L1 inbox and L2 board search on sonnet, L3 board status on haiku. The root re-checks the kept postings and judges every lane. Then tracker_ops append sends kept postings to For Approval and excludes the rest, tracker_ops move records Interviewing or Closed from lane evidence, and tracker_ops gaps optionally collects repeated skill gaps. Beside the lanes, the root reads the rows the owner marked in an earlier run: approved rows are submitted and moved to Applied, rejected rows go to Excluded, and the others stay. Every run ends with a digest to the owner.

Caption: Figure 2. The daily job scan: lanes search and check, the root writes the tracker, and a row is submitted only on the next run after the owner marks it approved. White = trigger, green = root, orange = lanes, blue = tracker_ops calls, white dashed = digest.

## Fig 3, one source, many tools

Alt text: One source, many tools. The canonical source (rules, workflows, skills, learnings and tool subagents) feeds two sets of scripts. Per repo, setup-repo, ensure-symlinks and sync-tool-configs write links or thin exports. Per machine, install-global-surfaces links skills and agents and adds a managed block. A table lists what each of eight tools gets in the repo and in the home folder: Claude Code, Codex, Cursor, Windsurf, GitHub Copilot (one generated instructions file in the repo, nothing per machine), Gemini CLI, OpenCode and Antigravity.

Caption: Figure 3. One source, many tools: the canonical source (blue) is linked or exported by per-repo and per-machine scripts (orange) onto each tool's own paths (dashed table). Solid arrows = per repo, dashed arrows = per machine. The per-machine install covers only skills, agents and a managed block in each tool's instruction file. The paths follow `docs/tool-compatibility-paths.md`: Codex, Cursor and Windsurf share the `.agents/skills` root, Cursor rules are generated `.mdc` files, and Copilot gets one generated instructions file.

## Fig 4, validation pipeline

Alt text: Validation pipeline: before commit, three checks run on your machine: index validation, the security check, and npm run validate. After a push, two CI workflows run on every pull request. validate.yml installs pinned scanners, runs the index and security checks, scans every skill with SkillSpector in parallel, runs the value-check and duplicate-file gates and the node validators, and runs the unit tests once. changed-code-quality-gate.yml runs semgrep on the changed lines. When all required checks are green the pull request is ready for the owner's review; otherwise fix the root cause and push again.

Caption: Figure 4. The validation gate: three checks on your machine before commit, then two CI workflows on every pull request; a pull request is ready for the owner's review only when every required check is green. Light orange = local checks, orange = CI steps, green = ready, white dashed = retry; the numbers give the order of the steps.

## Regenerate

Edit the `.svg` in a text editor, then check it and render the `.png` with the `svg-figure.js` script in section 10 of `skills/diagram-authoring/references/publication-diagram-style.md`. It needs Node.js with Playwright and its Chromium. Save the script outside the repository and run, from this folder:

```bash
node /path/to/svg-figure.js <name>.svg <name>.png
```

- The script refuses markup that GitHub or an image viewer would not render (external fonts, images, scripts, `foreignObject`), measures every text against its card, and writes the PNG at twice the `viewBox` size only when all text fits. The committed PNGs were produced this way.
- The sources name Arial so they render correctly when opened directly. The PNG is rendered in Inter when it is installed (`fc-list | grep -i inter`), and in Arial otherwise; the script checks the text in both.
- Layout: a 1200-wide `viewBox`, cards on a column grid, titles 24 to 28 px bold and other text 20 to 24 px, the role palette of section 2 of the style reference, straight connectors with rounded corners, and no line crossing a card, a label or another line.
- After rendering, open the PNG and check it at README width (about 880 px): every label readable, nothing clipped, margins even. PNG anti-aliasing can differ between machines, so review a re-render by eye, not by hash.
- When a figure changes, update its alt text and caption here, and the same alt text where the figure is embedded.
