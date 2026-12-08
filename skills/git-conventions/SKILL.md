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

## Known pitfalls

- Pass an ABSOLUTE path to `git -C <repo> worktree add <path> <ref>`: `-C` makes git resolve relative paths against the repository, so a relative path silently creates the worktree inside the project root. `cd` out of a worktree before `git worktree remove`.
- When the PR's branch is checked out in another local worktree, do not merge with `gh pr merge N --squash --delete-branch`: its local branch cleanup runs against a branch that the other worktree has checked out. Merge with `gh pr merge N --squash --match-head-commit <sha>` (no `--delete-branch`), then verify the worktree is clean, run `git worktree remove <path>`, `git branch -D <branch>` and `git fetch --prune`. Repos with auto-delete enabled remove the remote head themselves. Merge only under the merge rule in `rules/git-conventions.md`. (sig: tool-misuse/pr-merge-delete-branch-with-checked-out-worktree)
- On a machine holding more than one account on the same hosting service, isolate the identities before the first commit: one SSH key per account, a `Host <alias>` block per account carrying `HostName`, `User git` and its own `IdentityFile` (with `IdentitiesOnly yes` under `Host *`, which fails without them), the account's identity selected by `[includeIf "gitdir:<path>/"]` or `[includeIf "hasconfig:remote.*.url:git@<host-or-alias>:**"]` matched against what the remote URL actually holds, and `[user] useConfigOnly = true` so git refuses to commit instead of guessing an email; report any pre-existing global `user.name`/`user.email` to the owner, who removes it first (an agent never edits the global config unasked), since it silently defeats the guard, and when git does refuse, fix the scope rule instead of setting an identity to get past it. Verify with `git var GIT_AUTHOR_IDENT` and `git config --show-origin --get-all user.email` inside the repository plus `ssh -T git@<alias>` (the ssh route only); config blocks, include order and checks in `references/multi-account-identity.md`.

## Related

- `rules/git-conventions.md` — Complete Git rules
- `workflows/pre-pr-check.md` — PR preparation workflow
