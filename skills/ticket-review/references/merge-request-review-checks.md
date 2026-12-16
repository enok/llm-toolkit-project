# Reviewing other people's merge requests

Checks and posting conventions for a review that a human reviewer will act on, from reviews done in 2026-12. They add to the S1/S2/S3 procedure in `../SKILL.md`; nothing here is posted without the approval gate in `rules/human-comment-reply-gate.md`.

## Before any verdict

- **Play the hidden gates.** Some projects mark test and schema-check jobs on MR pipelines as `when: manual` with `allow_failure: true`: the pipeline shows green although the jobs never ran, and a red result would not block the merge. List the pipeline's jobs, play every manual gate (unit tests, schema or migration checks) on the latest (merge-result) pipeline, wait for the result, and name and link the jobs you played.
- **Map a stack of dependent MRs first.** Write down the merge order, which MR targets another MR's branch (it needs a retarget once its base merges) and which commit pins point at branch heads (they need a re-pin to the merge commit). Put this in the review as numbered steps in merge order.
- **Ask about rollback for each cross-service change.** For example: if the client starts refusing what an older server sends, what happens when the server is rolled back?

## Change-specific checks

- **Version guards in CI.** A guard of the form "the fixture for version N must not already contain X" is right only for versions older than the one that introduces X; when a change adds a step for version N or later, the guard fires on every run. The fix gives each forbidden item the version condition of the release that adds it (for example `[ "$installed" -lt 35 ] && grep -q ...`), matching the guards already in the script.
- **Keyed reads instead of query checks.** When a change replaces query-based conflict checks with reads by primary key or unique index, or relies on a commit-time "already exists" error: open the schema/DDL on the main branch and confirm every index it reads by exists and is UNIQUE (a non-unique index turns the conflict check into a partial one); check that the commit-time error maps to the API's conflict code and that a test pins "no write, one refusal audit row, no extra event".
- **Database tests CI does not run.** Ask the author for local test counts of the database integration classes at the reviewed head SHA. A mock test that pins the read calls is not proof of database behaviour.
- **Routes behind a feature switch.** Check whether the route can do anything with the switch on: default off plus an allowlist or catalogue that ships empty means every call is refused. Ask what turns it on in the first environment and which ticket does it, before counting the related acceptance criterion as covered.
- **Endpoint admission order.** Check that a new endpoint verifies the workload credential and the transaction token before it reads the request body, and that the body read obeys the request deadline. A size cap alone does not bound time: a slow or large body from an unauthenticated caller can hold a worker.
- **Test scope of a feature MR.** Expect focused tests (HTTP tests for the new route, database checks run locally with their counts posted on the MR). Expanding a shared regression suite or route matrix inside a feature MR needs a separate agreement; ask for it to move out rather than review it as part of the feature.
- **Contract bounds.** Compare request header and size bounds and the declared status codes (for example 429 versus 503 on a full admission pool) with the API contract. A timeout answer that can follow a commit should say that a retry with the same idempotency key is safe.

## Posting the findings

- One finding per diff note, on the line that causes it (the newly added line), not one long general note. Count the line number from line 1 of the file at the MR head, and keep it inside the diff: a line counted by eye was off by one and the API answered "Line code can't be blank". Link other relevant lines by blob URL at the head SHA.
- Match how the team writes on MRs: no greeting and no "Good catch" or "Non-blocking:" openers; the problem first, then why it matters, then one concrete ask ("Could we ...?"), in short paragraphs. Show the drafts to the human first and post only after their yes.
- Approve pinned to the current head SHA (the API's `sha` guard), so a later push cannot inherit the approval. Approve the MRs with no blocking point and hold only the one whose question is open.
- Put non-blocking follow-ups in one short top-level note with the approval, phrased as asks; accept "by design" answers that cite the contract. Resolve your own thread once the fix is verified at the source and the author has answered.

## Reading chat for context

- When a web chat (Discord) shows a terms modal over the page, read the DOM (`li[id^="chat-messages-"]`) with page JavaScript; never click through terms on the user's behalf.
