# Changes that span several services: author and reviewer checks

Checks from review comments on a set of merge/pull requests (MR/PR) that changed access rules in several services together, and on one seed change. Use them when a change adds or narrows an access scope, calls another service for a decision, replays or recovers work, or needs a deploy in more than one place. Also use them in a single service when it touches a shared list of allowed types, a seed or catalogue, a store of person IDs, or an endpoint that is registered only when configured. General checks are in `lessons-from-review-comments.md` (your own change) and `merge-request-review-checks.md` (somebody else's).

## A missing setting must refuse, never widen the scope
- For each setting, route entry or version the access check reads, ask what happens when it is absent, unknown or in log-only mode. The answer must be a refusal. Falling back to the older, wider read is a finding, even if no environment is configured that way today.
- An absent scope is not "all". The caller states "everything" explicitly, and a request with no scope is refused.
- If the service that issues the scope does not send it yet, put the strict refusal behind a setting per environment, and turn it on there once the issuer is live. That setting is a temporary exception: name who turns it on and removes it.
- Test each case: setting missing, unknown version, scope absent.

## Who is listed and who can be selected: one definition
The rule that builds a list and the rule that validates a choice from that list share one definition in code. Two copies drift, and then a person who is shown cannot be selected, or one who is hidden can. Test that every listed item is accepted and that an item outside the list is refused.

## Answers that depend on a token: caching, cursors and test trust
- Send `Cache-Control: no-store`, and `Vary` on the header that carries the token, on every route whose answer depends on it. Set it where the token is read, not by matching paths: the next route is forgotten otherwise.
- A page cursor can carry an ID that the field mask hides. Decode one and look. If it does, encrypt it; base64 or a signature alone still shows the ID.
- A token issuer or key that exists only for tests is not accepted by the production verifier. Wire it in test code, not behind a production setting.

## Refusal reasons: keep them separate
- "There is no value" is not "the value is withheld", and "expired, fetch a new one" is not "never allowed". The caller does something different for each, so each has its own code.

## A dependency's 403 is a refusal, not an outage
- Pass a 403 from a dependency on as a refusal, with no `Retry-After`. Keep "temporary, try again" for timeouts, 5xx and 429. Some APIs signal a rate limit with 403 instead: only that documented case is temporary.

## Missing wiring: park the work instead of retrying
Work that fails because a setting, a route or a credential is missing cannot fix itself between attempts. Park it with the reason and alert, instead of using up its retries.

## Replay of a request: recorded result, but still check expiry and revocation
- A replay returns the recorded result without a second policy decision. It still refuses when that result has expired or was revoked since.
- The first run, and the recovery of one that was prepared but never finished, do check the current policy.
- Test a repeat request for the same item under a new key, with an optional field left out, and from another requester.
- A field that must be present as null is not the same as a missing field. Test both.

## Recovery sweep: cover every tenant the entry path admits
Compare the filter of the background sweep with the condition that lets work in. A tenant admitted by the entry path but skipped by the sweep keeps its stuck items for ever. Use one shared condition, or test with a tenant of each admitted kind.

## Before a feature is called on: deploy order, existing rows, configuration
Before you call a feature on, check its deploy order, its configuration and what happens to existing rows.
- Merged code is not a feature that can be switched on. List every key, issuer and route version it reads, and check that the infrastructure code sets each one in the environment where the acceptance criterion is measured.
- Write the exact deploy order across the services in the description, and what a request gets between two steps.
- Say what happens to rows that already exist: migrated, refused or left as they are.
- A pin to the head of a draft MR is for review only. Merge the source first, then pin its commit on main, before this change merges.

## Endpoint missing from the generated API docs while the check is green
An endpoint that is registered only when a setting is present, or a member marked hidden, can be left out of the generated OpenAPI document. A contract check that compares two generated documents then passes, because both lack it. Generate the document with optional endpoints enabled and hidden members included, and search it for the new route or member by name.

## New routes and required fields: name the caller
- A required request field needs a read that gives its value to the client.
- Name the caller of each new route. When a second design replaces the first, delete the first.

## New store of person IDs: add an erasure test
A new table, cache, log or event that holds person IDs joins the erasure process in the same change. The test writes a row, runs the erasure and reads the store again.

## A seed or catalogue change can move another active pointer
- A seed that only edits a catalogue can also republish derived data, such as each tenant's policy snapshot, and change which version is active. Find every writer of the active pointer: seed service, reconciler, migration, admin route.
- Prove that customised data survives. A custom deny that was active before the seed is still active after it, and still denies.

## A shared definition gains another member type
A shared definition, such as a list of allowed types, gains another member type. When validation accepts only what all listed types have in common, adding a type can silently narrow what is accepted. Compare the common set before and after. If something was lost, say so in the description and the release note, and name the stored items that a new version would now refuse.
