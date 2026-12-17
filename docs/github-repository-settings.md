# GitHub repository settings

The CI workflows in `.github/workflows/` run on every pull request, but GitHub only enforces them, and only runs its own security features, once the repository settings are in place. Settings are not applied from Git (only the ruleset is exported, in step 5), so a fork or a fresh copy of this repository starts without them. This guide lists every setting this repository uses, why, and how to apply and check it. You need the **Admin** role on the repository.

Apply the steps in order. Step 2 must come before the first pull request, because the `dependency-review` check fails with `403 Forbidden` until the dependency graph is on. Step 5, the ruleset, comes after the others, so it cannot block the pull request that brings in the workflows.

The values below were read from the live repository with the GitHub API and the settings pages on 16 December 2026 (step 6 shows how to read them). GitHub moves and renames these pages from time to time; the setting names are the stable part.

## 1. General → Pull Requests

Settings → General → Pull Requests.

| Setting | Value | Why |
| --- | --- | --- |
| Allow merge commits | Off | `main` keeps one commit per pull request |
| Allow squash merging | On | The only merge method; the ruleset in step 5 also enforces it |
| Allow rebase merging | Off | Same reason as merge commits |
| Automatically delete head branches | On | Merged branches do not pile up |
| Always suggest updating pull request branches | Off (optional) | Turning it on shows the **Update branch** button early, which helps because the ruleset requires branches to be up to date |

## 2. Advanced Security

Settings → Advanced Security (older name: Code security and analysis).

| Section | Setting | Value | Why |
| --- | --- | --- | --- |
| | Private vulnerability reporting | Enabled | Lets people report a vulnerability privately instead of in a public issue |
| Dependency Scanning | Dependency graph | On | **Required.** The `dependency-review` check reads it and fails with `403 Forbidden` without it |
| Dependency Scanning | Automatic dependency submission | Disabled | Not needed: the dependency graph already reads this repository's lock and requirements files |
| Dependabot | Dependabot alerts | On | Alerts for vulnerable dependencies in the lock files, separate from CI |
| Dependabot | Malware alerts | On | Alerts when a dependency is a known malicious package |
| Dependabot | Dependabot security updates | On | Opens fix pull requests for alerts that have a patch; they go through the same required checks |
| Dependabot | Grouped security updates | On | One fix pull request per package manager and directory instead of one per package |
| Dependabot | Dependabot version updates | Configured in `.github/dependabot.yml` | Nothing to click: the file turns them on. One grouped pull request a week for GitHub Actions, the KB image's base image and the document-conversion requirements; the file says which locks are left out and why |
| Code Security → Tools | CodeQL analysis | **Advanced setup** | `.github/workflows/codeql.yml` runs CodeQL (Python, JavaScript/TypeScript, Actions) on every pull request, on `main` and weekly. Do not switch to *Default setup*: GitHub then refuses the workflow's uploads |
| AI Scan | AI Scan for repositories / for pull requests / Scan for AI applications | Off | Each run spends AI credits; turn on only if that cost is accepted |
| | Copilot Autofix | On | Suggests fixes on CodeQL alerts; needs CodeQL (above) |
| | Agentic autofix | Off | Opens pull requests on its own and spends AI credits |
| Protection rules → Check runs failure threshold | Security alert severity level | **Medium or higher** | Matches the local gate (`scripts/security-check-toolkit.sh`), which blocks medium and above |
| Protection rules → Check runs failure threshold | Standard alert severity level | Only errors | Non-security CodeQL findings fail only at error level |
| Secret Protection | Secret Protection | Enabled | Alerts on secrets committed to the repository; free for public repositories |
| Secret Protection | Push protection | On | Blocks a push that contains a supported secret, for every contributor |

**Not available on this repository.** *Non-provider patterns* and *Validity checks* are offered only for repositories owned by an organization with GitHub Secret Protection (a paid add-on); a public repository under a personal account does not show them. The CI gate covers much of the same ground: gitleaks and trufflehog scan the files and commits of every pull request in `validate.yml` and fail on any finding (trufflehog also tries to verify each finding against its provider).

**Private repositories.** CodeQL code scanning and the dependency review action need GitHub Code Security on a private repository. Without it, `analyze (*)` and `dependency-review` cannot pass, so leave them out of the ruleset in step 5 or license the feature.

