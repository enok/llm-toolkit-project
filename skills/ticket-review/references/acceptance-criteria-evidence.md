# Acceptance criteria: evidence from plan to close

Checks on how a ticket's acceptance criteria (AC) get proven, from closing backend tickets in 2026-12. Read the first two sections when you plan the ticket, the test totals section each time a pipeline gives you evidence, and the rest right before you close. How to collect lessons from review comments at the close is in `lessons-from-review-comments.md` › Before closing a ticket.

## An acceptance check waits for another ticket's feature: ask in the plan
A criterion that can't be verified until another team or ticket ships its part is a planning question.
- While planning, go through each criterion and list what its check needs that other tickets still have to deliver: a route, a service version, data in an environment. Write the blockers and their tickets in the plan.
- Ask the tech lead right then whether the check can come later or move to its own ticket. In one case this was asked only at the end, and a finished ticket stayed open for a week.
- If the check moves, give the follow-up ticket an explicit trigger (what must ship first), link both tickets, tell the reviewer in their own thread, and then close the first one.

## A criterion needs a document only someone else can edit
- Ask early who keeps the authoritative document, register or wiki page. The page people read can be an export, and the next sync overwrites an edit made there. Look for a note on the page that names its source.
- If you can't edit the source, send its keeper the exact text to add and ask them to confirm when it is in. Keep the criterion open until you have seen the change or their confirmation.

## Copy the test totals when the pipeline runs
CI test reports and artifacts expire, and an old job or pipeline can later show zero tests. On the day of the run, write into the evidence the total, passed, failed and skipped counts, the name of each failed test, the commit, the pipeline link and the date. A link alone can't be checked later.

## Before closing: does each test named as evidence still exist on main?
A later refactor can move, rename or delete a test. Right before the close, fetch the main branch and search it for every test class and method named in the evidence. If one moved, name its new place. If one is gone, find or write the test that proves the criterion now, or leave the criterion unticked.

## Closing with a criterion still open: leave it unticked
When the tech lead agrees to close a ticket with an item open, do not tick that criterion. Say in the closing comment what is missing, who will finish it, where it is tracked, and who agreed to the close.
