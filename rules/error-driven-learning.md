---
trigger: always_on
description: Every session saves what it learned to the knowledge base and the toolkit asset that owns it, never to `learnings/`, and loads it at once
---

# Error-Driven Learning

- Before a non-trivial task, read the owning assets' `## Known pitfalls` and follow their solution.
- After each validated task and before the final reply, every session saves all new reusable knowledge, unasked, in the knowledge base (`kb.py add`) and the skill, rule, workflow, agent or script that owns it, on a branch with a pull request (`workflows/capture-learning.md`). Nothing new: say so.
- Never add a file to `learnings/`. No clear owner: extend the nearest asset.
- Every new toolkit PR, on any topic, first processes `learnings/` (`workflows/pre-pr-check.md` step 3).
- Load it at once: re-read the changed asset and use it in this session; after every toolkit merge, update all LLM clients yourself; hand over the rest (`docs/global-install.md` "After every toolkit merge"). Name what was not reached.
- No ticket IDs, customer names, hostnames or credentials; project facts go to that project's own store.
- Never reference a `learnings/<slug>.md` that does not exist (`tests/test_learning_promotion_coverage.py`).
