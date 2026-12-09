---
title: Reusing build outputs across CI pipelines: decide who may restore from whom first
category: deployment
created: 2026-12-09
tags: [ci, cache, build-artifacts, restore-rules, merge-request, hit-rate, artifacts-by-reference, simulation]
---

# Problem

When a cache of compiled classes or built jars is shared between pipelines, a statement such as "only the default branch ships" is often wrong: a manual package or deploy job in merge request pipelines, or a separate production branch, also ships what the build job produced.

# Failed Approaches

None recorded beyond the first attempt described in Problem.

# Solution

- Before designing the cache, list every pipeline type that can package or deploy the artifact.
- Put the restore rules with the consumer and base them on the platform's own record of who published a file (pipeline, ref, commit), never on what the archive says about itself. Typical rules: a merge request restores only from the default branch or from its own ref; the default branch restores only from itself, or from an identical whole-repository tree behind a switch; production restores nothing.
- Measure the hit rate again with the rules applied. In one case the any-earlier-pipeline rate of 54 to 60% for compiled production classes fell to 34% with the rules, and test classes fell to 3%, which decided that test classes are only shared inside one pipeline.
- Before building a keyed store, check whether the platform already serves the artifacts of the newest successful job of a branch or merge request by reference name. For reuse across pipelines that gives provenance for free (the platform decides which pipeline answers) and needs no store, no retention rule and no clean-up job.
- Simulate on real pipeline history before choosing. Per pipeline, compute a content key of the inputs. Variant A: a store with a look-up by key and a restore rule (default branch or the same merge request). Variant B: the newest successful pipeline of the same merge request, then of the default branch. In one project both served exactly the same pipelines (94% for pinned dependencies, 35% for compiled classes); the default branch alone served 88% and 30%.
- Model the mechanism exactly as the script will ask, including the order of the refs. A simulation that matched only the pipeline's exact ref understated variant B and nearly decided the comparison the wrong way; an independent reviewer caught it by simulating the plan's own order.
- Check three things about a by-reference look-up: whether it matches merged-result refs as well as head refs; whether a branch can be given a name that collides with another ref namespace (if so, ask the default branch only); and that "newest successful" is about the pipeline, not the job.
- The consumer still compares a content key it computes from its own checkout with the provider's key file. A keyed store stays necessary only where work must be found by content from a pipeline the consumer cannot name, such as the default branch reusing the last pipeline of the merge request that was just merged.
- A miss must never fail a job, a store runs only after the job's own work succeeded, and a cache key should be derived from its inputs (pins, script id, image) so nobody has to raise a version by hand.
- When a job starts depending on an earlier job's artifact inside the pipeline, say plainly that an expired artifact now stops it: "a miss never fails a job" is only true for the look-ups the script controls.

# Why

Restore rules rest on the platform's own record of who published a file, not on what the archive says about itself. Restore rules also cut the hit rate sharply (54 to 60% down to 34% in one case), so the pre-rule rate overstates the benefit.
