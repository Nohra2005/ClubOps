# Team preparation for the professor's two-hour review

Task C-53 (with C-28/C-30). The professor-facing guide is [PROFESSOR_WALKTHROUGH.md](PROFESSOR_WALKTHROUGH.md).
This file is for us only: decisions, what to fill in, who does what, and the video scripts.

**Deadline: everything ready by Saturday 5 December 2026, 22:00 Beirut.** The 10-minute presentation is
the same day (09:00-15:00), so do the presentation items first.

Source: the 30 November grading slides. The two-hour review is worth 35 points (slide 2). The professor
asks: one starting point, inputs and expected results (slide 3), the first ten minutes covering user,
baseline, a representative case and a difficult case (slide 4), recovery (slide 6), agent decisions,
AgentOps, a protected action and a measured limit (slide 8), usefulness, depth and a fresh case (slide 9).

## 1. What we decided

| Question          | Decision                                                                                                                                                                                 |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Workspace         | The real **Running Club** on the production app. No isolated or synthetic workspace.                                                                                                     |
| Role              | **President** (has every feature). His Gmail is added to the cabinet list beforehand. No other roles.                                                                                    |
| What they may see | Everything. Nothing is private or hidden.                                                                                                                                                |
| What they may do  | Anything, except: submit the real OSA form, press "Hand over now", send real messages.                                                                                                   |
| Google Calendar   | They may approve (entries go to the club calendar, never their own) and cancel at the end; screenshots for the "rather not" path.                                                        |
| Main event        | Look at a finished past event first, then plan a suggested new run event (Corniche sunrise run, outside guests, sponsor, café) that they may change freely.                              |
| Order             | A chain where each step uses the one before: see a finished event → ask Chat (keep an unanswered question) → plan → paperwork → teach the missing answer → handover → trust → free time. |
| Free time         | 18 minutes, plus freedom to change content at every step.                                                                                                                                |
| Trivial screens   | Settings details, logo, roles editing, late-task list: not in the route.                                                                                                                 |
| Videos            | One welcome (V0) and eight checkpoint videos (V1-V8), 1-2 minutes each, about 15 minutes in total.                                                                                       |

**Defaults chosen by the assistant (Christophe: change any of these):**

| Question                  | Default                                                                                                                                                                                                     |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Speakers and language     | English, all three of us. Screen recording with our faces in a small corner for V0 and V8; screen only for V1-V7. Speakers by ownership (section 4).                                                        |
| Format and hosting        | This Markdown guide on GitHub as the one entry point, linked from the README and the report. Videos as **unlisted YouTube** links (or Google Drive "anyone with the link").                                 |
| Review conditions         | The professor reviews alone, any time. Live model on production; our usual $0.05 per run cap. One of us reachable on WhatsApp during their review window.                                                   |
| Learning, in one sentence | Every approved fact (taught in Chat, uploaded, from OSA emails, handover interviews or after-event forms) is used by the next plan and answer. No model training; it is a reviewed, sourced knowledge base. |
| Learning demo             | Chat cannot answer a club habit → they teach it → approves it in Review → Chat answers with their fact as source.                                                                                           |
| Failure to showcase       | Lost approval response (C-54: 0/24 → 24/24) in V7 with links, plus the hostile-text test they run themselves.                                                                                               |
| Future (V8)               | One cabinet year: from setup interview, through a semester of events and after-event lessons, to the handover interviews and turnover in May. Stated as our expectation, not a measurement.                 |

## 2. Placeholders to fill in PROFESSOR_WALKTHROUGH.md

