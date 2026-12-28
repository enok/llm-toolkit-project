# Reviewing other people's merge requests

Checks and posting conventions for a review that a human reviewer will act on, from reviews done in 2026-12. They add to the S1/S2/S3 procedure in `../SKILL.md`; nothing here is posted without the approval gate in `rules/human-comment-reply-gate.md`.

## Before any verdict

- **Hidden manual gates, version guards, comment placement and pinned approval** are in `reviewing-for-a-human-reviewer.md`; apply it first. The items below add to it.
- **Map a stack of dependent MRs first.** Write down the merge order, which MR targets another MR's branch (it needs a retarget once its base merges) and which commit pins point at branch heads (they need a re-pin to the merge commit). Put this in the review as numbered steps in merge order.
- **Vendored copies of a file from another open MR.** When one MR copies a file byte for byte from another still-open MR (for example a schema pinned to that MR's head), every later change to the source must also reach the copy: re-pinning to the source MR's merge commit is not enough, the copied bytes must be refreshed too. Write this into the review as a merge-time step.
- **Ask about rollback for each cross-service change.** For example: if the client starts refusing what an older server sends, what happens when the server is rolled back?

## Change-specific checks

- **Keyed reads instead of query checks.** When a change replaces query-based conflict checks with reads by primary key or unique index, or relies on a commit-time "already exists" error: open the schema/DDL on the main branch and confirm every index it reads by exists and is UNIQUE (a non-unique index turns the conflict check into a partial one); check that the commit-time error maps to the API's conflict code and that a test pins "no write, one refusal audit row, no extra event".
- **Database tests CI does not run.** Ask the author for local test counts of the database integration classes at the reviewed head SHA. A mock test that pins the read calls is not proof of database behaviour.
- **Routes behind a feature switch.** Check whether the route can do anything with the switch on: default off plus an allowlist or catalogue that ships empty means every call is refused. Ask what turns it on in the first environment and which ticket does it, before counting the related acceptance criterion as covered.
- **Endpoint admission order.** Check that a new endpoint verifies the workload credential and the transaction token before it reads the request body, and that the body read obeys the request deadline. A size cap alone does not bound time: a slow or large body from an unauthenticated caller can hold a worker.
- **Test scope of a feature MR.** Expect focused tests (HTTP tests for the new route, database checks run locally with their counts posted on the MR). Expanding a shared regression suite or route matrix inside a feature MR needs a separate agreement; ask for it to move out rather than review it as part of the feature.
- **Contract bounds.** Compare request header and size bounds and the declared status codes (for example 429 versus 503 on a full admission pool) with the API contract. A timeout answer that can follow a commit should say that a retry with the same idempotency key is safe.
- **Retryable or not.** A failure that a retry cannot fix must not use a "temporary, try again" status, and a new refusal needs its own named code in the contract.
- **New limits.** Check that a tenant already above a new limit can still update what it has, that a new cap does not shorten a configured route timeout, and that a size budget drops optional facts before required ones.
- **Replays.** A replayed request returns the recorded result and does not decide again, but still checks expiry and revocation (`multi-service-change-checks.md`).
- **Access scope, several services, seeds, person IDs, config-gated endpoints or shared type lists.** Apply `multi-service-change-checks.md`: missing settings, refusal reasons, recovery sweeps, deploy order, seeds.
- **Idempotency key on a start route.** The contract says what a retry answers (`lessons-from-review-comments.md`).
- **Clocks.** A time check between two services allows a small skew.
- **Contract text.** It states what the operation does, not how one deployment is configured or "not enforced yet". Ids use the owner's pattern with a rejection example, and a shared version reference stays a reference.
- **Pinned hash of a live fixture.** Ask for a small frozen vector instead of a new hash value (`skills/testing/references/guide.md` › Pinned hash of a live fixture).
- **Read the contract before posting an ask.** Behaviour that looks like a gap can be required there. Name exactly which requests are affected.

## A gate: which thresholds can fail with the default settings
For a change that adds a gate, list each threshold with its default value and say whether it can fail a run at all. One that is unset, null, or compares a count that is always zero for this kind of input never fails. Then take the main risk that the gate exists for, and check that a run showing it fails with the defaults. If it passes, ask for a default, or for the owner's decision to rely on another control.

## A contract cites an owner decision: find it on the ticket
When a contract or description cites an owner's decision, look for that decision on the ticket. If it is not there, ask the author to record it, with who decided and when. A date in the contract alone cannot be checked later.

## Posting the findings

Placement, wording and approval rules are in `reviewing-for-a-human-reviewer.md`. Extra details:

- One finding per diff note (GitLab diff note / line comment). Count the line number from line 1 of the file at the MR head and keep it inside the diff.
- No "Good catch" or "Non-blocking:" openers; problem first, then why it matters, then one concrete ask, in short paragraphs.
- On a stack, approve the MRs with no blocking point and hold only the one whose question is open.
- After the author pushes answers, re-check the approval state of every MR in the stack one by one: repositories differ (observed once: one cleared the approval on a docs-only push, three kept it). Re-approve only where it was cleared, pinned to the new head, and resolve your own threads when the answers cover them.

### GitLab diff note error "Line code can't be blank"

The API answers "Line code can't be blank" when a diff note's line number is outside the diff or wrong: a line counted by eye was off by one. Count from line 1 of the file at the MR head and pick a line the diff adds or shows.

### GitLab refuses a line note when the file's diff is too large

The error is the same ("Line code can't be blank") although the line is correct. Put the note on a smaller file of the same MR that shows the same text, such as a bundled copy, and name the real file and line in it.

### One note of a batch failed: read back before retrying

When one note of a batch fails, the notes before it are already posted. Read back what was created before you retry, and send only the missing ones.

## Reading chat for context

- When a web chat (Discord) shows a terms modal over the page, read the DOM (`li[id^="chat-messages-"]`) with page JavaScript; never click through terms on the user's behalf.
- Long scroll-up loops in page JavaScript can freeze a web chat tab: read only the messages already loaded, and open a fresh tab for older history instead of looping.

## Posting to team chat

- Cross-posting the same team message to two chat apps, each copy linking to the other: post first on the app whose messages you can edit, then post the twin ending with a link to the first, then edit the first to add the twin's link.
- Check a post or edit against the app's own message object (mentions count, embeds count, edited flag, exactly one copy of the text), not against what the compose box showed.
