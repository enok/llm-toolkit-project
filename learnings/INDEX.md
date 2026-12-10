# Learnings Index

Fast-scan index of **pending learning intake items**: lessons captured before their owning skill, rule or workflow was clear. It is normally empty, because a lesson whose owner is clear goes straight into that owner (`rules/error-driven-learning.md`). Read it at session start, after the owning assets' `## Known pitfalls` (per `skills/error-driven-learning/SKILL.md`).

**Format:** one line per pending item — link, one-sentence summary, and tags for keyword matching.

**Update rule:** a new intake file `learnings/<kebab-topic>.md` gets its line here in the same commit. When the item is migrated into its owner, the file and its line are deleted in that change, at the latest in the next toolkit maintenance pass. A migrated learning never keeps its file.

---

## Pending intake

- [`absence-alert-heartbeat.md`](./absence-alert-heartbeat.md) — an absence watchdog must count a per-run heartbeat line, not event or fault lines, or it fires on every quiet period (`watchdog`, `heartbeat`, `absence-alert`, `monitoring`).
- [`chat-workspace-directory-roles.md`](./chat-workspace-directory-roles.md) — a chat workspace member directory gives identity (name, email domain, timezone), not job titles; take roles from written documents (`chat-workspace`, `member-directory`, `roles`).
- [`ci-build-output-reuse-restore-rules.md`](./ci-build-output-reuse-restore-rules.md) — before sharing build outputs across CI pipelines, list who can ship the artifact, set consumer-side restore rules from the platform's publisher record, re-measure the hit rate, and simulate the platform's artifacts-by-reference look-up before building a keyed store (`ci`, `cache`, `build-artifacts`, `restore-rules`).
- [`gitlab-ci-needs-either-of-two-manual-jobs.md`](./gitlab-ci-needs-either-of-two-manual-jobs.md) — a GitLab CI job cannot wait for either of two manual jobs: `needs` is an AND list and `optional: true` only covers an absent job (`gitlab-ci`, `needs`, `manual-job`).
- [`measure-repeated-ci-work-with-git-content-addresses.md`](./measure-repeated-ci-work-with-git-content-addresses.md) — measure how much CI work repeats with git tree/blob ids before designing a cache (`ci`, `cache`, `git`, `pipeline-analysis`).
- [`meeting-roster-from-screenshot-headcount.md`](./meeting-roster-from-screenshot-headcount.md) — reconcile a participant panel against its headcount (screen sharers count twice, recording bots count as participants, grouped tiles hide people) and timestamp the roster (`screenshot`, `video-call`, `attendance`).
- [`monday-com-item-description-replace-whole.md`](./monday-com-item-description-replace-whole.md) — through the API an item's description can only be replaced whole with `set_item_description_content`; back up, rebuild, write, compare (`monday-com`, `mcp`, `graphql`).
- [`spec-document-fenced-payload-extraction.md`](./spec-document-fenced-payload-extraction.md) — extract each fenced payload by its own section heading and assert fence boundaries and payload size or first line before writing (`extraction`, `fenced-code`, `assertions`).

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