| Placeholder                                                       | Fill with                                                                                                                                                                                        | Owner                           |
| ----------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------- |
| `VIDEO_LINK_V0` ... `VIDEO_LINK_V8`                               | Unlisted links, tested in a private window                                                                                                                                                       | Each speaker; Christophe checks |
| `CONTACT_NAME`, `CONTACT_PHONE`, `CONTACT_EMAIL`, `REVIEW_WINDOW` | Who answers and when. Phone only if we agree to put it in the repo; otherwise send it privately and write "sent by email".                                                                       | Christophe                      |
| `REPORT_LINK`                                                     | Final report                                                                                                                                                                                     | Tatiana                         |
| `EXAMPLE_EVENT_TITLE`                                             | A finished Running Club event with a good plan, proposal, drafts and tips                                                                                                                        | Christophe + Tatiana            |
| `AFTER_EVENT_TITLE`                                               | A past event left approved but **not closed**, for the optional after-event form                                                                                                                 | Tatiana                         |
| `FORM_FILLER_STATUS`                                              | If C-74 is deployed: "Install the extension from the Proposal tab (one-time, about 2 minutes)." If not: "This is still in testing; watch the second half of V4." and remove the three sub-steps. | Christophe                      |
| `FINAL_EVAL_LINE`                                                 | The T-64 headline with its link, or delete the line if the final evaluation is not published                                                                                                     | Tatiana                         |
| `walkthrough/approved-plan.png`, `walkthrough/calendar.png`       | Screenshots of the suggested event after approval and the Calendar page (no personal data)                                                                                                       | Christophe                      |

## 3. Checklist by owner

### Christophe (guide, app, access, recording)

