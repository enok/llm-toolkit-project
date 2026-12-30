---
name: git-conventions
description: |
  Git branch naming, commit messages, PR lifecycle, and rebase workflow. Use for all
  Git operations including commits, branching, pull requests, and merges.
license: MIT
---

# Git Conventions

Branch naming, commit messages, and PR lifecycle conventions.

> **Reference**: For complete rules, see `rules/git-conventions.md`

## Quick Reference

### Branch Naming
- Format: `<TICKET-ID>` or `<TICKET-ID>-short-description`
- Examples: `ABC-123`, `ABC-123-add-user-endpoint`
- Never use generic names like `feature/my-changes`
- Never commit directly to `main`

### Commit Messages
- Use imperative mood: "Add", "Fix", "Update" (not "Added", "Fixed")
- Prefix with ticket ID: `ABC-123: Add user profile endpoint`
- Write clear, concise descriptions

### Commit Structure (PR Organization)
Organize commits in this order:
1. LLM configs (`.windsurf/`, `.cursor/`, `AGENTS.md`)
2. Documentation (`README.md`, `docs/`)
3. Logs improvement (logger setup/changes)
4. Application configs/structure (build config, DI config)
5. Code changes (source code, business logic, tests)

### Draft PR Lifecycle (Mandatory)
1. **Always** open PRs as drafts
2. PR stays draft until:
   - All CI checks pass
   - All bot review comments addressed
   - All human review comments resolved
   - Pre-PR check reports no blockers
3. Only then mark as ready

### Rebase Before Push
```bash
git fetch origin
git rebase origin/main
# Resolve conflicts
# Re-run tests
git push --force-with-lease
```

### Duplicate-File Gate (Mandatory)
Before every push, check for cloud-sync duplicates:
```bash
git ls-files | grep -E ' \([0-9]+\)\.' && echo "BLOCKED: remove duplicate files" && exit 1
```

## When to Apply

- Creating a new branch
- Writing commit messages
- Organizing commits for PR review
- Preparing to push changes
- Managing PR lifecycle

## Solution Diagrams (Mandatory)

Every proposed solution to a ticket, in the plan shown to the user and in the PR body, has a `## Diagrams` section: one structure diagram of what changed with the changed parts marked, and detailed sequence diagrams of the same request before and after the change, so a reader sees how and where the fix was made. Prove every participant, message and "unchanged" label from the source (`skills/diagram-authoring/SKILL.md`), render each diagram once before publishing, and have the independent reviewer check the diagrams against the code. In Mermaid sequence text write a literal `#` as `#35;`; a bare `#` cuts the message there.

## Known pitfalls

