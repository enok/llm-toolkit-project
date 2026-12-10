---
title: A spec document with several fenced payloads needs per-section extraction, not first-match
category: toolchain
created: 2026-12-09
tags: [extraction, fenced-code, spec-document, assertions, wrong-file-write]
---

# Problem
A document carried several ready-to-paste blocks for different targets. A script that extracts "the fenced block" takes the first one, so it writes the wrong content into the wrong file.

# Failed Approaches
Taking the first fenced block of the document. None recorded beyond that first attempt.

# Solution
Anchor each extraction on its own section heading and assert the fence boundaries before using what comes out. Also assert something about the payload itself, such as its size or first line, before writing it.

# Why
A first-match extraction cannot tell which target a block belongs to, and the wrong write is silent. A cheap assertion turns a silent wrong-file write into an early stop.
