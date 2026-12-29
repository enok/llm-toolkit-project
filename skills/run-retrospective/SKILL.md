---
name: run-retrospective
description: Use when a non-trivial LLM or agent run (workflow, skill-driven task, orchestrated lane set, scheduled automation) ends and its mistakes must be classified by signature, recorded in the run log, promoted to learnings, checklists, guards, or rules, and measured over time; also use before starting a workflow to read its known pitfalls, or when asked about first-pass yield, recurring mistakes, or promotion candidates.
license: MIT
metadata:
  author: dev-tools
  version: "1.0.0"
---

# Run Retrospective

Tooling for the loop in `rules/workflow-self-improvement.md`:
preflight -> capture -> retrospective + record -> promote -> verify -> measure.
This skill holds the procedure, quick start, and reference set;
`workflows/run-retrospective.md` is only the routing entry.

## When to use

- **Before a run:** append any pending records (only when the log is durable), then list the workflow's
  known pitfalls and fold them into the plan and acceptance criteria
  (`preflight`).
- **After a non-trivial run:** 3+ steps, or any validator `fail`, tool error
  that forced another approach, user correction, or escaped defect. Look up
  existing signatures, classify, record, promote (`signatures`, `append`,
  `candidates`).
- **Periodic review:** trend per workflow, recurring signatures, and the
  promotion backlog (`summary`, `candidates`).
- **Log hygiene:** check every stored record (`validate`).

One record per root run, written by the root/parent agent. Lanes, nested
workflows, and workflows invoked by the retrospective report
`mistake: <signature> - <one line>` instead.

## Quick start

Run from the toolkit root (use `py -3` on Windows when `python3` is not on
PATH). Every subcommand accepts `--log PATH` after the subcommand name.

Log location, first match wins:

1. `--log PATH`
2. environment variable `LLM_RUN_LOG`
3. `~/.llm-toolkit/run-log.jsonl` (user-level, cross-project, never committed;
   parent folders are created on first append)

```bash
S=skills/run-retrospective/scripts/run_retro.py
# [brackets] mark optional flags; the values shown are the defaults

# Before a run: ranked pitfalls (count, last seen, latest fix, prevented_by)
python3 $S preflight --workflow <name> [--limit 5] [--include-global]

# Before inventing a signature: every recorded one, all workflows, with count
# (distinct runs), workflows, last seen, highest promoted level
python3 $S signatures [--workflow <name>] [--json]

# After a run: validate + append one record (file or stdin); prints the run_id
python3 $S append --record run.json
python3 $S append --record - < run.json

# Signatures that need promotion, with the proposed next level
# (--threshold 1 also proposes `learning` for single occurrences)
python3 $S candidates [--threshold 2] [--json]

# Trend per workflow: FPY last vs previous window, correction/escape rates,
# rework, top recurring signatures with promoted level and ineffective flag
python3 $S summary [--workflow <name>] [--window 5] [--json]

# Per resource: runs that loaded it, first-pass yield, attributed mistakes
# (records with `resources` and per-mistake `resource`); input of the weekly audit
python3 $S resources [--resource <path>] [--since YYYY-MM-DD] [--json]

# Check every stored line; prints "ok: N records" or "line N: <error>"
python3 $S validate
```

```powershell
$env:LLM_RUN_LOG = "<path>/run-log.jsonl"   # optional override of the default
py -3 skills/run-retrospective/scripts/run_retro.py preflight --workflow <name>
py -3 skills/run-retrospective/scripts/run_retro.py append --record run.json
```

In Windows PowerShell prefer `--record <file>` over piping into `--record -`:
piping text to a native command re-encodes it and can mangle non-ASCII
characters.

Exit codes: `0` ok, `1` validation failed (nothing appended), `2` usage or IO
error. A missing log is not an error: `validate` prints `ok: 0 records`,
`preflight` prints `no known pitfalls for <name>`, `candidates` prints
`no candidates`, `signatures` prints `no signatures recorded`. `validate` and
`append` may print non-fatal `warning:` lines on stderr for likely
under-reporting (exit code unchanged): resolve the warnings `append` prints for
this record, or explain in `notes`; `validate` repeats them per earlier line
(`warning: line N:`) as information only.

## Dry run (before promoting)

Validate and count a draft record without touching the real log: append it to
a fresh scratch copy, then ask for candidates against that copy.

```bash
S=skills/run-retrospective/scripts/run_retro.py
LOG="${LLM_RUN_LOG:-$HOME/.llm-toolkit/run-log.jsonl}"
rm -f <scratch>/retro-draft.jsonl; [ -f "$LOG" ] && cp "$LOG" <scratch>/retro-draft.jsonl
python3 $S append --log <scratch>/retro-draft.jsonl --record <scratch>/run.json
python3 $S candidates --log <scratch>/retro-draft.jsonl
```