- Pass an ABSOLUTE path to `git -C <repo> worktree add <path> <ref>`: `-C` makes git resolve relative paths against the repository, so a relative path silently creates the worktree inside the project root. `cd` out of a worktree before `git worktree remove`.
- When the PR's branch is checked out in another local worktree, do not merge with `gh pr merge N --squash --delete-branch`: its local branch cleanup runs against a branch that the other worktree has checked out. Merge with `gh pr merge N --squash --match-head-commit <sha>` (no `--delete-branch`), then verify the worktree is clean, run `git worktree remove <path>`, `git branch -D <branch>` and `git fetch --prune`. Repos with auto-delete enabled remove the remote head themselves. Merge only under the merge rule in `rules/git-conventions.md`. (sig: tool-misuse/pr-merge-delete-branch-with-checked-out-worktree)
- On a machine holding more than one account on the same hosting service, isolate the identities before the first commit: one SSH key per account, a `Host <alias>` block per account carrying `HostName`, `User git` and its own `IdentityFile` (with `IdentitiesOnly yes` under `Host *`, which fails without them), the account's identity selected by `[includeIf "gitdir:<path>/"]` or `[includeIf "hasconfig:remote.*.url:git@<host-or-alias>:**"]` matched against what the remote URL actually holds, and `[user] useConfigOnly = true` so git refuses to commit instead of guessing an email; report any pre-existing global `user.name`/`user.email` to the owner, who removes it first (an agent never edits the global config unasked), since it silently defeats the guard, and when git does refuse, fix the scope rule instead of setting an identity to get past it. Verify with `git var GIT_AUTHOR_IDENT` and `git config --show-origin --get-all user.email` inside the repository plus `ssh -T git@<alias>` (the ssh route only); config blocks, include order and checks in `references/multi-account-identity.md`.
- After every push, read the merge-request approvals from the API before asking reviewers to approve again or telling anyone approval was lost; do not assume what a push does to them. In one case a project set to reset approvals on push reset them after a push that changed the diff, and kept them after force-pushes of a rebase that left the commits' changes identical.
- Do not rely on a pre-commit hook to stop unchecked commits: measured on git 2.43, a non-fast-forward merge fires pre-merge-commit and a conflicted merge finished by hand fires pre-commit, but cherry-pick, rebase, rebase --continue, am, revert and fast-forward merges fire no pre-commit or pre-merge-commit hook. To keep unchecked work from leaving the machine, gate at push time (pre-push), knowing that `--no-verify`, `-c core.hooksPath=`, plumbing commands and a fresh clone made before the hooks are installed still bypass it; only a server-side check closes those.
- Read changed-file lists from git null-delimited (`-z`, or `core.quotePath=false`) and feed them to a consumer that reads null-delimited input: by default git C-quotes any path holding a non-ASCII character, so a directory prefix test and a read of the file's content by that path both fail and the check quietly inspects nothing. A step that cannot read a file it was asked to inspect must fail, not report a skip, because treating could-not-read as non-blocking is how a filename bypasses a check.
- In a partial clone (a repository with a promisor remote), probe for missing objects with `GIT_NO_LAZY_FETCH=1 git cat-file -e <sha>`: without it each missing object triggers its own lazy network fetch, so a loop over hundreds of commit ids looks hung and downloads far more than needed. Collect the missing ids and fetch them in one batch with `git fetch --no-tags --filter=blob:none origin <sha> <sha> ...` (trees arrive with the commits, so `git rev-parse <sha>:<path>` then works offline and blobs are fetched only when read); commits of old CI pipelines usually stay fetchable by id on the hosting service even when no branch or tag points to them, so a scratch bare repository whose `objects/info/alternates` points at an existing clone analyses them without touching the working clone.
- Push agent-written work from a separate clean clone that receives the commits as a bundle, with no push options and hooks off, and test that clone with a planted push option and a planted hook: `git push` takes `push.pushOption` from configuration when no `--push-option` is given and runs the pre-push hook unless `--no-verify`, and on some forges a push option can open or auto-merge a merge request, so a push-only credential in a working copy the agent wrote to is not a safe gate.
- Worktrees of one clone share the remote-tracking refs, so a fetch by any worktree or any other session moves `origin/*` for all of them: before a rebase or a force push, run `git fetch` again yourself, record the exact SHAs, and pin `--force-with-lease=<branch>:<sha just fetched>` instead of relying on a ref read earlier.
- When you resolve a conflicted file by taking one side whole (`git checkout --ours` or `--theirs`, or a script that starts from the mainline's text; during a rebase `--ours` is the branch you rebase onto and `--theirs` is your own commit being replayed), re-apply every hunk your own commit had in that file, then compare the lines your branch adds before and after the rebase (for example the sorted `+` lines, without the `+++` headers, of `git diff <old-base>...<old-head>` against those of the new range) and explain each difference. In one case taking the mainline's side of a generated API document silently dropped the branch's own description line, and only an independent review caught it.
- When parallel branches both bump the same counter (a pre-release number such as `x.y.z-draft.N`), the one that merges second must take the next number after rebasing, not keep its own, because otherwise two merged changes publish the same pre-release number with different contents. Bump only the spots that state the current version (package manifests and lockfile, catalog, fixture fields, published version fields, the current-version line in the docs), leave mentions that record history, and do the bump with a script that asserts how many replacements each file gets.
- Treat a clean `git range-diff` (every commit shown as `=`) after a rebase as showing only that your patches are unchanged, not that the result builds: the new base can change a signature that your commits call. Compile every module, tests included, right after each rebase and before any test run or push. In one case a mainline change added a parameter to a method that two restored tests called; range-diff showed every commit unchanged and the test compile broke.
- When a merge request is merged by mistake, undo it with a revert merge request, then re-land the work on a new branch cut from the updated mainline by cherry-picking the original commits, with a new merge request, because the original commits are already in the mainline's history. Check that the revert's tree equals the pre-merge mainline tree and that the re-land's tree equals the original branch tip's tree (`git rev-parse <sha>^{tree}`), and point every tracker link at the new merge request. In one case a change merged without review was reverted this way, its four commits were cherry-picked onto the updated mainline under a new merge request, both tree checks passed, and the tracker links moved to the new merge request.

### Branch and worktree cleanup leftovers

- When a command sandbox write-protects `.git/config`, `git branch -D <branch>` still deletes the branch and exits 0, so the branch's tracking section stays behind. The only sign is an error such as `could not lock config file .git/config` (or `could not write`) and a warning. After a sandboxed cleanup, list the sections with `git config --local --get-regexp '^branch\.'` and remove only those of branches you deleted with `git config --local --remove-section branch.<name>`, run with permission to write that file. A section whose branch does not exist can also belong to a branch that is not created yet.
- Before `git worktree remove`, read the worktree's reflog (`git -C <path> log -g --oneline`): a clean status does not show commits made on a detached HEAD, and their only reflog entry goes away with the worktree. When a rebase or amend was made on a branch, the old commit also stays in that branch's own reflog, until `git branch -D` deletes that too. Save work worth keeping first with `git branch <new-name> <sha>`, which keeps the commit and its ancestors; `git format-patch -1 <sha>` exports only that one commit and does not work for a merge.

## Related

- `rules/git-conventions.md` — Complete Git rules
- `workflows/pre-pr-check.md` — PR preparation workflow
