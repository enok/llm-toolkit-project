---
name: error-driven-learning
description: |
  ALWAYS-ON continuous learning discipline. Before starting ANY task, follow the owning
  assets' known pitfalls. After each validated task, and after ANY
  recovery from trial-and-error, a non-obvious fix, a platform/toolchain gotcha, or a
  repeated mistake, save the lesson to the knowledge base and to the skill, rule or workflow
  that owns it (never to `learnings/`) via the `capture-learning` workflow, and load it at once. This skill is baseline context for every session and every
  workflow — the user should NEVER have to ask for it.
license: MIT
metadata:
  author: llm-toolkit
  version: "1.1.0"
  always_on: true
---

# Error-Driven Learning (Always-On)

Every LLM session must produce **auto-improvement**: the agent consults past lessons before acting and records new ones in the asset that owns them when trial-and-error led to a discovery. This is how subsequent interactions avoid repeating the same mistakes.

> This skill is **always on**. Do not wait for the user to mention learnings, `capture-learning`, or past discoveries. Apply this discipline automatically in every session.

## The Learning Loop

```
          ┌────────────────────────────────┐
          │  1. READ owner known pitfalls  │
          │                                │
          └──────────────┬─────────────────┘
                         │
                         ▼
          ┌────────────────────────────────┐
          │  2. DO THE TASK                │
          │     (avoid known dead ends)    │
          └──────────────┬─────────────────┘
                         │
                         ▼
          ┌────────────────────────────────┐
          │  3. DID I LEARN ANYTHING NEW?  │
          │     (≥2 failed attempts /      │
          │     non-obvious fix / gotcha)  │
          └──────────────┬─────────────────┘
                         │ yes
                         ▼
          ┌────────────────────────────────┐
          │  4. CAPTURE via                │
          │     workflows/capture-learning │
          │     (KB + owner), then LOAD IT │
          └────────────────────────────────┘
```

## Phase 1 — Consult Learnings (session / task start)

**Every new session and every non-trivial task:**

1. Read the `## Known pitfalls` (and references) of the skills, rules and workflows the task uses: migrated lessons live there.
2. Follow the happy path documented there. Do not retry the failed approaches listed.

If the task matches a recorded lesson exactly, say so to the user and name the asset that holds it.

## Phase 2 — Work the Task

Proceed with the normal workflow. While working, keep a mental note of any of the following **capture triggers**:

| Trigger | Example |
|---|---|
| **2+ failed approaches** before success | Tried bash array, then jq, then finally yq — capture yq-only path |
| **Non-obvious fix** | Setting `AWS_SDK_LOAD_CONFIG=1` was required even though docs say otherwise |
| **Platform gotcha** | Junction on Windows needs `mklink /J`, not `ln -s` inside Git Bash |
| **Toolchain quirk** | awk -v truncates at newlines; must use ENVIRON lookup instead |
| **Repeated-mistake detection** | User had to correct the same assumption twice in one session |
| **API / config surprise** | Endpoint returns 403 without param X, even though docs only list Y |
| **Any other reusable knowledge** | A better procedure, a routing gap, a decision that applies beyond this run |

Do **not** capture:

- Trivial typos.
- One-off environment blips that are not reproducible.
- Information already documented clearly in the owning asset.

## Phase 3 — Capture (task end or on trigger)

When a capture trigger fires, and at the latest before the final reply, invoke `workflows/capture-learning.md`. Summary:

1. One-sentence problem statement, failed approaches, correct solution, root cause.
2. Write the lesson into the owning asset — a skill `## Known pitfalls` bullet or reference, one workflow bullet, or one rule line. No clear owner: extend the nearest asset. Never add a file to `learnings/`.
3. Put it in the knowledge base (`kb.py check`, then `kb.py add`); unreachable: say so and list it as still to add.
4. Commit on a branch and open a pull request; the approval gate is step 7 of the workflow. Merging always needs the owner's explicit yes.
5. **Load it at once:** re-read the changed asset and use it in this session; after every toolkit merge, update every LLM client yourself and hand over the rest (`docs/global-install.md` "After every toolkit merge").
6. Never reference `learnings/<slug>.md` for a file that does not exist; `tests/test_learning_promotion_coverage.py` fails on it.

## Integration Points

Every workflow that acts on code, data, or infra MUST:

- Begin with: *"Consult the owning assets' known pitfalls for prior discoveries relevant to this task."*
- End with: *"If this session produced a new learning per the capture triggers above, run `capture-learning`."*

The main orchestration workflows (`project-execution-main.md`, `thesis-writing-main.md`, `ticket-implementation.md`) enforce this bookend explicitly.

## Why This Skill Is Always-On

The biggest failure mode of LLM-assisted development is **repeating the same mistakes across sessions** because no memory persists. The owning skills, rules and workflows are the memory; this skill is the discipline that uses and grows it.

If the agent waits for the user to mention learnings, the loop breaks. So the rule is simple:

> **Session start → read the owners' known pitfalls. Session end → save what is new to the knowledge base and the owner, and load it. No exceptions. No prompting required.**

## Related

- `workflows/capture-learning.md` — step-by-step capture procedure
- `docs/global-install.md` — loading merged knowledge on every machine
