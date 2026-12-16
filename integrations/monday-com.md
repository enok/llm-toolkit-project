# monday.com

How to work with monday.com boards and items from an LLM agent.

## Access options

1. **MCP connector**: the usual route, which exposes the GraphQL API as tools. monday.com's official CLI is for building apps, not for board and item work, so `rules/cli-over-mcp.md` leaves the connector as the first choice.
2. **GraphQL API directly**: with a personal API token kept in an environment variable, never on the command line or in a file under version control.
3. **User paste**: last resort, when neither is available.

## Item descriptions can only be replaced whole

Observed in 2026-12 through the MCP connector. An item's description is stored as a doc, but the doc queries and `create_doc_block` do not find it ("Doc not found"), so a block cannot be inserted. The mutation that works is `set_item_description_content(item_id, markdown)`, and it replaces every block of the description.

To add text safely:

1. Read the current blocks and save them to a file.
2. Build the whole new description as Markdown: the new part plus the original text, word for word.
3. Write it.
4. Read the blocks again and compare the original part (text, bold, links) with the saved copy.

Its result type is `DocBlocksFromMarkdownResult` with `success`, `block_ids` and `error`; asking for `id` fails ("Cannot query field id"). Select `{ success error }`.

Tell the owner the side effects before writing: every block then shows the API user as its author, including blocks someone else wrote, and a Markdown table is drawn with equal column widths.
