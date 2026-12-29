---
description: Implement a ticket using its research output as input
---

# Implement Ticket Workflow

Implement a Jira ticket guided by its research documentation. Expects ticket research to have already produced `docs/jira/<TICKET>/README.md` (implementation plan, files to modify, testing plan) and optionally `architecture.md`.

The user will provide a **ticket ID** (e.g., `ABC-1234`). Replace `<TICKET>` below with that ID.

---

## Phase 1 — Load Research and Validate

### 1. Read the research docs

- Read `docs/jira/<TICKET>/README.md` and `docs/jira/<TICKET>/architecture.md` (if present).
- Extract: acceptance criteria, implementation plan, files to modify, testing plan, open questions.
- If research docs are missing or stale, tell the user and suggest researching the ticket first (Part 1 of `workflows/ticket-research-and-implementation-and-validation.md`).

### 2. Validate prerequisites

- [ ] Every acceptance criterion has a corresponding implementation step
- [ ] No open questions remain unresolved — if any exist, present them to the user and **stop until answered**
- [ ] All repos mentioned in the research are available locally
- [ ] The research was generated against the current branch state (check if key files have changed since research)

### 3. Confirm the plan with the user

Present a concise summary:
- Number of files to change and which repos
- Highest-risk step
- Criteria whose check waits for another ticket or someone else's document (`skills/ticket-review/references/acceptance-criteria-evidence.md`)
- Proposed implementation order
- Estimated scope (small / medium / large)
- Diagrams of the proposed solution: structure of what changes, and sequence diagrams of the same request before and after (`skills/git-conventions/SKILL.md § Solution Diagrams`)

**Do not start coding until the user approves.**

---

## Phase 2 — Branch Setup

### 4. Create or checkout the ticket branch

```bash
git fetch origin
git checkout -b <TICKET> origin/main   # or the appropriate base branch
```

If the branch already exists, check it out and rebase onto the base branch.

---

## Phase 3 — Implement

### 5. Follow the implementation plan step by step

For each step in the research README's **Implementation Plan**:

1. **Read the actual source file** before modifying — never code from memory or the research summary alone.
2. Apply the change following existing code style and project conventions.
3. After each logical unit of change, verify syntax or compilation:
   - Java: `mvn -pl <module> -DskipTests compile`
   - Python: `python -m py_compile <file>`
   - JS/TS: `npx tsc --noEmit` or the project's typecheck command
4. Move to the next step only after the current one compiles cleanly.

### 6. Update configuration and permissions

- Add required environment variables, secret references, feature flags, or config entries.
- Update DI configuration (XML, modules, annotations) if new beans or services are introduced.
- Keep secret material out of source control.

### 7. Update documentation

- Update `README.md`, architecture docs, or runbooks if behavior or operating model changed.
- Update API specs or contract files if endpoints or payloads changed.
- If the repo maintains paired or translated docs, update both sides or note the intentional drift.

---

## Phase 4 — Test

### 8. Write tests per the testing plan

Follow the research README's **Testing Plan**:

- **Unit tests**: create test file mirroring source path if none exists. Cover happy path, edge cases, error conditions, boundary values.
- **Regression test** (bugs only): write a test that fails without the fix and passes with it.
- **Integration / E2E tests**: add or update when the change touches APIs, cross-service flows, or persistence.

Map every AC to at least one test. Add an AC coverage comment at the top of the primary test file:
```
// AC Coverage for <TICKET>:
// AC-1: "<AC text>" → testMethodName()
// AC-2: "<AC text>" → testMethodName(), testEdgeCaseName()
```

### 9. Run tests and verify 100% pass

Run the project's standard test command. Fix any failures immediately — do not proceed until green. Copy CI totals into the evidence that day.

### 10. Run full build

Run the full build or compilation step to catch anything missed:
```bash
mvn clean verify          # Java
npm run build && npm test # JS/TS
pytest                    # Python
```

If anything fails, fix and re-run. **Loop until green.**

---

## Phase 5 — User Approval Gate (MANDATORY)

**Implementation and tests are complete. STOP and present a summary to the user.**

Present:
- Files changed (grouped by category)
- Tests added/updated
- Any deviations from the research plan

**Do NOT commit or push until the user explicitly approves.** If the user requests changes, go back to Phase 3. Skip this gate only if the user explicitly asked to skip approval.

---

## Phase 6 — Commit, Push, and PR

### 11. Organize commits by semantic category

Run `workflows/commit-and-push.md`. It applies the canonical
**Infrastructure**, **Configuration**, **Support + utilities**,
**Business logic + related unit tests**, **Integration tests**,
**Documentation**, and **Cleanup** categories from `rules/git-conventions.md`,
including meaningful subgroup splits and exact-tree safeguards for history-only
regrouping.

### 12. Validate, rebase, and push

Complete Steps 3–5 of `workflows/commit-and-push.md`. Do not duplicate or bypass
its category, exact-tree, duplicate-file, approval, rebase, validation, or safe
push gates here.

### 13. Open a draft PR

