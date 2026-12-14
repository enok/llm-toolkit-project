---
description: Add a new dataset or external feed to a data platform with contracts, validation, and docs
---

# Dataset onboarding workflow

Use when adding a new source dataset, external feed, or research extract to a data platform. This includes APIs, flat files, warehouse exports, and public open-data sources.

## Steps

1. Confirm source access, license, rate limits, refresh cadence, and permitted use.
2. Decide the raw landing contract first: path, filename, partitioning, replayability, and whether the source is immutable, append-only, or snapshot-based.
3. Add or update the metadata or config source of truth before writing downstream transformation logic.
4. Define downstream schema, keys, grain, nullability, and temporal semantics explicitly.
5. Implement ingestion with idempotency, retry behavior, and resumable or backfill-safe operation where feasible.
6. Add focused tests for contract parsing, schema validation, and at least one end-to-end happy path.
7. Update docs or runbooks with dataset purpose, refresh cadence, validation commands, and operational caveats.
8. If localized docs or translation maps exist, sync them in the same change or record intentional drift.
9. Call out cost, storage, and reprocessing impact when the dataset changes orchestration or infrastructure behavior.

## Known pitfalls

- An automated cleaning pass should lose as little information as it can: a value becomes NULL only when it cannot be interpreted at all; anything readable is kept, even if odd. For dates and times in mixed formats, try several formats in order with parsers that return NULL instead of raising, choosing formats from a varied sample, not the first rows; a field that fails structured parsing keeps its raw text and is listed in the report. Strip surrounding spaces from text but leave letter case alone unless a requirement asks for it. Never drop columns as part of cleaning. Convert units only when one unit clearly dominates; flag a column with no clear majority unit instead of converting it. Flatten nested values only if the target schema needs a flat shape. Finish with a short report: what changed, in which columns, how many rows, and why. (external guidance, untested here)
- Do not finalize cleaning logic before a data profile (null rates, distinct counts, ranges, format variance) exists; record the profile evidence in the plan, or the reason it was declined. Verify by running the transformation into a temporary, size-capped, expiring sample table, fixing runtime errors, profiling it, and comparing every transformed column with the source profile: flag NULL-rate increases beyond about 1 percent and unexpected range or format shifts, find rows where the source is non-null but the output is null, fix, and repeat. Test only what the change was meant to fix, and document per transformation the issue found, the change applied, and the benefit. (external guidance, untested here)
