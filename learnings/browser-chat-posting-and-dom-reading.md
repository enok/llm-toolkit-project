---
title: Post exact approved text in a web chat and read chat messages reliably
category: toolchain
created: 2026-12-08
tags: [browser, chrome, chat, mention, composer, dom, tab-group, approval]
---

# Problem
An agent had to post a multi-line message the user had approved word for word, as a reply in a web chat, with one @mention, and to read recent messages across channels and DMs through the browser extension.

# Failed Approaches
- Returning message text from the JavaScript tool failed with "BLOCKED: Cookie/query string data" whenever the text held URLs with query strings.
- Reading a long message in one call returned it truncated, so part of it was never seen.

# Solution
- Read messages from the DOM (each message is a list item with its own id; time, author and content are child elements). Strip URLs and `? & =` from the text before returning it, and read long messages in slices.
- To post: open the reply on the target message (context menu, Reply), type each line, press Shift+Enter between lines, type the mention prefix and pick the person from the suggestion list (Tab), then zoom on the composer and compare it with the approved text before pressing Enter. Record the new message id.
- Close every tab the agent opened as soon as the browser work is done, so its tab group disappears.

# Why
Enter sends the message and a typed "@name" is not a mention until it is picked from the list; the output filter treats query strings as possible secrets. Comparing the composer to the approved draft is the last check that what goes out is what the user approved.
