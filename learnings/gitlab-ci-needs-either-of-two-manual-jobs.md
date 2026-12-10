---
title: GitLab CI needs cannot express either of two manual jobs
category: toolchain
created: 2026-12-09
tags: [gitlab-ci, needs, manual-job, optional, pipeline-design]
---

# Problem

In GitLab CI a job had to wait for "either of two manual start jobs". A job cannot be built that way: `needs` is an AND list, and a manual job that is in the pipeline but has not been run blocks every job that needs it.

# Failed Approaches

- `optional: true` on the `needs` entry: it only helps when the needed job is absent from the pipeline, not when it is present and unstarted.

# Solution

If two manual starts must share an upstream job, either merge them into one start, or let only one of them feed the shared job.

# Why

`needs` requires every listed job to finish, and an unstarted manual job never finishes. `optional: true` only tolerates a needed job that does not exist in the pipeline, so it cannot turn the list into an OR.
