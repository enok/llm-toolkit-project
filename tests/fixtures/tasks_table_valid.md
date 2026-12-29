## Session: demo-run-01 (2026-01-15 09:00 UTC) — synthetic ledger used as a test fixture (in progress)
Requested by: a user · Route: `INTENTS` row "build feature" → skill `example-skill` + workflow `example-workflow` · Rules in force: `example-rule` · Agents: `example-agent` (reviewer lane, large model), root (small model) · Helpers: `scripts/example_check.py`

| Wave | Task | Assets | Complexity | Model/Effort | Status | Validation | Evidence | PR/CI links | Used vector DB | Tokens | % Complete | SLA | Remaining SLA |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| W0 | 1. Route the request and load the contract | INTENTS · rule:example-rule | light (root inline) | Claude Haiku 5.5 / low | completed | machine-verified | first-pass; plan in notes/plan.md | — | yes - 2 searches; prior plan for this route | 12.4K | 100 | 00:05 | 00:00 |
| W0 | 2. Survey the files the change touches | workflow:example-workflow | light (root inline) | Claude Haiku 5.5 / low | completed | machine-verified | first-pass; 6 files listed in notes/survey.md | — | no | ~3.1K | 100 | 00:05 | 00:00 |
| W1 | 3. Implement module A | skill:example-skill · script:scripts/example_check.py | standard | Claude Sonnet 5.5 / medium | completed | PASS | refined once; src/module_a.txt; example_check exit 0 | — | no | 48.7K | 100 | 00:20 | 00:00 |
| W1 | 4. Implement module B | skill:example-skill | standard | Claude Sonnet 5.5 / medium | running (dispatched 10:05) | pending | expected output: src/module_b.txt | — | no | — | 40 | 00:20 | 00:12 |
| W1 | 5. Draft tests for module A | agent:example-agent | standard | Claude Sonnet 5.5 / medium | validating | pending | tests/draft_a.txt written; review pending | — | no | 22.0K | 80 | 00:15 | 00:04 |
| W2 | 6. Independent review of modules A and B | agent:example-agent · rule:example-rule | deep (validator is not the producer) | Claude Opus 5.5 / high | pending | n/a (validator) | — | — | no | est. 30-50K | 0 | 00:10 | 00:10 |
| W2 | 7. Run validators and the test suite | script:scripts/example_check.py | light (root inline) | Claude Haiku 5.5 / low | pending | pending | — | — | no | — | 0 | 00:05 | 00:05 |
| W2 | 8. Final table and ledger close | none (inline) | light (root inline) | Claude Haiku 5.5 / low | blocked (waiting for a human decision) | pending | — | — | no | — | 0 | 00:05 | 00:05 |
| **Total (all tasks)** | 8 |  |  |  |  |  |  |  |  | ~86.2K |  | 01:25 |  |
| **Total (remaining/not completed)** | 5 |  |  |  |  |  |  |  |  |  |  |  | 00:36 |
| **Remaining SLA to complete all tasks (critical path)** | 4 → 6 → 7 → 8 |  |  |  |  |  |  |  |  |  |  |  | 00:32 |

Tokens: root rows use the session token counter, or a ~ estimate where the host exposes none (row 2); delegated rows are the usage reported by the dispatch tool; the total is marked ~ because it sums an estimate. Row 6 shows its planned band until it runs.
