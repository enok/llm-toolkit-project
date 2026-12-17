# monday.com

How to work with monday.com boards and items from an LLM agent.

## Access options

1. **`mcli` CLI** (first choice): monday.com's GraphQL CLI, documented in the [mcli guide](https://developer.monday.com/api-reference/docs/mcli-cli-guide) (source `mondaycom/mcli`). It covers boards, items, column values, updates, item descriptions and docs, and runs raw GraphQL (`mcli query`, `mcli mutation`). A CLI keeps the API's tool definitions out of the model's context, which an MCP connector loads into every session (`rules/cli-over-mcp.md`). Install with `go install github.com/mondaycom/mcli/cmd/mcli@latest` or a release binary; authenticate through the `MONDAY_API_TOKEN` environment variable or `mcli auth login`, which stores the token in the OS keychain. Never pass the token on a command line that is logged or saved.
2. **MCP connector**: when `mcli` is not installed or lacks the operation; record which gap applied.
3. **GraphQL API directly**: with a personal API token kept in an environment variable, never on the command line or in a file under version control.
4. **User paste**: last resort, when none of these is available.

The notes below were observed through the MCP connector; `mcli item description` and `mcli doc` call the same GraphQL API, so expect the same limits.

## Item descriptions can only be replaced whole

Observed in 2026-12 through the MCP connector. An item's description is stored as a doc, but the doc queries and `create_doc_block` do not find it ("Doc not found"), so a block cannot be inserted. The mutation that works is `set_item_description_content(item_id, markdown)`, and it replaces every block of the description.

To add text safely:

1. Read the current blocks and save them to a file.
2. Build the whole new description as Markdown: the new part plus the original text, word for word.
3. Write it.
4. Read the blocks again and compare the original part (text, bold, links) with the saved copy.

Its result type is `DocBlocksFromMarkdownResult` with `success`, `block_ids` and `error`; asking for `id` fails ("Cannot query field id"). Select `{ success error }`.

Tell the owner the side effects before writing: every block then shows the API user as its author, including blocks someone else wrote, and a Markdown table is drawn with equal column widths.

### Size, partial writes and read-back

Observed in 2026-12 while rewriting finished items' descriptions:

- `set_item_description_content` failed with a generic internal error once the Markdown was too large: about 19 KB with 150 table cells worked, 20 KB with 224 cells failed (table cells count as blocks). A failed call leaves the old text; a smaller call that succeeds replaces the whole description, so a "first half only" write truncates the item. Check the file's size and cell count before writing; if it is too big, shorten older narrative (tables to lists, superseded steps to a link) rather than drop the new required tables, and say so in the text.
- `update_doc_block(block_id, content)` works on description blocks, so a small in-place edit does not need a whole rewrite. `create_doc_block`, `create_doc_blocks` and `add_content_to_doc_from_markdown` do not work on item descriptions ("Doc not found" or HTTP 500): test one small block before planning around them.
- `export_markdown_from_doc(docId: <description id>)` returns the description as Markdown: use it for the before copy (taken from the live text just before the write) and for the read-back.
- Verify each rewrite with an independent read-back: byte-compare against "new part + saved original" where possible; otherwise compare the start, the join and the end, normalising rendering differences (spaces, table pipes, bold markers, blank lines).
- Tell any other session that edits the same description to keep your change: the next whole replace overwrites it.

## Linking items to their origin in a planning tool

When asked to link tickets to "the PM tool" or a plan:

1. Find out which tool is meant; it may not be the one used for priorities.
2. Search the existing items for the pattern they already use (an ID column holding the plan's deliverable and milestone code, a reference column naming the source task word for word, an epic relation, a description header) and copy it rather than invent a second one: the pattern on the oldest items is the team's agreed convention.
3. Before promising a link, check whether the source tool has a URL per item. If not, link the nearest stable page (the task list) and name the item in the link text; text columns cannot hold links, so the clickable link goes in the description.
4. Audit read-only and report the gaps; change only the items the owner approves.
5. When several numbering sources disagree (a plan file and the UI order), check the team's own reference values before calling a code wrong.
