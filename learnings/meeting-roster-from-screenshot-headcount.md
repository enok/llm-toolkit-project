---
title: "Reading a meeting roster from a screenshot: reconcile against the headcount"
category: toolchain
created: 2026-12-09
tags: [screenshot, video-call, participant-panel, headcount, attendance]
---

# Problem
Reporting who attended a video call from a screenshot of the participant panel. A naive list is off by one against the headcount badge.

# Failed Approaches
Reading the list as shown. None recorded beyond that first attempt.

# Solution
Reconcile the list against the panel headcount before reporting who was there:
- A participant who is sharing their screen appears twice, once as the person and once as a presentation entry, and the headcount badge usually counts both.
- Collapsed tiles such as a "7 others" group hide people who are still named in the side panel, so take the roster from the panel and not from the tile grid.
- Keep attendance facts separate from role facts: a screenshot shows who was present, muted and on camera at one moment, and nothing about their job.
- Treat the attendee list as a point-in-time observation and timestamp it, since people join and leave.

# Why
The panel counts a presenter twice and the tile grid hides grouped people, so only a reconciled panel list matches the real attendance.
