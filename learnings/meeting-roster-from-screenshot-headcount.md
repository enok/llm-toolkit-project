---
title: "Reading a meeting roster from a screenshot: reconcile against the headcount"
category: toolchain
created: 2026-12-09
tags: [screenshot, video-call, participant-panel, headcount, attendance, recording-bot]
---

# Problem
Reporting who attended a video call from a screenshot of the participant panel. The panel listed 16 entries
against a headcount badge of 16, but only 14 of them were people.

# Failed Approaches
A first reconciliation found the presenter's duplicate entry but still counted a recording bot as a person,
reporting 15 people instead of 14; an independent check caught it.

# Solution
Reconcile the list against the panel headcount before reporting who was there:
- A participant who is sharing their screen appears twice, once as the person and once as a presentation
  entry, and the headcount badge counts both.
- A recording or note-taking bot is listed as a participant and counted in the badge; count it separately
  (observed: 16 entries = 14 people + 1 recording bot + 1 presentation).
- Collapsed tiles such as a "7 others" group hide people who are still named in the side panel, so take the
  roster from the panel and not from the tile grid.
- Keep attendance facts separate from role facts: a screenshot shows who was present, muted and on camera at
  one moment, and nothing about their job.
- Treat the attendee list as a point-in-time observation and timestamp it, since people join and leave
  (general guidance, not observed in this session).

# Why
The panel models a screen share and a bot as participants, and the tile grid hides grouped people, so only a
reconciled panel list that separates people from presentations and bots matches the real attendance.
