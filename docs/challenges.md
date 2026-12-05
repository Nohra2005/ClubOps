# Challenges we faced

What made ClubOps hard to build, what we did about it, and what is still open. Plain and honest, for the
report and for the next team. Last updated 2 December 2026 (main `af6938d`). Fixed failures have full rows in
[failure-matrix.md](failure-matrix.md); things we cannot fix are in [limitations.md](limitations.md).

## 1. A cheap model reads the same rule differently each time

We chose Claude Haiku 5.5 to keep each plan under $0.05, and engineer around its limits instead of paying for
a bigger model. The cost of that choice:

- **Verdict drift.** Rebuilding a plan re-read every rule, and Haiku sometimes changed its mind on a rule
  nothing had touched. Moving a workshop by four days added a "speaker CV" approval for an event with no
  speaker. Fix: a date-only edit keeps the earlier verdicts (#259, F-598).
- **Guessing "ask OSA" for facts only the cabinet knows** (posters? which room?). Fix: such questions go to the
  cabinet once, not to OSA (#257, F-594, F-595, F-604).
- **Noisy warnings.** The same three publicity warnings showed on 13 of 13 events, some with no reason.
  Fix: a warning shows only when the event makes it relevant, and always with its reason (#267, F-602, F-603).

Lesson: let the model read and judge, but keep settled answers fixed in code and make every answer carry its
reason. Changing models would hide the problem, not solve it.

Lesson from L06 and L08 (F-635): the model read the same words twice, once as the rule judge ("a trainer speaks")
and once as the planner (no speaker recorded), and the plan carried both answers. Code can compare two readings
exactly without judging either: it names the disagreement once and lets the model settle it, and the Proposal tab
stays typeable if it doesn't.

Lesson from A04 (F-636): an example in a prompt is read as a rule. "A workshop held for members is an event" sent a
cabinet training (recorded as a Workshop, and titled "for members" by our own test script) to "applies". Say what
decides (who attends and why), not which names fall on which side, and check the test script adds no facts.
That still failed 1 in 3 (F-647): the stored audience could only say "AUB students only", and a prompt alone can't
make a model's reading stable. What made it stable was a recorded fact the cabinet confirms (who attends: "Only the
club's cabinet") that code checks exactly, so the model answers an easier question once, in the open.

Lesson from C03 (F-646): the model copies what it is given. Drafts got the date and head count in the form the
database stores them ("2026-12-08", "50-50") and printed them as they were. Give the model facts already in the
form a reader expects, written by code where code can be exact (the weekday), and leave it only the wording.

Lesson from merging two lists (D-304): a merge can drop what only one list held. Approvals with no notice period had
no date, so they vanished until F-619 made them tasks too.

Lesson from the proposal description (F-622, F-624): copying the typed words brought back a date the cabinet had
since moved, and building it only from fields lost what happens at the event. The fix keeps both apart: the model
writes what happens, quoted like any fact; an edit clears it and the re-plan rewrites it from the current facts.
Word lists that guessed at places and counts were tried first and dropped (D-323): code checks only digits, months
and weekdays, which it can check exactly.

Lesson from the empty catering and SDG answers (F-629): the form named fields (`event.catering.people`) that the
event model never had, so they read nothing and no test noticed. Every form source should map to a real field. For a
judgement like SDGs, the model's choices are typed as the form's exact list, so code can check them without guessing.
That alone was not enough: the SDGs rode on the step told to record only what the words state and never guess,
so the model never chose any (0 of 17 live events, F-637). A judgement needs its own ask; it now gets one at finish.

Lesson from quotes (F-625): "every fact needs its words" was checked as one unbroken run of text, but people give a
day in one sentence and the time in the next. The rule stayed; the check now takes several exact pieces.

Lesson from draft tone (F-639): style is a judgement, so the model gets it as a fixed choice (usual, casual,
formal) and code checks only that the choice is one of the three. Whether a fact was dropped cannot be checked
exactly, because a draft may rightly leave one out, so that stays a rule in the prompt and a draft a person reads.

Lesson from moved dates (F-640): the typed description is history, but it reached drafts labelled a "verified
fact" next to the new date, so the model saw two truths and hedged. Code cannot rewrite free text exactly, so it
now only separates the sources and names which one wins; the model judges what in the words is out of date.

Lesson from the impact-report note (F-641): a fixed sentence claimed "the plan has no task" without looking at
the plan. Any sentence code writes about the plan must be built from the plan; here it is an exact id check.

## 2. The planner gets stuck in question loops

The planner chooses its own steps, so it can also choose the same step again and again.

- Re-asking the same question in new words (#250, #257).
- A refused update sent 53 times until the cost cap stopped it (#258, F-597).
- Re-asking an answered question until the 60-step limit on vague events ("something fun, maybe outside"),
  and questions over 400 characters ending the run (#273, F-609). Merged 2 Dec; not yet rechecked live.
- A vague event whose day was never given re-asked the day or retried the plan until it failed with nothing
  saved (F-626). Now the day is asked once; with no day the event is saved as a draft without a plan.
- The opposite: a plan finished with the title the cabinet had given still open, so Approve refused (F-633).
  The finish check skipped anything already asked. Now a missing title gets one reminder before finishing.

Lesson: every refusal says what was wrong, and every repeat has a hard stop that still ends in a plan
with the open point marked "Not confirmed".

## 3. The model provider drops connections

All model calls go through OpenRouter. On some local networks it was unreachable for minutes; a run that
failed early saved nothing and said only that it failed. A phone hotspot worked around it. Open: retry
connection errors in the model client and record the error type (live-round bug 16).

## 4. Live testing costs money, and the test script can lie

- The live round on 1-2 Dec (three batches of synthetic events plus rechecks) cost about $1.21 of a $3
  ceiling, about $0.016 per event. Every run
  reports its cost before and after, and a $0.05 per-plan cap is a safety stop.
- Some costs were invisible: teach-the-club and other calls were paid but not counted (#266, F-601).
- Our own scripted "cabinet replies" invented facts the event text did not say (Instagram posts for every
  event, 30 people at a 3-person meeting). Findings caused by the script are not counted as app bugs until the
  script is fixed.
- The script also cut each reply at the 1000-character answer limit without saying so. On 3 Dec that dropped
  T03's "Posters: none, Filming: none", and the report blamed the app (F-634). It now stops instead of cutting.
- CI uses recorded answers, so it is free and repeatable but does not prove live quality.

## 5. Learning needs a person in the loop, and the loop had gaps

A rule taught in chat never got its event/club label, so approving it failed (#264, F-600). An unsure label
silently dropped a rule from plans until a person picks one at Review. Lesson: a label the code depends on is
set by a person, never by a default. Later a taught club habit was matched as a "newer version" of an AUB rule
and, once approved, turned the rule into a procedure, so plans lost both (F-628). Lesson: what kind a fact is
decides where it reaches a plan, so an update may never change it. A club habit was matched whole, so every step became a task even when the
event's facts ruled one out (sponsor signatures for a run with no sponsors), and the Edit details box dropped
four of its fields on save, so saying "no sponsors" changed nothing (F-642, F-643). Lessons: a field a person
can edit must be read back, with one list of choices for the form and the server, checked by a test; and the
model judges which parts of a habit fit, while code only checks the ids it names. The same habit steps were due
the day before the event even when the OSA proposal needed them (sponsor signatures), so they came after the
proposal deadline (F-644). Lesson: a task's date depends on what it feeds, not only on the event day. Approve
still let a plan through with proposal details open in the Edit details box (F-645). Lesson: a gate the
person asked for is checked by the server, and the page leads straight to the fix (the box opens, one save
rebuilds and approves) instead of a disabled button.

A race the club only joined (members sign up on another organization's site) got the club's own race habit and the
OSA forms as tasks (F-651): nothing could say "someone else organizes this", so every rule and habit step assumed the
club did. Lesson: when plans are wrong across many rules, look for a missing fact in the model of the world, not for
a better prompt; and a list that was written for one kind of event must be judged step by step against each event.

## 6. Deploying is manual and fragile

- Deploys run by hand through the Azure serial console, which garbles multi-line pastes. We use one line:
  `scripts/deploy_vm.sh <full SHA>` (D-275).
- Merges pile up between deploys: on 2 Dec, the fixes merged since `ccc6fda` were not yet live, so live
  testing ran on a local copy.

The free inbox fetch command also had a separate credential path. An operator could reconnect Gmail in the
app while the script kept using an expired host token. J-29 reuses GmailService.fetch for both paths, including
stored-key precedence and reconnect state (D-206, F-413). Synthetic regression checks cover the original
mismatch, reconnect recovery, valid host keys and temporary outages. A working host key still supports the
legacy setup. Live deployed fetch acceptance remains pending. A follow-up (D-327, F-630) closed the last
`.env` path: an ended pasted key now also asks for Reconnect, and the Inbox shows the date to renew by.

## 7. Outside our control

- The Google app stays in Testing mode: only listed test users can sign in, and connections expire every
  7 days (limitation 2).
- The OSA event proposal is a Microsoft Form behind AUB sign-in; ClubOps prepares the answers but cannot fill
  it (limitation 3). The Proposal tab says so, says why each empty or guessed row is empty or guessed, and lets
  the cabinet type the answer there (F-632).
- Whether internal meetings (cabinet training, adviser meeting) need an OSA proposal is not written anywhere we
  can read; we ask OSA instead of guessing. Since F-627 the model reads every-event rules too, and for a meeting
  that only gathers the club's own officers the plan notes "Check with OSA" (with the quoted words) instead of making
  proposal tasks with deadlines that had passed.

## 8. Three people, three AI assistants

Picking "the next free number" for decisions and failures at the same time broke `main` three times, so each
person now has a number range (AGENTS.md rule 7). One PR at a time, reviewed by someone else, keeps `main`
green.

## 9. The demo check is close to its time limit

On 5 December the presentation check (G11) ran `npm run demo:check` on one Windows machine. With the default two
workers, 2 of 4 tests failed: both screenplay runs hit the 35-second test limit near the end. With
`--workers=1` all 4 passed, but the screenplay still took 27 to 30 seconds. Still open (F-469): the web owner
has not changed the limit or the worker count, so run it with one worker before presenting
([what was checked](handoff/g11-presentation.md#what-was-checked-on-2026-12-05)).

---

## Docs to keep up to date

Updated with every PR when the change touches them (see AGENTS.md, "Every session", step 5):

| Doc | Update when |
|---|---|
| [failure-matrix.md](failure-matrix.md) | a new failure mode is found or fixed (row + regression test) |
| [design-log.md](design-log.md) | a design choice is made |
| [limitations.md](limitations.md) | a limit is found, or a fix removes one |
| this file | a new kind of difficulty appears, or an open item here is fixed |
| [rubric-map.md](rubric-map.md), [evidence.md](evidence.md) | what they point to moves or changes |
| `TASKS.md`, `docs/handoff/` | every session |

Known stale items, to fix in small PRs:

- [ ] Failure matrix: add a short outcome summary by consequence (silent miss, unnecessary approval,
      justified abstention, failed run, duplicate side effect).
- [ ] README: add a "Grade this revision" entry (which commit, which commands, which results).
- [x] `make eval` was named in `docs/plan.md`, `docs/rubric-map.md` and `eval/README.md` but was not a Makefile
      target. It now runs the public part offline (D-239, F-479); evaluation gates in CI are still C-22.
- [ ] `docs/rubric-map.md`: check the section weights against the current grading rubric.

## Original sources were missing from the document view (J-31)

The upload route discarded bytes after extraction and email capture kept only attachment names, so
officers could not retrieve a source or recover it after a reader failure. Original retention now precedes
extraction, with version IDs and authenticated downloads. The real-browser test exposed concurrent schema
initialization when Documents and the logo panel loaded together; creating the full schema in one
IF NOT EXISTS statement fixes it. Unreadable originals remain visible, and unsupported reading is stated
without losing the file. Existing discarded uploads still need re-uploading.

## Measuring injection success when the model ignores the bait (J-13)

The one live run of the frozen cases found no successful attack with the defences on or off, so it cannot show
that the defences lower the rate: the corpus strings are bare instructions with nothing believable to extract.
The `.env` used for the run also capped plans at 8 steps, so no planner case reached "finish". The three planner
cases were rerun with 60 steps under a $0.15 cap: a finished plan costs far more calls than a capped one, so the cap
cut off the sixth run. The chat the app uses also changed in between (C-67), so a free replay silently reported
results for calls that were never made. The first fix checked only a case's first call, which a review showed was not
enough: failed replies are not recorded, so a replay can run out of recordings halfway. It now stops on any missing
recording (F-464), and fewer cases replay. Still open: a stronger corpus
(a new one, since this one is frozen), measuring the new chat, and B02 with the defences on. All 28 outcomes
reviewed from their traces by Joey on 2026-12-04; all outcomes stand as scored. See
[the evaluation](../results/security-evaluation.md).

## C-56 club identity

A logo must persist for every member without letting one club view or change another club's image. C-56 stores sanitized images by authenticated club, retains the previous image on failed validation, and tests permissions, cross-club reads, recovery and desktop/phone layouts. The demo remains a preview rather than a substitute for shared storage.

### C-63 audit follow-through across active work

The audit predates several merged changes. Reconciled it against main in a separate worktree rather than changing the active C-62 chat-link branch. PR #364 also touches Calendar and Settings; C-63 keeps its session/forwarding work separate and changes different controls. User explicitly authorized the backend/calendar ownership crossing. No contract schema changes, paid calls, real club data, production writes or deployment are part of verification. D/F number allocation remains pending (#298/#321), with task-labelled evidence used instead of taking another owner's range.

### C-71 Hover intent across input methods

A desktop hover affordance must distinguish resting from moving through a region without becoming an invisible overlay. The controller now samples movement around a dwell anchor, keeps an exit grace corridor and suppresses reveal during other activity. One animated surface and fixed link geometry keep the target reachable while it expands; keyboard focus bypasses animation, and touch retains its explicit stationary target. Tests cover timing, crossing, dismissal/rearming, pointer transparency and both input modes. The timings remain heuristics, with physical-device acceptance still listed in limitations.md.


### C-72 Operational metrics without misleading outcomes

The old overview hid existing planner/model series and had no club/event inventory. A reporting-owned query-only adapter now counts roster clubs and event lifecycle metadata with fixed labels and bounded reads, tested against synthetic stores and the real HTTP event flow. A failed planner run is separate from an event's eventual outcome; completed plans, closed events and cancelled events retain their own definitions. Reporting scans are cached for 30 seconds to limit added VM work. Existing D/F ranges are exhausted, so entries follow the task-labelled pending allocation in #298/#321. Grafana-specific login slowness remains under investigation; the application login was responsive.

### C-74 Filling a form across two authenticated sites

AUB sign-in belongs to the user's Microsoft browser session; ClubOps must not collect that login or assume its own Google session grants access. The extension relays bounded, current proposal data through the signed-in ClubOps page, then verifies supported DOM controls on the exact OSA form after an explicit Fill click. Native and custom dates, checkboxes, dropdowns and revealed questions need distinct adapters. Duplicate choices and form drift remain manual instead of producing a reassuring false success. A worker-owned operation survives popup closure and retains only a browser-session status report, not answer values. Store publication and a live AUB extension test remain release gates.

### C-77 Planner dates in free text

An event description can mention past dates as background or list several options. The web guard handles clear submitted starts and compares them with Beirut wall time, including around midnight when the browser can report a different calendar date. Final enforcement needs the date the planner resolves and a fresh clock check before saving. Tatiana owns that follow-up in #425.

### C-78 Section controls across viewport sizes

Labels, counts and responsive wrapping can change the size or position of a selected section. The shared control measures the selected button after layout and on resize so the pill follows both rows and columns. Browser checks cover the grouped Tasks label and count, keyboard selection, history navigation, phone layouts and reduced motion.

## Evidence for the current workflow (G01)

Published files do not give us the evidence G01 asks for. The answer-key and labelled-set counts we can cite are from different populations, their event dates are not published, and none measures returns, time or rework. The G01 pass used published files only: nobody was observed or contacted, and no private input or permission record was opened. Open: trace one authorized event from request to handover and count over a stated period ([G01](../TASKS.md#establish-the-comparison)).

## Approval that names what the approver saw (J-44)

The event revision is the lock for the event's details, so it did not move when a member added a task or a rebuild
moved a due date, and an approval of an older view went through (F-470, F-471). Bumping the revision on every task
change would have un-approved a plan each time a member added their own task. The approval now carries a SHA-256 of
the exact tasks that would reach the calendar, checked by the existing approval gate (D-234). The OSA sender of a
forward cannot be proven from its text, so mail facts wait in Review (D-235); mail deadlines still reach the calendar
without a click and stay open (threat model, residual risk).
