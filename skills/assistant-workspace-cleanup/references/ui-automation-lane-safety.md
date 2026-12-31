---
trigger: model_decision
description: Load when dispatching any agent or lane that drives a browser or desktop UI (owned tabs only, stable-ID allow-lists, live re-read before acting, named concurrent lanes, no sign-in for the user)
---

# UI automation lane safety

A lane driving a browser or desktop UI works inside the user's own profile,
beside tabs, windows, and sessions it did not create. What it sees there is
shared live state: other sessions, scheduled tasks, or the user can change it
between a snapshot and a click, and look-alike items (repeated titles,
"Untitled" entries) are common. These constraints add to
`rules/external-write-authorization.md` (authority for each mutation) and
`rules/command-safety.md` (credential handoff); they do not replace them.
Procedure that applies them: `skills/assistant-workspace-cleanup/SKILL.md`.
Result-size, wait, screenshot and multi-browser limits of the browser tools:
see "Browser tool limits" below.

## Contents

- [Scope of touch](#scope-of-touch)
- [Destructive and configuration steps](#destructive-and-configuration-steps)
- [Concurrent lanes](#concurrent-lanes)
- [Sign-in](#sign-in)
- [Return](#return)
- [Browser tool limits](#browser-tool-limits)
- [Chat panes: reading messages and posting approved text](#chat-panes-reading-messages-and-posting-approved-text)
- [Missing messages when reading chat page text](#missing-messages-when-reading-chat-page-text)

## Scope of touch

- Record the ID of every tab or window the lane creates, and navigate, reuse,
  or close only those. Pre-existing tabs, even empty ones, are never cleanup
  targets.
- On a cookie or consent prompt, choose the most privacy-preserving option
  offered (reject non-essential cookies); never accept tracking to clear a
  banner.

## Destructive and configuration steps

- Act only on an explicit allow-list of stable IDs (for example the UUID in
  the item's URL) supplied by the dispatch. Never pick a target by title,
  position, or search hit. The dispatch also names known look-alikes as a
  deny-list; a deny-list match stops that item.
- Re-read live state immediately before each destructive or configuration
  step: open the item, confirm its ID matches the allow-list entry, and confirm
  the precondition the plan relied on (empty, paused, finished, unpinned) still
  holds. A snapshot from inventory or approval time is a hint, not evidence.
  The root applies the same re-read to state its plan depends on when it
  presents that plan for approval.
- If live state contradicts the plan, an ID is not on the allow-list, or an
  unexpected dialog appears, skip the item and report it. Never adapt the
  action to the new state.
- Sliding or animated panels move under the pointer: wait for them to settle,
  take a fresh screenshot, click again, and confirm the result from a state
  summary, not from the click. A setting can live both in the operating system
  and in a vendor app; check both before reporting it changed.
- Selecting the first row can move the whole list: a selection toolbar replaces
  the banner above it, and every row shifts. A shift-click aimed from the earlier
  screenshot then lands on the wrong row (observed in a cloud drive's trash: five
  rows selected instead of three). Take a new screenshot after the first click,
  then check the "N selected" count and the highlighted items against the
  approved list (by ID where shown; if names cannot tell two items apart, delete
  neither) before clicking delete, and the item count again in the confirmation
  dialog. Never use "Empty trash" for an approved subset.

## Concurrent lanes

- Every dispatch of a UI lane names the other lanes, sessions, or scheduled
  tasks known to be active on the same account or browser profile, with their
  scope, so observed side effects are attributed correctly. Changes inside a
  named scope are expected; changes outside every named scope are reported,
  never assumed benign.
- Split concurrent UI lanes by disjoint ID sets, per
  `rules/multi-agent-orchestration.md`.

## Sign-in

- Never sign in, enter credentials, approve a second factor, or trust a new
  device on the user's behalf. If the browser in use is not signed in (for
  example it redirects to a login page), stop and ask which signed-in browser
  to use, or ask the user to sign in.

## Return

- Report per ID: the live state confirmed just before acting, the action, and
  the result.
- Report every deviation explicitly: a tab or window touched that the lane did
  not create, an item skipped or changed outside the allow-list, a changed
  precondition, an unattributed change in shared state. With none, state
  `deviations: none`.

## Browser tool limits

Tool-side limits, not site behavior; knowing them avoids misdiagnosing the page
and wasting retries. Observed failures in long runs: a single wait over 10
seconds was rejected; a very long page extraction exceeded the result-size
limit; the file-upload tool refused host file paths; the JavaScript tool
redacted cookies and query strings; tab handles from an earlier turn were
reported "not in the tab group"; a screenshot right after navigating to a heavy
app failed with a zero-width error.

- A custom (React-style) widget that ignores a plain `click` (dropdown stays
  closed): dispatch on the trigger `pointerdown`, `mousedown`, `pointerup`,
  `mouseup`, `click`, in that order, and pick the option the same way. Do not
  assign `.value`; the framework tracks its own state.
- Start each browser turn with the tab-context call and use the ids it returns;
  do not reuse tab ids across turns.
- Chain waits of 10 seconds or less instead of one long wait; retry a failed
  screenshot after a short wait.
- Split long extractions (fewer scrolls per call, or a subtree) instead of
  extracting a whole lazy list in one call.
- When a file must be attached from the owner's disk and the tool cannot read
  the path (do not pass a local path), ask the owner to click the page's upload
  control and continue after.
- Expect redaction in script results; log what you need in short fields.
  Query-string-like returned text is blocked outright.
- A "not connected" message from the extension is often transient: retry once,
  then tell the owner how to reconnect. It can also appear in the middle of a
  publish or save: re-read the page state before doing anything else and never
  assume the publish landed (or did not land); a retry on an unread state can
  duplicate it.

### Several browsers connected

- Do an explicit select-browser (or switch-browser) step before any tab action;
  a tab call without it can land in the wrong browser or fail.
- Each account or identity may have its own Chrome profile. Pick the profile
  that is signed in to the account the task needs, and never sign in for the
  owner.
- Prefer the real signed-in browser over the built-in app browser, which is
  often signed out of the services the task needs.

## Chat panes: reading messages and posting approved text

The details below were observed in one chat application. Another one may
differ, so confirm the behaviour in the application in front of you before
relying on it (with the owner's approval, a harmless test is the way to
check a reply control, a mention picker or a newline key).

- Where the page is structured like that application, read messages from
  the DOM rather than from a screenshot: each message is a list item with
  its own id, and time, author and text are child elements of it. Read a
  long message in slices so no part of it goes unseen. Stripping URLs and
  the characters `? & =` from text is a workaround for an output filter
  that blocks returned text containing what looks like a query string. It
  applies only to chat message text being returned through a tool, not to
  page content in general. Mark each removal (for example `[url removed]`)
  so a stripped message is not taken for the whole message, and never return
  cookie, token or session values this way.
- Post only text the owner approved, to the target the owner approved, and
  post it through the target message's own reply control (context menu,
  Reply). Where Enter sends, as it did there, type the message line by line
  with Shift+Enter between the lines.
- For a mention, type the prefix and pick the person from the suggestion
  list (Tab, only while the list is open: with no list Tab moves focus out
  of the composer). A typed `@name` is ordinary text, not a mention, until it
  is picked.
- Before pressing Enter, check four things besides the wording, reading the
  composer's text from the DOM where possible and by zoom otherwise: the
  composer was empty before you typed, with no text left from an earlier
  attempt; the reply label or channel name shows the approved target; each
  mention resolved to the named person, not a similarly named one; and the
  editor has not reformatted what was typed (`*`, `_` or backticks turned
  into formatting, a link expanded). Any mismatch means clear the composer
  and retype; never send what is close enough
  (`rules/human-comment-reply-gate.md`).
- After sending, re-read the posted message and compare it with the
  approved text, because the composer and the posted result are not always
  the same. Record the id of the new message as the evidence of what was
  posted, and report any deviation instead of leaving it.
- Close every tab the lane opened as soon as the browser work is done, so its
  tab group disappears instead of staying in the owner's window.

## Missing messages when reading chat page text

Compare the collected replies with the reply count the page shows: chat web
pages load only the messages near the visible area, so text read from the
page can silently miss some.

- Scroll the whole list or thread, collect items by their id, and compare
  the number collected with the reply count the page itself shows. Read
  again every thread that does not match.
- A thread whose parent has scrolled out of view loses its first reply if
  the script simply drops the first item.
- This applies when every reply must be collected. For reading a chat only
  for context, and for long scroll loops freezing a tab, see
  `skills/ticket-review/references/merge-request-review-checks.md`,
  "Reading chat for context".
