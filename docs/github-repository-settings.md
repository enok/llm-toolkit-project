# GitHub repository settings

The CI workflows in `.github/workflows/` only protect `main` when the repository's own GitHub settings are set to match them. Those settings live in GitHub, not in the code, so a fork or a fresh copy of this repository starts without them. Follow this guide once, as a repository admin, after you create the repository on GitHub. Then repeat the check at the end after any change to the workflows.

## Contents

- Before you start
- 1. Code security settings
- 2. The ruleset for main
- 3. Repository secrets
- 4. Check the settings
- What each check does
- Changing a check later

## Before you start

- You need admin rights on the repository.
- The steps assume a public repository on a personal account. Secret scanning, push protection and CodeQL are free there. A private repository needs GitHub Advanced Security (GitHub Secret Protection and GitHub Code Security) for sections 1 and 2.
- Order: do section 1 first (the `dependency-review` check fails until the dependency graph is on), then merge the workflows, then do section 2. GitHub only lists a status check in the ruleset form after that check has run at least once.

## 1. Code security settings

Open **Settings → Advanced Security** (`https://github.com/<owner>/<repo>/settings/security_analysis`). Use the repository's page, not the account page at `github.com/settings/security_analysis`, where "Enable all" changes every repository you own.

| Setting | Value | Why |
| --- | --- | --- |
| Private vulnerability reporting | Enabled | Lets people report a vulnerability privately instead of in a public issue. |
| Dependency graph | On | Required: without it the `dependency-review` check fails with "Dependency review is not supported on this repository". |
| Automatic dependency submission | Disabled | This repository has no Maven or Gradle build for it to submit. |
| Dependabot alerts | On | Alerts on vulnerable dependencies between CI runs. |
| Malware alerts | On | Alerts when a dependency is known malware. |
| Dependabot security updates | On | Opens fix pull requests. A pull request that bumps a hash-locked file (`*.lock`) may need the lock regenerated with the command in its header before CI passes. |
| Grouped security updates | On | One fix pull request per package manager and folder, not one per package. |
| CodeQL analysis | Advanced setup | Set by `.github/workflows/codeql.yml`. Do not switch to default setup: GitHub refuses to run both. |
| AI Scan (all options) | Off | Optional. Each run spends AI credits, and CodeQL plus the security gate's prompt-injection scan already cover this repository. |
| Copilot Autofix | On | Suggests fixes on CodeQL alerts. |
| Agentic autofix | Off | Optional. Spends AI credits. |
| Check runs failure threshold | Security alerts: **Medium or higher**; standard alerts: **Only errors** | Matches the security gate, which blocks medium findings. |
| Secret Protection (secret scanning) | Enabled | Scans every push and the history for known secret formats. |
| Push protection | On | Rejects a push that contains a supported secret, for everyone who pushes. |

Non-provider patterns and validity checks only appear with paid GitHub Secret Protection. Without them, the security gate's gitleaks and trufflehog scans still catch generic secrets in every pull request.

## 2. The ruleset for main

Open **Settings → Rules → Rulesets → New ruleset → New branch ruleset** (`https://github.com/<owner>/<repo>/settings/rules`) and set:

- **Name:** `main-ruleset`. **Enforcement status:** Active. **Bypass list:** empty.
- **Target branches:** Add target → Include default branch.
- **Restrict deletions:** on. **Block force pushes:** on. **Require linear history:** on.
- **Require a pull request before merging:** on, with **Required approvals: 0**. GitHub does not let you approve your own pull request, so a one-maintainer repository needs 0. Raise it when there is a second maintainer. **Allowed merge methods:** Squash only.
- **Require status checks to pass:** on, with **Require branches to be up to date before merging** on. Add these checks, all from GitHub Actions:
  - `validate`
  - `changed-code-quality-gate`
  - `dependency-review`
  - `analyze (actions)`
  - `analyze (javascript-typescript)`
  - `analyze (python)`
