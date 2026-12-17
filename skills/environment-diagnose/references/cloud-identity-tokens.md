---
title: Cloud identity and ID tokens for service accounts
tags: [environment-diagnose, cloud, auth, identity, id-token, service-account]
---

# Cloud identity and ID tokens for service accounts

Detail for the Known pitfalls in `SKILL.md`. Covers minting an ID token as a service account when the caller holds only the ID-token permission, and reauthentication failures in non-interactive runs.

## Two tokens, two handling rules

- Caller access token: the logged-in user's own short-lived credential. It authorizes the call to the IAM Credentials API and nothing else. Never reuse it for the target service, and never send it anywhere but that API.
- ID token: minted for one service account and one audience (the target service). It goes only to that service, only for the call the user asked for.

Both are credentials. Do not print, log, echo, decode-and-display, redirect to a file or otherwise save either one (the minting response included), and do not put either on a command line, where another process can read it.

## Mint an ID token as a service account without the token-creator role

Identifiers, with confidence: the permission `iam.serviceAccounts.getOpenIdToken` and the role `roles/iam.serviceAccountOpenIdTokenCreator` that grants it (confident; the broader `roles/iam.serviceAccountTokenCreator` also covers it). The error text `iam.serviceAccounts.getAccessToken` is copied from the observed failure.

Observed with the CLI version in the recorded case (version-dependent, so check yours): `gcloud auth print-identity-token --account=<user-account> --impersonate-service-account=<service-account> --audiences=<service-url>` failed with `PERMISSION_DENIED: iam.serviceAccounts.getAccessToken`. The error shows the CLI asked for an access token for the service account first, which a caller holding only the ID-token permission lacks. Other versions may take a different path. <!-- llm-surface-security: allow (names the gcloud print-identity-token command in an error report; nothing is printed or sent) -->

Call the IAM Credentials API directly with the caller's own access token instead. Mint and use in one command, so no token has to survive between tool calls (each call is often a fresh shell, and a variable set in one call is gone in the next; the recovery of printing or saving the token to carry it over is the failure to avoid):

```bash
ID_TOKEN=$(
  CALLER_TOKEN=$(gcloud auth print-access-token --account=<user-account> --impersonate-service-account="") &&  # llm-surface-security: allow (feeds the pipe below; never shown or saved)
  printf 'Authorization: Bearer %s\n' "$CALLER_TOKEN" |
  curl -fsS -H @- -H "Content-Type: application/json" \
    -d '{"audience":"<service-url>","includeEmail":true}' \
    "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/<service-account>:generateIdToken" |
  jq -er .token
) && printf 'Authorization: Bearer %s\n' "$ID_TOKEN" |
  curl -fsS -H @- "<service-url>/<path>"
unset ID_TOKEN CALLER_TOKEN
```

- `curl -H @-` reads the header from stdin and `printf` is a shell builtin, so neither token appears in a process list. Never write `-H "Authorization: Bearer $TOKEN"` on the curl line. Reading headers from stdin needs curl 7.55.0 or newer, released in 2017 (version from my recollection; unverified here). Run `curl --version` first: if it reports an older build, `@-` may be taken as something other than stdin and the header silently not sent, so do not run the command as written; ask the user for a newer curl rather than moving the token onto the command line.
- Do not add `curl -v`, `--trace`, `set -x`, `bash -x` or `echo` while debugging: they echo the request, headers included. This overrides the general advice in `rules/command-safety.md` to inspect sent bytes with `curl -v`; for these tokens, test with a request that carries no token, or compare only the status code (`-o /dev/null -w '%{http_code}'`).
- Keep the service response on the terminal or filter it with `jq`; do not pipe it to a file kept as evidence. If the service response itself could contain a token, stop and ask.
- Treat any command that touches either token under `rules/command-safety.md`: review it before running, and keep mint and use in the same call.
- `--impersonate-service-account=""` switches off any impersonation set in the CLI config, so the call is authorized as the caller (widely used; confirm on your version). The IAM Credentials API must also be enabled on the project the call is billed to, and a user credential may need an `x-goog-user-project` header naming that project. Using that header probably also requires the caller to hold the `serviceusage.services.use` permission on that project (reviewer's recollection, unverified). A 403 that names a disabled API or asks for a quota project is this case, not a missing role, and is fixed first.
- The audience is the service URL with no path for Cloud Run style services; a service behind IAP expects the OAuth client ID instead. Ask the service owner if unsure.
- The target may read the ID token from a header other than `Authorization`. Example: Cloud Run accepts `X-Serverless-Authorization: Bearer <id-token>` when `Authorization` is already used by something upstream, such as a proxy or a second credential. Find the right header from the target's own documentation or its owner. Do not guess by trying headers with a live token.
- `Reauthentication failed. cannot prompt during non-interactive execution.` means the caller's login has expired: ask the user to run `gcloud auth login <user-account>` interactively, because an agent cannot answer that prompt.

## When the direct call also fails

Read the 403 or `PERMISSION_DENIED` from the `generateIdToken` call itself before acting. If it names a missing permission on the service account (`iam.serviceAccounts.getOpenIdToken`), the caller lacks the ID-token permission, and the fix is a grant, not a workaround. If it names a disabled API or asks for a quota project, it is the case in the bullet above: fix that first, and do not ask for a role. If it names neither, stop and ask rather than guess. For the grant case, capture the active identity (`gcloud auth list`, no tokens involved), then hand the admin a request naming the principal (the caller), the role `roles/iam.serviceAccountOpenIdTokenCreator` (permission `iam.serviceAccounts.getOpenIdToken`), and the resource (the service account `<service-account>`). Do not retry.

## Why

`generateIdToken` is authorized by the ID-token permission on the service account. In the observed case the CLI's impersonation path needed `getAccessToken` on top of it, which a caller granted only the ID-token permission does not have.
