---
name: environment-diagnose
description: Diagnose local development environment issues across toolchains, auth, Docker, build caches, and project setup; split independent environment surfaces across subagents and synthesize the likeliest root cause. Use when setup, builds, or local services are failing.
---

# Environment Diagnose

Use this skill for local setup and workflow failures.

## When to use
- Builds or tests fail because the environment is misconfigured.
- Local services, containers, auth, or toolchains are broken.
- Repo onboarding or parity with CI needs troubleshooting.

## Parallel fanout
- Once the failing surface is classified, fan out the independent checks immediately by default.
- One subagent inspects build and dependency tooling.
- One subagent inspects Docker, services, and local runtime prerequisites.
- One subagent inspects auth and external integration readiness.
- Keep the final diagnosis and repair plan local.

## Outputs
- Likeliest root cause clusters.
- Concrete repair steps in the safest order.
- Follow-up checks to confirm the fix.

## Known pitfalls

- Treat HTTP 403 on package registries, GitHub web, release downloads, video sites, or Medium from a cloud sandbox as the sandbox's network policy, not a code defect: run best-effort checks there, report them as partial, and run the definitive build and tests on the user's machine. (sig: env-constraint/sandbox-egress-blocks-registries)
- Before saying a local repo or file is unreachable from chat, check the session's connected tools, including a desktop file plugin.
- In the cloud container GraphQL is blocked and the repository is not attached: try `gh pr create` at most once, then use REST (`gh api -X POST repos/<owner>/<repo>/pulls ...`); details in `references/device-bridge.md` › "gh in the cloud sandbox". (sig: env-constraint/gh-graphql-blocked-in-cloud-sandbox)
- When `git checkout` on Windows fails with "cannot rmdir ...: Permission denied", check the ReadOnly directory attribute before blaming symlinks or process handles (both were ruled out in the recorded case): remove junctions as links only (no `/s`), clear ReadOnly on the affected directories, then mark link surfaces with `git update-index --skip-worktree`.
- Before reading missing or empty content as a broken clone, check the branch: `git status`, `git log --oneline --graph --all -15`, and `git rev-list --count HEAD..origin/main`; a nonzero behind count means a lagging checkout, not missing content.
- Running or scanning commands through Desktop Commander on a Windows machine has quoting and output pitfalls (PowerShell versus cmd, truncated output, long-running scans). Never scan a whole drive in one process: one `start_process` per top-level folder, poll with `read_process_output` (timeout at most about 170-175 s), write results to a file. See `references/device-bridge.md` › "Desktop Commander on Windows: long scans".
- When a site is "unreachable", separate three causes before changing anything: the sandbox's network policy, the device bridge, and a browser-side filter. Test from each path and report which one blocked; a `claude-in-chrome` refusal is a tool-level URL filter, not evidence about the site. See `references/device-bridge.md` › "A site will not open for the user".
- A cloud CLI that fails with PERMISSION_DENIED or "cannot set quota project": capture which identity is active, name the exact missing role from the error, prove what already works with a read-only probe, and hand the admin a copy-paste request (principal, role, resource) instead of retrying.
- Before blaming a component for a crash, check that the test copies are not derived from the damaged artifact: build fresh from empty, inside and outside the suspect location, changing one variable at a time. (sig: wrong-assumption/cause-inferred-from-contaminated-copy)
- Cloud session working with a user's PC through a device bridge (file refresh with `cat new > old`, zero-context patch transport, hidden `skills/` and `tool-subagents/`, Windows security gate via Git Bash): see `references/device-bridge.md`. Work only in allowed folders; a refusal on a protected folder is a boundary, not an obstacle; ask the owner for approval before reaching any other folder.
- A cloud CLI that refuses to mint an ID token for a service account with `PERMISSION_DENIED: iam.serviceAccounts.getAccessToken` may be failing on its own impersonation path (observed, version-dependent) rather than on the ID-token permission, `iam.serviceAccounts.getOpenIdToken` (role `roles/iam.serviceAccountOpenIdTokenCreator`; confident). If the caller holds that permission, call the IAM Credentials `generateIdToken` endpoint with the caller's own access token, minting and using the token in one command; if that call returns 403, read what it names: a missing permission on the service account means hand the admin the principal, role and service account instead of retrying, while a disabled API or a request for a quota project is not a missing role and is fixed first. Read `Reauthentication failed. cannot prompt during non-interactive execution.` as an expired login only the user can refresh interactively. Never print, log or save either token: `references/cloud-identity-tokens.md`.
- PermissionError on the first cache read or download, or HTTP 500 on every search request while health checks still pass, in a container started as the host uid: run a long-lived service container as the host user (pass uid/gid through compose) rather than a fixed image uid, so bind-mounted data folders stay writable on Linux; keep root only for one-off commands that write into a root-owned Docker volume. Then also point `HOME` (and any cache dir, such as an embedding-model cache) at a folder that uid can write: a home made by `useradd --create-home` for a fixed image user is mode 0700 and owned by that user, so a container started with `--user <host uid>` cannot read or write its cache there.
- Docker Desktop crashing at start with error 1920 ("The file cannot be accessed by the system") on a `.sock` path usually means an agent shell started it earlier: never run its executable from an agent shell; diagnose and recover with `references/device-bridge.md` › "Docker Desktop crashes after an agent started it".
- A file or backup looks missing from cloud storage: the connector and the device may use different accounts. See `references/device-bridge.md` › "A file looks missing from cloud storage: compare the accounts".
- Google Drive for desktop keeps showing "Can't upload" or "Can't download": read its log and database before you change files; in the one recorded session the causes were dead junctions and a stuck upload with an empty cloud copy. See `references/device-bridge.md` › "Google Drive for desktop on Windows: errors that never clear". On macOS, in one recorded session, a working symbolic link to a folder also failed to upload at every start: same file › "Google Drive for desktop on macOS: a folder link that never uploads".
- A Drive or Calendar connector refuses a move or trash, shows a Google Doc cut short, or finds no old events: these can be tool limits, not missing data. See `references/device-bridge.md` › "Google connectors: limits of the Drive and Calendar tools".
