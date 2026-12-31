# Sync run state: what a later scheduled run must see

Detail for the Known pitfalls in `workflows/knowledge-base-sync.md`. The sync is a scheduled routine, so every run starts without memory of the last one. State that exists only on the machine, or only in a side document, is invisible to the next run's preflight unless the preflight is told to look for it. Evidence labels are kept exactly: "observed", "observed once", "tested once", "predicted, not observed", "untested", "candidate".

## Contents

- [An unposted local sync commit](#an-unposted-local-sync-commit)
- [Finished work parked in a side document](#finished-work-parked-in-a-side-document)
- [Keep a small sync cheap](#keep-a-small-sync-cheap)
- [Overlapping runs of one routine](#overlapping-runs-of-one-routine)
- [Another open pull request already carries the rolling branch](#another-open-pull-request-already-carries-the-rolling-branch)
- [The first tasks table prints late or incomplete](#the-first-tasks-table-prints-late-or-incomplete)
- [The rolling branch moved during the run](#the-rolling-branch-moved-during-the-run)
- [A full re-index does not reach new commits](#a-full-re-index-does-not-reach-new-commits)
- [A novel verdict can miss a lesson buried in a long list](#a-novel-verdict-can-miss-a-lesson-buried-in-a-long-list)
- [A stale worktree still holds the rolling branch](#a-stale-worktree-still-holds-the-rolling-branch)
- [`kb.py scheduled-run` in a here-document reads the rest of the script](#kbpy-scheduled-run-in-a-here-document-reads-the-rest-of-the-script)

## An unposted local sync commit

Problem: a sync that cannot push (no credential on the machine) ends with its commit only on the local rolling intake branch. Nothing records that state where the next run decides whether there is work: the inbox items stay pending, no pull request exists, and Phase 5 starts by removing the earlier worktree and re-creating the branch from the default branch with a reset.

- Predicted, not observed: a run that resets the branch drafts and validates the same items again and orphans the earlier commit, on every run until the owner signs in.
- Observed in two later runs: the local branch was ahead of the default branch, had no remote counterpart and no pull request, and the default branch had not moved (it was an ancestor of the local branch). Both runs kept the branch instead of resetting it. The second read the inbox names listed in the commit message, treated those items as in flight, ran the intake check on every item, and added new commits on top. The branch stayed a fast-forward of the default branch; the push was attempted once and reported with its command.
- Candidate fix, untested as a written workflow step: in preflight, when the local rolling branch is ahead of the default branch and has no remote counterpart, treat the inbox items named in its commit message as in flight, skip drafting them, repeat the push probe, and only push (when the standing authorization is recorded) or report the push command. Reset the branch only when it is an ancestor of the default branch.
- Interim practice, used once: list the covered inbox names in the commit message and keep a patch file of the commit outside the repository.
- Untested limits: the default branch moving between runs (the local commits would need a rebase, or a fresh branch with a cherry-pick); a covered inbox item changing after its commit; a branch whose commit messages do not list the inbox names.
- Observed: items whose destination file is not on the default branch yet were deferred and stay pending, so every later run meets them again. Candidate, untested: a recorded deferral list that the preflight reads, so they are not classified again.

## Finished work parked in a side document

Rule: a run that parks finished work (drafts, checksums, a state description) in a side document must leave a pointer where the next run's preflight looks, and the next run reads the routine's hand-off documents before it drafts anything.

Observed once: a scheduled sync lost its connection to the machine after three drafts had been validated and before anything was written, so it parked the drafts with checksums in one document and described the state in a second. The next run's stored prompt and preflight listed the inbox, the run log, the pull request, past chats and memory as sources, but not those documents, and the status command showed nothing about them. That run did not open them, drafted and validated the same three items again (six review lanes plus one refinement round each), committed its own versions, and found the parked drafts only while writing its report. Nothing wrong reached the repository, but the drafting cost was paid twice and the parked drafts were superseded.

Happy path, not yet tested:

- Name the hand-off document in the stored prompt as the first thing to read.
- Or keep the parked state in the routine's own scratch area, where the status command or preflight already looks: a state file next to the worktree, or a marker on the inbox item.
- Agent side: when a session lists documents that the same routine wrote earlier, read them before deciding there is work.

## Keep a small sync cheap

Problem (observed once): a run that promoted two short notes took 45 turns and 17 minutes. It ran the full validators, edited the text again after an independent review, and ran them a second time; it built a clean checkout of the default branch to compare test failures; it measured search distances twice with a hand-written script; and it polled long commands every few seconds.

Limits for a run with few items (written from that log, not yet measured):

- Order: draft, independent review, corrections, then the validators once. Run them again only when a later edit changes a file.
- One lane drafts all the notes, not one lane per note. The independent review stays: it gets the request, the acceptance criteria, the diff and the source paths, and may open any file it needs to check them.
- Build a clean checkout of the default branch only for a test failure that the previous run record did not already list as failing there with the same test and message.
- Do not tune wording to search distances. One `kb.py search` per item after indexing is enough.
- Start a long command once, write its output to a log, and wait with one long timeout. Print only the failures and the summary.
- When the push probe of Phase 0 fails and the pending items are already in a local commit, do not draft them again. Handle any other new item, run any validation not yet recorded as passed, and report the push command.

## Overlapping runs of one routine

General guidance (single-run guard, mtime guard, integrity audit): `workflows/automation-maintenance.md` › "Catch-up runs and overlapping sessions". Only what is specific to the sync is here.

Observed once for the sync, and a second observation of overlap overall (a different routine and trigger from the first): two runs of the same routine were active within one minute of each other, because the earlier run's slot was delivered about two hours late and started just before the next slot; the cause of the late delivery is not known. Both did the same pre-check and source comparison, each stored a watermark (the later value won), and both went on to add the same dated section to the shared state file kept next to the worktree. No damage: neither had anything to write to the repository, and the second edit of the state file stopped by itself because its script asserted that the anchor line matched exactly once before writing, and the first run had already changed that line. The decision phase was paid for twice.

Risk when there is work: two writers in one worktree and on one rolling branch, the same inbox item distilled twice, two commits for the same items, and a watermark stored by a run that did not handle the records.

Proposed, not implemented, not tested:

1. The first step after the pre-check reads a run marker in the scratch folder (run id and start time). A marker younger than the expected length of a run means another run is active: report that and stop without writing anything.
2. Otherwise write the marker, and remove it as the last step.
3. Keep every edit of a shared state file anchored and idempotent (assert the anchor matches exactly once before writing).
4. Store the watermark only after the records were handled (already Phase 10 step 1).

## Another open pull request already carries the rolling branch

Phase 0 handles three states: an open pull request for the rolling branch, a merged one, and none. A fourth is not covered: no pull request exists for the rolling branch, but a different open pull request already contains it. Read literally, the workflow would open a second pull request whose whole diff is a subset of the first. Observed in one run only.

Proposed happy path (untested as a workflow step): list open pull requests, then for each head run

```bash
git merge-base --is-ancestor <rolling-branch-tip> <other-pull-request-head>
```

If it exits 0, record that pull request as the carrier and treat the inbox items named in the rolling branch's commits as in flight; add no commit and open no pull request; re-evaluate when the carrier merges or closes.

Untested: a carrier merged by squash (there the same test run on the rolling branch against the default branch would fail); a carrier closed without merging, where opening the usual pull request is expected.

## The first tasks table prints late or incomplete

Problem: the stored prompt tells a run to read the contract files and then print; the Phase 0 step and the state file both say print first, but were read in that same batch, too late (observed once). The first print was late in 3 runs, including the first run after the step was added. Signatures: `quality-defect/first-tasks-table-printed-after-work-had-run` (late in 3 runs) and `quality-defect/uniform-model-column-in-first-tasks-table` (2 runs: one tier on every row; a role word as Model/Effort, no manifest, no footer rows, SLA not in HH:MM).

- Observed once: the first print was complete; its shape came from the state file's list of print parts and the previous run's persisted table, and it passed `scripts/check_tasks_table.py` (0 fail, 0 warn) before printing.
- Tested once: a two-row table with the second signature's defects fails the checker with exit status 1.
- Observed once, the run that printed a complete first table persisted it, ran the checker, then printed. Untested as a written step: that sequence, and correcting the table in the next print, with a note, if later reads change it.
- Candidate, not tested: carry the print order in the stored prompt, since it must hold before the first reads. Changing a stored prompt is the owner's decision; a run does not change it.

## The rolling branch moved during the run

Observed once: while a run drafted and validated text against the head of the rolling pull-request branch, another session pushed a commit to that branch, so the drafts and the patch were made on an old head.

Happy path (observed once): record the head commit at the start. Before creating the write worktree, fetch and compare, and stop the step when the head differs. Read what the new commit changed. When it touches other lines, re-apply the same patch on the new head in a second checkout, re-run the mechanical checks there, and compare the per-file checksums of the push worktree with that re-applied copy, not with the first draft. Fetch and compare once more right before the push, and never force.

## A full re-index does not reach new commits

The service rescans the corpus by file hash every `LLM_KB_SCAN_SECONDS`, so `kb.py index` normally re-embeds nothing; what limits what can be found is the checkout the index reads. When that checkout is behind its remote and has uncommitted edits that overlap the incoming commits, the fast-forward is blocked and the new commits stay unindexed (observed once).

- Before a full re-index, compare the corpus checkout with its remote (`git status -sb`, commits behind, modified files).
- Never stash, discard or commit someone else's edits to unblock it. Report the dirty checkout as the owner's decision: save the edits to a branch and fast-forward, or point the index at another folder.
- To index the current default branch meanwhile, index a clean snapshot: `git worktree add --detach <absolute-path> origin/<default>` and index that folder (observed once). Until the owner decides, the scheduled sync still reads the old checkout, and its next pass can bring the stale files back into the index.
- An agent shell that is refused connections to localhost by its sandbox gets the plain-text fallback from `kb.py search`; a prompt hook runs outside the sandbox and can still reach the service.

## A novel verdict can miss a lesson buried in a long list

Observed once: `kb.py check` rated two candidate lessons `novel` (nearest distance about 0.47) although the default branch already held each one as a bullet in a long Known pitfalls list; the run found the duplicates only by reading the owner files. One cause, confirmed later: the embedding model reads 256 tokens and chunks were up to 1,700 characters, so the end of a long chunk was never embedded. Chunks are now at most 800 characters, but a bullet can still share a chunk with its neighbours (see the findability note in `SKILL.md`).

Happy path (the grep step is untested): before treating `novel` as final, search the likely owner asset's text, such as its Known pitfalls, for the lesson's key terms. Keep the thresholds as they are.

## A stale worktree still holds the rolling branch

Seen in three runs: an earlier run's worktree still had the rolling branch `kb/knowledge-intake` checked out, so `git worktree add -B` failed.

Workflow Phase 5 removes such a worktree. Use this fallback only when the run is not allowed to remove it, for example because its owner requires approval for any deletion.

1. Choose the start point exactly as Phase 5 does, including its stop when the remote rolling branch exists without an open pull request and is not an ancestor of the default branch.
2. Compare the local rolling branch with that start point. If it holds commits that are not in the start point and were not merged by squash, start from the local tip (see "An unposted local sync commit"). If both sides have new commits, stop and report.
3. Add a detached worktree at the chosen commit, then edit, validate and commit there.
4. When the push is authorized, run `git push origin HEAD:refs/heads/kb/knowledge-intake`. Never force.
5. When the commit is not posted, no branch holds it: put it on its own local branch (`git branch <new-name> HEAD`) and report that name, the inbox names and the push command. Untested: a later preflight does not look at that branch by itself.

(sig: env-constraint/worktree-branch-held-by-stale-worktree)

## `kb.py scheduled-run` in a here-document reads the rest of the script

When a sync runs `kb.py scheduled-run` from a here-document, add `</dev/null` to that command. See `skills/environment-diagnose/references/device-bridge.md` > "A command that reads standard input swallows the rest of a piped script". (sig: tool-misuse/stdin-reader-consumed-heredoc-script-tail)