## 3. Account-level settings (optional)

Settings of the account or organization that owns the repository, not of the repository: profile menu → Settings → Code security.

- **Push protection for yourself:** On. Blocks your own pushes of supported secrets to any public repository.
- **Automatically enable for new repositories** (Dependency graph, Dependabot alerts) and **for new public repositories** (Private vulnerability reporting): tick them if every new repository should start with step 2's basics. *Enable all* on that page changes every existing repository of the account, so prefer the per-repository page.

## 4. Repository secrets (optional)

Settings → Secrets and variables → Actions → **New repository secret**. The workflows use the automatic `GITHUB_TOKEN` and need no other secret to pass.

| Secret | Required | What it changes |
| --- | --- | --- |
| `SNYK_TOKEN` | No | `validate.yml` runs the Snyk Agent Scan on new or changed skills. With the secret set, a finding fails the `validate` check; without it the scan only reports and CI prints a warning (SkillSpector still blocks either way). Fork pull requests never receive the secret, so for them the scan is always report-only. Use a Snyk API token from a Snyk account you control. |

Never put a secret's value in a file, a workflow or a pull request; `gh secret set SNYK_TOKEN -R OWNER/REPO` prompts for it. `gh secret list -R OWNER/REPO` shows the names only. This repository has `SNYK_TOKEN` set, so the Snyk Agent Scan of new or changed skills blocks on runs from this repository (fork pull requests stay report-only). A CI run with the secret shows `SNYK_TOKEN: ***` in the security step and no "SNYK_TOKEN secret is not set" warning.

**Snyk GitHub integration (separate, optional).** Connecting the repository in Snyk (Snyk → Integrations → GitHub, then import the repository) adds a Snyk webhook under Settings → Webhooks (push, pull request and comment events). With it, Snyk can test the imported projects on push and, when PR checks are turned on in Snyk, can add its own check to pull requests; the Snyk menu names may change, see Snyk's GitHub integration docs. It needs no Actions secret. Its pull request check is a commit status named `security/snyk (<your Snyk org>)`; this repository also requires it in the ruleset (section 5). Check it (admin access needed) with `gh api repos/OWNER/REPO/hooks --jq '.[] | {id, url: .config.url}'` (an `api.snyk.io/webhook/github/...` entry) and `gh api repos/OWNER/REPO/hooks/HOOK_ID/deliveries --jq '.[] | {event, status_code}'` (expect `202`).

## 5. Branch ruleset for `main`

Settings → Rules → Rulesets. The ruleset is exported in [`.github/rulesets/main-ruleset.json`](../.github/rulesets/main-ruleset.json).

**Import it:** Rulesets → **New ruleset** → **Import a ruleset**, choose the JSON file, review, **Create**. Or with the GitHub CLI (Admin token):

```bash
gh api -X POST repos/OWNER/REPO/rulesets --input .github/rulesets/main-ruleset.json
```

**What it enforces** (target: the default branch, enforcement: Active, bypass list: empty):

| Rule | Value | Why |
| --- | --- | --- |
| Restrict deletions | On | `main` cannot be deleted |
| Require linear history | On | Refuses merge commits on `main`, even if merge commits are allowed again later |
| Block force pushes | On | History on `main` cannot be rewritten |
| Require a pull request before merging | On, 0 approvals | Every change goes through a pull request and its checks. 0 approvals because a sole maintainer cannot approve their own pull request; raise it when there are other reviewers |
| Require an additional approval for unattributed Copilot pull requests | On | GitHub default; only matters once approvals are above 0 |
| All other pull request options (dismiss stale approvals, Code Owners review, specific teams, approval of the most recent push, conversation resolution) | Off | Not useful with 0 required approvals |
| Allowed merge methods | Squash | One commit per pull request on `main` |
| Require status checks to pass | `validate`, `changed-code-quality-gate`, `dependency-review`, `analyze (actions)`, `analyze (javascript-typescript)`, `analyze (python)` (source: GitHub Actions), plus the Snyk check `security/snyk (<your Snyk org>)` (any source) | The PR gates in `.github/workflows/`, and Snyk's check |
| Require branches to be up to date before merging | On (and *Do not require status checks on creation*: Off) | Each pull request is tested against the latest `main`; after every merge the other open pull requests need **Update branch** and a fresh run (`docs/ci-pipeline-practices.md`, "Branches that must be up to date before merging") |
| Require code scanning results | CodeQL: security alerts *Medium or higher*, alerts *Errors* | A pull request that adds a CodeQL alert at that level cannot merge |

