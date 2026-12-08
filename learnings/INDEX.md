# Learnings Index

Fast-scan index of **pending learning intake items**: lessons captured before their owning skill, rule or workflow was clear. It is normally empty, because a lesson whose owner is clear goes straight into that owner (`rules/error-driven-learning.md`). Read it at session start, after the owning assets' `## Known pitfalls` (per `skills/error-driven-learning/SKILL.md`).

**Format:** one line per pending item — link, one-sentence summary, and tags for keyword matching.

**Update rule:** a new intake file `learnings/<kebab-topic>.md` gets its line here in the same commit. When the item is migrated into its owner, the file and its line are deleted in that change, at the latest in the next toolkit maintenance pass. A migrated learning never keeps its file.

---

## Pending intake

- [`follow-provided-verification-steps-verbatim.md`](./follow-provided-verification-steps-verbatim.md) — run a teammate's verification steps word for word and tick each before reporting (`verification`, `instructions`, `evidence`).
- [`gcp-id-token-as-service-account-without-token-creator.md`](./gcp-id-token-as-service-account-without-token-creator.md) — mint an ID token as a service account with only the ID-token permission via generateIdToken (`gcloud`, `id-token`, `impersonation`).
- [`browser-chat-posting-and-dom-reading.md`](./browser-chat-posting-and-dom-reading.md) — post approved text with line breaks and a real mention, read chat messages from the DOM (`browser`, `chat`, `mention`).

---

## Scanning Tips

- Match by **tags** first (grep the tags line) — fastest filter.
- Match by **title** second.
- If multiple items match, read the newest (`created:` date) first.
- If nothing matches, proceed normally and watch for capture triggers (see `skills/error-driven-learning/SKILL.md` § Phase 2).

## Hygiene Checklist When Adding An Intake Item

- [ ] The owner is genuinely unclear; otherwise write the lesson into the owner instead (`workflows/capture-learning.md` §3).
- [ ] File created under `learnings/<kebab-topic>.md` following the template in `learnings/README.md`.
- [ ] Frontmatter has `title`, `category`, `created`, `tags`.
- [ ] Body has `# Problem`, `# Failed Approaches`, `# Solution`, `# Why` sections.
- [ ] Line added under "Pending intake" above (replacing `_None._`).
- [ ] User approval gate passed (per `workflows/capture-learning.md` §7).
- [ ] Committed with a descriptive message.