```powershell
$log = if ($env:LLM_RUN_LOG) { $env:LLM_RUN_LOG } else { "$HOME/.llm-toolkit/run-log.jsonl" }
Remove-Item <scratch>/retro-draft.jsonl -ErrorAction Ignore; if (Test-Path $log) { Copy-Item $log <scratch>/retro-draft.jsonl }
py -3 skills/run-retrospective/scripts/run_retro.py append --log <scratch>/retro-draft.jsonl --record <scratch>/run.json
py -3 skills/run-retrospective/scripts/run_retro.py candidates --log <scratch>/retro-draft.jsonl
```

## Durable log and pending records

If the log is unreachable (exit 2) or not durable (ephemeral sandbox, CI
runner, a fresh scheduled session whose home is discarded), point
`--log`/`LLM_RUN_LOG` at a durable path, such as a mounted or connected folder
on the user's machine. Otherwise paste the final JSON under
`### Pending run records` in `CONTEXT_STATE.md` and include it in the final
report; an exit 0 into a discarded home is not a record. At the next preflight
whose log is durable, first append any `### Pending run records` from
`CONTEXT_STATE.md`, and delete each one once `append` prints its run_id (or
reports it already exists); in a discarded home leave them pending. Promotions
into committed assets never wait on the log.

## Record in one minute

One JSON object per run: `schema` 1, `date`, `workflow`, `outcome`, six
`metrics`, `mistakes` (signature, category, severity, source, summary, fix,
prevented_by), `promotions` (signature, level, asset). `workflow` is the
kebab name of the owning workflow (<= 80 chars). Signatures are
`<category>/<kebab-slug>`, at most once per record; reuse an existing one
(`signatures`) when the root cause matches.
Full field rules and a complete example: `references/run-record-schema.md`.

## Root cause (per mistake)

Answer two questions per mistake, one line each:

1. **Why did it happen?** The mechanism (wrong flag, unverified belief,
   platform behaviour, missing criterion).
2. **Why was it not caught earlier?** Which preflight item, acceptance
   criterion, validator, or test should have stopped it; this usually names the
   missing guard and becomes the promotion target.

Write the fix applied in this run to `fix`. Set `prevented_by` to the asset
that prevents recurrence: the existing one that should have caught it, the one
this run's promotion creates, or `null` when none exists yet. If the mistake
happened although its `prevented_by` asset already existed, that prevention was
ineffective: climb one level when promoting. When that existing prevention was
never recorded in the log, backfill it in this record's `promotions` at its
actual level, and also record the higher level you land.

## Rules that keep the numbers honest

- Metrics are diagnostic only (Goodhart guard in
  `rules/workflow-self-improvement.md`). Under-reporting a mistake is itself a
  `validation-gap` mistake.
- Records stay generic; the script rejects emails, credential-like strings,
  key headers, and URLs with query strings. Names, hostnames, handles, and
  ticket IDs are not linted: keep them out yourself.
- A promotion counts only after it is verified: a guard must fail on the
  original mistake (`references/promotion-ladder.md`).

## Known pitfalls

- Run `preflight` and read the owning asset's `## Known pitfalls` before the first tool call, even when the brief already lists every step; skipping it let a documented pitfall recur in a second workflow. (sig: coordination/run-preflight-skipped)
- When changing `references/promotion-ladder.md`, `scripts/run_retro.py`, or both, write the CLI contract first (inputs, outputs, exit codes, candidate and ineffective-prevention semantics) and run every documented example and rule against the script, adding each as a case in `tests/test_run_retro.py`, before handoff. (sig: validation-gap/governance-doc-script-drift)
- Keep run-record `task_shape` to 120 characters and `notes` to 500, each mistake `summary` and `fix` to 200 and each `signature` to 80, because the `append` help lists no limits and an over-length record is rejected with nothing written; check the draft against a scratch log (`append --log <scratch file> --record <file>`) before appending to the real log. (sig: tool-misuse/run-record-fields-over-length-limit)

## References

- `references/run-record-schema.md` - fields, metric counting rules, validation, privacy lint, fallback storage.
- `references/mistake-taxonomy.md` - the eleven categories with examples, signature naming, severity, source.
- `references/promotion-ladder.md` - levels, triggers, landing places, `## Known pitfalls` convention, verification, metrics and trend reading.

## Related

- `workflows/run-retrospective.md` - routing entry for this skill.
- `rules/error-driven-learning.md` and `workflows/capture-learning.md` - the `learning` rung.
- `workflows/task-quality-loop.md` - per-task iterations, first-pass flags, defect lists.