**The Snyk check is not in the exported JSON.** Its name contains the Snyk organization (`security/snyk (<org>)`), so a copy of this repository would wait forever for a check its own Snyk never posts. Add it after connecting Snyk (section 4) and seeing the check on one pull request: Rulesets → `main-ruleset` → Require status checks → **Add checks**, type the exact name, no source. Leave it out if Snyk is not connected: a required check that never reports blocks every merge.

**Checks deliberately not required:**

- `non-root-smoke` (from `kb-image.yml`) runs only when `kb/**` or that workflow changes. A required check that does not run stays "Expected" and blocks every other pull request.
- Steps and checks that GitHub reports under a workflow's name (such as the `CodeQL` summary) are covered by the jobs above.

**Bypass list.** Empty: nobody, including admins, can merge past a red check or push to `main`. For an escape hatch, add *Repository admin* with *For pull requests only*: an admin can then merge a pull request past a broken check but still cannot push directly.

**Keep it in step with the workflows.** Required checks match by **job name**. Renaming a job in `validate.yml`, `changed-code-quality-gate.yml`, `dependency-review.yml` or `codeql.yml`, or changing the CodeQL language matrix, leaves the old check "Expected" and blocks every merge. Change the ruleset in the same change and re-export the JSON (sorted keys, so the diff shows only real changes; the filter drops the organization-specific Snyk check):

```bash
gh api repos/OWNER/REPO/rulesets --jq '.[] | {id, name}'   # find RULESET_ID
gh api repos/OWNER/REPO/rulesets/RULESET_ID --jq '{name,target,enforcement,conditions,bypass_actors,rules}' | jq -S '(.rules[] | select(.type == "required_status_checks") | .parameters.required_status_checks) |= map(select(.context | startswith("security/snyk") | not))' > .github/rulesets/main-ruleset.json
```

Importing with `gh api -X POST` creates a new ruleset each time; if one with the same name exists, edit it instead (`gh api -X PUT repos/OWNER/REPO/rulesets/RULESET_ID --input .github/rulesets/main-ruleset.json`).

**Merging from the command line or an agent:** `gh pr merge <number> --squash`. Merge-commit and rebase merges are refused.

## 6. Check the result

Run these with the GitHub CLI signed in as an Admin of the repository. The comments show what a correctly configured repository returns (the same values; key order can differ).

```bash
R=OWNER/REPO
# Merge methods: squash only, branches deleted after merge
gh api repos/$R --jq '{allow_squash_merge,allow_merge_commit,allow_rebase_merge,delete_branch_on_merge,allow_update_branch}'
#   allow_squash_merge true, allow_merge_commit false, allow_rebase_merge false, delete_branch_on_merge true, allow_update_branch false (or true if you turned it on)
# Secret scanning, push protection and Dependabot security updates
gh api repos/$R --jq '.security_and_analysis'
#   dependabot_security_updates, secret_scanning, secret_scanning_push_protection: "enabled"
# Dependabot alerts (and with them the dependency graph): HTTP 204 means on, 404 means off
gh api -i repos/$R/vulnerability-alerts | head -1
# Private vulnerability reporting and automated security fixes
gh api repos/$R/private-vulnerability-reporting      #   {"enabled":true}
gh api repos/$R/automated-security-fixes             #   {"enabled":true,"paused":false}
# CodeQL must stay on advanced setup (the workflow), not default setup
gh api repos/$R/code-scanning/default-setup --jq .state   #   not-configured
# The ruleset is active
gh api repos/$R/rulesets --jq '.[] | {name, enforcement}'  #   {"name":"main-ruleset","enforcement":"active"}
```

The check-runs failure threshold (step 2) has no simple read endpoint; check it on the Advanced Security page. Finally, open any pull request: its checks list should show the six workflow checks, and the Snyk check if you added it, with a **Required** label.