- [ ] Add the professor's Gmail to the Running Club cabinet as **president** and to Google's test users (and `CLUBOPS_BETA_TEST_USERS` if set). Sign in with it in a private window, or ask the professor to confirm it works.
- [ ] Deploy C-75 (PR #406) before 12:00 on 5 December and check Settings → AI provider key with a test key, then press **Stop using this key** so the course key keeps working until it ends. After 12:00 every AI step fails until a key is pasted: say so in V0.
- [ ] Create a Grafana **viewer** account for the professor; send the login privately (never in the repo).
- [ ] Decide on C-74 (form filler): deploy by Saturday afternoon or mark it as video-only.
- [ ] Check every step in the guide on production once, in order, with a timer (section 5). In particular check that a president can start a handover interview **assigned to themselves** and answer it; if not, change Part 6 step 2 to "watch V6".
- [ ] Take the two screenshots; fill the placeholders; test every link from a logged-out browser.
- [ ] Record V1, V4 (second half), V6, V7 (recovery part); edit V0/V8 with the team.
- [ ] Put the guide link at the top of the README and send it to Tatiana for the report.
- [ ] Freeze: no deploys between the final check and the end of the review, unless something is broken.

### Tatiana (planner, learning, evaluation, report)

- [ ] Pick `EXAMPLE_EVENT_TITLE` with Christophe and keep `AFTER_EVENT_TITLE` open.
- [ ] Run the suggested event once live; check the questions, rules and Tips are sensible. If the planner does something embarrassing with it, change the suggested text (not the app) and tell Christophe.
- [ ] Make sure the Part 3a questions are answerable from approved facts, and that the "breakfast" question is not.
- [ ] Record V3 and V5. Fill `FINAL_EVAL_LINE` and `REPORT_LINK`.

### Joey (chat, drafts, calendar, inbox, security)

- [ ] Check the club calendar is connected and shared, and that **Cancel event** removes the entries from Google.
- [ ] Check the hostile text in Part 7 ends up flagged or rejected in Review, not approved.
- [ ] Check drafts for the suggested event in all three tones.
- [ ] Record V2, V4 (first half), V7 (security part).

### After the review (anyone)

- [ ] Cancel and delete the test events; reject or retire facts the professor taught that are not true for the club; cancel any handover interview they started.
- [ ] Take the professor off the cabinet list only when the grading is final.

## 4. Videos

Record at 1080p, browser zoom 110-125%, cursor visible, no account menus or emails on screen. Say what
mode it is ("this is the live app"). Upload unlisted, add auto-captions, test the link logged out.

| ID  | Length | Speaker               | Show                                                                                                                                   |
| --- | ------ | --------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| V0  | 2:00   | All three             | Welcome, the problem, how to use the guide (script below)                                                                              |
| V1  | 1:30   | Christophe            | The finished event: tasks by role, How this plan was made, proposal counters, drafts, tips; a fact and Where it came from              |
| V2  | 1:00   | Joey                  | Chat: an answer with sources, then an honest "I don't know"                                                                            |
| V3  | 2:00   | Tatiana               | New event from plain words, the agent asking, a rule with its source, a "check this" value, Edit details, Approve, reload              |
| V4  | 2:00   | Joey, then Christophe | Proposal tab (filled, guessed, empty with reason), drafts and tones; then the form filler filling the OSA form, stopping before Submit |
| V5  | 1:30   | Tatiana               | Teach in Chat → Review card with its quote → approve → same question now answered with the source                                      |
| V6  | 2:00   | Christophe            | Handover page with sources and gaps, an interview, cabinet turnover **activated in a test club**, a new club's setup interview         |
| V7  | 2:00   | Joey, then Christophe | The hostile text flagged in Review; the lost approval reply before and after the fix; the monitoring dashboard                         |
| V8  | 1:30   | All three             | Thank you, what a year of use looks like, what would change our minds (script below)                                                   |

### V0 script (2 minutes)

**Tatiana (0:00-0:35), faces, then the Events page:**
"Hello Professor, and welcome to ClubOps. We are Tatiana, Christophe and Joey. We built it for AUB club
cabinets, which all share the same problem. Every year the cabinet changes,
and how things actually get done leaves with the people who graduate. Every event needs a long OSA
proposal, and small mistakes get it sent back. ClubOps keeps the club's know-how and uses it to
prepare each event."

**Christophe (0:35-1:10), the guide, then a finished event:**
"The page under this video is your guide for the two hours. You are signed in as president of the
real Running Club, with its real events and knowledge. Each part starts with a short video like
this one, then you try it yourself. You will look at a finished event, ask the club questions, plan
your own event, see its OSA answers and messages, and then teach ClubOps something it did not know.
Change anything you like along the way. First, put your own OpenRouter key in Settings, as Step 0
of the guide shows; it takes two minutes."

**Joey (1:10-1:40), Review and the safety notes in the guide:**
"The AI proposes and people decide. Every plan and every new fact waits for a person's approval, and
every rule shows where it came from. Please try anything, with two exceptions written at the top of
the guide: do not submit the real OSA form, and do not press Hand over now. Near the end we show you
what happens when things go wrong, and what it costs."

**All (1:40-2:00):**
"The last eighteen minutes are yours to try whatever you want. If anything blocks you, our contact
is at the top of the page. Thank you, and let's start with the Running Club."

### V8 script (1 minute 30)

**Christophe:** "Thank you for going through ClubOps with us. Today you saw it plan an event, prepare
its paperwork and learn from you."

**Tatiana:** "Over a full cabinet year we expect it to matter more. A new club starts with a short
setup interview. Each event adds lessons through the after-event form and OSA emails. In May, the
handover interviews capture what each officer knows, and turnover hands everything to the next
cabinet in one step. That is our expectation; we have measured parts of it, not a whole year."

**Joey:** "What would change our minds: if officers found its answers wrong more often than their
own memory, or if checking its plans took longer than doing them by hand. Our limitations page
lists what it does not do yet."

**All:** "Thank you, Professor."

## 5. Final check (Saturday, before 18:00)

One of us who did not build the step runs the whole guide on production in a fresh browser, with a
timer, signed in as a test president. Write down the time per part and anything confusing, fix the
guide (not the app, unless it is broken), then clean up as in "After the review".

| Part  | Planned | Actual | Problems |
| ----- | ------- | ------ | -------- |
| 1-2   | 18 min  |        |          |
| 3a-3b | 32 min  |        |          |
| 4     | 14 min  |        |          |
| 5     | 14 min  |        |          |
| 6     | 10 min  |        |          |
| 7     | 12 min  |        |          |

## 6. The separate 10-minute presentation (Saturday)

Do not play the videos. One result and one failure, then questions. Each of us prepares 45-60
seconds: **my contribution → one technical decision → the evidence → its limit → what would change my
mind.**

| Time       | Speaker    | Content                                                                                |
| ---------- | ---------- | -------------------------------------------------------------------------------------- |
| 0:00-1:00  | Tatiana    | User, problem, baseline                                                                |
| 1:00-3:00  | Christophe | The live app: one event from words to approved plan and proposal                       |
| 3:00-5:00  | Tatiana    | How the agent decides, and the measured comparison (including where the baseline wins) |
| 5:00-7:00  | Christophe | The lost approval reply: failure, fix, retest                                          |
| 7:00-9:00  | Joey       | A protected action, the injection test and its limits                                  |
| 9:00-10:00 | All        | Recommendation, main limit, contribution                                               |
