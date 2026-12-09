---
title: Reusing build outputs across CI pipelines: decide who may restore from whom first
category: deployment
created: 2026-12-09
tags: [ci, cache, build-artifacts, restore-rules, merge-request, hit-rate]
---

# Problem

When a cache of compiled classes or built jars is shared between pipelines, a statement such as "only the default branch ships" is often wrong: a manual package or deploy job in merge request pipelines, or a separate production branch, also ships what the build job produced.

# Failed Approaches

None recorded beyond the first attempt described in Problem.

# Solution

- Before designing the cache, list every pipeline type that can package or deploy the artifact.
- Put the restore rules with the consumer and base them on the platform's own record of who published a file (pipeline, ref, commit), never on what the archive says about itself. Typical rules: a merge request restores only from the default branch or from its own ref; the default branch restores only from itself, or from an identical whole-repository tree behind a switch; production restores nothing.
- Measure the hit rate again with the rules applied. In one case the any-earlier-pipeline rate of 54 to 60% for compiled production classes fell to 34% with the rules, and test classes fell to 3%, which decided that test classes are only shared inside one pipeline.
- A miss must never fail a job, a store runs only after the job's own work succeeded, and a cache key should be derived from its inputs (pins, script id, image) so nobody has to raise a version by hand.

# Why

Restore rules rest on the platform's own record of who published a file, not on what the archive says about itself. Restore rules also cut the hit rate sharply (54 to 60% down to 34% in one case), so the pre-rule rate overstates the benefit.
