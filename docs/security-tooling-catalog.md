# Security tooling catalog

Which external security tool covers which layer of a project that uses
AI-generated code, how this toolkit uses it, and what it must never be used
for. `rules/security-check-required.md` stays the mandatory gate; this
catalog says where each extra tool fits and what it takes to adopt one.

Source of the shortlist: a public post on open-source security tools for
AI-generated code (12 repositories plus two reader suggestions), checked
against what this toolkit runs. Last checked on 2026-12-29.

## Adoption rules

- **Pin what you install.** Install by an exact version and verify a published
  checksum, the way `.github/workflows/validate.yml` installs gitleaks. Do not
  follow a moving branch or a `latest` tag, and pin GitHub Actions by commit SHA.
- **AI-backed tools need a data-flow review first.** Strix, Codex Security,
  Claude Code Security Review and agent audit skills send code or findings to a
  model provider. Before a pilot, record which provider receives what, under
  which account, and whether that is allowed for the repository.
- **Third-party skills go through intake.** Import an agent skill only through
  `skills/external-skill-intake/SKILL.md` (SkillSpector, LLM-surface scan, trust
  check on the source URL). Never install one straight into a tool folder.
- **Dynamic and offensive tools only against targets you own.** Nuclei, Strix
  and PyRIT send attack traffic. Run them only against local or staging targets
  that you own or have written authorization to test, never against production
  or third-party hosts, and treat a run against a shared environment as an
  external write (`rules/external-write-authorization.md`).
- **A scanner finding is a ticket, not a merge block, unless the gate says so.**
  Decide per project which severities block a merge and who owns the backlog;
  otherwise teams learn to click "ignore".

## Coverage by layer

| Layer | Tool | Upstream | Status in this toolkit | How to run |
| --- | --- | --- | --- | --- |
| Secrets in files | gitleaks | gitleaks/gitleaks | **Gate** (CI + local) | `scripts/security-check-toolkit.sh` |
| Secrets in files and git history, with live-key verification | TruffleHog | trufflesecurity/trufflehog | **Gate** (CI + local) | gate scans the files, the full git history and the commits of the change, failing on any finding |
| Insecure code patterns | Semgrep | semgrep/semgrep | **Gate** (CI + local) | gate runs `semgrep scan --config auto` |
| Vulnerable packages, IaC and container misconfiguration, secrets | Trivy | aquasecurity/trivy | **Gate** (CI + local) | gate runs `trivy fs` and `trivy config`, failing on `MEDIUM` or higher |
| Dependency vulnerabilities, SBOM | osv-scanner, pip-audit, syft, grype | google/osv-scanner, pypa/pip-audit, anchore | **Gate** | gate |
| Malware in files or user uploads | ClamAV | Cisco-Talos/clamav | **Gate, optional** (runs when `clamscan` and its signature database are present) | gate runs `clamscan --recursive --infected` on the scoped paths; for apps that accept uploads, scan uploads server-side too |
| Agent skills hiding prompt injection or data exfiltration | SkillSpector | NVIDIA/SkillSpector | **Gate** for new or changed skills | `scripts/validate-skills-with-skillspector.sh` |
| Prompt-injection text in rules, workflows, docs | toolkit scanner | this repo | **Gate** | `scripts/scan-llm-surface-security.py` |
| Security review of each pull request by an LLM | Claude Code Security Review | anthropics/claude-code-security-review | **Optional, per project** | GitHub Action on pull requests; needs a model API key stored as a repository secret; pin the action by SHA |
| Finding and auto-fixing vulnerabilities with an agent | Codex Security | openai/codex-security | **Candidate** (evaluate before use) | review its fix as any other diff; it never replaces the gate |
| Turning a coding agent into a repo-wide auditor | Cloudflare security-audit-skill | cloudflare/security-audit-skill | **Candidate** for import | only via `external-skill-intake`; until then use `workflows/security-report.md` |
| Known-vulnerability scan of running apps and servers (DAST) | Nuclei | projectdiscovery/nuclei | **On demand**, authorized targets only | e.g. `nuclei -u https://staging.example.test`; pin the template version used in the report |
| Agentic penetration test with proof-of-concept exploits | Strix | usestrix/strix | **On demand**, authorized local or staging targets only, after data-flow review | follow upstream docs; keep its output as evidence in the security report |
| Red-teaming LLM applications (jailbreaks, prompt injection) | PyRIT | Azure/PyRIT | **On demand** for projects that ship an LLM feature | run against your own endpoint and test keys; record attack sets and results in the report |
| Making binaries and JS bundles harder for agents to reverse-engineer | Blind LLM Agents | qybaihe/bla | **Not adopted** | obfuscation is not a security control for this toolkit, and the source is unvetted |

Reader suggestions not yet evaluated: Lagune (wellwelwel/lagune, security
learning across the development cycle) and Kodus (kodustech/kodus-ai, AI pull
request review with bring-your-own-key). Evaluate them with the adoption rules
above before listing them as candidates.

## Where each tool plugs in

- **Every change:** `rules/security-check-required.md` and
  `scripts/security-check-toolkit.sh`. Missing optional scanners are reported as
  skipped, never as passed.
- **Security report or audit:** `workflows/security-report.md` uses the gate
  output plus, when the scope includes a running service or an LLM feature, a
  Nuclei, Strix or PyRIT lane against an authorized target.
- **New or imported skills:** `skills/external-skill-intake/SKILL.md`.
- **Install commands per OS:** `scripts/bootstrap-dev.sh`,
  `scripts/bootstrap-dev.ps1` and the Windows section of
  `rules/security-check-required.md`. ClamAV is a manual install
  (`brew install clamav`, then `freshclam` for the signatures).
