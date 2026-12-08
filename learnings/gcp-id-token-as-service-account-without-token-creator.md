---
title: Get an ID token as a GCP service account with only the ID-token permission
category: toolchain
created: 2026-12-08
tags: [gcloud, gcp, impersonation, id-token, generateIdToken, iamcredentials, cloud-run, reauthentication]
---

# Problem
A person had been granted permission to mint ID tokens for a service account (to call a Cloud Run service as that account), but not Token Creator. The standard command failed.

# Failed Approaches
- `gcloud auth print-identity-token --account=<user> --impersonate-service-account=<sa> --audiences=<url>` failed with `PERMISSION_DENIED: iam.serviceAccounts.getAccessToken`: gcloud impersonation first fetches an access token for the service account, which the ID-token permission alone does not allow.
- Running gcloud non-interactively after the user's login had expired failed with "Reauthentication failed. cannot prompt during non-interactive execution."

# Solution
- Use the user's own access token and call the IAM Credentials API directly:
  `CALLER_TOKEN=$(gcloud auth print-access-token --account=<user> --impersonate-service-account="")`, then
  `curl -fsS -H "Authorization: Bearer $CALLER_TOKEN" -H "Content-Type: application/json" -d '{"audience":"<service-url>","includeEmail":true}' "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/<sa>:generateIdToken" | jq -er .token`.
  `--impersonate-service-account=""` turns off any impersonation set in the gcloud config.
- Keep tokens in shell variables only; never print or save them; unset them after use.
- When gcloud asks for reauthentication, the user has to run `gcloud auth login <account>` interactively; an agent cannot do it.
- Send the ID token in the header the target service expects; a service behind a proxy may read dedicated headers instead of `Authorization` (check the service's own instructions).

# Why
`generateIdToken` is authorized by the ID-token permission on the service account; gcloud's impersonation path needs `getAccessToken` as well.
