---
name: jupyter-notebook
description: Work effectively in Jupyter notebooks. Use for notebook cleanup, kernel-state bugs, cell-order issues, output hygiene, notebook review, and promoting stable notebook logic into reusable code.
license: MIT
metadata:
  author: dev-tools
  version: "1.0.0"
---

# Jupyter Notebook

Help engineers work in notebooks without turning them into opaque, one-off artifacts.

## When to Apply

- notebook cleanup and restructuring
- kernel-state or cell-order bugs
- output cleanup and reviewability improvements
- data loading and environment setup inside notebooks
- promoting notebook logic into scripts or modules
- preparing a notebook for sharing, review, or reruns

## Steps

1. Inspect notebook inputs, environment assumptions, and data-loading cells before changing analysis logic.
2. Make the cell order executable from a clean kernel and remove hidden state dependencies.
3. Keep markdown explanations close to the logic they explain.
4. Clear or reduce noisy outputs that do not help review.
5. Extract stable logic into reusable code when the notebook is doing repeated or production-adjacent work.
6. When building a notebook with a tool that can run cells, write one cell, run it and check the output (row counts, column types, a few rows, simple assertions) before writing the next, so one early mistake does not spread through everything after it; if cells cannot be run from the agent, hand over the notebook and ask the user to share the results, and if no kernel is available, stop instead of writing cells that cannot be checked. Explore schemas and try snippets inside the notebook so the exploration is reproducible, and fix a broken cell rather than adding a corrected copy below it, so the final notebook runs clean. Close with a plain-language conclusion that cites only numbers the notebook printed, answers the questions asked, and suggests at most two next steps. (external guidance, untested here)
7. Restart and run all before considering the notebook complete.

## Known pitfalls

- Before committing a notebook with Plotly or other rich-output cells, run the project's `scripts/clear_notebook_outputs.py` (or its equivalent; it clears all `outputs` and resets `execution_count` to `null`) and check file sizes: an embedded `application/vnd.plotly.v1+json` choropleth was about 40 MB per cell and one notebook reached 124 MB against GitHub's 100 MB limit. Wire the script into the pre-commit hook and re-stage the stripped notebooks so the bloat cannot land.
- Before staging notebooks, compare cell sources with `HEAD` (do not judge by `git diff --stat` counts) and revert files whose only change is `ExecuteTime` metadata with `git checkout -- <notebook>`; keep the noise out of later diffs with an `nbstripout` filter in `.gitattributes` or by stripping `metadata.ExecuteTime` in the output-clearing script.
- Never hardcode bucket or profile names in code cells: read them from environment variables first, then from the project's runtime config file (for example `config/runtime_config.json`), and never `print()` them (printed values land in committed outputs). Edit the notebook JSON cells with a Python script, because text-replace edit tools in most IDEs cannot edit `.ipynb` JSON. Replacement cell pattern and rationale: `references/runtime-config-cell.md`.
- Never debug with `jupyter nbconvert --inplace`: it overwrites the notebook with failed-execution outputs and destroys fixes applied between runs. Write to a temp file (`--output /tmp/test.ipynb`) and copy back only on success.
- When a notebook cell fails, surface the failure instead of papering over it with stand-in data: do not swap in generated rows for data that did not load, a different or dummy model for one that did not load, a local file or session for a remote one, or a sample or row cap to escape a timeout, unless the user agrees, and do not change the cell's purpose or comment out the failing line to get a green run (a visible failure is recoverable; a plausible-looking result built on substitutes misleads everyone downstream). Self-fix only clear coding slips (typos, undefined names, a missing package). Retry a transient error (timeout, throttling, kernel restart) once, and only when the cell has no side effects such as writes or schema changes; otherwise check what partially happened first. For permission errors, missing inputs or environment mismatches, stop: show the error and the cell, explain the likely cause from what was observed, propose what the user can do, and wait. (external guidance, untested here)

## Related Rules And Workflows

- `workflows/notebook-analysis-update.md`
- `workflows/notebook-to-script.md`

## Pair With

- `python-best-practices`
