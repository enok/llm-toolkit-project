---
description: Change an existing Bronze, Silver, Gold, or warehouse-style data pipeline safely
---

# Data pipeline change workflow

Use when modifying ingestion, normalization, aggregation, storage layout, feature generation, or pipeline orchestration in an existing data platform.

## Steps

1. Classify the scope first: ingestion, schema, transformation, feature logic, orchestration, infrastructure, docs, or mixed.
2. Read the authoritative contract files before changing code: metadata, schemas, translation maps, job config, or storage conventions.
3. Trace the impacted path across config, pipeline code, scripts, tests, notebooks, and docs before editing.
4. Check whether the change alters grain, keys, partitions, filenames, S3 or warehouse paths, cache behavior, or downstream expectations.
5. Decide whether a backfill, reprocess, cache reset, or migration note is required and document that decision.
6. Implement the smallest safe change that preserves idempotency and observability.
7. Run the narrowest meaningful validation first, then broader tests if the change crosses layers.
8. Update docs, runbooks, and localized counterparts when behavior, commands, or outputs change.
9. Summarize operational impact clearly: what changed, what must be rerun, and what downstream readers should expect.

## Known pitfalls

- When a Gold (or other consumed) dataset changes schema (for example a column rename), update every notebook that reads it, English and pt-BR pairs alike. Also search for dynamically built names (for example `f'{col}_norm'` over a `raw_features` list), which a grep for explicit names misses, and check the pt-BR translation map for renamed columns and update it.
- For a SQL model pipeline built by a templating tool, validate with non-mutating steps, because executing a model rewrites warehouse tables: render or compile the project to see the dependency graph, then after each edit compile again, run the data tests, and dry-run the generated SQL; each real execution needs the user's go-ahead for that run. A dry run can fail only because an upstream model was never built: then fall back to compile output plus reading the SQL; any other dry-run failure is a defect to fix. Refer to other models and raw inputs through the tool's dependency functions, not literal table names; keep the connection profile with the project so scheduled runs find it; declare each model's materialization and document tables and columns; add or update model tests whenever neighbouring models have them. (external guidance, untested here)
- For many-table source-to-target mappings, write a mapping plan and get approval before any pipeline code, one target table at a time (batching causes hallucinated columns and context bloat). Per table: pick an anchor source table and list lookups; resolve synonyms by business meaning, not name similarity; prefer structured columns over generic key-value tables; classify each field as direct, derived, joined, aggregated, or gap, and search every source before declaring a gap. Never map NULL into a NOT NULL target: derive it, default it to a valid placeholder, or flag it. Cite only source names and types present in the supplied schemas. Plan casts for strict types; note join fan-out or duplicate risks, key type mismatches, and large-versus-small join sizes; sample ambiguous fields (formats, JSON, distributions) first. (external guidance, untested here)
