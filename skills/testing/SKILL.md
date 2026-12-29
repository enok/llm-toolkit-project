---
name: testing
description: Universal testing discipline and best practices for any project regardless of tech stack. This skill should be used when writing, reviewing, or planning tests. Triggers on tasks involving test coverage, AC traceability, unit/integration/E2E tests, mocking strategies, test structure, or test-driven development.
license: MIT
metadata:
  author: dev-tools
  version: "1.1.0"
---

# Testing Best Practices

Universal testing discipline that applies to any project and tech stack. Contains 20+ rules across 5 categories, prioritized by impact to guide test authoring, review, and coverage planning.

## When to Apply

Reference these guidelines when:
- Writing new tests for features or bug fixes
- Planning test coverage for a ticket or story
- Reviewing tests for completeness and quality
- Mapping acceptance criteria to test cases
- Choosing between unit, integration, and E2E tests
- Designing mocks, fixtures, and test data
- Testing Terraform-managed resources, dashboards, metrics, alarms, or
  non-Production post-apply convergence

## Rule Categories by Priority

| Priority | Category | Impact | Prefix |
|----------|----------|--------|--------|
| 1 | Test Discipline & Non-Negotiables | CRITICAL | `discipline-` |
| 2 | AC-to-Test Traceability | HIGH | `ac-` |
| 3 | Test Structure & Patterns | HIGH | `pattern-` |
| 4 | Mocking & Test Isolation | MEDIUM | `mock-` |
| 5 | Coverage & Test Pyramid | MEDIUM | `coverage-` |

## Quick Reference

The slugs below are checklist IDs, not file paths: every slug's expanded guidance lives in this skill's compiled `references/guide.md`, and only the rule files explicitly listed under "How to Use" exist as standalone `rules/` files.

### 1. Test Discipline (CRITICAL)

- `discipline-never-skip` - Never commit without ALL related tests passing at 100%
- `discipline-every-method` - Every new/modified method requires test coverage
- `discipline-verify-yourself` - Run and verify tests yourself — never ask user to test
- `discipline-read-source-first` - Read source before writing tests — verify signatures, types

### 2. AC-to-Test Traceability (HIGH)

- `ac-mapping` - Map every acceptance criterion to test(s) before writing code
- `ac-missing-blocker` - Unmapped ACs are merge blockers
- `ac-untestable` - Flag untestable ACs to ticket author before starting

### 3. Test Structure & Patterns (HIGH)

- `pattern-arrange-act-assert` - Structure: given/when/then or arrange/act/assert
- `pattern-named-constants` - Named constants over magic literals in tests
- `pattern-one-assertion-focus` - Each test verifies one behavior
- `pattern-dry-fixtures` - Shared builders/factories — no copy-paste test data

### 4. Mocking & Test Isolation (MEDIUM)

- `mock-at-boundary` - Mock external dependencies at the interface boundary
- `mock-no-internals` - Never mock private methods or internal implementation
- `mock-verify-interactions` - Verify mock was called with expected arguments

### 5. Coverage & Test Pyramid (MEDIUM)

- `coverage-happy-path` - Always test the happy path first
- `coverage-edge-cases` - Null, empty, boundary, negative, max-value
- `coverage-exception-paths` - Verify exception type and message
- `coverage-pyramid` - Many unit tests, fewer integration, fewest E2E

## Infrastructure and observability contracts

For Terraform structural parity, non-Production post-apply validation,
dashboard and widget semantics, visual evidence, alarm transitions, and
notification delivery, use
[`references/terraform-observability-contract-testing.md`](references/terraform-observability-contract-testing.md).

## How to Use

Read the standalone rule files for detailed explanations and code examples. These are the only rule files that exist on disk — every other quick-reference slug is expanded in `references/guide.md`:

```
rules/ac-mapping.md
rules/pattern-arrange-act-assert.md
```

[references/rules.md](references/rules.md) is a compact always-on summary of this baseline for consumer repos that want the whole thing in one short file.

Each rule file contains:
- Brief explanation of why it matters
- Incorrect code example with explanation
- Correct code example with explanation
- Additional context and key rules

## Known pitfalls

- Normalise newlines (CRLF to LF) in the test helper that captures subprocess output before asserting on it: text-mode stdout writes CRLF on Windows and the assertions failed there. (sig: env-constraint/windows-text-stdout-crlf)
- Store fixtures the changed-code gate cannot classify (HTML, Mermaid) under a `.txt` suffix. See `references/changed-code-gate-fixtures.md` (suffix, `{{SPACE}}`, `NON_CODE_NAMES` and `NON_CODE_SUFFIXES` rules).
- When one defect shape repeats across many generated files, find the template or script that emits it, fix that generator first, then fix the instances in one change, and guard both sides: a contract test on the output and a lint on the generator source.
- Mockito verify on an overloaded method: after a new overload is added to a mocked port, `verify`/`never()` still targets the old one, so `never()` passes vacuously. See `references/guide.md` § Mockito verify on an overloaded method.
- Flaky test that times out on a cold start: give a test that is not about time its own generous limit. See `references/guide.md` § Time limit in a test that is not about time.
- When a case needs a control, make them two rows of one parameterized test, with one call per run. See `references/guide.md` § Parameterize a case together with its control.

## Related Skills

This skill provides **universal testing discipline**. Pair it with language-specific testing patterns:

- **python-best-practices** — pytest, `Mock(spec=ABC)`, fixtures, given/when/then patterns for Python
- **js-ts-best-practices** — Vitest/Jest, `vi.fn()`, async test patterns, mock-at-interface for TypeScript
- **best-practices** — Architecture patterns (layered, SOLID) that make code testable in the first place
- **terraform-change-safety** — the change-safety side of the Terraform contracts referenced above
- **run-tests** — derive a plan from a diff, then execute the repo's suite

## Full Compiled Document

For the complete guide with all rules expanded: `references/guide.md`

## Sources

- <https://martinfowler.com/articles/practical-test-pyramid.html>
- <https://testing-library.com/docs/guiding-principles>
- <https://jestjs.io/docs/getting-started>
- <https://docs.pytest.org/>