Before creating the PR, build the mandatory **File changes** table from the
live base-to-head diff and place one file-specific row in the PR body for every
added, modified, deleted, or renamed path. Follow
`rules/git-conventions.md § PR File Change Table`; do not aggregate paths.
Add the mandatory `## Diagrams` section (structure diagram plus before and after
sequence diagrams, rendered once and checked against the code) per
`skills/git-conventions/SKILL.md § Solution Diagrams`.

```bash
git diff --name-status --find-renames origin/<base-branch>...HEAD
gh pr create --draft --title "<TICKET>: <summary>" --body-file <pr-body.md>
gh pr view --json body --jq .body
```

Reconcile the body table against the same diff after creation. The PR creation
step is incomplete if any path is missing, duplicated, or described only with a
generic placeholder.

The PR creation step is also incomplete if the Diagrams section is missing or
unrendered; follow `skills/diagram-authoring/SKILL.md` for diagram style.

---

## Phase 7 — Post-Implementation

### 14. Run pre-PR check

Suggest running the **pre-pr-check** workflow to catch anything missed before marking the PR ready.

### 15. Update the research docs

If the implementation deviated from the original plan (different files, different approach, new discoveries):
- Update `docs/jira/<TICKET>/README.md` to reflect what was actually done.
- Note deviations and the reasons for them.

### 16. Present completion summary

- What was implemented (1-2 sentences per AC)
- Files changed (grouped by category)
- Tests added
- Any deviations from the original plan
- Remaining follow-ups or known limitations

### 17. Before closing the ticket, learn from its MR/PR comments

Read every comment, from bots and people, and save the lessons to the project's knowledge base and the toolkit: `skills/ticket-review/references/lessons-from-review-comments.md` › Before closing a ticket. Then run the closing checks in `skills/ticket-review/references/acceptance-criteria-evidence.md`. The ticket closes only after both.

---

## Notes

- **Always read actual code** before modifying — the research docs are a guide, not a substitute for reading the source.
- If the research is outdated (files moved, APIs changed), update the research docs and adjust the plan before implementing.
- If a step turns out to be more complex than the research estimated, pause and inform the user before proceeding.
- For multi-repo changes, implement and test in dependency order (upstream first).

## Known pitfalls

- Before coding, read the lessons from earlier review comments: the project's own file and `skills/ticket-review/references/lessons-from-review-comments.md`.
- Before designing a feature that projects upstream data, confirm the data type is present in the feed the service consumes: the subscribed catalogue or contract, the consumer's list of read types, any "no source writes it" notes. A type can exist in a schema or architecture diagram with no producer; bring the scope change to the owner as a decision before writing the design.
- A script that plays a chain of manual CI jobs must poll each job and play it whenever its status turns `manual`: jobs often show `created` first, and a script that checks once and then waits for success hangs.
- Before playing deploy jobs, list the environment's recent deployments (GitLab: `glab api "projects/:id/deployments?environment=<env>&order_by=created_at&sort=desc"`). If someone else's newer deployment is running, stop and let it finish, and do not retry the old jobs: they fail with `failed_outdated_deployment_job` (GitLab: a newer deployment of the same environment overtook them), and a retry would deploy the older commit over the newer one. Verify that the environment runs the newer commit instead.
- Bare ticket key autolinks to the issue tracker: when the Git host has an issue-tracker integration, every bare `KEY-123` in an MR description autolinks to that tracker, even when the ticket lives elsewhere. Write ticket keys as explicit Markdown links to the real tracker, give look-alike words (`ADR-071`, `SOW-20`, `SHA-256`) a non-breaking hyphen (U+2011) so they stay plain text, and check the rendered HTML (GitLab: `?render_html=true`) for wrong links. Titles cannot hold links.
- Editing MR descriptions in bulk or near the platform's size limit: dry-run first, back up each description once, build the new text from the stored copy (skip code spans, fenced blocks, existing links and URLs), measure the bytes, write it from a file, then read it back and compare. The GitLab full-size diagram-link case is in `skills/diagram-authoring/references/diagram-export-quality.md`.
- Exit code 0 is not a pass when the test command ignores failures: report the run, failure, error and skip counts as the evidence. To clear suspected emulator timeouts, re-run only the failing classes with the job's own setup lines (a trimmed copy of the job definition), not the whole suite.
- When an acceptance criterion names an environment that no longer exists (for example a removed CI stage), keep its text verbatim and tick it only with an evidence row that says where it was proven instead and what still fails.
- Before drafting a question to the team about a gap (for example from an audit), check who owns the ticket and re-read the latest status document and the ticket itself: ask only about the user's own tickets unless they say otherwise, and report gaps on others' or unowned tickets to the user instead. Observed once: an audit from the morning had two stale premises by evening (one gap already fixed, another's blocker already decided on the ticket).
- Absent vs empty: before documenting what an operator returns (is-empty, exists, any), check how the producer stores "nothing" (no row or attribute at all vs an empty set or list), because the two give different results (`skills/testing/references/guide.md` § Absent vs empty values).
- Regression tests need the team's OK: do not add regression or integration test suites to a feature MR without it; prove the change with docs and focused unit tests, or ask first.

---

## Final Step — Self-improvement

Run the per-run retrospective (`workflows/run-retrospective.md`) before closing this workflow.
