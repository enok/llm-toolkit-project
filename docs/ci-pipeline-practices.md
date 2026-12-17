# CI pipeline practices

Lessons for designing, speeding up and wiring CI pipelines, gathered from real runs. Read this before you add a cache to a pipeline, change branch protection, wire a check to a new event, or run the security scanners for the first time on a machine. To fix a red check, start with `workflows/gh-fix-ci.md`; to change this repository's own checks, read `.github/workflows/` and, for the GitHub settings and the `main` ruleset that enforce them, `docs/github-repository-settings.md`.

## Contents

- [Measure repeated work before designing a cache](#measure-repeated-work-before-designing-a-cache)
- [Reusing build outputs across pipelines](#reusing-build-outputs-across-pipelines)
- [Caching per-unit scanner reports](#caching-per-unit-scanner-reports)
- [Running tests once, in parallel](#running-tests-once-in-parallel)
- [GitLab CI: a job cannot wait for either of two manual jobs](#gitlab-ci-a-job-cannot-wait-for-either-of-two-manual-jobs)
- [GitHub Actions events](#github-actions-events)
- [Branches that must be up to date before merging](#branches-that-must-be-up-to-date-before-merging)
- [The first run of the real scanners](#the-first-run-of-the-real-scanners)
- [Before-and-after comparisons](#before-and-after-comparisons)

## Measure repeated work before designing a cache

Before you design a cache, measure how much work actually repeats across pipelines and branches.

- Build one key per piece of work from git's own content addresses of its inputs (`git rev-parse <commit>:<path>` gives a tree or blob id) for every pipeline's commit, and count the keys an earlier pipeline already had. An identical key means identical inputs, whatever the branch or commit, with no build and no file hashing.
- Report two counts: repeats against any earlier pipeline, and against an earlier successful pipeline only, because a canceled pipeline left nothing to reuse.
- Compare whole-commit trees between a merge request's last merged-result pipeline and the target branch's pipeline after the merge: when they match, the second pipeline repeats the first.
- Say that the key approximates the inputs: a job may read files the key leaves out, so the repeat rate is an upper estimate until a real cache key is proven.
- Count how often the cheap inputs change (dependency pins, build files) against how many pipelines ran. A few distinct states under many pipelines is the case a keyed cache pays for.

## Reusing build outputs across pipelines

A statement such as "only the default branch ships" is often wrong: a manual package or deploy job in merge request pipelines, or a separate production branch, also ships what the build job produced. Decide who may restore from whom before you share compiled classes or built packages.

- List every pipeline type that can package or deploy the artifact.
- Put the restore rules with the consumer, and base them on the platform's own record of who published a file (pipeline, ref, commit), never on what the archive says about itself. Typical rules: a merge request restores only from the default branch or from its own ref; the default branch restores only from itself, or from an identical whole-repository tree behind a switch; production restores nothing.
- Measure the hit rate again with the rules applied. In one case the any-earlier-pipeline rate of 54 to 60% for compiled production classes fell to 34%, and test classes fell to 3%, which decided that test classes are shared only inside one pipeline.
- Before you build a keyed store, check whether the platform already serves the artifacts of the newest successful job of a branch or merge request by reference name. That gives provenance for free (the platform decides which pipeline answers) and needs no store, retention rule or clean-up job.
- Simulate both designs on real pipeline history, modelling each look-up exactly as the script will make it, refs in the same order. In one project a keyed store and the by-reference look-up served exactly the same pipelines; a simulation that matched only the exact ref understated the by-reference variant and nearly decided the comparison the wrong way.
- Check three things about a by-reference look-up: whether it matches merged-result refs as well as head refs; whether a branch name can collide with another ref namespace (if so, ask the default branch only); and that "newest successful" applies to the pipeline, not the job.
- The consumer still compares a content key computed from its own checkout with the provider's key file. A keyed store stays necessary only where work must be found by content from a pipeline the consumer cannot name, such as the default branch reusing the last pipeline of the merge request that was just merged.
- A miss never fails a job, a store runs only after the job's own work succeeded, and a cache key is derived from its inputs (pins, script id, image) so nobody raises a version by hand. When a job starts to depend on an earlier job's artifact, say plainly that an expired artifact now stops it.

## Caching per-unit scanner reports

A scanner that checks many independent units (skills, packages, modules) one by one can dominate a pipeline's run time.

- Run the units in parallel, and cache each unit's report keyed by a content hash of that unit's files plus the scanner version and its settings. An unchanged unit then costs one hash.
- Cache only passing reports, so a failure is always re-checked, and give the cache a short time to live (a day) so new scanner rules still reach every unit.
- Run a scanner that inspects files before any step that executes those files: running a unit's scripts first can leave generated files (for example `__pycache__`) that the scanner then reports as findings.
- In one pipeline, parallel scanning plus the report cache and a single parallel test run (next section) cut the job from about 13 minutes to about 5 minutes cold and 3 minutes warm.

## Running tests once, in parallel

Run the unit tests in one place, once, with a parallel runner. A pipeline where several validator steps each start the same test suite pays for it several times. Keep the parallel runner's exit status as the step's status.

## GitLab CI: a job cannot wait for either of two manual jobs

`needs` is an AND list, and a manual job that is in the pipeline but has not been run blocks every job that needs it. `optional: true` only tolerates a needed job that is absent from the pipeline, not one that is present and unstarted, so it cannot turn the list into an OR. When two manual starts must share an upstream job, merge them into one start, or let only one of them feed the shared job.

## GitHub Actions events

- Since 2 December 2026 GitHub blocks `pull_request_target` workflows in public repositories by default ([changelog](https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2)). A check that needs no secrets and no write token belongs on `pull_request`. Its policy can still come from a trusted revision: check out the pull request's base commit into a separate folder and run the checker from there, never from the candidate.
- A check that diffs a push against `github.event.before` breaks after a force push or rebase, because that commit is no longer in the pushed branch's history and the diff base cannot be resolved. Fetch the before-commit into the candidate checkout explicitly (from a checkout of that commit, or from the remote), which gives a wider, never narrower, range. A new branch has an all-zero `before`; diff it against the trunk.
- Branch protection requires checks by job name. Step names can change freely; renaming a job leaves its required check waiting as expected and blocks every merge until protection is updated.

## Branches that must be up to date before merging

When branch protection requires a branch to be up to date with the target before merging, every merge makes all the other open pull requests fall behind, and each needs an update and a fresh CI run before it can merge.

- Merge one pull request at a time, and update only the next one, right before it merges. Updating every open pull request after each merge spends a CI run per pull request per merge.
- Where the platform offers a merge queue or auto-merge, use it so the update and the re-run happen in order without anyone watching.
- Parallel sessions or agents that each open a pull request must not edit the same file, above all shared indexes and catalogs: the second merge then conflicts as well as falling behind. Agree file ownership before the work starts (`skills/agent-orchestrator/references/fan-out-and-recovery.md`, section 5).

## The first run of the real scanners

The first run of a security check with real scanners on a machine, after runs where most scanners were skipped, mixes three kinds of noise with real findings. Sort them before fixing anything.

- New linter rules: a scanner upgrade can fail code that passed before, with no code change. Example: shellcheck 0.12 added SC2337 (`grep -q`, `-m` or `-L` at the end of a pipe under `pipefail` can fail the pipeline through SIGPIPE on the writer, a false negative; feed the input with `< <(cmd)` or `<<<` instead) and SC2336 (`cp -r` is implementation-defined; use `cp -R`). Record scanner versions with the results.
- Missing optional dependencies: unit tests that skip on one machine and run on another usually lack optional packages or command-line tools. Group the skip reasons from a verbose test run before suspecting anything deeper.
- A scanner that could not install: a scanner whose native dependency fails to build (seen with a YARA binding against a newer OpenSSL on macOS) turns its check into a skip, not a failure. Read the skip list, not only the exit status.

## Before-and-after comparisons

Credit each measured change to everything that produced it.

- Credit a number measured after several merges to all of them, not to one: list the merges between the two runs you compare.
- Credit a change by its author and description, not by its branch name.
- Reconcile every delta: when the known contributors sum to the whole difference, say so instead of "most".
- In one case an independent review caught a pipeline time credited to one change when two others had merged before the run, and a test-count growth of 846 called "mostly" other work when three other merges (+37, +8, +801) explained all of it.
