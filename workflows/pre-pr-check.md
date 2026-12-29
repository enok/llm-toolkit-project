---
description: Run validation, review, and docs pass before opening or updating a PR
---

# Pre-PR check workflow

Use when the user is ready for a PR, wants a full branch check, or wants a review-ready summary before pushing. This file holds the procedure the **pre-pr-check** skill runs.

## Steps

1. Establish scope: diff, base branch, ticket, and intended PR surface.
2. **Check for cloud-sync duplicates** (blocking — see `rules/git-conventions.md § Duplicate-File Gate`):
   ```bash
   git ls-files | grep -E ' \([0-9]+\)\.' && echo "BLOCKED: remove duplicate files before pushing" && exit 1
   ```
   If any are found, `git rm` them and verify originals before proceeding.
3. **Process `learnings/`** (toolkit repository only; blocking for every new PR,
   whatever its topic). List what is there in the base, the branch and
   uncommitted work:
   ```bash
   git fetch origin
   git ls-tree -r --name-only origin/<base> learnings/
   git ls-tree -r --name-only HEAD learnings/
   git status --porcelain --untracked-files=all -- learnings/   # here and in the main checkout
   ```
   Only `README.md` and `INDEX.md` may exist, and the INDEX "Pending intake"
   section must read `_None._`. Process anything else in this PR with
   `workflows/capture-learning.md` step 10, then list it again. The one
   exception is another session's uncommitted file: process its content, leave
   the file and report its path to the owner.
   `tests/test_learning_promotion_coverage.py` fails while an item is pending.
   State the result in the PR body: "learnings/: nothing pending" or each item
   and the asset that now holds it.
4. Once scope is known, split independent lanes **immediately by default**:
   - validation command selection and execution
   - diff review and risk clustering
   - docs or config drift
   - security or release-impact checks when relevant
5. Do not pause before internal fanout unless there is a user-visible tradeoff, risky external side effect, or overlapping write ownership.
6. Run the repo's lint and tests (infer from `package.json`, `Makefile`, `pom.xml`, or ask); on failure report and stop. Run the smallest safe set, then broaden only when needed.
7. If source code was created or updated, run the blocking
   **changed-code-quality-gate** workflow with the trusted PR base. A
   worktree-only scope run cannot validate committed branch changes.
8. Build or validate the mandatory per-file **File changes** table from
   `git diff --name-status --find-renames origin/<base>...HEAD`. Require exact
   path coverage and file-specific purposes as defined by
   `rules/git-conventions.md § PR File Change Table`.
   Require the `## Diagrams` section with before and after sequence diagrams
   that match the final diff (`skills/git-conventions/SKILL.md § Solution Diagrams`).
9. If the branch adds a skill, workflow, rule, or agent, run the value gate
   (blocking; see `workflows/resource-value-check.md`):
   ```bash
   python3 scripts/check_value_checks.py --base origin/<base>
   ```
10. Optional Snyk: if the user wants security scanning and `snyk` is available, run `snyk test`; report critical findings, block on non-critical only when the user asks.
11. UI verification, when the diff touches front-end UI and the user has not waived browser verification: read `docs/jira/<TICKET>/ui-verify-report.md`. `pass` continues; `fail` or `blocked` is a pre-PR blocker unless waived. UI changed with no report: Yellow finding recommending **ui-verify** before merge.
12. Run the author's self-check in `skills/ticket-review/references/lessons-from-review-comments.md` and the project's own review-lessons file, if it has one. Then in-agent review of the branch diff per `skills/ticket-review/SKILL.md` (rubrics, Red/Yellow/Green findings, `review.md` and `review-report.json` under `docs/jira/<TICKET>/`). Result: fail on any Red finding or blocking gate failure, neutral on Yellow/Green only, pass with no findings.
13. Produce one summary with blockers, warnings, follow-up fixes, and readiness status.

See `rules/multi-agent-orchestration.md`.

---

## Final Step — Self-improvement

Run the per-run retrospective (`workflows/run-retrospective.md`) before closing this workflow.
