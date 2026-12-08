---
title: Follow a teammate's verification steps verbatim and completely
category: testing
created: 2026-12-08
tags: [verification, e2e, instructions, handoff, chat-message, command-block, headers, evidence]
---

# Problem
A teammate sent step-by-step instructions to verify a change on a shared dev environment: a UI check, a shell block that calls an API as a service account, and "record both request ids on the ticket". The agent read the message in truncated slices, skipped the part of the shell block with the request headers, wrote its own script instead, skipped the UI step, and reported the result as following the instructions. The user had to ask whether the instructions were followed.

# Failed Approaches
- Reading the chat message through a tool that truncated it, and filling the gap from memory: the rewritten script sent the token in `Authorization`, while the block used two dedicated service headers; the API answered 401 for both calls.
- Reporting "done" from a run in a shared folder without checking who changed the script: another session had edited it to the right headers just before the run, so the result was right by accident.
- Treating the UI step as optional because the API calls already proved the point.

# Solution
1. Read the whole message; if a tool truncates, read it in slices until every line is seen. Reread the channels and DMs for a newer message that supersedes it.
2. List every step, including checks done in a UI and what must be recorded where.
3. Save any command block verbatim to a file (one comment line on top naming the source) and run that file; keep its output as evidence. Do not rewrite it.
4. Do each step; before reporting, tick each one against the message and say which were not done and why.
5. If a file in the evidence folder changed and the session did not change it, say so and find out why before citing it.

# Why
The teammate's block encodes details the agent cannot infer (header names, audience, flags). Paraphrasing loses them, and a partial run that "looks right" hides the gap until a person checks.
