# Scheduled-task lessons

Detail behind `workflows/automation-maintenance.md`. Read when renaming a
folder a scheduled task uses, firing a catch-up, scheduling a deferred
follow-up, building chained tasks, consolidating tasks, reviewing or renaming
tasks, deleting paused ones, or setting up a daily job such as a backup on a
person's own computer.

## Contents

- [Attached folder rename](#attached-folder-rename)
- [Catch-up after a usage limit](#catch-up-after-a-usage-limit)
- [Many daily automations](#many-daily-automations)
- [Deferred follow-ups](#deferred-follow-ups)
- [Chained email-to-folder and workbook-update tasks](#chained-email-to-folder-and-workbook-update-tasks)
- [Consolidation: pause only enabled repository writers](#consolidation-pause-only-enabled-repository-writers)
- [Orphaned worktrees from parallel save requests](#orphaned-worktrees-from-parallel-save-requests)
- [Prompt size cap](#prompt-size-cap)
- [Default model](#default-model)
- [Where a task can be edited](#where-a-task-can-be-edited)
- [Edit a long prompt from the live text](#edit-a-long-prompt-from-the-live-text)
- [Draft instead of send: notify the person](#draft-instead-of-send-notify-the-person)
- [Scheduled backup finds the database busy: retry, then fail](#scheduled-backup-finds-the-database-busy-retry-then-fail)
- [Daily job on a laptop: schedule it when the laptop is awake](#daily-job-on-a-laptop-schedule-it-when-the-laptop-is-awake)
- [A busy check by script name also matches harmless commands](#a-busy-check-by-script-name-also-matches-harmless-commands)
- [Checks around a schedule change](#checks-around-a-schedule-change)
- [Readers after writers](#readers-after-writers)
- [Before an owner deletes paused tasks](#before-an-owner-deletes-paused-tasks)
- [Renaming a task that looks itself up by name](#renaming-a-task-that-looks-itself-up-by-name)
- [Reading the task list completely](#reading-the-task-list-completely)
- [Create a computer-bound task complete](#create-a-computer-bound-task-complete)
- [Prove that a scheduled run did its work](#prove-that-a-scheduled-run-did-its-work)
- [Find which scheduled tasks use the most of the usage limit](#find-which-scheduled-tasks-use-the-most-of-the-usage-limit)
- [Approval card on a task created from a session](#approval-card-on-a-task-created-from-a-session)
- [Moving a task to another project](#moving-a-task-to-another-project)
- [Pid locks](#pid-locks)

## Attached folder rename

A computer-bound scheduled task has attached folders ("folders" in its
settings). A reorg that renames one can update the task prompt but not the
attachment.

- `update_trigger` has no folders field (only name, cron, enabled, model,
  prompt). Do not try computer use on the Claude desktop app: it does not
  resolve as a controllable app, so any setting only that app can change is
  the user's to change there (see "Where a task can be edited").
- Do not create a replacement task with the new folder while keeping the old
  one disabled: the auto-mode permission check refused it; re-enabling a task
  can be refused the same way. `fire_trigger` for a one-off catch-up was also
  refused once; a single retry after the owner explicitly asked to finish the
  pending tasks went through.
- Before the move: pause every task that reads the folder and write a pause
  record (id, enabled_before, next run, pause time) so any session can resume
  exactly those.
- When creating tasks, attach the folder's PARENT (or a stable root) so renames
  below it only need prompt edits; mount name = the folder's basename
  (`$HOME/mnt/<basename>`).
- After the move: update prompts with `update_trigger` (re-signed for the
  computer), then ask the user to change the attached folder in the task
  settings and toggle the task on.
- Keep a task paused while any path it uses is broken; record skipped runs and
  offer a one-off `fire_trigger` catch-up after checking the run history (see
  "Catch-up after a usage limit").
- Why: folder attachments are approved by the user on the device and are not
  editable through the scheduling API; enabling or creating device-bound tasks
  may need a human decision.

## Catch-up after a usage limit

Observed once: a daily scan task (one schedule only) skipped its normal run
while paused for a folder move; catch-ups were then fired by hand. The owner
got three digest emails and the run history showed more sessions than fires.

- The first catch-up ended FAILED with reason USAGE_LIMIT_REACHED after about
  9 minutes; a second, fired 2 hours later, ended the same way. The third,
  hours later, succeeded (22 minutes) but was not the only run that day.
- During the third run two other sessions of the same task also ran: one of
  about 41 minutes that started before the third fire, and one of about 1
  minute that saw the work already done and only sent a note.
- Most likely these were the FAILED catch-ups resuming once usage returned
  (inferred from timing, not confirmed). A run ending FAILED on a usage limit
  is therefore not necessarily dead, and the task cannot know about the other
  session unless its prompt checks for work already done today.
- The shared xlsx tracker survived because every write was guarded by the
  file's mtime: one write aborted with exit 3, the run re-read the file and
  redid the write. A read-only audit afterwards found no duplicate ids.
- Do not treat a catch-up that ended FAILED as finished, and do not keep
  firing catch-ups until one succeeds (that produced the overlap): fire a
  catch-up at most once.
- The remaining catch-up guidance in `workflows/automation-maintenance.md` › Catch-up runs and overlapping
  sessions (check run history first, single-run guard, audit shared files) is
  general guidance, not observed in this session.

## Many daily automations

Rule: `workflows/automation-maintenance.md` › Hygiene. Rationale: the usage limit is shared across the window, so a retry hits the same limit and small start-time nudges keep the same total work in it (observed with back-to-back digests plus a priority task).

## Deferred follow-ups

Rule: `workflows/automation-maintenance.md` › Deferred follow-ups. Rationale: deferred tools are invisible until searched, so "I can't" needs evidence; the stated check lets the user see the limit is real.

## Chained email-to-folder and workbook-update tasks

Split one flow that turns emailed documents into saved files and then workbook
rows into two tasks with a shared contract file. A single task that downloads,
parses and rewrites the workbook is hard to review. Splitting the writers gives
each a small blast radius.

- Ingest task: only the mail downloader. It removes mail-carried passwords,
  saves under the existing naming convention, emails the saved paths only when
  something new arrived, and uses a lookback window with slack plus a cutoff
  date for the first run. Dry-run the first run and list the files it expects to
  save.
- Update task: runs later, reads the saved files, changes the workbook
  additively (never regenerates), keeps a state file and a log, and ignores
  history before the cutoff.
- Update the prompt BEFORE enabling or first firing: editing it after enabling
  let the first firing run the old prompt and do nothing.
- Review findings: cells starting with `=`, `+`, `-` or `@` are prefixed so
  they stay text (formula injection). Connector write tools cannot be removed
  from a task, so the prompt carries an allow-list and pins the SHA-256 of every
  script it may run; re-pinning needs the owner's approval. No unattended
  deletes; unknown or generic routes go to quarantine; a poison-pill guard stops
  on `#REF`; regex limits; a spreadsheet-lock check before each commit.
- A first create may attach only one requested folder: recreate once and verify.
- Local-folder tasks run only while the computer is on with the app open; say
  so in the task description.
- Never put derived passwords, tax ids, biller names, personal ids or folder
  paths in the prompt; use an untracked local secrets file.

## Consolidation: pause only enabled repository writers

Rule: `workflows/automation-maintenance.md` › Hygiene. Rationale: the recorded list is the only way to restore the prior schedule state without side effects. A long-lived consolidation PR is the base for further harvests.

## Orphaned worktrees from parallel save requests

Rule: `workflows/automation-maintenance.md` › Unsaved-work sweep. Parallel "save learnings, then archive" requests leave orphaned drafts in separate worktrees and stuck in-progress ledger rows. Rationale: a main checkout parked on a feature branch mixes new work with old and hides what is on main.

## Prompt size cap

Some schedulers cap the stored prompt of a scheduled task; one capped a task's prompt at about 2,000 bytes (observed when moving a task with a long prompt into a project). Keep the full run instructions in a file the run can read, versioned or in a shared folder, and make the stored prompt a short pointer to that file plus the hard limits that must hold even if the file cannot be read (what the run may write, what needs the owner's approval). To change what a run does, edit the file; edit the prompt only when the pointer or the limits change.

## Default model

Let `model-selector` check the complexity of every scheduled task, new or existing, and pick
its model: Haiku 5.5 (`claude-haiku-5-5`) for a simple one, a stronger model only
when the job really needs it. Without a selector, use Sonnet 5.6
(`claude-sonnet-5-6`). Name the model and the reason when reporting the task.

1. Create the task, due late enough to set the model first. `create_trigger` has no model field, so the task starts on
   the creating session's model, often a more expensive one.
2. Set the model at once with `update_trigger` (`model:` with the full ID
   of the picked model), before the first run. The rule covers every scheduled
   task, new or existing: an existing one that shows no model, or Opus without
   a recorded reason why the job needs it, is moved to the picked model.
3. Read the task back and report the model it shows. An inherited model is
   never accepted just because it is already there. If no model is shown, treat
   it as not set.
4. If the model shown is still not the right one, pause the task at once
   (`enabled: false`), so that no run uses an inherited model. The owner's
   standing rule covers this pause of a task you just created; for an existing
   task, ask the owner before pausing it. It is the normal
   case for a task that requires a computer: the API refuses to change its model.
   - Give the owner the exact step: that computer's desktop app, the task's
     settings, the model.
   - Say plainly that the task is paused and will not run until the model is set.
   - When the owner says it is done, read the task back. Turn it on only if it
     shows the right model, and report the next run. If a one-shot's time has
     passed, set a new one.
5. A task bound to an existing session runs on that session's model, and setting
   the task's model does not change it. Create a task that starts a fresh session
   instead. If the owner needs the bound one, keep it enabled only if that session
   runs the picked model or the owner accepts its model; otherwise pause it.
   Exception: a `send_later` message that only continues this conversation's own
   work (usage-limit resume, monitoring poll) needs this session's context, so it
   keeps this session's model. Name the model and the reason when arming it, and
   do not pause it. A new standalone job still starts a fresh session.

### An empty model can mean Opus

Observed: tasks created from a chat channel were saved with an empty model.
The log of one such run showed `init: model=claude-opus-5-6`, although its job
was a light mail check. The task list shows no error, so the rule was broken
without a sign.

- When reviewing tasks, list every enabled or paused one with its stored model
  (`derived_state.model`). Treat an empty value as a finding, like Opus.
- Fix it with an update that sends only the top-level field
  `{"model": "<picked model ID>"}`. Observed on seven tasks: the prompt, the
  schedule and the on or off state stayed the same. Do not send a partial
  `job_config`: an update replaces all of it, and the API refused one that had
  only the model.
- Read the task back, then confirm the model in the `init:` line of the next
  run's log. A one-shot bound to an existing session accepts the field too, but
  may still run on that session's model (step 5 above).

## Where a task can be edited

Where the edit is made decides whether it takes effect.

- A task that fires into a chat channel's session is listed and edited only
  from that channel; edit it there, not from another session.
- A task bound to a computer: its model changes only in that computer's
  desktop app, and a new prompt takes effect only when approved in a
  conversation linked to that same computer. Name, schedule and enabled state
  change freely. Computer use cannot drive the desktop app itself, so hand the
  model change to the user with the exact setting named.
- The scheduling API enforces the same limit: changing the prompt or the
  connector list of a computer-bound task from an unlinked session returned
  HTTP 403 `routine_bind_update_proof_required` (observed on two tasks). Do not
  look for another route. Give the owner a short block to paste into the task,
  or make the change in a file the prompt already reads.
- A task inside an app project runs on that project's model. Setting a model on
  such a task was refused (observed once, five tasks: one from inside its own
  project, four from outside theirs), so do not retry. For a new task, step 4
  of "Default model" still applies; the owner's step is the project's model
  setting, which may also change the model of the project's new chats.
  Recreating the task outside the project was not tested.
- A task created from a session starts on that session's model; see "Default
  model".
- Why: each of these limits is enforced by the scheduler or the app, so a
  retry from another surface fails the same way.

## Edit a long prompt from the live text

When changing a long scheduled-task prompt or rules file, read the live text,
apply each change as an exact string replacement that must match once, and
check the result with a diff against the live text. A copy retyped by an agent
is not byte-faithful and must not be the base of an edit. Why: a silent
retyping error changes limits or paths nobody reviews.

## Draft instead of send: notify the person

When a scheduled run changes from sending a message to saving a draft, add a
notification to the same change: what is waiting, where, and that the person
must press Send. A sent message announces itself; a draft does not, so without
the notification it goes unseen. For Slack's own draft limits see
`integrations/slack-cli.md`.

## Scheduled backup finds the database busy: retry, then fail

A scheduled backup that finds the database busy waits and tries again for a
set time, for example every minute for 30 minutes. If it is still busy, the
job saved nothing, so it writes an error line to its log and exits with a
non-zero code. Observed once: the script skipped the day and exited 0, so a
missed backup looked like a good run. Skipping with exit 0 is fine only when
the next run makes up for the missed one, such as a full re-index. Also check
the age of the newest good backup, because a job that never started reports
nothing.

## Daily job on a laptop: schedule it when the laptop is awake

Choose the hour of a cron or launchd job on a MacBook or other laptop with
care: an hour when the person normally uses the laptop, not the night.
Observed: a backup set for 03:17 failed three days in a row, because the
laptop was asleep on battery and woke for only about 2 seconds every 15 to 18
minutes. The same snapshot took 30 seconds when awake. A keep-awake agent that
works only on AC power does not protect a night job on battery. After changing
the time, check that the first scheduled run finished and that its output is
good.

An enabled task that has passed several slots with no recorded run is probably
not doing its job: compare its creation date with its last run, and its hour
with the hours the laptop is in use. On macOS, `pmset -g log` lists sleep, wake,
and display on and off events. State how many days the log covers and whether
they were normal working days. A missed slot suggests a sleeping laptop but does
not prove it.

## A busy check by script name also matches harmless commands

A check that searches every command line for a script's name (`pgrep -f`) can
say the job is running when it is not: it also matches an editor, a `grep` or
an agent command that only mentions the file. Observed once: this made a
backup run skip. Prefer the job's own lock. If the job has no lock, treat a
name match as "maybe busy": look at what the process is before you skip or
give up, and let the retry above absorb a short false match.

## Checks around a schedule change

- Next run. Read the next run time in the update result at once. A slot still
  ahead today fires today, perhaps before the owner has settled an open question
  such as the model. Pick a day whose next run leaves time for the decision, or
  tell the owner. Observed once: a weekly job moved to the current weekday was
  due two hours later; one weekday earlier put the first run in the next week.
- Leftover text. The stored prompt often repeats the old hour, or another task's
  old name, and does not change with the schedule. Search the task's prompt and
  the prompts of tasks that refer to it. Correct by exact replacement from the
  live text, or give the owner the find and replace pairs when the prompt is
  long. A leftover time does not move the run, but it misleads readers. In a new
  prompt, leave the run time out unless a step depends on it.
- Time zone. A cron with no time-zone prefix ran in UTC while its prompt named
  local hours. Convert before comparing, and prefer an explicit time zone.
- Model. Before a model change across all tasks, single out jobs whose results
  are recorded per model (benchmarks, resource audits): their earlier scores
  become stale and new verdicts hold only for the new model. The owner picks the
  model the resources are mainly used with.

### Update calls that did not run: resend one at a time

Several schedule update calls sent in parallel, in one batch, can return that
some did not run (observed twice in one session). Read every result, resend only
the missing ones, one at a time, and list the schedules again at the end. Setting
a name or a cron to a fixed value is safe to repeat; a create call is not, so
list first.

## Readers after writers

Place a task that reads the result of other tasks after the longest expected run
of the last writer. A daily usage or cost report belongs after the last task it
reports on, or that task is always missing from the same day. When the writer
runs several times a day, check its last run, not its first (observed: a last
run set 47 minutes after the report that reads it). Keep it clear of
local jobs that take the same lock, such as an hourly re-index. Before moving a
report, check whether its script assumes a fixed hour.

## Before an owner deletes paused tasks

Observed once: while the owner deleted paused tasks by hand, an enabled task
also disappeared from the list (cause not confirmed). It could be rebuilt only
because its full definition had been read earlier.

- Before the cleanup, keep the id, name, schedule, enabled state and prompt of
  every task, and give the owner the exact names to delete.
- Call a paused task safe to delete only after naming the enabled task that does
  the same job. Twins can differ only by a suffix, so quote full names.
- Afterwards, compare the live list with the saved one and report every enabled
  task that is missing, with what nobody watches any more. Offer to recreate it;
  its run history is lost.

## Renaming a task that looks itself up by name

A prompt may find its own task by exact name, for example to switch itself off
when its goal is met. A rename alone breaks that step. Search every prompt for
the current name first, then change the prompt together with the name or keep
the name.

## Reading the task list completely

- A page can end early because of its size: follow the cursor until none is left.
  Listings and update results carry full prompts, so give the check to a cheaper
  read-only lane that returns a short table.
- The list can miss tasks the owner sees in the app. Observed once: a paused task
  inside a project was in the app but not in the listing, with completed tasks
  included. Say what the listing cannot show, and never infer a task's content.
- Flag an empty model, and a task whose prompt uses local folders while none is
  attached. A succeeded run does not prove that files were written.
- Another session may be editing the same tasks: schedules changed between two
  reads minutes apart. Re-read before acting on a finding.

## Create a computer-bound task complete

The link to a computer and the attached folders are set only when the task is
created. A task created without them cannot be bound later (observed twice), so
the fix is a new task, with the old one disabled.

- Pass the local-device flag and every folder a run touches in the same create
  call, including sibling code and worktree folders. One task needed a sibling
  worktree folder that was not attached, and it had to be recreated.
- Read the task back after creating it: check the computer, the folders, the
  schedule and the next run.

## Prove that a scheduled run did its work

A manual or scheduled fire can show "succeeded" about a second later. That says
the run was handed to the computer, not that the work was done.

- Make every run append one line to a log file, also when there was nothing to
  do, and check that line or the real output.
- Name the shell in the prompt. In some runs the bridge VM shell saw no attached
  folder, so file and git steps had to use the computer's native shell.
- Before a manual test run, list what the task sends. A test fire repeats the
  real effects: in one case the day's email went out twice.
- After changing a script whose SHA-256 is pinned in a prompt, ask the owner to
  approve the new pin in the same piece of work. Otherwise the next run refuses
  the script and skips that step.

## Find which scheduled tasks use the most of the usage limit

The task list shows no token count per task. Read the usage page first to see
which surface uses the limit. Then rank the tasks by runs per week, times model
cost, times length of the last run, and start with the top of the list: fewer
runs, a cheaper model, a cheap check before the expensive step. In one case
the usage page showed 91 percent for the surface that runs the scheduled tasks
(it also holds interactive sessions). The list added up to about 190 runs a week,
and many appeared to end with nothing new (an estimate, not measured).

## Approval card on a task created from a session

Observed once, in a project with trusted-device protection: `create_trigger`
saved the new task switched off and the app posted a card with an "Allow"
button. One tap switched the task on, although the owner had asked for it to
stay paused and had been told not to tap.

- When the task must stay off, say in the first line of the reply what the
  card's button does.
- After a tap, pause the task again (`enabled: false`), read it back and check
  that no older copy now runs beside it.

## Moving a task to another project

Observed once: a task whose prompt read procedure files from its old project's
shared folder was recreated in a new project. The new project's session could
not see those files, and reading the old project's session transcript was
refused.

- Before creating the copy, list every path the prompt reads and check each one
  from the new project.
- Do not rewrite a missing file from memory. Ask the owner to download and
  attach it, or to approve a route to it, and compare its size and SHA-256
  with those of the original.
- Until every file is in place, keep the old task on and the new one off. Then,
  between two runs, turn the old one off and the new one on.
- Compare the two stored prompts by hash, not by eye.

## Pid locks

- Remove a pid lock only as its owner: in the exit trap compare the pid in the lock with `$$`; an unconditional `rm` removes another job's lock. Treat a lock folder that has no pid yet as stale only after a grace period, because its run may be starting.
- A pid in a lock can be reused after a reboot: treat the lock as stale when its mtime is older than the boot time (`sysctl -n kern.boottime` on macOS).
