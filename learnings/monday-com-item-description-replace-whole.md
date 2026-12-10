---
title: "monday.com: an item's description can only be replaced whole through the API"
category: api
created: 2026-12-09
tags: [monday-com, mcp, graphql, item-description, doc-blocks, set_item_description_content]
---

# Problem
Adding text to an existing item's description through the monday.com MCP connector (GraphQL API). Observed in 2026-12.

# Failed Approaches
The description is stored as a doc, but the doc queries and `create_doc_block` do not find it ("Doc not found"), so a block cannot be inserted.

# Solution
The mutation that works is `set_item_description_content(item_id, markdown)`; it replaces every block of the description. Safe procedure:
1. Read the current blocks and save them to a file.
2. Build the whole new description as markdown: the new part plus the original text, word for word.
3. Write it.
4. Read the blocks again and compare the original part (text, bold, links).

# Why
The description can only be replaced as a whole. Tell the owner the side effects: every block then shows the API user as its author, also blocks written by someone else, and a markdown table is drawn with equal column widths.
