---
title: Chat workspace directories give identity, not job titles
category: api
created: 2026-12-09
tags: [chat-workspace, member-directory, job-title, external-collaborators, who-is]
---

# Problem
Asked who a person is or what they do, a session looked in a team chat workspace member directory. The Title field is often empty for every member, leaving only name, email domain and timezone.

# Failed Approaches
Reading roles from the directory. None recorded beyond that first attempt.

# Solution
Check the directory first because it is cheap, but plan on a document search for the actual roles. Use the email domain to tell which organisation someone belongs to, and get job titles and responsibilities from the team's written documents (onboarding guides, chat digests, status reports). Read absence from the directory correctly: external collaborators are typically not members of the workspace at all.

# Why
The directory holds identity fields, not roles. Not finding someone there indicates they are external rather than that the name is wrong.
