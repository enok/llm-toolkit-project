---
name: "security-best-practices"
description: "Perform language and framework specific security best-practice reviews and suggest improvements. Trigger only when the user explicitly requests security best practices guidance, a security review/report, or secure-by-default coding help. Trigger only for supported languages (Python, JavaScript/TypeScript, Java); for other languages, fall back to the generic guidance path. Do not trigger for general code review, debugging, or non-security tasks."
license: MIT
metadata:
  author: dev-tools
  version: "1.0.0"
---

# Security Best Practices

## Overview

This skill identifies the languages and frameworks used by the current context, then applies security best practices specific to those stacks. It can write new secure-by-default code, passively detect major issues while working, or produce a formal security report with prioritized findings and fix guidance.

If the user explicitly asks for an OWASP review, OWASP Top 10 assessment, or a formal security findings report, prefer `security-report` as the primary workflow entrypoint and use this skill as a supporting source of stack-specific secure-default guidance.

## Workflow

The initial step is to identify ALL languages and ALL frameworks in scope. Focus on the primary core frameworks. Often you will want to identify both frontend and backend languages and frameworks.

Then check this skill's `references/` directory, but only when that directory is present — this skill currently ships without bundled reference files, so it usually is not. When references exist, filenames follow `<language>-<framework>-<stack>-security.md`, plus `<language>-general-<stack>-security.md` for framework-agnostic guidance; for a web application, check reference documents for BOTH frontend and backend.

When no matching reference exists (the default), take the generic path: apply the built-in guidance below together with the relevant language best-practices skills, plus well-known security best practices for the language and framework.

## Operating Modes

1. **Secure-by-default code** — Use the guidance to write secure code from this point forward. Useful when starting a new project or writing new code.

2. **Passive detection** — While working in the project, flag critical vulnerabilities or major security guidance violations. Focus on the highest-impact issues.

3. **Security report** — When explicitly asked, produce a full report describing where the project fails to follow security best practices. Prioritize by severity and urgency. Offer to work on fixes.

## Workflow Decision Tree

- If the language/framework is unclear, inspect the repo to determine it and list your evidence.
- If matching guidance exists in `references/`, load only the relevant files and follow their instructions.
- If no matching guidance exists, apply known best practices but note that concrete guidance is not available.

## Overrides

Projects may have cases where they need to bypass or override certain best practices. Pay attention to specific rules and instructions in the project's documentation and prompt files. When overriding a best practice, you MAY report it, but do not argue. Suggest adding documentation about the bypass.

## Report Format

When producing a formal security findings report, defer to the `security-report` workflow. Default to `docs/security/<repo-or-dir-name>-security-report.md`.

The report should have:
- Short executive summary at the top
- Sections delineated by severity
- Focus on the most critical findings
- Numeric IDs for all findings
- One sentence impact statement for critical findings
- Line numbers for all code references

After writing the report file, summarize the findings to the user and tell them where the report was written.

## Fixes

When producing fixes:
- Fix one finding at a time
- Add concise comments explaining the security best practice and why it matters
- Consider regressions — insecure code is often relied on for other reasons
- Follow the project's normal change and commit flow
- Run normal testing flows to confirm no regressions
- Inform the user of second-order impacts before making changes

## General Security Advice

### Avoid Using Incrementing IDs for Public Resource IDs

When assigning an ID for a resource exposed to the internet, avoid small auto-incrementing IDs. Use UUID4 or random hex strings instead to prevent enumeration.

### A Note on TLS

While TLS is important for production, most development work will be with TLS disabled or provided by a proxy. Be careful about reporting lack of TLS as a security issue. Also be careful with "secure" cookies — they should only be set if the application will actually be over TLS. Provide an env flag to override when needed. Avoid recommending HSTS without understanding the lasting impacts.

## Known pitfalls

- semgrep CLI broken, or a security gate reporting semgrep as a skipped scanner in CI: install semgrep in its own virtualenv. semgrep pins click and opentelemetry tightly, and installing another tool into the same environment can move them and leave the semgrep CLI broken, which a gate then reports as a skipped scanner.
- Python lock files not vulnerability-checked by syft, grype or `trivy fs`: these only recognise Python dependency files named `requirements.txt`, so hash-locked lock files with another name (`*.lock`, `requirements.lock`) are never checked by them. Scan those with osv-scanner, naming each file and its format: `osv-scanner scan source --no-resolve -L requirements.txt:<path>`.
- Folder scanners such as trivy, syft and grype also read gitignored files (from their configuration, not tested in a run): create the scanners' virtualenv outside the scanned repository and write scan output elsewhere, or they report on the virtualenv's packages and on their own output.
- osv-scanner `[[IgnoredVulns]]` also matches an advisory's aliases (a CVE id ignores the matching GHSA/PYSEC): keep one accepted-advisory list and let it serve both pip-audit and osv-scanner.
- GitHub dependency-review action fails with HTTP 403 Forbidden: enable the repository's dependency graph in its settings first; the action cannot run until then.
- `RUN pip install pkg==x` in a Dockerfile is invisible to osv-scanner, grype, `trivy fs` and pip-audit: pin the image's Python packages in a hash-locked requirements file and audit that file.

## grype: config file extension and ignore rules without an expiry

- grype reads a config file passed with `--config` only when its name ends in `.yaml`. A temporary file without that extension does not work: create a temporary folder and write `grype.yaml` in it.
- A grype ignore rule has no expiry date. Keep the review-by date in your own accepted-advisory list, generate the grype config from the lines whose date is still ahead, and run with `--fail-on <severity>`, because without it grype exits 0 whatever it finds. An expired exception at or above that severity then fails the scan again.

## Related Skills

- **python-best-practices**, **js-ts-best-practices** — language-specific patterns