- **Require code scanning results:** on. Add tool **CodeQL**, with security alerts set to **Medium or higher** and alerts set to **Errors**.

Do not add `non-root-smoke`. It belongs to `.github/workflows/kb-image.yml`, which only runs when `kb/` changes, so every other pull request would wait for it forever. Every check in the list above runs on every pull request into `main`.

With the bypass list empty, nobody can push to `main` directly or merge past a red check, including admins. For an emergency route, add **Repository admin** to the bypass list in **For pull requests only** mode.

With **Require branches to be up to date** on, every merge makes the other open pull requests fall behind `main`. Each one then needs **Update branch** and a fresh CI run before it can merge (see [`ci-pipeline-practices.md`](ci-pipeline-practices.md)). Merge from the command line with `gh pr merge <number> --squash`. A merge commit or a rebase merge is refused.

## 3. Repository secrets

Open **Settings → Secrets and variables → Actions**.

| Secret | Needed | Effect |
| --- | --- | --- |
| `SNYK_TOKEN` | Optional | With it, `validate` runs the Snyk Agent Scan on every new or changed skill and blocks on findings. Without it, the scan only reports, with a warning in the run, and SkillSpector remains the blocking skill scan. Create the token in your Snyk account. Never commit it or paste it into a pull request. |

No other secret is needed. The workflows use only the built-in `GITHUB_TOKEN`, with read-only `contents` permission, plus `security-events: write` for CodeQL.

## 4. Check the settings

With the GitHub CLI signed in as an admin:

```bash
repo=<owner>/<repo>
gh api "repos/$repo" --jq '.security_and_analysis'
gh api "repos/$repo/vulnerability-alerts" --silent && echo "Dependabot alerts: on"
gh api "repos/$repo/private-vulnerability-reporting" --jq '.enabled'
gh api "repos/$repo/rulesets" --jq '.[] | {name, enforcement}'
gh api "repos/$repo/rules/branches/main" --jq '.[].type'
```

Expected:

- `secret_scanning`, `secret_scanning_push_protection` and `dependabot_security_updates` are `enabled`. The `security_and_analysis` field is only returned to admins. Malware alerts and the check runs failure threshold have no REST field: check them on the settings page.
- The vulnerability-alerts call prints `Dependabot alerts: on` (GitHub answers 204).
- The private-vulnerability-reporting call prints `true`.
- `main-ruleset` is `active`.
- The rule types for `main` include `deletion`, `non_fast_forward`, `required_linear_history`, `pull_request`, `required_status_checks` and `code_scanning`.

Then open a small pull request and confirm that all six required checks run and pass, and that the merge button offers only **Squash and merge**.

## What each check does

| Check | Workflow | Covers |
| --- | --- | --- |
| `validate` | `validate.yml` | The security gate (`scripts/security-check-toolkit.sh`) with every scanner in `SECURITY_REQUIRED_CHECKS`: secrets (gitleaks, trufflehog, including the pull request's commits), semgrep, bandit, osv-scanner, pip-audit, zizmor, actionlint, hadolint, shellcheck, PSScriptAnalyzer, yamllint, syft/grype/trivy, plus SkillSpector, the index validators and the unit tests. |
| `changed-code-quality-gate` | `changed-code-quality-gate.yml` | semgrep on the lines the pull request adds or changes. |
| `dependency-review` | `dependency-review.yml` | Blocks a new or upgraded dependency with a known moderate or worse vulnerability. |
| `analyze (…)` | `codeql.yml` | CodeQL `security-extended` queries for Python, JavaScript and the workflows; also on every push to `main` and weekly. |
| `non-root-smoke` | `kb-image.yml` | Builds the KB image and checks it runs as a non-root user. Runs only when `kb/` changes; not required. |

## Changing a check later

Branch protection matches checks by job name. When you rename a job, add a matrix entry, or add a workflow, update the ruleset's list in the same change. A required check that no longer runs blocks every merge as "Expected — waiting for status to be reported". A new check that is not on the list never blocks anything. Never require a check from a workflow with `paths:` filters.
