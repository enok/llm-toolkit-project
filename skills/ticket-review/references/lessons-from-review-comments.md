# Lessons from review comments: author's self-check

Checks drawn mostly from review comments on about thirty merge/pull requests (MR/PR) of one backend team, plus a few lessons from closing that work. Run it before coding, and again before marking a change ready. Checks for reviewing somebody else's change are in `merge-request-review-checks.md` and `reviewing-for-a-human-reviewer.md`.

## Learn from every review comment
- After each review round, turn each valid comment into one checkable line in the project's own lessons file (project memory or knowledge base), with a link to the comment. If the line already exists, add the new MR to it: a repeated line is the one to fix first.
- Read that file before coding, before asking for review and before reviewing. Project names and links stay in the project; only the general form comes to this toolkit.

## Shared test suites: ask before expanding them
Leave shared regression suites, inherited test base classes and route matrices as they are on the main branch unless the change was agreed. Cover the behaviour with focused tests, or propose the integration test as its own MR. An agreed new test uses its own data and is safe to run in parallel.

## Database reads: select only what the caller uses
- For every new or reused store call, list the columns the caller reads and select only those. A state check does not load the full row.
- Put the type, the state and the page limit in the query. Collecting everything and filtering in application code is a finding.
- If one more stored column lets the index answer alone, add it before the schema ships; later it needs another migration.
- Items on one page that share a parent read the parent once, not once per item.

## Retries and background sweeps: one bad item must not block the rest
Write a test for each: an input that never arrives, a source confirmed missing, one tenant paused or full in a mixed batch, a transaction that always fails, and an item that is already done. Do not count an attempt against an item that was never tried.

## A new test must be able to fail
- Run the new assertion against the old code, or break the code, and see it fail. Check that it is not already true before the step under test.
- A fake service answers in the real service's format, copied from the code that produces it. A fake that returns what the client expects hides the bug.
- Compare values exactly. Normalising whitespace before the comparison lets a real difference pass.

## Claims in descriptions, comments and contracts: trace each to the code
Before writing "X already reaches Y", "never twice" or "answers unknown", open the path and confirm it. Reviewers check these sentences line by line.

## Version, seed and schema numbers after a rebase
Search the whole repository for the old number: config comments, every README, code comments, test pins and fixture hashes. Check open MRs as well as the main branch for the next free number.

## Values that expire
For a new operator or a new input: what happens when either side is stale, and what ends a cached "allow" when the fact behind it ends? Cover every evaluation path.

## Schema change: rollout and recovery
Write the deploy order, the revision to recover to if the rollout stalls after the migration, and whether the previous version can still start on the new schema.

## Cache keys and dependency lists must be complete
A cache key includes every file that changes the result, build-wrapper settings included. Some build tools resolve a separate build classpath that the plain dependency list does not show: compare the framework's own dependency tree before and after.

## Plan evidence that needs live traffic early
When an acceptance criterion needs a measurement in a live environment, check on day one that a test identity, its keys and its permission exist there. Observed once: neither existed at the end, so the criterion closed unproven. Measure from the start to the end that the criterion names, setup included. Keep a criterion open until its evidence is recorded, and get the owner's agreement before rewording it.

## A closing report claims only what was read back
Every "done", count and time in a closing package comes from reading the source again after the change. Take message times from the message's own timestamp (a Slack link's `p<digits>` is the epoch time in microseconds), not from memory.

## Never write a whole document from memory
When a tool replaces a whole document, read the current or reviewed file first and send that text. Do not start the read and the write in parallel: the write then goes out before the read returns.
