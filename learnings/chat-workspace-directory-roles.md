---
title: Chat workspace directories give identity, not job titles
category: api
created: 2026-12-09
tags: [chat-workspace, member-directory, job-title, external-collaborators, who-is]
---

# Problem
Asked who the people in a video call were and what each one does, a session looked up roles in a team chat
workspace member directory. Every profile returned (4 of 4) had an empty Title field; the directory gave
name, email domain and timezone only.

# Failed Approaches
- Reading roles from the directory: no titles at all (4 of 4 empty).
- Reading "not found in the directory" as "external": 9 attendees were not found, and 2 of them belonged to
  the same organisation but used a different chat tool day to day. Of the rest, 5 were external guests and
  2 were never identified.

# Solution
Check the directory first because it is cheap, but use it for identity only: a hit gives the organisation
through the email domain, and a miss proves nothing, because the person may be external or may simply work
in another chat tool. Get job titles and responsibilities from the team's written documents (onboarding
guides, people tables in chat digests, status reports, org-change announcements) with a full-text search,
and report anyone found nowhere as unknown instead of guessing (observed: 12 of 14 people placed, 2 reported
unknown).

# Why
The directory holds identity fields that are filled in automatically; a job title is an optional profile
field that people rarely complete, so roles live only in prose the team wrote. Membership of one chat
workspace says nothing about employer when an organisation uses more than one chat tool.
