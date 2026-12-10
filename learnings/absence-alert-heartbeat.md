---
title: An absence alert needs a per-run heartbeat, not event lines
category: monitoring
created: 2026-12-09
tags: [watchdog, heartbeat, absence-alert, monitoring, alert-fatigue]
---

# Problem
A watchdog that fires when a job has written nothing for N minutes counted the job's event or fault lines. Those lines are written only when something happens, so the watchdog fires on every quiet period (nights, weekends) and gets ignored.

# Failed Approaches
Counting event or fault lines as proof that the job ran. None other recorded.

# Solution
Count a heartbeat line that the job writes on every run. Keep the heartbeat a separate kind of line and make the event alert ignore it. Test the watchdog by pausing the job for longer than N.

# Why
Event lines measure activity, not liveness: a healthy job with nothing to report is indistinguishable from a dead one, so the alert fires on every quiet period.
