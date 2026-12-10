---
title: Measure repeated CI work across pipelines with git content addresses before designing a cache
category: build
created: 2026-12-09
tags: [ci, cache, git, rev-parse, tree-id, pipeline-analysis, repeat-rate]
---

# Problem

Before designing a CI cache, it is unknown how much work repeats across pipelines and branches.

# Failed Approaches

None recorded beyond the first attempt described in Problem.

# Solution

Build one key per piece of work from git's own content addresses of its inputs (`git rev-parse <commit>:<path>` gives a tree or blob id), for every pipeline's commit, and count the keys an earlier pipeline already had. An identical key means identical inputs, whatever the branch or commit, and it needs no build and no file hashing.

Keep the result honest:

- Report two counts: repeats against any earlier pipeline, and against an earlier successful pipeline only, because a canceled pipeline left nothing to reuse.
- Compare whole-commit trees between a merge request's last merged-result pipeline and the target branch's pipeline after the merge: when they match, the second pipeline repeats the first.
- Say that the key approximates the inputs: a job may read files the key leaves out, so the repeat rate is an upper estimate until a real cache key is proven.
- Count how often the cheap inputs change (dependency pins, build files) against how many pipelines ran: a small number of distinct states under many pipelines is the case a keyed cache pays for.

# Why

Identical git tree or blob ids mean identical inputs, so the key is exact for those inputs without building or hashing anything. It still only approximates the job, which is why the rate is an upper estimate.
