# Reviewing for a human reviewer

Use when you review someone else's pull/merge request (PR/MR) and a human will read, post or act on your findings.

## Hidden CI gates
- List the pipeline's jobs before giving any verdict. A green pipeline does not prove the gates ran.
- Look for test and schema/migration-check jobs configured as manual and allowed to fail (in CI systems that support manual jobs, e.g. `when: manual` with `allow_failure: true`). They show green without running, and a red result would not block the merge. The same holds for an automatic job that is allowed to fail: open it and read its result, because a green pipeline can hide a failed unit job. A job that itself shows success can also hold a failed test: read its test report (`workflows/run-tests.md` › Green job with a failed test in its JUnit report).
- Play every such gate job (unit tests, schema/migration checks) on the latest merge-result pipeline and wait for the result.
- State in the review which jobs you played and link them.
- When a played job's log is cut at the size cap (4 MiB on GitLab) before the failures, read them from the pipeline's test report instead: the Tests tab, `.../-/pipelines/<id>/test_report?job_name=<job>` in the browser, or `GET /projects/:id/pipelines/:pipeline_id/test_report` through the API.
- Observed once: playing the manual schema-check job found the only blocker of a large MR.

## Claims-vs-code table: checking the author's claims
- Reviewing a teammate's review request: build a claims-vs-code table from their post and the MR description, one row per claim, with the code line and the test that backs it.
- Find the ticket acceptance criterion behind the headline guarantee and confirm a test exercises that exact case (for example "a grant revoked after scheduling is refused at send time"), not only a nearby refusal path.
- Scope creep check: list the behaviour and lifecycle changes the description does not mention (new states, changed defaults, rules that now also hit an existing path), and look for a test for each. Unmentioned and untested changes are findings.
- Mock verifications: when the change adds an overload to a mocked port, check every `verify`/`never()` in the touched tests against the overload the code now calls (see `skills/testing/SKILL.md` Known pitfalls).

## Version-gated CI guards
- Check guards of the form "fixture for version N must not already contain X". They are correct only for versions older than the release that introduces X.
- If the change adds a step that qualifies version N or later, such a guard fires on every run. Ask for a version condition on each forbidden item, matching the guards already in the script, for example `[ "$installed" -lt <N> ] && grep -q <marker> <fixture>`.

## Placing and wording the comment
- Post as a diff note / line comment on the newly added line that triggers the problem, not as a general note.
- Link any other relevant line by permalink (blob URL) at the head commit SHA.
- Match how the team already writes on PRs/MRs: no greeting, a direct statement of what fails and why, then short "Could we/you ...?" asks.
- Reply inside an existing GitLab discussion, not as a new note: `POST /projects/:id/merge_requests/:iid/discussions/:discussion_id/notes`. Find `discussion_id` by listing the MR's discussions and matching the note id.
- Show the full draft to the human first. Post only after their explicit yes (see `rules/human-comment-reply-gate.md` and `rules/external-write-authorization.md`).

## Approving
- Approve only after the human's explicit yes; never approve on your own.
- Pin the approval to the current head commit SHA (the API's sha guard), so a later push cannot silently inherit it.
- Resolve your own thread once the fix is verified at the source and the author has answered.
- Put non-blocking follow-ups in one short top-level note posted with the approval, phrased as asks.
- Accept "by design" answers that cite the contract.
