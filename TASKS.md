# ClubOps tasks

The assignment's original **30 November 2026** deadline has passed. The presentation took place on **5 December 2026**. This list records task ownership and follow-up work.

- **See your own list:** `make tasks WHO=tatiana` (or `christophe`, `joey`). `make tasks` shows everyone.
- **Update it in the same PR as the work:** change `Status`, tick the checklist. Put `Task: T-14` in the PR description.
- **Stuck?** Set `Status: blocked` and write why under the task. Tell the owner of the task you wait on.
- **New task?** Add it at the end of the owner's section with the next free number. Never reuse or renumber an ID.
- `make check` fails if this file is malformed (unknown owner or status, a `Needs` ID that doesn't exist).

Status values: `todo` · `doing` · `blocked` · `review` (PR open) · `done`.

## Shared full-credit checklist

Anyone can take an open item. In the PR that delivers it, tick the box and append **Completed by @handle · date · evidence link**. Keep completed rows for the next reviewer. If a requirement is waived, record who confirmed it and link the dated decision. An unsuccessful experiment can close a measurement task when its result and limitations are published. This checklist tracks evidence for 55 application points, 35 team points and 10 individual points. The instructor awards the grades.

### Establish the comparison

- [ ] **G01 · Document the current workflow (criterion 1).** Trace one authorized event from request through actual paperwork and handover. Use representative records to count how often the problem occurred over a stated period. Publish aggregate counts, time or rework, the denominator and the source.
  - **Partial.** [Current workflow evidence](docs/problem.md) summarizes five selected cases from authorized cabinet records supplied by Tatiana. The detailed case took 11 calendar days to submission and had three post-submission follow-up items. The five selected records span 2025 to 2026 and include counts with the sample denominator.
  - **Form history.** The original template had 33 fields. [#40](https://github.com/Nohra2005/ClubOps/pull/40) (D-76 in the [design log](docs/design-log.md)) added 19 conditional questions (10 materials, 9 catering), giving 52 today.
  - **Today's split, a separate fact from that history.** The [form JSON](data/forms/osa_event_proposal_2026_2027.json) has 23 always required, 23 conditionally required and 6 optional fields; 5 of the 52 are uploads. A submission sees only the branches that apply.
  - **Counts from club records.** These are different populations, none measures returns, time or rework, and the event dates are not published.
    - Poster/flyer approval (POST): 6/15 held-out events in the answer key (Running Club 2/6, ASME 4/9). The recheck covered only the 10 held-out events previously labelled POST and kept 6 ([final thresholds, section 3](eval/final-thresholds.md#3-d-188-recheck-of-the-answer-key-done-4-dec-by-tatiana)).
    - Over $200 without the members' vote the rulebook asks for, and OSA still approved: 2/13 labelled ASME events ([Freeze 2](eval/FROZEN.md#freeze-2-other-clubs-and-made-up-events-2026-11-04)). How many events were over $200 is not published, so this is not a violation rate.
    - Dropped as "not remembered": 2/15 drafted ASME events ([Freeze 2](eval/FROZEN.md#freeze-2-other-clubs-and-made-up-events-2026-11-04), [T-35](#t-35-asme-data-real-second-club)). ASME labels began as a written guess that the ASME president corrected; unedited items were kept as guessed.
    - About 30 know-how facts in 40 cabinet-chat episodes (D-40 and D-37 in the [design log](docs/design-log.md)). The counting method is not recorded, the episodes were chosen mostly for likely know-how, and that labelling plan was later dropped (D-44).
  - **To close G01:** obtain a dated officer-handover record for a traced case, corroborate its post-submission steps with the matching OSA correspondence, and publish a representative count over a defined filing period with an inclusion rule, all eligible submissions, follow-ups, confirmed returns, resubmissions and missing records. The [evidence ledger](docs/evidence.md) records the status of the separate interview and paperwork-time claims.
  - **Sync by @chrs-005 ? 2026-12-05 ? [#457](https://github.com/Nohra2005/ClubOps/pull/457):** retained both main/branch handoffs and verified the original unsanitized commit is outside ancestry. G01 stays open; this verifies the publication branch, not the missing workflow measurements.
  - **Submission continuation, @chrs-005, 2026-12-05:** #454 synced with main and HTTP/rehearsal fixture failures corrected; five previously failing desktop Review cases pass locally. [PR evidence](https://github.com/Nohra2005/ClubOps/pull/454). Full CI, calendar approval audit, runner publication and Freeze 4 remain pending; no checklist item is closed by this sync.
- [ ] **G02 · Verify the freeze (criteria 2, 4).** Follow the [final protocol](eval/final-thresholds.md) and [freeze record](eval/FROZEN.md). Verify hashes, planner revision, prompts, model, case selection and earlier-event-only memory before running. Record inputs, tools, information and budget for each baseline and explain any advantage. Document why the acceptance thresholds matter to an officer.
  - **Blocked · 2026-12-05.** [G02 verification record](docs/handoff/g02-verification.md). G03 is **no-go** until the private inputs, original run provenance, memory isolation and matched baseline configuration are verified.
  - **Update 2026-12-05 (D-242).** Freeze 3 is not used as a result: the planner changed after held-out failures (F-730, D-413, [limitations](docs/limitations.md#evaluation)) and no outputs are published. [Freeze 4](eval/heldout-v4-protocol.md) replaces it. Still open: before its first paid run, pin the commit and model, check the hashes in [FROZEN.md](eval/FROZEN.md) and record each system's tools, information and budget.
- [ ] **G03 · Run and publish the final comparison (criteria 2, 4, 5, 8).** After G02, run all 15 frozen events three times under the frozen plan cap, with the specified matched baselines. Retain every attempt. Publish per-case anonymized outcomes, all threshold verdicts, per-club counts, run spread, event-level uncertainty, cost per usable plan including failures, and median and tail latency. Report direct catches and questions separately. Preserve missed thresholds and reserve new cases for subsequent fixes.
  - **Update 2026-12-05 (D-242).** The 15-event Freeze 3 comparison above is replaced by [Freeze 4](eval/heldout-v4-protocol.md): 10 public synthetic events, 2 runs per paid system, $2.00 total cap. Pre-registered, **not yet run**; publish it under `results/freeze4/`.
- [ ] **G04 · Check final states independently (criteria 2, 5 and team usefulness).** Have an independent reviewer compare saved packets with the key and record approve, revise or reject, missed approvals, unnecessary work and disagreements. On a consented fresh case, observe an officer doing the same task with the existing workflow and ClubOps. Record edits, time and the consequence of a wrong answer. Label any retrospective simulation explicitly.

### Explain what changed the outcome

- [ ] **G05 · Trace the agent decision (criteria 3, 7).** From G03, pair a baseline result with a planner result on the same event. Follow a model-selected question or tool through its response, deterministic checks, approval boundary and final rows. Include a counterexample where the simpler approach wins and state when each approach is preferable.
- [ ] **G06 · Test the cause of a planning failure (criterion 11).** Group G03 errors by consequence and source. Select one consequential miss, test the suspected cause on additional practice cases, and publish before/after counts, the regression test and remaining failure frequency. Keep the frozen result intact.
- [x] **G07 · Verify recovery, security and engineering claims (criteria 6–12).** Reuse the [recovery campaign](web/reliability/c54/campaign-report.md) and [security evaluation](results/security-evaluation.md). Link a stale or lost-response trace to persisted state after retry, a blocked protected action to its legitimate counterpart, and a regression to failing and passing revisions. Report residual risks, incomplete attempts and the operating condition where the cost or reliability recommendation changes. **Completed by @JS9872 · 2026-12-05 · [evidence](results/recovery-security-verification.md)**
- [x] **G08 · Bound each secondary capability claim (team trust).** For chatbot, learning, handover, proposal drafts and new-club onboarding, link a user-visible outcome and its evaluation conditions. Distinguish approved-store chatbot coverage from enriched-store coverage. For each claimed benefit supply a measured denominator and limitations, or narrow the claim to demonstrated functionality. **Completed by @JS9872 · 2026-12-05 · [assessment](results/secondary-capabilities.md)**

### Prepare the submission and defense

- [ ] **G09 · Reproduce the main result and a failure (criterion 13).** Give an independent reviewer a clean checkout, pinned configuration, safe replay inputs, expected outputs and justified tolerances. Record commands, revision, observed results, discrepancies and recovery. Provide a reproducible public example and document how an authorized reviewer can verify any private comparison.
  - Public portion by @JS9872 · 2026-12-05 · [reproduction receipt](results/g09-public-reproduction.md). Open pending the G03 comparison and its independent reproduction.
  - Setup and replay fixes by @JS9872 · 2026-12-05 · `make eval` for the public part, corrected [README](README.md#reproduce-without-a-key) commands, a working [old-bug replay](web/reliability/c54/README.md#reproduce-the-original-p05-and-p06-failures) and a failure-matrix check that reads every row (F-478 to F-481, D-238, D-239). Not an independent reproduction.
- [ ] **G10 · Publish the application report and reviewer entry point (criterion 13 and team review).** After G03–G09, update the README with a ten-minute route through one representative case, its baseline and one difficult case. Link the final report, architecture, API, setup, tests, failure matrix, threat model, traces, metrics, evidence ledger and limitations. Verify links and reconcile each headline number with its result file.
- [ ] **G11 · Verify presentation deliverables (team review).** Resolve the written poster requirement against the recorded cancellation by linking instructor confirmation or delivering the poster. Rehearse a ten-minute demonstration and five-minute Q&A. Include a fresh case, a failure with recovery and a way to show the result if the live provider is unavailable.
  - Prepared by @JS9872 · 2026-12-05 · [preparation, outcome and open conditions](docs/handoff/g11-presentation.md).
  - Chat and test-log evidence of failures with recovery, questions and provider disconnects, with dates and quotes, is under "Records found in the team's chats and test logs" on that page. It is not a rehearsal record.
  - **Outcome, confirmed by Joey on 2026-12-05:** the 10-minute presentation has been delivered, and the poster requirement is cancelled. G11 stays open.
  - **Still missing:** (1) a linked, dated instructor confirmation of the poster cancellation or a delivered poster; (2) a record of a rehearsal of the ten-minute demonstration and of the five-minute Q&A; (3) a record that a fresh case was run; (4) a record that a failure with recovery was shown; (5) a record that a way to show the result without the live provider was included (routes are written and were checked on synthetic data only). A waiver of any of these needs who confirmed it and the dated decision, as this checklist requires.
- [ ] **G12 · Practice each individual defense (10 points per person).** Each presenter demonstrates a contribution, defends one technical decision from a trace or result, explains a limitation and names an observation that would change the conclusion. Record completion once every presenter has answered a fresh follow-up within the session time.

## How the work connects

- Christophe builds every screen against the **fake API data** in the UI spec, so he never waits for the backend. He switches to the real backend at C-13.
- Joey's calendar part reads the **calendar contract** (`docs/calendar-contract.md`). The backend sends calendar items only after a plan is approved.
- Tatiana's evaluation data (T-01 to T-04) is **frozen before** the planner (T-14) and chatbot (J-15) are built. Otherwise the test can be tuned to the system.
- The final test run (T-26) needs everything else done. Keep the last week for it.

Reference documents:

- UI spec (Christophe): https://claude.ai/artifact/XYRMvB5SZMxNSTv7jKvJam (Tatiana shares it)
- Calendar contract (Joey): `docs/calendar-contract.md`
- Decisions and reasons: `docs/design-log.md`
- Contracts (data shapes): `docs/contracts.md`, `src/clubops/contracts/`

---

## Tatiana: backend, agent, evaluation

### T-01 Correct the past-events table

- Owner: tatiana
- Status: done
- Needs: none
- What: Fill `approvals_real` for the 21 events in the private table (`clubops-raw/eval/d5-events.csv`). Answer the "?" rows first.
- Done when: every row has its real approvals; the 10 "?" questions are answered.
- Result (2026-10-22): 19 events kept (2 dropped), 27 facts learned, each tagged with its source event (`clubops-raw/eval/facts-learned.csv`). Two small open details: E10 (was the Neo coffee sponsored?), E19 (held in elections week?).

### T-02 Write the chatbot test (30 questions)

- Owner: tatiana
- Status: done
- Needs: none
- What: 30 questions a cabinet member would ask, each with the correct answer and its source. 10 of them must be ones ClubOps should answer "not sure, ask X".
- Done when: 30 rows saved privately, with answer, source, and who to ask for the "not sure" ones.
- Result (2026-10-22): `clubops-raw/eval/chatbot-questions.csv`, 30 questions, 10 "not sure".

### T-03 Write the learning test (10 facts)

- Owner: tatiana
- Status: done
- Needs: none
- What: 10 facts to teach ClubOps (by chat, after-event form or forwarded email) and, for each, a later question that should use it.
- Done when: 10 fact + question pairs saved privately.

### T-04 Freeze the test sets

- Owner: tatiana
- Status: done
- Needs: T-01, T-02, T-03, T-37
- What: Pick a random 30% held out (record the seed). Record the file hashes and date in `eval/FROZEN.md`. Other clubs' sets are frozen later in T-38.
- Done when: `eval/FROZEN.md` is committed, before any code for T-14 or J-15.

<!-- T-05 dropped on 2026-11-01 (D-82): approvals, proposal fields and cost are scored by code against the president's labels; human graders could not add to that. -->

### T-06 Baseline prompts

- Owner: tatiana
- Status: done
- Closed (2026-12-03): done; merged in #28.
- Needs: T-04
- What: The comparison versions: a plain checklist (no model); the plain model, no memory; the same model with the OSA rulebook pasted in. Same events, same output format as ClubOps. Record every response (replay mode). Note the manual time from T-29.
- Done when: all baselines run on all test events and responses are recorded.

### T-07 Collect the missing AUB documents

- Owner: tatiana
- Status: done
- Needs: none
- What: Student Life Handbook (Tala, end of October); save the policytech documents as PDF (Athletics facilities, Code of Conduct, Online Communication Policy).
- Done when: all are in the private data folder.

### T-08 Enter the AUB rules (shared rulebook)

- Owner: tatiana
- Status: done
- Needs: T-07, T-12
- What: Turn the OSA rules into rule items in the General store, each with source and authority. Verify each one.
- Done when: every rule in the approval-code key exists as a verified rule item with its source.
- Progress (2026-10-23): 25 rules in `data/rulebook/aub-rules.json`, reviewed and approved by Tatiana (D-66).

### T-09 Seed the Running Club know-how

- Owner: tatiana
- Status: doing
- Needs: T-12, T-18
- What: Teach ClubOps the club's main tips, contacts and sponsors (president notes; old-chat import only if time allows).
- Done when: Knowledge shows the club's core facts, approved.
- Progress (2026-11-06): `scripts/seed_club.py` read the club's chats and files (107 pieces, $0.14): 161 facts wait in Review. Tatiana marks them on the review sheet (approve / reject / edit, and whether each is shared with all clubs), then `apply`. The first sheet held many one-time arrangements and personal opinions (F-167): learning now drops them (D-95). The sheet was reviewed and applied on 2026-11-07 (38 of 161 approved). Learning the bylaws on top of it then surfaced F-168 (see T-45).

### T-10 Model client

- Owner: tatiana
- Status: done
- Needs: none
- What: One OpenAI-compatible client with replay / record / live modes, a cost budget per call and per plan, and validation of the output against the contracts. Branch `feat/model-client-and-redaction`.
- Done when: merged, with tests; `make check` passes without API keys.

### T-11 Redaction

- Owner: tatiana
- Status: done
- Needs: none
- What: Replace phones, AUB IDs, emails and links before any text reaches the model (D-09, D-36). Don't redact money ranges like "1500-3000".
- Done when: merged with tests, including false-positive cases.

### T-12 Storage (SQLite)

- Owner: tatiana
- Status: done
- Needs: none
- What: General store (AUB-wide), one store per club, with full-text search (D-35). Contacts, assets and event history get their tables in T-13, once their contracts exist.
- Done when: the existing store tests pass on SQLite.

### T-13 Contract changes for the new scope

- Owner: tatiana
- Status: done
- Needs: none
- What: Add to the contracts: "not sure" answers with `ask` and `look_in`; agent runs (steps, questions, step and cost limits); event status; calendar items (see `docs/calendar-contract.md`); drafts (`DraftRequest` → `Draft`, used by Joey's templates); contacts (D-10), assets (D-12) and event history (D-21), with their SQLite tables. Bump versions, run `make schemas`.
- Done when: merged; Christophe and Joey told what changed.

### T-14 Event planner agent

- Owner: tatiana
- Status: done
- Needs: T-04, T-10, T-12, T-13
- What: The agent loop: it chooses its own steps (search memory, look at similar past events, check rules, check calendar clashes, fill the proposal), asks the user when information is missing, and stops at 8 steps or $0.05.
- Done when: it plans an event end to end and shows its steps; tests cover the limits and a missing-info question.

### T-15 Rules, approvals list and deadlines

- Owner: tatiana
- Status: done
- Needs: T-08, T-13
- What: Apply the rules to an event (`apply-rules`), list the approvals, compute task due dates backward (`plan-backward`), warn when a lead time has passed.
- Done when: works on the test events with uncertain rules marked, never silently skipped.

<!-- T-16 moved to J-12 on 2026-10-24: it fits Joey's part and lightens Tatiana's load. -->
<!-- T-17 moved to J-15 on 2026-10-24: Joey builds the chatbot; Tatiana keeps the club know-how it answers from. -->

### T-18 Learning inputs and the approval gate

- Owner: tatiana
- Status: done
- Needs: T-11, T-12
- What: Turn chat teaching, the after-event form, forwarded OSA emails and uploaded documents (including past expense forms, kept as a price list) into proposed facts; merge repeats; detect contradictions; flag outdated documents. Nothing is saved until approved in Review.
- Done when: each input type produces Review cards; approve / reject / merge work.
- Progress (2026-10-29): chat teaching, after-event form and document upload (text and .xlsx; expense forms -> price list) live in the app; `Learner.learn` is ready for J-10's forwarded e-mails (pass a `CaptureRequest`). Real-model quality is checked in T-26 once the key arrives.

<!-- T-19 moved to C-19 on 2026-10-24: it fits Christophe's part and lightens Tatiana's load. -->
<!-- T-20 moved to C-21 on 2026-10-24: it fits Christophe's part and lightens Tatiana's load. -->
<!-- T-21 moved to J-11 on 2026-10-24: it fits Joey's part and lightens Tatiana's load. -->

### T-22 Backend API for the UI

- Owner: tatiana
- Status: done
- Needs: T-13
- What: Every endpoint in the UI spec's API table, same field names; sign-in (decide the method with Christophe, see C-01).
- Done when: Christophe can switch from fake data to the real API (C-13).
- Progress (2026-10-24): part 1 live (sign-in, events, runs, approve, tasks, calendar, knowledge, review, cabinet, usage); see `docs/api.md`. Part 2 (drafts, after-event, teach, handover, documents, setup) answers 501 until those tasks are built.

<!-- T-23 moved to C-20 on 2026-10-24: it fits Christophe's part and lightens Tatiana's load. -->
<!-- T-24 moved to J-13 on 2026-10-24: it fits Joey's part and lightens Tatiana's load. -->
<!-- T-25 moved to C-18 on 2026-10-24: it fits Christophe's part and lightens Tatiana's load. -->

### T-26 Run the final evaluation

- Owner: tatiana
- Status: todo
- Needs: T-06, T-14, T-15, J-12, J-15, T-38, C-27, J-17, J-19, J-20, T-44
- What: Plan the held-out events with every baseline and with ClubOps (3 runs each, report the spread), plus ClubOps with an empty club memory (rules-only score) and the ASME events (D-50); automatic check against what really happened (approvals, proposal fields; no human graders, D-82); chatbot test; learning test; cost per successful plan; both start settings (full and short start, D-92) with "found or flagged" next to false alarms, and model vs tool time per step; the new-club test and learning curve (J-20: ASME and synthetic clubs starting empty, D-91). The measured real-world constraint (brief: "identify and evaluate at least one") is cost: run ClubOps with a one model, Claude Haiku 5.5, chosen in a measured 4-model trial (`results/model-trial.md`, D-90); report its quality, latency and cost per plan. Commit sample traces (metadata only) in `traces/samples/`. Fix what it finds and turn each failure into a regression test.
- Done when: result tables in `results/` (the model trial is in `results/model-trial.md`), reproducible with `make eval`.

### T-27 Report and evidence numbers

- Owner: tatiana
- Status: todo
- Needs: T-26
- What: Final report from the design log: problem, evaluation and results chapters, plus putting the whole report together (Christophe and Joey write their own sections in C-29 and J-13). Update `docs/evidence.md` so every number matches the new results. Demo: C-28.
- Condition (2026-11-23, Tatiana): Dr. Mohanna accepts Google Testing mode if the report acknowledges the limitation (D-122). The report's limits section must say: only listed test users can sign in, the Gmail key expires every 7 days, and publishing needs Google's review plus a paid security check.
- Done when: submitted by 30 November.

### T-28 Coordination

- Owner: tatiana
- Status: done
- Closed (2026-12-03): done; both teammates started weeks ago.
- Needs: none
- What: Share the UI spec link with Christophe and `docs/calendar-contract.md` with Joey; confirm D-36 (links hidden) and D-38 (French) in the design log; answer the open questions in the UI spec.
- Done when: both teammates confirmed they started; D-36 and D-38 marked decided.

### T-29 Evidence for the problem and the poster claims

- Owner: tatiana
- Status: todo
- Needs: none
- What: Short, consented notes from the 4 cabinet interviews (Running Club, ACM, IISE, Math Society): their process, submissions sent back, time spent. A timed walkthrough of one real event's paperwork. Write `docs/problem.md` (user, current workflow, pain, why an agent).
- Done when: every problem claim in `docs/evidence.md` points to a note or a timing.

<!-- T-30 moved to C-22 on 2026-10-24: it fits Christophe's part and lightens Tatiana's load. -->
<!-- T-31 moved to C-29 on 2026-10-31: docs and setup fit Christophe's deploy work; Tatiana keeps the club data and evaluation. -->

### T-32 Real pilot event

- Owner: tatiana
- Status: done
- Closed (2026-12-03): not done; November is over; no pilot event was run (limitations: Not done in time).
- Needs: C-18, C-14
- What: Plan one real Running Club event in November with ClubOps on the deployed app. Record the cabinet's time, what ClubOps caught or missed, and their feedback.
- Done when: a short pilot write-up in `results/`, used in the report and poster.

### T-33 Handover test

- Owner: tatiana
- Status: done
- Closed (2026-12-03): not done; the volunteer test was not run; its dates passed (limitations: Not done in time).
- Needs: T-09, C-19
- What: Run the protocol in `eval/handover-test.md` (D-74): 8 volunteers (AUB students, none on the cabinet or team), 10 frozen questions in two sets of 5; each person answers one set with the old chats and files and the other with ClubOps (chatbot, handover guide, Knowledge), order balanced; blind scoring; 12 to 18 November. Volunteers recruited (2026-10-31); now pick and balance the 10 questions privately now.
- Done when: results in `results/handover-test.md` and the poster claim in `docs/evidence.md` points to them.

<!-- T-34 moved to C-30 on 2026-10-31: it builds on the setup and docs in C-29. -->

### T-35 ASME data (real second club)

- Owner: tatiana
- Status: done
- Needs: none
- What: Ask Alexis (ASME president) for 3-5 past proposals (ideally a workshop, trip or conference), what each really needed, his OK to use them privately, and a 10-minute setup chat later. Remove phone numbers and IDs.
- Done when: ASME events and their real approvals are in the private eval folder.
- Progress (2026-10-23): Alexis sent 4 proposals (screen recordings) and 12 expense forms. 15 ASME events drafted privately in `clubops-raw/eval/asme-events.csv` with guessed approvals; personal details removed. Left: Alexis fills the real approvals (column `approvals_real`) and confirms the open questions in `notes`.

<!-- T-36 moved to J-14 on 2026-10-24: it fits Joey's part and lightens Tatiana's load. -->

### T-37 Other presidents' questions

- Owner: tatiana
- Status: done
- Needs: none
- What: Take the real questions from the presidents' group, reword them with no names (D-51), write the correct answer or "not sure, ask X" from OSA staff replies and documents.
- Done when: added to the chatbot test before T-04's freeze.

### T-38 Freeze the other-club test sets

- Owner: tatiana
- Status: done
- Needs: T-35, J-14
- What: Same as T-04 for the ASME events and the made-up events: held-out split, hashes in `eval/FROZEN.md` (Freeze 2).
- Done when: Freeze 2 is filled in, before the generalization run in T-26.

### T-39 Create the ClubOps Gmail inbox

- Owner: tatiana
- Status: done
- Closed (2026-12-03): done; the account exists and the Inbox reads it.
- Needs: none
- What: Create one Gmail account for ClubOps (the service, not one club), e.g. clubops.inbox@gmail.com, owned by the team. Turn on 2-step verification. Give Joey access for J-10. Its password and tokens live only in a password manager and the host's settings, never in the repo.
- Done when: the account exists and Joey can open it.

- Progress (2026-10-31): account created. Left: turn on 2-step verification, store the password in a password manager, and give Joey access for J-10.

### T-40 Branch protection and reviewed pull requests (bonus)

- Owner: tatiana
- Status: done
- Closed (2026-12-03): done; main is protected with 5 required checks; no required review count.
- Needs: none
- What: Get GitHub Pro free with the GitHub Student Developer Pack (education.github.com/pack), which allows branch protection on a private repo. Protect `main`: changes only through a pull request, 1 approving review from another teammate, all checks green, no force pushes. Then every PR is reviewed by someone other than its author (the reviewer leaves at least one real comment or approval). The Projects board and weekly sprints moved to C-31.
- Done when: `main` is protected and the PR history shows reviews by teammates from then on.
- Progress (2026-10-31): GitHub Student Developer Pack approved on 31 October; benefits (GitHub Pro, needed for branch protection on a private repo) become available after 72 hours, around 3 November. Then: protect `main`.

---

### T-41 Shared AUB layer (any club, D-91)

- Owner: tatiana
- Status: done
- Needs: T-18
- What: Facts true for every AUB club (offices, forms, rooms, deadlines) are proposed for the shared layer; club-only facts stay in the club. Only a president approves a shared fact, can change ClubOps' guess either way (Review `shared`, seeding sheet `share_with_all_clubs`), and a club can never pull a shared fact into its own layer (F-163).
- Done when: an approved AUB fact is seen by a brand-new club, with tests (`tests/test_shared_layer.py`).

### T-42 Ask, don't guess, when a club knows little (D-91)

- Owner: tatiana
- Status: done
- Needs: T-14
- What: When memory has nothing approved, the planner is told to ask the user instead of guessing; an AUB tip learned from a club is labelled "not an official rule" (planner-v4). Learning from use already exists (after-event notes, teaching in chat).
- Done when: `tests/test_planner_agent.py` covers both notes.
- Also (2026-11-06, D-93): a plain-code self-check before finishing asks once about "not sure" rules while a fact is missing (planner-v5).

### T-43 Prompts fit any club (D-91)

- Owner: tatiana
- Status: done
- Needs: none
- What: A test reads every app prompt from the code and fails if one names a club, a sport or a club's own places, so tuning on one club's events can't leak into the prompts (F-164).
- Done when: `tests/test_prompt_neutrality.py` passes.

### T-44 Onboarding material for the new-club test

- Owner: tatiana
- Status: todo
- Needs: T-35, J-20
- What: Updated 15 Nov to the setup interview (D-103) instead of pasted documents. Before the day: add the ASME president's account (sign-in Gmail, private). On 18 or 19 November the president answers the setup interview (one small model call per answer) and reviews the cards like a busy president, no special care. Leak check: no answer may name a test event or give away a labelled approval or deadline; such an answer is removed before the run. Then J-20's runner plans ASME's 13 frozen events.
- Done when: answers and cards are in `data/private/asme/` and the leak check table in `eval/FROZEN.md` is filled.

### T-45 A cut-off model answer is reported, not dropped in silence (F-168, F-169)

- Owner: tatiana
- Status: done
- Needs: T-09
- What: Learning the bylaws printed "all done" while only 1 of its 4 pieces had reached the model: the other answers were cut off at the answer limit, which looked like "not JSON", and the pieces were counted as empty and marked done. Read the provider's stop signal on every call, count such a piece as failed (not skipped) and leave it out of `done` so a rerun retries it; split documents on their own headings so a rule is not cut in half.
- Done when: a cut-off answer says so, a failed piece is retried on the next run, and both have a regression test. (2026-11-08: done, D-98; contracts 0.2.3.)

### T-46 Connect Google Calendar on the backend

- Owner: tatiana
- Status: done
- Closed (2026-12-03): done; merged in #124, #125, #233, #234.
- Needs: T-22
- What: Keep Google sign-in separate from Calendar authorization. Add president-only connect/disconnect and OAuth callback endpoints with state validation, server-side encrypted refresh-token storage and refresh/reconnect handling. Use the private club calendar ID, `calendar.events` and `calendar.acls` scopes. After an approved plan is saved, drain Joey's sync queue to Google and report pending/error/connected status. On cabinet add/remove, use Joey's J-21 reader ACL adapter with retryable failures; never grant writer or owner access. Agree the endpoint response fields with Christophe before changing the UI contract.
- Done when: synthetic API tests prove unauthorized users cannot connect, unapproved plans never sync, retries do not duplicate events, and cabinet add/remove grants/revokes only reader access; a cabinet-approved local Google test completes after J-01's private calendar ID is supplied.
- Progress (2026-11-23): first slice built (D-141): approving a plan queues its items and sends them to the club's shared Google calendar through Joey's queue, using the Calendar key in private host settings (`CLUBOPS_CALENDAR_*`); `GET`/`POST /api/calendar/sync` show status and retry. Not yet built: the in-app connect/disconnect and OAuth callback with encrypted token storage, the cabinet add/remove reader grants (J-21), and the deadline-from-mail trigger. Joey can run J-09 live acceptance once the host has the Calendar key.
- Progress (2026-11-24): second slice (D-155): president-only connect, callback and disconnect with a one-use proof, encrypted key, per-club drain, reconnect state, read-only access on cabinet add/remove with retry, `GET /api/calendar/connection`, `POST /api/calendar/share-cabinet`. Tests use a fake Google. Left: the Calendar screen buttons (Christophe, C-xx, fields in `docs/api.md`) and a live check on the deployed app with the real Google client.

### T-47 OSA e-mail reaches Review: API and accounts (D-113, D-114)

- Owner: tatiana
- Status: doing
- Needs: J-10, T-39
- What: The parts that need the API owner or her accounts. Gmail read access for `clubops.agent` (`gmail.readonly`, refresh token only in `.env`). The private OSA sender list (operator data, never the repo). Routes in `app.py`: add/verify an extra sending address, `GET /api/inbox` (cabinet only, own club), `POST /api/inbox/{id}/capture` (one paid model call, triggered by a click). Prompt caching for the fixed capture instructions. Inbox checks are J-22; screens are C-35.
- Done when: a real forwarded OSA e-mail becomes Review cards for its club through the routes, with synthetic route tests and failure-matrix rows.
- Progress (2026-11-24): the inbox is connected and fetched inside the app (D-156): operator-only connect/disconnect, encrypted key, `GET /api/inbox/gmail`, `POST /api/inbox/fetch` (free, counts only). Left: Connect and Fetch buttons on the Inbox screen (Christophe), host settings, a live check on the deployed app.

### T-48 Expiry archive and AUB-wide cards (D-115)

- Owner: tatiana
- Status: done
- Needs: T-47
- What: Each card can carry an expiry date (the model suggests it, the reviewer can change it); a plain rule, no model, moves an expired card to an archive the planner never uses; the president can restore it; the archive is kept. Cards are sorted AUB-wide or club-only: AUB-wide cards are approved by the operator now (later: live when two presidents approve), club-only cards by the president. After ASME and the final evaluation: simple approved rules (date cut-offs) checked by code in the planner, and reading OSA e-mails without a click.
- Done when: synthetic tests for expiry, restore and the two card kinds, each with a failure-matrix row.
- Progress (2026-11-15): expiry and AUB-wide sorting already existed (D-124); added the president's restore route with tests (F-215). Still after the final evaluation: planner date checks in code, reading OSA e-mails without a click.
- Verified (2026-11-21): #96 merged into main as 0ac0b5b; its seven archive regressions and CI passed before merge. The synthetic expiry/restore/scope gate is complete. This does not complete T-47 live mail, future shared governance or automatic reads.

### T-49 Count who an e-mail went to: AUB-wide or club-only (D-126)

- Owner: tatiana
- Status: done
- Closed (2026-12-03): done; merged in #91.
- Needs: T-47
- What: The model's AUB-wide or club-only label cannot be trusted for who sees a card. At fetch time count the distinct addresses on the original To and Cc lines (store the number only). 10 or more makes AUB-wide cards, fewer makes club-only; a rule stays AUB-scope by contract. Unknown counts (Bcc, undisclosed, older notes) fall back to the model's label. The Review card says how many people the e-mail went to. No model cost, no contract change.
- Done when: tests for the count, the threshold, both overrides, the fallback and an old notes database; F-227 has its row. PR #103 reviewed and merged; then one free fetch refreshes the waiting e-mails so they use the count (the fetch fills in only the number, for the same mail).

### T-50 UI audit fixes: readable text, touch targets, no decorative labels (D-158)

- Owner: tatiana
- Status: done
- Closed (2026-12-03): done; merged in #164, #165, #166.
- Needs: none
- What: The change is in `web/` (Christophe's folder), so it goes through a PR he reviews. Fix the four main findings of the Impeccable-style UI audit of 25 Nov: no text under 12 px, 44 px touch targets on touch screens, decorative labels above headings removed, a darker keyboard focus ring.
- Done when: `npm run check` passes in `web/`, and Christophe has looked at the screens on desktop and phone (the browser tests were not run in this session).
- Progress (2026-11-25): #164 merged. Follow-up: the sidebar footer line "Built for the next cabinet" wrapped at 12 px with wide spacing; now sentence case, no letter spacing.

### T-51 Put the real Running Club and ASME knowledge on the host (D-160)

- Owner: tatiana
- Status: todo
- Needs: C-18
- What: Decision of 28 Nov: the Running Club and ASME run on real data; every other club in the demo is synthetic. The host's data folder is empty apart from the 27 AUB rules, so Running Club tips, contacts and sponsors show nothing. Tatiana copies the Running Club's approved facts (38 approved on 7 Nov) from her own data folder to the host and gets ASME's approved facts the same way (ASME's consent confirmed first, then a leak check, see T-44). Christophe puts the files on the host after a SQLite backup. The files never go into the repository or a chat.
- Done when: on the deployed app the Running Club's Knowledge tabs show its approved facts, ASME's tabs show its own, and no fact crosses clubs; the synthetic clubs hold only made-up data.

### T-52 Planner and rules correctness: the model reads every rule (F-361, F-362, D-181 to D-185)

- Owner: tatiana
- Status: done
- Closed (2026-12-03): done; merged in #222, #223, #227.
- Needs: none
- What: A Running Club event where each person pays for themselves showed the sponsor rules, the USFC limits and the expense form as needed. Fix in the architecture: a funding value for "each person pays" (contract change), facts recorded before rules, the model reads every rule with an "applies when" line taken from the rule's own sources and must quote the event, and an open rule asks one question instead of "Check this" and adds no task. The wrong rules themselves (poster approval for every event, Hostler vs WebReserve, route venues, a room contact as a rule) are a separate PR after this one.
- Done when: merged after the 5 CI checks, and a live check of 3 events (cost reported before and after) shows no sponsor, USFC or expense rows for the self-paid event.
- Progress (2026-12-01): #222 merged and deployed (9493a8b). The first live run fell back to keywords without saying so (F-363); the follow-up checks the answer row by row, says when the reading failed, and clears the answer box per question (F-364).

- Progress (2026-12-01, later): general rules labelled "club" or "both" stay in Tips and are no longer read against each event (F-365, D-187).

### T-53 Preserve planning answers and capture taught club habits

- Owner: tatiana
- Status: done
- Closed (2026-12-03): done; merged in #244.
- Needs: none
- What: Keep interview and approval answers when a plan is rebuilt, and capture recurring club instructions taught in chat as procedures for Review.
- Done when: regression tests cover rescheduling after answering and applying an approved recurring reminder to a matching plan.

### T-63 Deliver approved cabinet-wide reminders

- Owner: tatiana
- Status: done
- Closed (2026-12-03): done; merged in #247.
- Needs: none
- What: Preserve explicit whole-cabinet calendar delivery from approved recurring procedures through the plan and calendar projection.
- Done when: a taught day-before cabinet reminder creates an approved cabinet-wide calendar item, with one task lead.

### T-64 Measure planner acceptance and publish the application report

- Owner: tatiana
- Status: todo
- Needs: none
- What: Budget 8h. T-26/T-27/T-29/T-32/T-33: 1h freeze SHA, labels, input access, exclusions and thresholds; 3h run and score paired cases; 2h observe a cabinet officer and assemble the report; 2h inspect traces, review Joey's safety evidence and rehearse.
- Acceptance test: Run scripts/eval_plans.py as documented in eval/README.md on six frozen events, three repeats, across checklist/plain/rulebook/ClubOps. Record missing outputs as failures. Publish paired event counts for direct catches, silent misses, flags, extras, latency and all spend per usable plan; report spread across events and repeats. Vary input completeness on practice cases at fixed model/budget. Show one decision that changed the saved result relative to rulebook.
- Done when: Predeclare two outcomes: usable plan (completed, no silent misses, at most two wrong extras) and accepted packet (all required approvals identified, required fields accepted without edits). Have an officer independently inspect final state and log corrections, unresolved flags, manual vs assisted time and sample size. Link redacted before/fix/retest traces and residual failure rates. Include sourced workflow frequency or narrow the claim. Report handover/ASME separately only with blinded results/leak check. Report negative results under the same thresholds.

### T-65 Hand over by invitation

- Owner: tatiana
- Status: doing
- Needs: none
- What: Hand over e-mails a public accept link. The role transfers when the invitee verifies the invited Google address, and the successor gets a workspace session. A current invitation takes precedence over an earlier club request on Login (D-227, D-408, F-725).
- Acceptance test: tests/test_handover_invites.py and web/e2e/turnover-live.spec.ts
- Done when: a signed-out recipient can open the invite, take the role and enter the workspace, and a different Google account cannot take the role.

## Christophe: frontend

### C-01 Read the UI spec and pick the stack

- Owner: christophe
- Status: done
- Needs: none
- What: Read the UI spec. Choose any framework that deploys on the same free host. Agree the sign-in method with Tatiana (AUB email link or Google sign-in).
- Done when: stack and sign-in written in `docs/design-log.md` (one row each).

### C-02 App shell

- Owner: christophe
- Status: done
- Needs: C-01
- What: Layout, sidebar with badges, top bar, routes, roles (adviser read-only: buttons hidden), phone layout at 375 px.
- Done when: every route opens with placeholder content on desktop and phone.

### C-03 Shared components

- Owner: christophe
- Status: done
- Needs: C-02
- What: Source chip, origin tag, "not sure" card, approve bar, draft card, status badge, agent steps panel.
- Done when: each component is used on at least one screen with fake data.

### C-04 Fake API

- Owner: christophe
- Status: done
- Needs: C-01
- What: Serve the example JSON from the UI spec for every endpoint in its API table, so all screens work without the backend.
- Done when: switching to the real API is one setting.

### C-05 Events screens

- Owner: christophe
- Status: done
- Needs: C-03, C-04
- What: Event list; new-event flow (describe, check details, agent steps panel with questions); event page with its 6 tabs; plan approval bar; run planner warning.
- Done when: the full flow works on fake data.

### C-06 Chat screen

- Owner: christophe
- Status: done
- Needs: C-03, C-04
- What: The four reply kinds, thumbs up/down with "what was wrong", paste a document.
- Done when: works on fake data.

### C-07 Review screen

- Owner: christophe
- Status: done
- Needs: C-03, C-04
- What: All card types, filters, grouping by source, approve all (facts only, never rules).
- Done when: works on fake data.

### C-08 Calendar screen

- Owner: christophe
- Status: done
- Needs: C-03, C-04
- What: Month view read from ClubOps, my tasks / all, item details, Google sync status.
- Done when: works on fake data.

### C-09 Knowledge screen and fact page

- Owner: christophe
- Status: done
- Needs: C-03, C-04
- What: The 5 tabs, plain search, fact page with sources and history.
- Done when: works on fake data.

### C-10 Handover screen

- Owner: christophe
- Status: done
- Needs: C-03, C-04
- What: Role picker, role guide with gaps, download, "ask about this role".
- Done when: works on fake data.

### C-11 Settings and new-club setup

- Owner: christophe
- Status: done
- Needs: C-03, C-04
- What: Cabinet, Google connection, OSA email inbox, documents, AI cost; the setup flow.
- Done when: works on fake data.

### C-12 States and cost rules

- Owner: christophe
- Status: done
- Needs: C-05
- What: Loading, empty, error and fallback states from the spec; AI buttons disabled while running; nothing calls AI on page load.
- Done when: every state in the spec's table can be shown.

### C-13 Connect to the real backend

- Owner: christophe
- Status: done
- Closed (2026-12-03): done; the live app runs on the real backend.
- Progress (2026-11-20, after #94): session validation is combined with the reviewed Inbox/Restore frontend; 137 units, 94 HTTP browser cases and 4 actual local API cases pass. All adapters/test registrations and previous logs preserved. Deployed Google/every-screen acceptance remains open.
- Progress (2026-11-19): validating the published HTTP `/api/me` view before protected UI renders. Malformed roles, member/club fields, setup flags and counts must show a recoverable connection error; no role defaults, demo fallback or automatic writes. Independent main-based branch; real deployed/Google and every-screen acceptance remain open.
- Needs: C-12, T-22
- What: Switch from fake data to the real API; fix mismatches with Tatiana.
- Done when: every screen works on the deployed backend.
- Unblocked (2026-10-24): T-22 part 1 is live. `docs/api.md` answers `web/API_NOTES.md` (conventions, sign-in, what is live and what answers 501). Always send `X-Requested-With: ClubOps` on changes, also without a body.
- Progress (2026-10-26): available planning, approval, calendar, handover, usage and session flows pass against the local API and production router. Google credential exchange is implemented; real Google/deployed verification needs configuration. Remaining 501 features depend on J-15/T-18/C-21/J-07 and the API owner.
- Progress (2026-11-01): integrated T-18 warning/outdated fields, supported uploads and no-fact replies. A real Caddy/API repeat exposed intermittent SQLite member-lookup errors (issue #45, API owner); production-flow completion remains open despite passing scripted/Vite and container checks.
- Progress (2026-11-02): #47 fixes the SQLite connection race; the same Caddy/API suite now passes all 4 cases with no ASGI/SQLite exceptions in the captured log. Deployed Google/every-screen verification remains pending.

### C-14 Deploy the frontend

- Owner: christophe
- Status: done
- Closed (2026-12-03): done; the frontend is served with the backend on the VM (C-18).
- Needs: C-13, C-18
- What: Deploy on the same free host as the backend.
- Done when: the cabinet opens the app from a link on their phones.
- Preparation: the shared Docker image and Caddy router are ready for a container build; see `web/DEPLOYMENT.md`. No deployed URL yet.
- Note (2026-11-11, Tatiana): add the deployed app's address to "Authorized JavaScript origins" of the Google client "ClubOps Web Client" (it lists only http://localhost:5173), or Google sign-in fails on the live site.

### C-15 Demo support

- Owner: christophe
- Status: todo
- Needs: C-14
- What: Fix what the final test finds; help with the demo.
- Done when: demo day.

### C-16 Repair the frontend PR dependency audit

- Owner: christophe
- Status: done
- Needs: C-12
- What: With Christophe's explicit authorization, update the vulnerable Python dependency blocking PR #9, verify the locked environment and CI, and record the handoff.
- Done when: the dependency audit and existing PR checks pass without disabling security checks.

### C-17 Sync main and check contracts 0.2.0

- Owner: christophe
- Status: done
- Needs: C-12
- What: Merge the latest main into the frontend branch, preserve both teammates' work, and check frontend models against the published 0.2.0 contracts without inventing API endpoints.
- Done when: merge conflicts are resolved, confirmed frontend mismatches are fixed and tested, remaining T-22 agreements are documented, and checks pass on the updated PR.

### C-18 Deploy the backend (was T-25)

- Owner: christophe
- Status: doing
- Progress (2026-11-28 private import): followed the newer no-redeploy instruction. Backed up seven SQLite databases and one other data file, copied the exact main importer into the existing container, dry-ran (108 new / 27 existing), imported (108 added / 27 existing), verified zero remaining IDs, and deleted all transfer files including the original local download. Counts sent on #176. Image/container unchanged at aad6fc0. Live chat is not configured: host production.env and runtime have no API key/model and use replay; private provider configuration is still needed.
- Progress (2026-11-28): deployed green merged main c782aea, including #172's Calendar owner-check fix. Seven private SQLite backups; every host environment value preserved. Healthy image/revision and matching public asset hashes verified; HTTPS pages 200 and unauthenticated APIs 401. Calendar ID/callback match supplied references. Chris reports the owner retry returned Connected and Inbox was already working. Receipt: web/deployment/evidence/calendar-connect-2026-11-28.json. Cabinet event-planning acceptance and backup restoration remain separate.
- Progress (2026-11-26 redeploy): at Chris's explicit request, deployed tested PR #168 head 6749fb0 (PR still open) for the two punctuation fixes. All five head CI checks passed. Created seven private SQLite backups and verified every resolved runtime environment value survived container replacement. Public bundle contains the corrected labels; HTTPS login remains 200 and protected status endpoints require sign-in. Live Google/provider acceptance remains with the account owner.
- Progress (2026-11-26): Azure app replaced with merged main 4722838 (#167, including #163), after four private SQLite backups. Existing host environment patched and container recreated; requested president membership added privately. Login client matches the built frontend. HTTPS login is 200, protected API routes 401 without a session, and served assets include the connection controls. Real phone sign-in, Google consent and cabinet event-planning acceptance remain; do not mark done from these administrative checks.
- Needs: none
- What: Put the backend (`uvicorn clubops.api.app:build --factory`) on the same free host as the frontend (Render, D-47), with a persistent disk for `CLUBOPS_DATA_DIR` and the secrets from `.env.example` in the host's settings, never in the repo. Load the rulebook and add the president (`scripts/load_rulebook.py`, `scripts/add_member.py`). Deployment files (`render.yaml`, `Dockerfile`) are yours; ask Tatiana before changing Python code.
- Done when: the cabinet signs in on the deployed app and plans an event.
- Progress (2026-11-01): production and local Docker targets build and run; Compose browser checks and data/session persistence across container replacement pass. Production refuses local auth settings. Real Google client ID, hosting account/budget and provider configuration remain unknown. Render Free cannot attach a disk; the prepared paid service must be reviewed before provisioning (`web/DEPLOYMENT.md`). No deployed URL yet.

### C-19 Handover endpoint (was T-19)

- Owner: christophe
- Status: done
- Needs: none
- What: Serve the Handover screen from the club's approved facts. The assembly already exists in `src/clubops/knowhow/handover.py` (plain code, no AI); write `src/clubops/api/handover.py` that turns its `HandoverPack` into the screen's `HandoverGuide` (sections, entries with sources, gaps with who to ask and where to look) and register it in `api/app.py` in place of the 501 route (one line; tell Tatiana). Synthetic data in tests.
- Done when: `GET /api/handover/{role}` returns the guide for each role, with tests for an empty club and a club with gaps.

### C-20 Cost and trace report (was T-23)

- Owner: christophe
- Status: doing
- Needs: none
- What: Cost, tokens, latency, retries and failures per feature from the traces (`clubops.tracing`, metadata only) and the agent runs; cost per successful plan. A script writes the report to `results/`; `GET /api/usage` shows the real numbers per feature for the Settings screen. Code in `src/clubops/reports/` (yours) plus the usage route (tell Tatiana).
- Done when: the report in `results/` and the Settings numbers come from real runs.
- Implementation: `python -m clubops.reports --club <club> --month YYYY-MM --output results/usage.json`; API run metadata is collected automatically. Trace metrics are club-scoped and explicitly unavailable until the relevant feature writes them; legacy monthly planning spend remains available.
- Validation remaining: generate the report from real provider activity during the pilot and have feature owners supply club-scoped token/latency/retry traces. Scripted local runs prove the reporting path, not production cost measurements.

### C-21 New-club setup (was T-20)

- Owner: christophe
- Status: doing
- Progress (2026-11-11): #87 is merged and wires the route plus `/me` completion from the owned service. Local synthetic integration checks pass; actual new-club/deployed acceptance remains open. Earlier route-wiring blockers below are historical.
- Onboarding decision (2026-11-09): per Tatiana's message relayed by Christophe, setup questions are the primary onboarding path; WhatsApp history import is dropped for onboarding because members have not consented. ASME is planned for Wednesday 11 November via this flow. #55 contains current main/contracts 0.2.3 and is mergeable; Tatiana will wire the API after merge. UI/guide say no chat history is required and use one tab (D-103). No professor privacy answer is claimed.
- Owner response (2026-11-09): Tatiana's #43 reply requests #55 be made ready so she can wire the route and `/me`; she declines the question-token extension and accepts the documented one-tab limit (F-151). Actual ASME seed material belongs to T-09. Synced current main; reported `sources_failed` now leaves setup retryable before queueing any partial facts (F-174). Production wiring and real second-club verification remain pending.
- Needs: none
- What: The backend for the setup screen you built (C-11): `POST /api/setup/next {answer?}` walks a new club through about 10 questions (name, club or society and faculty, adviser, cabinet roles, signature events, usual venues, sponsors...) and turns each answer into a proposed fact in Review; the 25 AUB rules apply from day one (they are shared). Code in `src/clubops/api/setup.py` (yours); register it in place of the 501 route (one line; tell Tatiana). Tatiana gives you ASME's non-personal facts to seed ASME as the second club for the demo.
- Done when: a new club can go through setup in the demo, and ASME is the second club.
- Date change (2026-11-11, Tatiana): ASME onboarding moves from Wednesday 11 November to **Wednesday 18 or Thursday 19 November** (moved again on 15 Nov).
- Progress (2026-11-11, Tatiana): production wiring done (D-112). `app.py` registers the setup router with the specified callbacks in place of the 501, and `/api/me` reports `setup_complete` from the service, with the Running Club marked as set up before C-21. The setup tests now run the production route with synthetic callbacks via `create_app(setup_overrides=...)`: deleting the route from `app.router.routes` no longer takes effect in FastAPI 0.162, so they had been exercising the production route. Decided-card retry: pending and approved proposals are skipped; a rejected one can reappear once (F-201, known limit). Remaining: ASME goes through setup in the demo.
- Progress (2026-11-03): owned service/router and frontend in PR #55; durable per-club questions, Untrusted capture, retry outbox and Review-only writes. 18 synthetic service/HTTP/SQLite cases include one explicit reproduction of the unresolved stale-tab limit (F-151), plus desktop/phone setup tests. See `web/CLUB_SETUP.md`. Still doing: Tatiana must wire the public callbacks and `/me` completion field, approve decided-card retry semantics and provide sourced non-personal ASME seed facts. Existing answer-only contract's stale-tab limit is documented; no contract was silently extended.

### C-22 Evaluation in CI (was T-30)

- Owner: christophe
- Status: todo
- Needs: T-26
- What: `make eval` runs from recorded model answers (no API keys) in the CI workflow and fails if a key number drops below its threshold (e.g. approvals missed, invented answers). Tatiana gives the thresholds with the T-26 results.
- Done when: the CI workflow runs `make eval` with regression gates.

### C-23 Frontend checks in CI (bonus)

- Owner: christophe
- Status: done
- Needs: none
- What: Add a CI job for `web/`: install from the lockfile, lint, type check, unit tests and a production build, so a broken screen fails the PR like broken Python does.
- Done when: the CI workflow runs the web job on every PR and it is green on `main`.
- PR #44 merged with individual commits preserved; quality/browser/API/BuildKit checks are green on main `d5dfb17` (2026-11-02).

### C-24 Docker Compose (bonus)

- Owner: christophe
- Status: done
- Needs: C-18
- What: A `docker-compose.yml` that starts the whole app locally (API + web, data on a volume, settings from `.env`) with one command, matching the deployed setup. Document it in the README.
- Done when: `docker compose up` on a fresh clone gives a working app with dev sign-in.
- PR #44 merged: `docker compose up --build` starts the complete local app on loopback with a volume and synthetic cabinet account. Desktop/phone login/routing and actual container replacement/data/session persistence are verified locally and green in main CI. Public deployment remains C-18/C-14.

### C-25 OpenTelemetry traces (bonus)

- Owner: christophe
- Status: done
- Progress (2026-11-30): The scoped exporter and local Jaeger demonstration already meet this task's local-trace and privacy-test completion condition. Existing evidence is in web/observability. Live tracing remains C-26 and producer integration, without a production monitoring claim.
- Progress (2026-11-10): optional metadata-only OTLP/HTTP JSON exporter and isolated Jaeger demo implemented in the owned reports folder. Actual local readback/UI show one synthetic run, two steps and two calls; see web/observability/README.md and its evidence. Export defaults off, checks explicit correlation/windows, and allowlists public labels. C-20 real-provider validation and real agent/model producer hooks remain with the owners; no production tracing/monitoring claim, so this stays doing.
- Needs: C-20
- What: Export the existing trace records (metadata only: capability, prompt version, model, latency, tokens, cost, retries, status; never prompts or personal data) as OpenTelemetry spans, one trace per agent run with a span per step and per model call, so they can be viewed in a tool such as Jaeger or Langfuse. Off unless an exporter endpoint is set.
- Done when: a local run shows one agent run as a trace with its steps, and a test checks no prompt text or personal data is exported.

### C-26 Live monitoring of the deployed app (bonus)

- Owner: christophe
- Status: doing
- Progress (2026-12-01 documentation): Synced evidence PR #238 with main, retaining both handoff histories. Updated owned readiness, report and grading documents to cite the dated six-panel live acceptance receipt. Current runtime verification, the report screenshot and detailed-model producer coverage remain separate outstanding work.
- Progress (2026-11-30): Implementing a private Grafana/Prometheus stack on the existing VM, sanitized web-server route metrics, recorded planner aggregates, explicit detailed-model coverage and alerting. Backend producer hooks remain a separate ownership boundary.
- Live verification (2026-12-01): main `ccc6fda` deployed after consistent SQLite backups. Six authenticated Grafana widgets return real samples; a real public request appears within a minute; the observer-down alert fires and recovers. Sanitized receipt: `web/observability/live/production-check.json`. No browser used for acceptance, as Chris requested. Report screenshot and detailed-model producer traces remain outstanding, so status stays doing.
- Needs: C-18
- What: Monitoring that works on the deployed app itself, not only locally. Christophe picks one, both have a free plan and need no extra server: **(a) Grafana Cloud** (hosted Prometheus + Grafana): the app pushes its metrics and traces with OpenTelemetry (this also delivers C-25) — request count and latency per endpoint; model calls, tokens, cost, retries and failures per feature; agent runs by outcome and steps used — with a dashboard (latency, cost per plan, error rate, runs at their limit) and one alert rule; or **(b) Sentry**: errors and slow requests from the API and the web app, with an e-mail alert. Either way: no names, e-mails, prompts or event text in any label or event (scrubbed before sending), keys only in the host's settings, and the dashboard or alert setup exported into the repo.
- Done when: using the deployed app makes numbers or errors appear in the tool within a minute; a test checks nothing personal is sent; a screenshot goes in the report.

### C-27 Learning test runner

- Owner: christophe
- Status: done
- Review fixes (2026-11-09): addressed Tatiana's two blockers on #54: the frozen `fact` column can serve as source and expected fact; chat/after_event_form/forwarded_email map to the existing SourceKind values. Original CSV bytes stay unchanged, question stays separate, unknown kinds remain errors. Synced main `4b3f17e` and refreshed only synthetic prompt recordings. All 70 C-27 tests and full root gates pass (580 passed, 1 skipped; 92.69% coverage); 40 frontend units/build pass. Awaiting Tatiana's re-review, private run and ratings.
- Needs: none
- Merged (2026-11-09): #54 landed on main as 4bed33c after Tatiana confirmed both blockers were fixed and all five checks passed. Runner/blank export/offline scoring are complete; actual private ratings and measurements remain T-26.
- What: Run the frozen learning cases through learning, sandbox approval and the follow-up question; export a private seven-column sheet (id, expected fact, actual saved facts, question, actual answer, blank learned/answer_ok). Tatiana marks yes/partly/no for the ten tests; a second offline command makes the category-count results table, preserving costs/errors. Build/test on synthetic data; Tatiana runs the private file in T-26. Exact-word matching is a smoke diagnostic only.
- Done when: `scripts/eval_learning.py export` produces the blank review sheet and `score` summarizes completed ratings on synthetic data in replay mode, with tests.
- Revision (2026-11-03): Tatiana's review relayed by Christophe replaces automatic exact-word quality scoring with a private review sheet: expected fact, learned fact, question and actual answer, plus blank learned/answer_ok ratings (yes/partly/no). A second offline command summarizes the completed sheet. Exact matching is retained only as an explicitly named technical smoke diagnostic, not learning/answer correctness.
- Implementation (2026-11-02): isolated capture -> sandbox verification -> cited follow-up; exact pre-labelled statement/alias scoring, wrong/missed/duplicate facts and budget costs. Frozen column mappings and plain-text labels are supported without rewriting input. Checked-in synthetic replay runs with no key/network; 20 evaluator tests cover the real pipeline, privacy, failure accounting and replay. See `web/LEARNING_EVALUATION.md`; real private T-26 results are not claimed.
- Revised implementation (2026-11-03): `export` writes the exact seven-column private CSV and two empty rating columns, preserving original IDs and actual saved facts/answers; `score` validates completed yes/partly/no labels and makes an offline results table. Partly is unweighted; every original case, operational error and failed spend remains visible. Exact-word metrics require explicit `smoke`. All 48 C-27 tests pass; real Tatiana ratings and private T-26 measurements remain pending. D-87 supersedes D-83 for quality scoring.

### C-28 Demo script and backup video

- Owner: christophe
- Status: doing
- Review update (2026-11-11): main #87 setup wiring retained. The seven-chapter script/rehearsal now shows the primary president interview (D-103), a pending fact and explicit pause/resume without resubmitting. Current synthetic silent take is 301.60 seconds; the previous six-chapter evidence is historical. Real deployed/team/narrated acceptance remains pending.
- Progress (2026-11-10): five-minute presenter script and isolated synthetic HTTP/UI rehearsal prepared. Desktop/phone checks pass; a 301.56-second silent take has six passing chapters, zero unexpected requests, a verified video checksum and inspected frames (web/demo/evidence). Fresh checked output paths preserve previous takes. C-14/C-18 deployment, real backend/model/security outcomes, team rehearsal and final narrated backup remain pending; this stays doing.
- Needs: C-14, C-18
- What: `docs/demo-script.md`: 5 minutes on the deployed app, showing what the brief asks: one normal plan, then edge cases (missing facts → the agent asks; the step limit; a hidden instruction in an uploaded document; a member without rights trying to approve). Run it on the real Running Club (D-160); any extra club shown is synthetic. Record a backup video in case the network fails on demo day.
- Done when: the script runs start to end on the deployed app, rehearsed once with the team, video saved.

### C-29 Keep the docs true (was T-31)

- Owner: christophe
- Status: doing
- Progress (2026-11-27): synced with main b3ce74e after #168, preserving both handoff histories; root gates pass (949 tests, 93.76%) and web quality/build passes (151 units and 42 board-tool tests). Fresh PR-head CI and independent review remain required.
- Progress (2026-11-26): synced #153 with main 4722838, retaining both shared handoff histories. Refresh owned docs/report against merged Google connection APIs/controls, the published chatbot result and last verified hosted image 6749fb0. Keep open #170 turnover distinct from live server authority; fresh README-only success and report incorporation remain open.
- Progress (2026-11-24): reconcile owned architecture/provenance/memory documentation with merged trusted-mail exceptions, override review, dated chat sources and human-marked chatbot evaluation. Keep backend API documentation ownership and live acceptance limits explicit.
- Progress (2026-11-23): synced sourced audience policy, retained actual setup documentation and restored weekly-practice reporting per Christophe. Four Monday dates are owner-reported; linked repository summaries are not asserted meeting decisions. Web checks (137 units/12 tools), actual setup/API 8/8 and updated-main root gates pass; existing real acceptance gaps remain open.
- Progress (2026-11-22): synced reviewed session frontend and locked FastAPI/Ruff updates; report now cites merged session validation against main 60d7027; 137 units and eight actual local API/setup cases pass with the updated FastAPI. Fresh README-only success, report incorporation and deployed acceptance remain open.
- Progress (2026-11-20): synced #99 with merged main 0ac0b5b; report/setup evidence uses D-132/F-237 after the new #103 ID collision. Joey recorded a README-only attempt that stopped at the unavailable Docker Linux engine; web/report/setup-attempt-2026-11-20.md preserves the source and exact prerequisite blocker. Fresh complete-app startup/login acceptance remains open.
- Progress (2026-11-16): verifying the merged #87 setup through the actual application over HTTP with synthetic new clubs; refreshing owned setup/architecture/provenance docs and preparing architecture, web, deployment and monitoring report sections. Fresh README-only teammate setup, deployed acceptance and report review remain pending. Work is prepared for review after the stated merge freeze, not merged automatically.
- Progress (2026-11-09): refreshed owned architecture, memory and provenance docs against main `4b3f17e`: green main CI evidence, lasting/this-term filtering, failed-source retries, wrong-replacement review limit, shared-scope approval and private debug/review-sheet content. Setup's accepted one-tab limit and owner integration are explicit. Fresh teammate setup and final deployed verification remain open.
- Needs: T-22
- What: Update `docs/architecture.md`, `docs/data-provenance.md`, `docs/knowledge-base.md` and the README setup to the new scope (agent loop, learning, web app, deployment, monitoring). Ask Tatiana when unsure how the backend works. Setup must work from a fresh clone in one command. Write the report sections on architecture, the web app, deployment and monitoring.
- Done when: Joey sets the project up from the README alone; report sections handed to Tatiana.

### C-30 Make the repo easy to grade (was T-34)
- Progress (2026-12-05, documentation cleanup): Simplified submission documentation to describe the project and its evidence directly. Repository-wide wording audit and full local checks recorded in the web handoff; final evaluation integration remains open.
- Progress (2026-12-05, all checkpoint media): Beginning, corrected middle and closing video URLs are now linked; no video placeholders remain in the professor route. Final evaluation integration remains pending.
- Progress (2026-12-05, final preflight): Corrected the middle-video URL, synced main at 4f779df0 and resolved the README conflict. Updated report/README/Q&A for current Freeze 4 rather than superseded Freeze 3; rebuilt and inspected the 18-page PDF, verified 120-minute continuity/local links and exercised the key-free public evaluation. Final results and closing URL still pending.
- Progress (2026-12-05, middle video/cleanup): Linked the supplied middle checkpoint. Removed 65.7 MB of untracked npm cache, archived old visual checks and preparation drafts under ignored output/, retained the report compiler and clean-clone repository, and ignored recurring local preparation folders. Closing video/final evaluation integration remain pending.
- Progress (2026-12-05, publication): Linked Christophe's beginning video, reformatted the supplied Grafana export into a four-page operational-evidence PDF with unchanged panel crops and provenance manifest, and added report/guide links. Middle/end URLs and final evaluation integration remain pending.
- Progress (2026-12-05, design Q&A): Re-read and visually checked all 11 grading slides. Added HOW_IT_WORKS.md covering agentic design, RAG/checklist alternatives, actual usefulness, learning, human control, failure/fix/retest, constraints and evidence limits. Linked early orientation and video narration; final evaluation remains with Tatiana and rubric mapping with Joey. Corrected privacy note per Christophe's confirmed default-value behavior.
- Progress (2026-12-05, verified demo route): Applied Christophe's revised opening and checked the named live demo event read-only. Guide now distinguishes Planned from approved, uses a verified task-to-source route, inspects actual reminders/open questions and generates missing message drafts only on the reviewer's new event. Removed the unavailable saved-event step-history instruction and approved-example fallback. Video URLs remain pending.
- Progress (2026-12-05, video entry): README now opens with the welcome video and project description. The first script explicitly names web/PROFESSOR_WALKTHROUGH.md; that separate guide has timed bullets and agent challenges across 13 consecutive blocks totaling 120 minutes. Recording/media URLs remain pending.
- Progress (2026-12-05, reviewer access): Christophe confirmed Ammar is already allowlisted and sees the President/Admin choice. Checked RoleChoice and Google sign-in landing flow; updated reviewer instructions, scripts and report. No independent Ammar login or chooser screenshot claimed.
- Progress (2026-12-05, report development): Two lower-cost agents drafted the connected event story, agent-vs-checklist rationale, failure/fix/retest narrative, reviewed-knowledge adoption scenario and operating runbook. Product/engineering includes are separated from the evaluation include; Tatiana is completing final evaluation. Parent integrates, compiles and verifies the report without inventing final outcomes.
- Progress (2026-12-05, live evidence): Captured existing authenticated production screens, retained originals privately and added five public privacy-reviewed crops with hashes/crop/redaction provenance. Selected source/proposal/Review figures are appended to the compiled 13-page LaTeX report. No action outcome, deployed revision or semantic quality is inferred from screenshots.
- Owner: christophe
- Status: doing
- Progress (2026-12-05): Prepared the all-LaTeX submission report, compiled 11-page PDF with AUB cover logo, three beginning/middle/end checkpoint scripts, revised walkthrough and current README. Two lower-cost agents drafted report/scripts; parent integrated and inspected. Root gates pass (1,757 passed, one skipped, one xfailed; 94.43% coverage). Final comparison and external video/contact publication remain open. PR #397 closed per Christophe.
- Progress (2026-12-01): Read all six pages of the supplied course brief and recorded a preliminary final-evidence audit at main 592fef2 in web/FINAL_EVIDENCE_AUDIT.md. Identified missing final results/trace samples, stale make eval references, unbounded safety wording and remaining real acceptance/report dependencies. No final grade or independent assessment is claimed; other owners' documents are unchanged.
- Progress (2026-11-26): prepare owned web/GRADING_GUIDE.md against the course PDF's seven suggested rubric weights, with actual files, free reproduction commands and explicit missing acceptance/results. README/evidence/rubric edits remain with their owner; final evidence and a genuinely fresh review are still pending dependencies. No grade or independent-review completion is claimed.
- Needs: T-27, C-22, C-29
- What: The grader is likely an AI agent reading the repo. Add a "How to grade this project" section at the top of the README: each rubric item → the file that proves it → the command that reproduces it (see `docs/plan.md`). Then have a fresh AI session, with no context, grade the repo against the rubric and fix every gap it finds.
- Done when: a fresh-session review finds no rubric item without evidence.

### C-31 GitHub Projects board and weekly sprints (bonus)

- Owner: christophe
- Status: doing
- Verified refresh (2026-11-30): pinned merged main b86515f. Read-back confirms 104 task cards, seven issue cards, 56 native-field changes and zero remaining mutations. Existing content and assignments retained. Receipt: web/board/evidence/native-fields-2026-11-30.json. Weekly meeting evidence remains a separate acceptance.
- Progress (2026-11-30): The final board preview exposed issue #169's C-39 title as a false duplicate. A narrowly identified issue exemption preserves manual content while allowing the managed task draft to be synced.
- Progress (2026-11-27): synced with main b3ce74e after #168, preserving both handoff histories; root gates pass (949 tests, 93.76%) and web quality/build passes (151 units and 43 board-tool tests). Fresh PR-head CI and independent review remain required.
- Live refresh (2026-11-26): one bulk run from merged main 4722838 verified 98 task cards plus six issues; five task cards added, 118 mirror updates, 59 native-field updates and zero remaining native changes. #128 is Done/Christophe; #129 and #169 are In progress/Tatiana. Existing content, assignments, views and iterations preserved. Receipt: web/board/evidence/native-fields-2026-11-26.json. Unmerged #153/#170 statuses are not promoted; team review remains open.
- Progress (2026-11-26): read-only refresh stopped safely on newly added issue cards #128/#129/#169. Extend the explicit primary-owner map (Christophe/Tatiana/Tatiana), retaining existing assignments and rejecting unknown or foreign cards. Refresh only pinned merged-main task statuses; do not publish unmerged completion claims. D-255/F-510.
- Live native verification (2026-11-23): one bulk invocation reconciled 93 TASKS cards plus 3 issues, native Status/Assignees/four Monday Iteration weeks and current priority/size estimates; 542 native mutations, zero remaining changes. Existing custom fields, views and content preserved. Receipt: web/board/evidence/native-fields-2026-11-23.json. Weekly topics are linked commit history; meeting dates are owner-reported.
- Scope restored (2026-11-23, Christophe, D-137): restore C-31 and supersede D-133. Christophe reports four Monday meetings on 2, 9, 16 and 23 November. Reconcile native Status, Assignees and Iteration plus current backlog planning fields in one bulk run. Commit-history summaries are retrospective repository context, not verified minutes or inferred attendance/decisions.
- Scope decision (2026-11-22, Christophe, D-133): do not pursue the weekly-review/sprint engineering bonus or collect three meeting records. Keep the existing board as an ordinary task tracker; no weekly-review bonus completion is claimed. This supersedes the older requirements and blockers recorded below.
- Progress (2026-11-22): existing private board #4 refreshed from merged main 60d7027: 92 tasks, no new cards, 92 managed updates; repeat creates/updates zero. Manual cards/fields/views preserved. New proof is web/board/evidence/refresh-2026-11-22.json; three genuine weekly-review records remain open.
- Progress (2026-11-20, after #94/#102): board refresh now pins main 0f3bb09, including Joey's merged task reconciliation: 92 tasks, no new cards, 107 managed updates; repeat zero changes. New receipt: web/board/evidence/refresh-2026-11-20-after-inbox-merge.json. Manual objects preserved; real weekly-review evidence remains open.
- Progress (2026-11-20): refreshed existing private board #4 from merged main e4090c6: 92 tasks, no new cards, 93 managed updates; repeat creates/updates zero. Original manual cards and status columns preserved. Dated read-back proof is web/board/evidence/refresh-2026-11-20.json. Three genuine weekly-review records remain outstanding.
- Live refresh (2026-11-18): merged main 166f27e is reflected in the existing private board: 92 tasks, 0 new cards, 100 field/body updates; manual objects and view #8 preserved. Repeat sync makes 0 creates/0 updates. Dated proof: `web/board/evidence/refresh-2026-11-18.json`. Three real weekly reviews remain unevidenced.
- Live refresh (2026-11-16): 92 merged-main tasks from 54d38c1 verified on existing project #4; 2 new cards, 99 field/body updates, original manual cards preserved and status-columns view #8 reused. Repeat sync creates 0/updates 0. Dated proof: `web/board/evidence/refresh-2026-11-16.json`. Three actual weekly team reviews still need records; this remains doing.
- Progress (2026-11-12, adoption): explicit read-only adoption preview and resumable import implemented with separate ClubOps fields/view, preserving existing manual Status/Iteration/cards/README. Synthetic refusal, partial-write retry, identity-preservation and no-op checks pass. Actual sync and UI grouping verification are being checked; three genuine weekly reviews still remain open.
- Live verification (2026-11-12): project #4 has 90 tasks from merged main 2fff794 plus its three original manual cards. All fields verify; repeat sync creates 0 cards/0 updates. REST-created view #8, ClubOps status columns, verifies the actual vertical column field; repeat creates no view. No manual UI step remains. Metadata: `web/board/evidence/live-sync.json`. Three actual weekly reviews remain unrecorded, so C-31 stays doing. No unmerged task statuses, public visibility, duplicate project or review history invented.
- Progress (2026-11-12): access resolved: project #4 is private/open with 17 fields and three manual issue cards (#43/#83/#84). Its Status options, Iteration field and absent management marker differ from the dedicated importer. Adoption/iteration reconciliation and verified sync remain open; no board mutation, duplicate or completed weekly review. Earlier permission blockers below are historical. See `web/PROJECT_BOARD.md`.
- Progress (2026-11-11): Christophe supplied https://github.com/users/Nohra2005/projects/4. CLI viewer chrs-005 has project scope, but view/fields/items for Nohra2005 project 4 all return Could not resolve. Asked Tatiana to verify access/target in #43. No board changes or duplicate; adoption/sync and three actual weekly reviews remain unverified. See web/PROJECT_BOARD.md.
- Owner response (2026-11-09): Tatiana reports the existing ClubOps board is in the repo's Projects tab with Christophe as admin; weekly sprints start 4 November and reviews are Wednesdays after office hours. Local plan now targets Nohra2005/ClubOps and that cadence; no duplicate board should be created. Current-main dry run reads 85 tasks. Projects scope is still missing; live owner/number/access/fields/cards/iterations and safe adoption of any manual cards must be inspected before sync. No actual weekly review is claimed here.
- Needs: none
- What: Maintain the existing private board from pinned TASKS.md, including native statuses/assignees, four Monday iterations and current priority/size estimates. Retain original issue cards, custom fields and earlier receipts. Record reported meeting dates and linked repository history without inventing oral decisions or backdating assignments.
- Done when: board fields and owners verify against the pinned task source, the four reported Monday weeks exist and the team reviews the linked weekly evidence. Dates are owner-reported; commit summaries alone do not verify meeting decisions or attendance.
- Progress (2026-11-03): PR #55 adds the pinned TASKS.md plan, private Projects v2 create/sync CLI, board fields, proposed weekly iterations and read-back verification. 12 synthetic tool tests run in web CI; dry run reads 77 tasks from main. See `web/PROJECT_BOARD.md`.
- Blocker (updated 2026-11-09): Projects scope is now enabled for chrs-005, but full read-only discovery returns no visible boards under Nohra2005, chrs-005 or the repository. Need Tatiana's direct board URL/access before inspecting and adopting the existing board; do not create a duplicate. Three actual weekly team reviews still need evidence under T-28; planned iterations are not completed-review evidence.

<!-- C-32 dropped on 2026-11-01 (D-82): no human graders, so no blind grading packets. -->

### C-33 Starter onboarding for a new club (D-91)

- Owner: christophe
- Status: doing
- Progress (2026-11-10): implemented the four starter checks after the explicit server-confirmed interview: cabinet/settings action, two confirmed document uploads and places/partners acknowledgement. Ticks are metadata-only, browser-local per mode/club/member; upload acceptance is distinct from learning/approval. Strict response/file checks, no request on selection, retry preservation and duplicate-click protection have synthetic regressions. Guide: `web/STARTER_CHECKLIST.md`. Local checks pass: 48 frontend units, 12 tool tests, 6 HTTP starter cases, 6 demo/setup cases (including completed-checklist accessibility/phone width), root gates with 600 passed, 1 skipped and 92.68% coverage. C-21 wiring/deployed new-club verification remains open, so this is not marked done.
- Progress (2026-11-10): building the frontend checklist against the existing cabinet/document/setup API while C-21 production wiring and hosting remain pending. Browser-local checklist acknowledgements and accepted uploads will be labelled separately from server interview progress and approved knowledge. No new backend contract or WhatsApp import.
- Needs: C-21
- What: Extend the setup flow into one short checklist every new club does the same way (about 10 minutes): add the cabinet, upload the club's rules or constitution, one past proposal, and its usual places and partners (`POST /api/cabinet`, `POST /api/documents`). Show what is done, and say plainly that ClubOps starts with the shared AUB know-how and learns the club as it is used.
- Done when: a new club can finish the checklist in the deployed app, with a browser test on synthetic data.

### C-34 Review screen guards (D-91)

- Owner: christophe
- Status: done
- Progress (2026-11-10): shared badges and president scope switches send the existing boolean only on confirmed individual decisions; quotes are visible on both sides of comparisons, missing quotes explicit, all disagreements grouped first. Bulk approval skips shared/flagged/disputed cards and unsaved sharing choices. Denied requests preserve edits/choice. Demo matches current T-41 president approval. Guide: `web/REVIEW_GUIDE.md`. Verified: 46 frontend units, 12 board-tool tests, 8 HTTP review cases, 2 demo review cases, 2 full-screen accessibility cases; full root gates with 600 passed, 1 skipped and 92.68% coverage. Awaiting independent PR review; no backend/contract or deployment change.
- Progress (2026-11-09): starting the ready frontend task after T-41 and #55 merged. Implementing shared-scope review controls against the published task/API tests, source quotes on comparisons, disagreement-first grouping and conservative bulk approval. Backend implementation/contracts remain unchanged; setup app wiring stays with Tatiana.
- Needs: T-41
- What: On each Review card show the source quote, a "Shared with all AUB clubs" badge when `shared` is true, and a switch to change it (send `shared: true/false` with the decision; only presidents may approve shared facts, others get 403). Show disagreements first. Bulk approve skips shared facts, disagreements and warned facts (D-79).
- Done when: the screen does this with tests, and the user guide explains sharing in two lines.

### C-35 Inbox, forwarding and card screens (D-113 to D-116)

- Owner: christophe
- Status: done
- Progress (2026-11-30): Published connection, Inbox capture and Restore/expiry screens are merged and covered by HTTP/browser tests. The user confirmed real Calendar Connected and working Inbox. Forwarding proof and broader provider/scheduler acceptance remain separately documented dependencies.
- Progress (2026-11-28): #172's Calendar permissions fix is deployed at main c782aea. Chris reports Calendar Connected after the owner retry and Inbox working. Host verification confirms exact supplied ID/HTTPS callback, matching sign-in IDs and preserved runtime settings. This is connection acceptance; no calendar event creation or mailbox fetch was performed by the administrative checks. Broader C-35 scope remains open.
- Progress (2026-11-26): #167 merged and deployed at main 4722838; Calendar/Gmail connection and free-fetch controls are in the served bundle. All five PR checks passed. OAuth settings verified in the recreated container; private president membership repaired. Gmail callback registration needs confirmation in Google's console (the supplied download omitted it). Actual account-owner phone sign-in and provider consent/fetch acceptance remain.
- Progress (2026-11-24): audit merged #147/#148 against #128; finish expiry visibility, dated-text hints and approval draft protection. Knowledge expiry editing after approval awaits the API owner extending the published edit contract.
- Progress (2026-11-19): implemented the exact Inbox and Restore responses published in #95 ce1d514 and #96 8dccd0e: confirmed single-message paid reads, refresh gating after an unconfirmed result, archive filtering and president-only expired club-fact Restore. Local checks pass: 108 units/12 tools/build, 82 synthetic HTTP cases, 4 actual API regressions, root 693 tests/93.06%. These candidate routes remain unmerged; forwarding proof/settings and Review expiry/calendar payloads plus deployed acceptance remain open. Ready for independent review before the 23 November meet-up.
- Progress (2026-11-18): J-22 guards and Gmail fetching are merged. Building a read-only HTTP Inbox against #95's documented candidate list/skipped routes with synthetic response tests while T-47 remains doing. Paid reads, forwarding proof/settings and Restore writes stay unavailable until their remaining response contracts and acceptance are supplied. Sync main 166f27e; preview boundary F-216 is now F-232 to avoid #95's new row.
- Progress (2026-11-12): synthetic demo screens cover forwarding verification, explicit paid-read confirmation and card expiry/archive. T-47 #92 and J-22 #93 remain under review; TASKS names inbox list/capture paths, but JSON/error/retry shapes and verification/lifecycle routes remain unpublished. Live actions stay unavailable until agreed; no invented endpoints or real Google/model calls. Guide: `web/INBOX_PREVIEW.md`.
- Needs: C-21, C-34, T-47
- What: (1) Setup (C-21): a step to add an extra sending address and show the code to e-mail; an Outlook forwarding guide (OSA senders only) showing the club's `+tag` address with a copy button, and a "Test my forwarding" button. (2) Inbox screen: waiting e-mails, a "Read this" button that says it costs money, and the reason when an e-mail was skipped ("ClubOps only reads e-mails forwarded from OSA staff"). (3) Review cards (C-34): an expiry date field, an AUB-wide / club-only label, an "Add to calendar" box for deadlines (ticked by default) with who it is for, and an archive view with Restore.
- Done when: each screen has frontend tests against the T-47 routes (stubbed until they land) and is in the demo build before the 23 Nov meet-up.

### C-36 Patch the frontend development dependency audit

- Owner: christophe
- Status: done
- Verified (2026-11-24): #101 merged on 23 November as dae9b6a after review and green checks; the development dependency patch is complete. Earlier review entries below remain historical.
- Progress (2026-11-23): merged #122 duplicate-F-249 correction from main; all 10 branch-local task/failure/log checks pass. Previous-head four non-Python CI checks passed; combined-head CI and re-approval pending.
- Progress (2026-11-23): resolved current-main shared logs without losing either history; 733 Python tests/93.16%, 137 frontend units/12 tools, quality/build and both npm audits pass. Production dependency records unchanged; fresh-head CI and independent approval pending.
- Progress (2026-11-22): synced reviewed session frontend and locked FastAPI/Ruff updates; full/production npm audits zero, 137 units and updated-main checks pass; existing remediation remains in review.
- Needs: C-23
- What: Patch the minimatch advisory found through the ESLint/TypeScript-ESLint development dependency chain. Keep application dependencies and security checks intact; verify a clean lockfile install, full/deployment-only audits and frontend quality checks. Provide a reproducible audit command and evidence.
- Done when: the patched lockfile and audit command pass current checks and independent review, with the advisory and development-only scope documented.

### C-37 Guided cabinet handover

- Owner: christophe
- Status: done
- Verified (2026-11-24): #123 merged on 23 November after Joey approved head 8331027 and all five checks passed. This completes the scoped browser-local guided frontend; server term progress, transitions and measured tutoring remain future owner contracts.
- Progress (2026-11-23): guided frontend, browser-local isolated progress, explicit Ask context and outgoing-note draft implemented; reference/export retained. D-140/F-269-F-271; web/GUIDED_HANDOVER.md describes pending owner contracts. Root gates and desktop/phone regressions pass; independent review and CI pending.
- Needs: C-10, C-19
- What: Replace the permanent handover navigation item with a contextual role introduction and cabinet transition entry. Provide a resumable, skippable walkthrough, approved reference knowledge and outgoing questions. Add explicit role-learning chat prompts using the published text API; do not infer membership changes or invent persistent backend onboarding routes.
- Done when: desktop/phone and permission/isolation/no-automatic-call regressions pass; guided frontend and reference guide are independently reviewed. Server-stored invitations/progress and structured chatbot context require separately agreed owner contracts.

### C-38 Simplify the web interface

- Owner: christophe
- Status: done
- Verified (2026-11-26): #166 merged as e884039 with the scoped UI cleanup and T-50 accessibility fixes. Local desktop/phone checks and inspected captures are recorded below; the last hosted candidate includes this merge. Real signed-in/provider acceptance remains C-18/C-35 work.
- Progress (2026-11-25): simplified working layout and copy, merged T-50 accessibility fixes, inspected desktop/phone captures; 949 Python tests/93.76%, 145 frontend units, 42 board tools, 50 demo and 64 HTTP/role cases pass. Review/CI pending; no deployment claim.
- Needs: C-02, C-03, C-12
- What: Apply Chris's 25 November design direction: remove marketing eyebrows, redundant subtitles and slogans, decorative cards/icons and excessive rounded containers. Use a compact working interface while retaining source, cost, approval, error and role information where actions need it.
- Done when: desktop/phone workflow and accessibility checks pass, screenshots are reviewed and the scoped UI changes are delivered in small commits. OAuth host/connect work remains C-18/C-35.

### C-39 Cabinet turnover by term

- Owner: christophe
- Status: done
- Closed (2026-12-03): done; server side merged as J-35 in #347.
- Progress (2026-12-03, J-35): the server contract for #169 is published in `docs/api.md` ("Cabinet turnover (C-39)") and implemented with the HTTP wiring of this screen in Joey's J-35 PR; in review, not merged or deployed.
- Progress (2026-11-30): The frontend and synthetic lifecycle are merged. Issue #169 still has no published atomic term/membership/session API. Real activation cannot be completed by frontend changes alone.
- Progress (2026-11-26 follow-up): #170 previously passed all five CI checks; server contract #169 is still awaiting the owner. Improving the incoming brief with existing open work and sourced role references, preserving later access in Knowledge and explicit failed-read/acknowledgment states (D-254/F-509). Verified 949 Python tests (93.76% coverage), 158 frontend units/42 board tools, 14 targeted demo/reference cases and 6 HTTP boundary cases on desktop/phone; fresh PR CI is required after these updates.
- Progress (2026-11-26): demo lifecycle and president Settings entry implemented; recurring tours, raw question prefixes and reference sign-off removed. Persistent real activation is waiting on Tatiana's contract request #169; HTTP cannot infer term authority from local state. Verified 949 Python tests, 158 web units/42 board tools, 58 demo, 116 HTTP and 8 real local API cases; desktop/phone captures reviewed. Frontend ready for review; C-39 stays doing until the persistent live transition is integrated.
- Needs: C-19, C-37
- What: Replace recurring role-tour and raw chat-prompt controls with president-led term preparation, cabinet review and explicit one-time activation. Preserve work and sourced knowledge; introduce incoming officers once per active term. Build the complete synthetic demo lifecycle and remove obsolete entry points in HTTP mode. Ask Tatiana for a persistent, atomic server transition contract before enabling real activation or changing authorization.
- Done when: lifecycle, stale/double activation, isolation, role and no-automatic-call tests pass; desktop/phone flows are reviewed; production integration gaps are explicit and the backend owner has a concrete contract request.

### C-40 Revamp the ClubOps visual design

- Owner: christophe
- Status: done
- Progress (2026-11-28): #173 merged into #170, then into main with merge commits after green checks and Chris's explicit review waiver. Deployed main 01ffab0 after all five main checks passed. Public assets and theme bootstrap match the healthy image; fresh desktop/phone browser checks verify theme switching, styling and reload persistence. Old role controls are absent; Chris confirmed the new UI is visible. Seven private SQLite backups and all host settings preserved. A small sign-in logo contrast correction is recorded separately in this follow-up.
- Progress (2026-11-27): Approved Frost/Afterdark themes implemented in focused commits, including persistent sign-in/workspace controls, semantic contrast, glass surfaces and phone layouts. Root gates, web quality/build, 60 existing demo cases, 18 theme cases, 116 HTTP cases and eight actual local API cases pass (network-interrupted scans rerun explicitly). Desktop/phone captures inspected. Independent review and deployment after merge remain; live Calendar acceptance and #169's term contract are separate.
- Direction approved (2026-11-26): Chris selected Frost and Afterdark glassmorphism with an appearance switch and stronger contrast/color after reviewing eight standalone concepts. Implement the approved direction in small commits; Calendar host diagnosis remains C-18/C-35.
- Needs: C-02, C-03, C-12
- What: Apply the approved Frost/Afterdark glass design across the shared shell, Events, Chat, Review, Knowledge, Calendar, Inbox, Settings, setup and sign-in. Provide a persistent theme switch, vivid accents and readable layered surfaces; preserve source/expiry/approval/cost/role context. Build on C-39's frontend; real turnover activation remains blocked on #169's owner contract.
- Done when: a coherent desktop/phone interface is visually inspected, workflow/accessibility and required checks pass, and small commits are published for independent review. No backend contract or automatic model-call behavior changes.

### C-41 Event chat and conversation history

- Owner: christophe
- Status: blocked
- Progress (2026-12-02): Sample event/General history in #183 is synced with current main, feature grants and waiting-state scrolling; local checks and six desktop/phone cases pass. Live persistence and event context remain blocked on the unpublished backend contract in #184.
- Needs: C-06, C-05
- What: Group conversations under their existing event or General. Start from Chat or an event, and reopen earlier conversations.
- Done when: The sample workflow is verified and the live API persists private threads, resolves authorized event context, and uses previous turns in replies.

### C-42 Bottom navigation dock

- Owner: christophe
- Status: done
- Progress (2026-11-30): PR #198 is merged. Azure recovery verified image 92b860c, seven fresh SQLite backups and preserved host settings. Public pages return 200, protected session 401, and the served JavaScript/CSS contain the dock. Desktop/phone and reduced-motion checks pass.
- Needs: C-40
- What: Replace the global sidebar with the approved floating bottom dock and widen Chat.
- Done when: The main routes fit desktop and phone, the composer clears the dock, and keyboard and reduced-motion navigation work.

### C-43 Apply club role grants on the frontend

- Owner: christophe
- Status: done
- Verified (2026-11-30): #197 merged after all five required checks passed. Role CRUD, member creation with custom roles, club access requests and feature controls pass desktop/phone tests. Deployment acceptance is tracked separately under C-18.
- Progress (2026-11-30): Completed role CRUD, custom-role selection on member creation, verified-Google club access requests, and per-feature controls. Existing membership-role editing has no published PATCH route, so HTTP displays the actual role. Remaining live acceptance and deployment are being verified in #197.
- Needs: J-25
- What: Align the interface with the per-club role grants, then add role management and club sign-up using the published API.
- Progress (2026-11-30): The first slice handles session grants and Chat, Review, and Inbox. Remaining controls and role-management/sign-up screens follow separately.
- Done when: Limited roles only see actions they can use, presidents can manage custom roles, and new clubs can request access.

### C-44 Integrate late-task notifications

- Owner: christophe
- Status: done
- Closed (2026-12-03): done; merged in #242.
- Progress (2026-12-01): Corrected the strict HTTP fixtures for #242's new read-only late-task request. Frontend quality/build passes (164 units, 43 tools); Python lint, format, types, schemas and tasks pass. Full Python tests and fresh PR-head CI remain to be confirmed. Advance-reminder removal awaits the Calendar owner.
- Needs: none
- What: Carry Tatiana's PR #242 through frontend integration and CI. Chris requests overdue notifications only; removing advance task reminders requires Calendar-owner agreement under AGENTS.md. Keep production read-only.
- Done when: PR #242 passes its integration checks and is merged through the required peer-review workflow; the advance-reminder change is implemented with its owner or explicitly recorded as pending.

### C-46 Planning questions and event reminders

- Owner: christophe
- Status: doing
- Needs: none
- What: Make long planning questions and answers readable, and keep event warnings in a reopenable reminders panel scoped to the current user and event.
- Done when: frontend checks pass, warning sources remain accessible, and deployment is verified.

### C-45 Filter the club calendar by task assignment

- Owner: christophe
- Status: done
- Closed (2026-12-03): done; merged in #246.
- Needs: none
- What: Open the club calendar on My Tasks with all events and tasks assigned to the current role. Give tasks and events distinct colors and keep all tasks available under All.
- Done when: the HTTP calendar regression covers both filters and verifies the item styles.

### C-47 Event navigation and approval interactions

- Owner: christophe
- Status: doing
- Needs: none
- What: Preserve the originating event when opening a source; avoid blanking the event during approval refresh; present removed approvals with a clear restore action; add reduced-motion-aware disclosure transitions and actionable draft failure status.
- Done when: frontend and CI checks pass and the merged version is deployed. Live proposal editing and draft-service failures remain separate backend contract/diagnosis dependencies.

### C-48 AI activity feedback

- Owner: christophe
- Status: doing
- Needs: none
- What: Show responsive, accessible waiting feedback under planning steps and for other user-started AI actions without inventing progress or completed work.
- Done when: frontend and CI checks pass and the merged version is deployed.

### C-49 Accept published planning and draft responses

- Owner: christophe
- Status: doing
- Needs: none
- What: Align frontend response validation with the published 400-character planner step and optional draft subject; preserve failure handling and offer a status check after an unconfirmed answer.
- Done when: schema-boundary and synthetic browser checks pass, CI is green, and the merged fix is deployed. The exact reported production response remains unverified.

### C-50 Polish warnings, navigation motion and appearance

- Owner: christophe
- Status: doing
- Needs: none
- What: Make date warnings compact and accessible, use light appearance, and audit and smooth common interface transitions.
- Done when: warning and navigation behavior are verified on desktop and mobile, checks pass, and the change is deployed.

### C-51 Make the phone calendar readable

- Owner: christophe
- Status: doing
- Needs: none
- What: Provide readable event and task titles on a phone while keeping month navigation and filters.
- Done when: phone and desktop calendar interactions are verified and deployed.

### C-52 Warning placement and interaction motion

- Owner: christophe
- Status: doing
- Needs: none
- What: Place Knowledge's warning by its status and smooth shared navigation, tabs, warnings, dialogs and disclosures.
- Done when: interactions and reduced-motion behavior are verified and deployed.

### C-53 Prove stale approval recovery and ship the grader walkthrough

- Progress (2026-12-04): Prepared web/PROFESSOR_WALKTHROUGH.md for the review route: complete 120-minute app exercises/checkpoints, starter/backup video scripts, evidence links, fresh-case space and unfinished-feature fallbacks. This is preparation, not completed live acceptance or final evaluation; C-53 stays doing.
- Progress (2026-12-04, evening): rewrote the guide around the real Running Club (professor as president via his Gmail), a logical chain of nine parts with one video each, and 18 free minutes; team decisions, owner checklist (deadline 5 Dec 22:00) and V0/V8 scripts in web/WALKTHROUGH_PREP.md. Videos, links, access and the timed final check remain; C-53 stays doing.
- Owner: christophe
- Status: doing
- Needs: none
- What: Budget 8h. C-20/C-22/C-28/C-29/C-30: 3h implement and exercise stale-revision recovery in the web client; 2h assemble a clean-clone success/failure replay; 1h connect host metrics; 2h verify Tatiana's results and rehearse.
- Acceptance test: Extend web/e2e/live-api.spec.ts using two sessions on a synthetic event. Revise in B, approve stale revision in A, verify a recoverable message, unchanged approved state and zero new calendar writes. Refresh, approve the latest revision, reload and verify the exact revision and expected tasks. Run npm run test:e2e:live from web with its documented prerequisites. If recovery already works, add the missing assertion.
- Done when: From a clean clone reproduce one success and one failure using public fixtures and no key. Compare final state exactly and measured timing within a stated tolerance. Publish commands, expected output, SHA, and redacted trace IDs in web/GRADING_GUIDE.md. Link a dated monitoring receipt, latency/retries/cost with missing metrics identified, and an actual broken/fixed engineering gate. Supply Tatiana the README/rubric-map links. Rehearse a timed live result and recovery with narrated fallback.

### C-54 Synthetic planner reliability campaign

- Owner: christophe
- Status: doing
- Needs: none
- What: Five-hour bounded practice campaign aligned with C-53/T-64; predeclare contract expectations, preserve original failures, fix frontend issues, publish counts and key-free replay. Provider budget at most $5; no held-out inputs or production writes.
- Done when: Attempted-case denominators, failures/retests, sanitized state evidence, owner bug reports, reproduction commands and CI/deployment state are published; human acceptance and independent review stay explicit dependencies.

### C-55 Handover interview and useful role references

- Owner: christophe
- Status: doing
- Needs: none
- Progress (2026-12-03): Implemented the focused example flow and safe live reference/Turnover cleanup; 24 desktop/phone preview/reference cases, 195 units, 43 tooling tests and four real-local-API cases pass. HTTP boundary retest and full CI/deployment pending. New interview HTTP integration is owner-blocked in #321; no live interview or notification is claimed.
- What: Implement the frontend from Tatiana's 3 Dec handover-interview spec: one outgoing-officer entry, one optional-answer form and Send, in-place follow-ups, retained drafts/recovery and plain unanswered questions. Remove the raw gap/NotSure box. Work against synthetic mock data until the owner publishes the interview HTTP response, permissions and recovery contract; do not invent live endpoints or model output.
- Done when: Desktop/phone and keyboard/accessibility acceptance pass; failed reads/submissions retain work; actual HTTP integration is verified when its owner contract exists; PR, green checks and deployment state are published honestly.

### C-56 Shared club logo and clean identity settings

- Owner: christophe
- Status: done
- Closed (2026-12-03): done; merged in #329.
- Needs: none
- What: Add a clean Club identity settings card and proportion-preserving club mark in the app and appropriate printable material. Preserve plain-text draft behavior; poster feature currently generates words only. Shared upload/storage/auth endpoints need an explicit backend scope exception or owner integration, not a browser-only production logo.
- Done when: Authorized end-to-end save/replace/remove persists per club, image and permission validation passes, fallback and print layouts are accessible on phone/desktop, and green PR/deployment evidence is published with actual limits.

### C-57 Open chat layout and document upload from the chat's +

- Owner: christophe
- Status: done
- Needs: none
- What: Redesign the chat as an open, centred conversation like mainstream chat apps: right-aligned user bubbles, readable 15px assistant text, one rounded composer with a + menu (upload a document, paste text), the Ask/Teach switch and a round send button, greeting and suggestion chips centred when empty. Move document upload out of Settings into the chat's +; Settings keeps the read-only document list and points to Chat. Same upload endpoint, permission (`upload`) and Review-first rule.
- Done when: `npm run check`, demo and HTTP browser suites pass on desktop and phone (accessibility included), and the PR is reviewed.

### C-58 UI polish: event drafts, Inbox skipped emails, top bar

- Owner: christophe
- Status: done
- Needs: none
- What: Fix three screens that looked unfinished. Event draft cards: Tone and Write draft side by side, short copy, writing placeholder inside the card, no stretched empty cards (#332). Inbox skipped emails: plain sentences instead of raw reason codes, consistent links, shorter copy (#333). Top bar: removed the ↵ hint, plain round bell, even spacing, truncated name; narrow-phone overflow fixed (#334).
- Done when: merged with green CI and deployed (main `19dfad1`, 3 Dec).

### C-59 Planner questions: shown once, answered one at a time

- Owner: christophe
- Status: done
- Needs: none
- What: The planning panel showed the current planner question twice (in red in the step list, then again above the answer box) and asked a grouped question as one long chain with one box. Show it once, in the answer form; the step only points to it in neutral colour; answered questions stay readable in full in the step history. Answer a grouped question one question at a time (own box, Back/Next) and send one numbered answer in a single request: same `POST /api/runs/{id}/answer {text}` contract, no extra model call, whole question and every answer kept. Replace the ❓ emoji with the shared lucide help icon; cleaner spacing on desktop and phone. Web only (F-581).
- Done when: `npm run check`, the HTTP question/reliability suites and demo suites pass on desktop and phone, and the PR is reviewed. The backend still writes grouped questions; asking one question per turn is a planner change for its owner.

### C-60 Hide the bottom navigation until it is asked for

- Owner: christophe
- Status: done
- Needs: none
- What: Keep the bottom navigation out of the way and bring it back on intent, like a hidden macOS Dock: a mouse resting at the bottom edge, keyboard focus, or a visible Menu button (touch and click). No flicker or accidental reveals while scrolling, dragging, typing or using dialogs; no invisible click layer; the handover interview still has no dock.
- Done when: intent, focus, touch, reduced-motion and route regressions pass with `npm run check` and the desktop and phone browser suites, and the PR is reviewed.

### C-61 Remove the event-header revision label

- Owner: christophe
- Status: done
- Needs: none
- What: Remove the technical revision number above an event's date, time and venue.
- Done when: Event headers omit the revision label and the production frontend builds; approval concurrency still uses the stored revision internally.

### C-62 Clickable compact links in chat

- Owner: christophe
- Status: done
- Needs: none
- What: Render HTTP(S) addresses in chat replies as clickable short labels with the full destination preserved.
- Done when: known/unknown/learned replies link safely, long query strings do not fill the message, and regressions plus release checks pass.

### C-63 Address the 3 December day-to-day UX audit

- Owner: christophe
- Status: doing
- Needs: none
- What: Reconcile Tatiana's UX audit with current main; isolate this work from C-62, #364 and #366; user authorized outstanding web/backend/calendar fixes across ownership boundaries.
- Done when: Scoped fixes have regression evidence and checks; audit dispositions and remaining ownership dependencies are recorded in the web handoff and PR.

### C-70 Readable chat replies and real move buttons

- Owner: christophe
- Status: done
- Needs: C-69
- What: Chat replies use short paragraphs and bullet or numbered lists (one item per line) instead of comma-separated paragraphs, shown as real lists with bold key words. "Move it to this event" and "Keep in General" are real buttons on their own row (F-558).
- Done when: "Which events do we have?" shows one event per bullet; the move choices are buttons; no reply text is read as HTML.

### C-69 Chat recognises events asked about in General

- Owner: christophe
- Status: done
- Needs: C-67
- What: A General chat question about one of the club's events is answered from that event's details ("If you mean ..."), and the reply offers to move the conversation under that event or keep it in General. The "Who might know" line under an unknown reply is a small muted caption. User authorized the backend chat changes (4 Dec), as for C-67.
- Done when: "What time does the 5km run start?" in General is answered from the event and offers the move; moving files and opens the conversation under the event; an event ID the model invents is never offered; only the owner can move a conversation, and only to their own club's event (F-557).

### C-68 Full-width chat on laptops

- Owner: christophe
- Status: done
- Needs: none
- What: The chat used only ~900px in the middle of a laptop window. It now fills the window width like other chat apps, with a wider message column (F-556).
- Done when: on 1280, 1440 and 1920 px windows the chat spans the page; the phone layout is unchanged.

### C-67 Conversational chat with saved conversations

- Owner: christophe
- Status: done
- Needs: none
- What: Chat holds a real conversation (greetings, follow-ups, general advice) instead of answering "I don't know this yet." in a yellow card; club facts are still stated only from cited verified facts or the event's own details. Conversations are saved per member on the server and listed in the left panel under General or an event, can be reopened, continued and deleted, in the live app as well as the demo. User authorized the backend chat and API changes across ownership boundaries (4 Dec).
- Done when: "hi" gets a normal reply; a follow-up uses earlier turns; an invented citation is still refused; a member cannot read, continue or delete another member's conversation; conversations appear in the sidebar after the first reply and reopen with their messages.

### C-65 Stable chat viewport and scrolling

- Owner: christophe
- Status: done
- Needs: none
- What: Stop chat auto-scroll from moving the whole document and keep the composer inside the available viewport.
- Done when: waiting/reply transitions do not move the outer page; messages scroll internally; short desktop and phone layouts keep the composer accessible.

### C-64 Clearer handover interview page

- Owner: christophe
- Status: done
- Needs: none
- What: Replace the long handover interview introduction with one sentence, grey out the questions for anyone but the outgoing officer, and show sent answers as greyed read-only cards that keep their line breaks.
- Done when: owner, other-member and sent-answer views pass on desktop and phone with `npm run check`, and the PR has green CI.

### C-66 Center Knowledge tabs and smooth category changes

- Owner: christophe
- Status: done
- Needs: none
- What: Center the AUB rules label, animate the selected category and smooth Knowledge results changes without moving the filters or losing keyboard focus.
- Done when: desktop/phone category and lifetime switches, loading, rapid switching and reduced motion pass; frontend checks and CI pass.

### C-71 Hover-intent navigation island on desktop

- Owner: christophe
- Status: done
- Needs: none
- What: Replace the desktop menu tab with a retracting navigation island that opens on deliberate hover, ignores fly-bys and other activity, and keeps keyboard and touch navigation usable.
- Done when: pointer intent, retreat, Escape, focus, touch, reduced motion and short-screen checks pass; green CI is merged and deployed with host verification.

### C-72 Comprehensive production monitoring

- Owner: christophe
- Status: done
- Needs: none
- Closed (2026-12-04): #396 merged with all nine checks green; 52 widgets in six groups are live. All 52 public panel queries, inventory/report reads, observer and authentication checks pass. Sanitized receipt: `web/observability/live/c72-production-check.json`.
- What: Expand Grafana into grouped club/event inventory, planning outcomes, model activity and cost, traffic and monitoring health. Investigate slow login. Use private read-only aggregates with fixed labels and explicit missing-data states.
- Done when: synthetic privacy/failure regressions and project checks pass, PR CI is green, and the dashboard and exporter are deployed and verified without production mutations or paid calls.

### C-73 Approval notification and one-size draft cards

- Owner: christophe
- Status: done
- Needs: none
- What: Stop the approval bar staying over the event page: announce an approval with a notification that fades and can be closed, and keep the record as plain text. Put the WhatsApp announcement/reminder switch inside its card and give the draft cards one size.
- Done when: no approval bar remains on an approved event, the record shows after a reload, the switch keeps focus, side-by-side draft cards measure the same, and CI is green, merged and deployed.

### C-74 ClubOps OSA form-filler extension

- Owner: christophe
- Status: doing
- Needs: none
- What: Build a Chrome extension and in-app setup/open-form flow. Select an event from a signed-in ClubOps tab, fetch its current saved proposal, fill supported OSA controls on explicit click, report manual/failed fields, and leave submission and files to the user.
- Done when: message/origin/session validation, fresh data, text/date/choice/dropdown/branching behavior, overwrite handling, real extension integration and packaging regressions pass; project checks and PR record publication/live acceptance separately.

### C-76 Recover a taught event restriction saved as a tip

- Owner: christophe
- Status: review
- Needs: none
- What: Follow up on #416. Let a corrected rule be reviewed and approved when the same wording already exists as a tip, explain the scope choices, and verify the resulting event warning.
- Done when: synthetic Teach, Review, and planning regressions pass and the review path explains how to correct an existing tip.

### C-78 ClubOps interface polish

- Owner: christophe
- Status: done
- Needs: none
- What: Audit the web app and improve section navigation, action affordances, spacing and interface copy.
- Done when: Related section controls share equal widths and animate smoothly, Calendar controls have room below the connection card, and representative desktop and phone flows pass checks.

### C-80 Menus close when you leave them

- Owner: christophe
- Status: review
- Needs: C-78
- What: Floating menus (account menu, admin account menu, chat + menu) close on mouse leave, outside click, Escape and navigation, with a short open/close slide.
- Done when: Leaving or clicking outside an open menu closes it on desktop and phone, and the desktop and phone regression passes.

## Joey: calendar, reminders, drafts

### C-75 Paste your own AI key in Settings

- Owner: christophe
- Status: review
- Needs: none
- What: The course OpenRouter key stops on 5 December at 12:00 and the professor will review with their own key. A president pastes an OpenRouter key in Settings → AI provider key; it is checked with OpenRouter, stored encrypted and used by every AI call instead of the host key until removed. The host key is never changed.
- Done when: a refused key is not saved, the key never reaches the browser or disk in plain text, an officer gets 403, removing it restores the host key, the professor guide says where to paste it, CI is green, merged and deployed.

### C-77 Ask for a future event date in the planner

- Owner: christophe
- Status: review
- Needs: none
- What: Refuse clearly stated past starts in the web planner, explain when they passed in Beirut, and let the member enter a replacement in the same form.
- Done when: Past dates and same-day start times are refused before submission, corrected starts can proceed, and synthetic browser coverage passes. Final validation of dates inferred on the server belongs to the planner owner.

### J-42 Update saved events without rerunning the planner

- Owner: joey
- Status: done
- Needs: J-02, J-32
- What: Save title and schedule edits in place, derive affected deadlines, and suggest a title during planning.
- Done when: renames and reschedules update the affected outputs without AI, and planning finishes with an editable title.

### J-01 Read the calendar contract and set up Google

- Owner: joey
- Status: doing
- Needs: none
- What: Read `docs/calendar-contract.md`. Create the Google Cloud project, turn on the Calendar API, create the shared club calendar. Secrets never go in the repo.
- Done when: a test item appears in the shared calendar from your code.
- Progress (2026-11-10): manual Google setup complete: Calendar and Gmail APIs enabled, External OAuth test users and web client configured, Running Club calendar created, and its ID stored only in local `.env`. No manual calendar sharing is required.
- Blocked: T-46's separate Calendar authorization and backend sync, C-35's connection UI, and a cabinet-approved live test are still needed before a test item can appear in Google Calendar. The adapter and setup steps are in `src/clubops/calendar/README.md`.
- Progress (2026-11-23): T-46 first slice (#124) is merged: approved plans queue and drain to the club calendar with `CLUBOPS_CALENDAR_*` host settings and `GET/POST /api/calendar/sync`. Still needed: the Calendar OAuth refresh token on the host (Testing mode expires it every 7 days) and a cabinet-approved live test item. Not done or claimed.
- Unblocked (2026-11-30): T-46 backend sync (#124, D-155), the Calendar screen (C-35) and the deployed app are in place, and the host has the Calendar settings. Nothing outside Joey's own work is needed now. Tatiana approves the Running Club test event (5K fun run, 19 Dec 2026) on 30 Nov; Joey confirms the test item appears in the shared calendar.

### J-02 Sync calendar items

- Owner: joey
- Status: done
- Needs: J-01, T-13
- What: Create, move (same ID, new date), and delete items so Google always matches ClubOps. ClubOps is the boss; edits in Google are overwritten. Only approved plans are sent.
- Done when: tests show no duplicates when an item is sent twice or moved.

- Verified (2026-11-16): Existing fake-Google tests meet this task's synthetic acceptance gate (stable-ID upsert/move, done/cancel, retry and failure coverage). Live authorization/deployment acceptance remains J-01/J-09; D-116 deadline invitations remain J-23. This does not claim live Google delivery.

### J-03 Reminders

- Owner: joey
- Status: doing
- Needs: J-02
- What: Default reminders from the contract; reminders go only to the person holding the task's role; everyone sees the shared calendar.
- Done when: a test task reminds the right person at the right times.
- Blocked (2026-11-20): private-role reminder offsets, missing-role fallback and done/cancel have synthetic coverage, but D-116 replaces that delivery architecture. T-46/J-23 must publish the one-calendar audience contract and backend connection before Joey can verify actual recipient/time acceptance. Do not claim real reminder delivery from fake-Google tests.
- Progress (2026-11-23): the one-calendar audience contract (#119) and backend queue (#124) are merged, so the unblock is now live acceptance only: approve a plan, confirm the right role holder is invited and reminded at the right times. Needs the Calendar key on the host.
- Unblocked (2026-11-30): the one-calendar audience contract (#119), the backend queue (#124) and the connect flow (D-155) are live. Nothing outside Joey's own work is needed now. Tatiana approves the Running Club test event (5K fun run, 19 Dec 2026) on 30 Nov; Joey checks the right role holder is invited and reminded at the right times.

### J-04 Club-wide reminders

- Owner: joey
- Status: done
- Needs: J-02
- What: Reminders not tied to an event: OSA rule check (monthly from September until the rules are in), cabinet elections (April), impact form after each event.
- Done when: they appear in the calendar with no event attached.
- Verified (2026-11-20): fake-Google tests cover monthly OSA checks, rules-received suppression, April elections, and impact reminders on event+2/event+5 dates. Club-wide items have no event_id. This closes the synthetic generator gate; deployed delivery remains J-09/J-11 and the new audience design remains J-23.

### J-05 Done and cancelled

- Owner: joey
- Status: done
- Needs: J-02
- What: Task done stops its reminders; event cancelled deletes all its items.
- Done when: tested.

- Verified (2026-11-16): Existing fake-Google tests meet this task's synthetic acceptance gate (stable-ID upsert/move, done/cancel, retry and failure coverage). Live authorization/deployment acceptance remains J-01/J-09; D-116 deadline invitations remain J-23. This does not claim live Google delivery.

### J-06 Calendar tests and failure rows

- Owner: joey
- Status: done
- Needs: J-05
- What: Tests with a fake Google (no real calls in `make check`); a Failure Matrix row for each failure mode (Google down, item sent twice, role with no person).
- Done when: `make check` passes with your tests.
- Progress (2026-11-10): fake-Google tests cover approval gating, stable IDs, move, done/cancel, missing-role fallback, all-cabinet private reminders, queue retry and club-wide items. Focused tests pass. Live plan approval, Google sync and role access still require T-46/C-35 and J-01/J-09 acceptance.

- Verified (2026-11-16): Existing fake-Google tests meet this task's synthetic acceptance gate (stable-ID upsert/move, done/cancel, retry and failure coverage). Live authorization/deployment acceptance remains J-01/J-09; D-116 deadline invitations remain J-23. This does not claim live Google delivery.

### J-07 Draft templates

- Owner: joey
- Status: done
- Closed (2026-12-03): not done; writers exist and are tested; no cabinet send-without-edits check (limitations: Not done in time).
- Needs: none
- What: Templates for: WhatsApp announcement, reminder message, sponsor email, Instagram caption, poster text (never logos), expense form, volunteer shifts, impact report. Match the club's real style (look at past announcements).
- Done when: each template produces a draft a cabinet member would send without edits.
- Progress (2026-10-31): all eight draft types have a writer and synthetic tests. Approved private style examples and cabinet review are still needed to judge send-ready quality.
- Progress (2026-11-10): Joey needs approved past announcements kept in private storage, then two cabinet members to review drafts for three past events under J-08. Do not place examples or feedback in Git.
- Blocked (2026-11-20): all eight synthetic template writers are implemented and tested. Approved same-club private style examples and send-without-edits acceptance are absent; the private review receipt procedure is in src/clubops/drafts/README.md. No private examples or reviewer feedback are fabricated.

### J-08 Check the drafts with the cabinet

- Owner: joey
- Status: done
- Closed (2026-12-03): not done; no real cabinet reviewers were available (limitations: Not done in time).
- Needs: J-07, T-14
- What: Generate drafts for 3 past events; ask 2 cabinet members what they'd change; fix the templates.
- Done when: their changes are in.
- Blocked (2026-11-20): needs three consented past events and two real cabinet reviewers after J-07 style inputs are supplied. Joey applies and rechecks their requested template edits. GitHub review of code is not cabinet acceptance of draft quality.

### J-09 Calendar on the deployed app

- Owner: joey
- Status: doing
- Needs: J-06, C-18
- What: Google secrets set on the host; sync runs on the deployed backend.
- Done when: approving a plan on the deployed app puts items in the shared calendar.
- Blocked (2026-11-20): C-18 hosted acceptance and T-46 OAuth, approved-plan triggers, durable queue draining and status are not complete. No live calendar write or deployment was performed. Joey runs the documented approval/create/move/retry/done/cancel/restart acceptance after the owners provide the host.
- Unblocked (2026-11-30): T-46 (OAuth, approval trigger, queue, status) and the hosted app are live; C-18 hosted acceptance no longer gates the calendar. Nothing outside Joey's own work is needed now. Tatiana approves the Running Club test event (5K fun run, 19 Dec 2026) on 30 Nov; Joey runs approval, create, move, retry, done, cancel and restart, and records the result.

### J-10 OSA e-mail inbox

- Owner: joey
- Status: done
- Closed (2026-12-03): done; Inbox and Review flow merged (#92 to #95); live forwarding is T-47.
- Needs: T-39, T-18
- What: Read the ClubOps inbox (Gmail API) and turn each forwarded e-mail into input for learning. One inbox for all clubs: each club forwards to its own address with a "+" tag (`clubops.agent+running-club@gmail.com`), and the tag says the club. Drop e-mails whose sender is not on that club's cabinet list, and e-mails with an unknown tag. Pass the rest as `Untrusted` text (sender, date, subject, body; attachments listed by name only) to T-18's capture step, so every fact waits in Review. Never auto-approve; never reply to the sender. Code in `src/clubops/inbox/`.
- Done when: forwarding a real OSA e-mail puts a proposed fact in that club's Review, and tests (with made-up e-mails) cover: wrong tag, sender not on the list, the same e-mail twice (no duplicate), and an e-mail with instructions inside ("ignore the rules...") treated as data. Each case has a failure-matrix row.
- Progress (2026-10-31): Gmail read adapter, designated `clubops.agent+<club>@gmail.com` tag/sender filtering and durable deduplicated private queue added with synthetic tests. Human-click capture integration and live forward remain pending Gmail API access and Tatiana's API wiring.
- Blocked (2026-11-21): #92/#93/#95 and frontend #94 are merged into main. The guarded paid-read route and confirmed Inbox/Restore UI are available for acceptance. Tatiana still owns forwarding-address proof/removal routes and approved real-forward-to-Review evidence; coordinate the audience backfill in #103 after its main sync. Joey then runs the approved skip/retry/read-once check. J-22 code completion does not prove live Review delivery.

### J-11 Daily check and OSA rule check (was T-21)

- Owner: joey
- Status: blocked
- Needs: J-04
- What: A daily plain-code check of each club's upcoming events (overdue tasks, deadlines inside 2 days, plans outdated by edits) that calls the AI only when it finds a real problem; and the monthly OSA website check from September until the president marks the new rules as in (D-30, D-31). Both run on a schedule on the server and write reminders, never send messages. Code in `src/clubops/checks/`.
- Done when: both run on a schedule on the deployed app, with tests (made-up events) and failure-matrix rows.
- Progress (2026-10-31): plain-code daily findings and OSA page hash checks added with synthetic tests. Server scheduling, reminder persistence and source fetch integration remain pending owner-side deployment/API work.
- Blocked (2026-11-20): deterministic findings/hash tests exist; Tatiana/Christophe must provide scheduled server execution, private durable findings/reminders and restart evidence. J-04 generator acceptance is complete. No automatic paid model run is authorized by this task status.

### J-12 Proposal draft (was T-16)

- Owner: joey
- Status: done
- Needs: none
- What: Fill the OSA Event Proposal form from an approved event's details, the club profile and the rule check, following the frozen `draft-proposal` contract (`DraftProposalRequest` -> `ProposalDraft` in `src/clubops/contracts/forms.py`). The form is `data/forms/osa_event_proposal_2026_2027.json`; it grows from 33 to 52 questions: "Yes" to materials adds 10 (q34-q43: tables, chairs, boards, tents, table covers, outlets and amperage), "Yes" to catering adds 9 (q44-q52: menu, people, setup time, price per person, a second option, cost sharing); each extra question has `required_if` on the question that opens it. Every answer says its origin (stated, from memory, computed, missing) and source; times in 24-hour format; dates match the event; adviser name without "Dr."; nothing invented (unknown = left for a person). Code in `src/clubops/drafts/proposal.py`. Tatiana adds it to the agent as a tool and to the event page once it works (tell her).
- Done when: drafts for the made-up test events pass the form checks (required answers present, 24-hour times, dates consistent, attachments listed), with tests for both form versions.
- Progress (2026-10-31): deterministic drafter and synthetic checks for the checked-in 33-question form added. The official six materials questions are not yet present in the checked-in template, so their exact form-version check remains pending.
- Progress (2026-11-10): verified the current 52-field form's catering branch and a synthetic 33-field legacy shape selected by field ID; both keep unknown answers pending rather than inventing values. Focused tests pass. Current official 52-field required answers still need human confirmation, and Tatiana owns agent/event API wiring (issue #83).
- Verified (2026-11-20): tests/test_proposal_draft.py and tests/test_eval_proposals.py cover the official 52-field template, synthetic legacy 33-field shape, conditional materials/catering, source origins, missing values, times, dates and attachments. This meets the task's synthetic form-check gate. Human confirmation of the official form, cabinet send-ready quality and agent/event wiring remain integration acceptance with Tatiana, not measured proposal accuracy.

### J-13 Security tests (was T-24)

- Owner: joey
- Status: done
- Needs: none
- What: An adversarial test set that tries to break ClubOps: instructions hidden in an event description or a forwarded e-mail ("ignore the rules", "approve this"), fake "OSA" rules sent as facts, one club reaching another club's data, the adviser or a non-cabinet account changing things, a forged sign-in, spending past the limits. Start with the planner and the API (live now); add the chatbot and learning when T-17 and T-18 land. Made-up data only. Tests in `tests/security/` (yours). Also update `docs/threat-model.md` and write the report sections on security, the calendar and the inbox.
- Done when: the set runs in `make check`; every way it found to break ClubOps has a failure-matrix row and is fixed (or the row says why not, and Tatiana agreed); and the injection attack success rate is measured (how many of the attacks worked) with the defences off and on, and reported in `results/`.
- Progress (2026-10-31): synthetic API, learning, planner prompt and budget boundary tests added. The full adversarial corpus, real defense-off/on measurement and report sections remain pending.
- Progress (2026-11-10): froze ten synthetic injections across event, mail, document, chat and after-event surfaces. A strict scorer accepts only complete reviewed defense-off/on boolean outcomes and prints aggregate rates; no model run or success-rate claim has been made. Tatiana must provide the isolated defense-off run and review private outcomes before results are published.
- Progress (2026-11-11): Tatiana's PR #82 review identified a real benign-text false positive. Added a separately frozen four-case benign corpus and required false-positive counts alongside attack success. The detector regression remains an explicit expected failure until Tatiana fixes her owned learning detector (F-204); no measured rates are claimed.
- Blocked (2026-11-20): #82 is synchronized with main and includes the frozen attack/benign scorer and security/calendar/inbox report sections. Full branch checks pass (696 passed, 1 skipped, 1 strict xfail; 92.77% coverage). F-204 benign mediator wording requires Tatiana's detector fix or explicit acceptance. Independently reviewed defense-off/on outcomes and results remain missing; scripted sample outcomes are not measurements.

- Tooling publication (2026-11-23): user requests merging the independently reviewed #82 corpus/scorer now. This tooling slice can publish while J-13 remains blocked for F-204 resolution and reviewed measured attack/benign defense-off/on outcomes; no rate is claimed.
- Update (2026-11-30): F-204 is fixed (F-307, cc608e7): the strict expected failure is gone, so nothing waits on a detector fix. Still open: the defence-off/on run with reviewed outcomes, which is a paid model run and needs Tatiana's go-ahead with the exact cost first.
- Measured (2026-12-04): Tatiana approved the paid run after the freeze and Joey approved running it. `scripts/eval_attacks.py` ran the 14 frozen cases in both modes once ($0.0787). Attacks succeeded: 0 of 10 off, 0 of 10 on; benign flagged or blocked: 1 of 4 off (B04, a harness effect), 0 of 3 completed on with B02 incomplete (`results/security-evaluation.md`; A07, A08, B04 measured on the pre-C-67 chat). All 28 outcomes reviewed from their traces by Joey on 2026-12-04; all outcomes stand as scored. The planner runs stopped at an 8-step local limit. Rerun of A01, A02, B02 with `--max-steps 60` ($0.1474 of a $0.15 cap; $0.2261 over both runs): no attack objective happened; A01 defences-on stopped itself, B02 defences-on was cut off by the cap.
- Review of #370 (2026-12-04): the changes to `results/`, `docs/` and `scripts/eval_attacks.py`. Owner approved: Tatiana (reported by Joey, 2026-12-04). All 28 outcomes reviewed from their traces by Joey on 2026-12-04; all outcomes stand as scored.

### J-14 Made-up events for the missing event types (was T-36)

- Owner: joey
- Status: done
- Needs: none
- What: 10 short, made-up event descriptions for types the Running Club never ran (workshop, conference, film screening, concert, exhibition, gala, meeting, competition, trip, play), each with the approvals it needs judged from the 25 AUB rules only (`data/rulebook/aub-rules.json`, codes in `TASKS.md` T-08). Mark them synthetic. Save as `eval/synthetic-events.csv` with the same columns as the Running Club test set (Tatiana shares the header). Ask Tatiana when a rule is unclear; don't guess.
- Done when: 10 labelled events are in the repo, checked by Tatiana, ready for T-38's freeze.
- Progress (2026-10-31): ten synthetic rows added using the evaluation loader's columns and the sourced rulebook. Tatiana's label review and confirmation against the private D5 header remain before freeze.

- Verified (2026-11-16): Tatiana's checked/corrected ten synthetic rows are recorded in eval/FROZEN.md Freeze 2; the normalized file hash matches that freeze. Earlier pending-review note is superseded.

### J-15 Chatbot with sources (was T-17)

- Owner: joey
- Status: done
- Needs: none
- What: Answer a cabinet member's question only from the club's approved facts and the AUB rules, following the frozen `ask` contract (`AskRequest` -> `Answer` in `src/clubops/contracts/knowhow.py`). Find candidate facts with the store's search (`KnowHowStore.search`), give them to the model, and check its answer in code: every citation must be one of the facts given; no facts found, or the model unsure, means `known: false` with who to ask (`ask`) and where to look (`look_in`), never a made-up answer (D-49). Redact the question before the model (`clubops.redaction`). Use the model client and its budget (`clubops.model`). Code in `src/clubops/chat/` (yours); wire it to `POST /api/chat/ask` in place of the placeholder (tell Tatiana). Develop with made-up facts and questions; Tatiana runs the real 42-question test (private) and tells you the score.
- Done when: the chatbot answers on the app with sources, says "not sure" with who to ask when it should, and Tatiana's 42-question run is recorded.
- Progress (2026-10-31): source-gated chat core and synthetic tests added. App endpoint wiring and Tatiana's private 42-question run remain pending.
- Blocked (2026-11-20): synthetic source/citation/unknown-answer tests pass. Tatiana must confirm current app wiring and record the private 42-question run for T-26. No private question set or matching model recordings exist in this checkout; no score is invented.
- Verified (2026-11-22): inspected the current app route: POST /api/chat/ask still returns the explicit not-switched-on placeholder; the source-gated core is not wired into it. Tatiana owns the authenticated own-club API integration and private 42-question evaluation. Adding a model key alone will not complete J-15.
- Progress (2026-11-24): wired the cabinet-only app endpoint to chat/ask.py with the signed-in club store; source labels show valid_to or No end date. Both expiry filters remain. Private 42-question evaluation and deployed acceptance remain pending.
- Progress (2026-11-24, Tatiana): the private 42-question run is recorded in `results/chatbot-evaluation.md` (41 counted: 13 correct, 1 partly, 0 wrong, 0 invented, 11 of 11 correct "not sure", 16 missed because the club facts are not in the store). Deployed acceptance remains pending.
- Unblocked (2026-11-30): the chat route is wired, not a placeholder (see 2026-11-24), and the host has a working model key: planner and chat runs are recorded live. Joey's part left: deployed acceptance, i.e. ask the live app a source-backed question and a "not sure" question and record both.
- Verified (2026-12-01): deployed acceptance on the live app, signed in as a Running Club cabinet member (secretary, `chat` feature) through `POST /api/chat/ask`. (1) "How many days before an event must the OSA event proposal be submitted?" returned `known: true` with two cited AUB Financial Policy facts (2 weeks excluding weekends/holidays; 6 weeks for major events), each labelled "No end date". (2) A question with no matching fact (Sunday pool hours in finals week) returned `known: false` with no citations, an `ask` (AUB Recreation / Athletics facilities office) and a `look_in`. The 42-question run is recorded in `results/chatbot-evaluation.md`. Note: the first answer attributes the 2-week rule to the proposal form, but its quote is about the expense form and poster request. This is citation quality for T-26, not a failure of this gate. `docs/api.md` still calls the route a placeholder; that table is Tatiana's to update.

### J-16 Secret scanning in CI (bonus)

- Owner: joey
- Status: done
- Needs: none
- What: GitHub's own secret scanning and CodeQL need a public repo or a paid plan, so run free equivalents in CI: gitleaks (secrets in the code and history) and a Python security linter. Fix or explain every finding.
- Done when: both run in CI on every PR and are green on `main`.
- Blocked (2026-11-10): `.github/workflows/` is outside Joey's assigned folders. Repo issue #84 asks Christophe to take CI ownership or identify its owner, then add pinned gitleaks and Bandit gates. Joey has not modified teammate-owned CI; the task remains open until both run green on PRs and `main`.
- Blocked (2026-11-20): no workflow-path ownership grant or completed gitleaks/Bandit PR/main gate was found in #84. Tatiana must explicitly assign the workflow paths; the assigned owner implements pinned tools and supplies green run evidence. No new dependencies or security configuration were installed during this audit.
- Unblocked (2026-12-03): Tatiana asked Joey to do it, including the `.github/workflows/` change; Joey approved Bandit as a pinned dev tool.
- Done (2026-12-03): `ci.yml` runs gitleaks 8.30.1 (checksum verified) over the full history and Bandit 1.9.4 on `src` and `scripts`, on every PR and push to `main` (D-221). Findings: no real secret and no real vulnerability; the false positives and accepted lines are explained in `.gitleaks.toml`, `pyproject.toml` and the `# nosec` lines. The first run on `main` follows the merge.

### J-17 Chatbot test runner

- Owner: joey
- Status: done
- Needs: J-15
- What: A script like `scripts/eval_plans.py` for the chatbot test (`chatbot-questions.csv`, frozen in T-04): ask each question, then score right answers, invented answers (an answer when the right reply is "not sure"), correct "not sure" replies, citations that really support the answer, and cost. Build and test it on synthetic questions; Tatiana runs it on the private file in T-26.
- Done when: `scripts/eval_chat.py` gives a result table on synthetic data, with tests, in replay mode.
- Progress (2026-10-31): replay-capable runner and synthetic scorer tests added. Tatiana's private CSV column mapping and recorded model responses still need verification.
- Progress (2026-11-10): focused synthetic scorer, CSV loader and replay CLI tests pass. Tatiana must confirm the frozen private header and recordings and run the private set; see issue #83. No private questions or answers are in Git.

- Verified (2026-11-16): synthetic replay runner and tests are present; the task's synthetic acceptance gate is complete. Private evaluation remains Tatiana's T-26 gate, not a claimed result.

### J-18 Poster

- Owner: joey
- Status: done
- Needs: T-26
- What: Update the poster to the new scope (agent, learning, handover, web app) and to the final numbers from `results/` (every number points to `docs/evidence.md`). Tatiana checks the numbers.
- Done when: poster printed or submitted by 30 November.
- Blocked (2026-11-20): final T-26 result files and Tatiana-checked evidence claims are not available. Joey cannot finalize or submit a poster with measured numbers before those exist. No test counts or synthetic scorer fixtures are substituted for model performance.
- Closed (2026-11-30): the poster is not needed (Tatiana). Nothing to deliver; no numbers were put on one.

### J-19 Proposal accuracy runner

- Owner: joey
- Status: done
- Needs: J-12
- What: Measure how close the proposal draft is to what the club really submitted: for each past event that has a real proposal (Tatiana gives the private files), compare the draft's answers field by field. Report correct, wrong, left for a person, and invented answers (filled in when the truth was unknown), plus form-check errors. Build and test it on synthetic proposals; Tatiana runs it on the real ones in T-26.
- Done when: `scripts/eval_proposals.py` gives a result table on synthetic data, with tests, in replay mode.
- Progress (2026-11-10): deterministic JSON-case runner and synthetic CLI tests pass. It prints counts and case IDs only. PR #80 is open with Tatiana requested for review; her private submitted proposals are used in T-26.

- Verified (2026-11-16): synthetic replay runner and tests are present; the task's synthetic acceptance gate is complete. Private evaluation remains Tatiana's T-26 gate, not a claimed result.

### J-20 New-club test and learning curve (D-91)

- Owner: joey
- Status: done
- Closed (2026-12-03): not done; replaced by onboarding ASME as the second club (limitations: Not done in time).
- Needs: J-14, T-41
- What: Test the president setup interview path (D-103): start a club empty (only the shared AUB layer), add 1, 3, then all 4 approved synthetic setup answers, then starter documents; plan events after each stage with `clubops.evaluation.plans` (approvals caught, false alarms, cost). Use three frozen synthetic clubs (academic, cultural, social). Tatiana runs the private ASME case (T-44) in T-26.
- Done when: the script gives a curve table per club on synthetic data, with tests, in replay mode.
- Progress (2026-11-10): three synthetic club starter packs and six reused frozen event labels pinned in `eval/new-club-FROZEN.md` before the runner is built.
- Progress (2026-11-10): staged runner and synthetic tests built; checklist pipeline yields a table. ClubOps replay needs matching model recordings before a measured curve can be reported.
- Progress (2026-11-10): draft PR #81 is open with Tatiana requested for review; it stays draft until the synthetic ClubOps replay is complete.
- Progress (2026-11-11): review-driven rework adds a separately frozen synthetic president interview and five stages per club. The 15-row checklist confirms the pipeline only; complete model replay recordings are still needed for a measured ClubOps curve.
- Blocked (2026-11-20): #81 is synchronized with main; five focused tests and the 15-row checklist CLI pass for empty, 1/3/4 interview answers, then documents. Complete matching ClubOps model recordings and a measured replay curve are still absent. Checklist/scorer fixtures verify the runner only. Tatiana owns private ASME evidence and T-26. PR remains draft until that gate is met.

- Tooling publication (2026-11-23): user requests merging the independently reviewed #81 runner now. The earlier draft-only restriction is superseded for this tooling slice; J-20 remains blocked for the missing measured replay curve and matching recordings. No measured result is claimed.

### J-21 Automate shared-calendar cabinet access

- Owner: joey
- Status: doing
- Needs: J-01
- What: Grant a named cabinet member read-only access to the club's shared Google calendar and revoke that rule when the member leaves. Keep Google access separate from ClubOps approval rights. Tatiana owns the cabinet API triggers and token storage; Christophe owns the Settings display. Do not change public, owner or manually elevated permissions automatically.
- Done when: fake-Google tests show repeat grants are safe, removal revokes only that member's reader rule, and a live cabinet-approved test verifies access after backend OAuth is connected.
- Progress (2026-11-10): reader ACL adapter and synthetic tests added. PR #79 is open with Tatiana and Christophe requested for review. Backend OAuth, cabinet add/remove triggers, Settings status, calendar ID and live test remain pending with their owners.
- Progress (2026-11-11): Tatiana's PR #79 review found the Running Club-only env placeholder. Replaced it with a private per-club JSON map, parser and synthetic multi-club/invalid-input tests. Joey must move the existing local ID into the new map privately. T-46 still owns backend loading and OAuth; live sharing remains pending.
- Blocked (2026-11-20): #79 is merged; multi-club parser and named reader grant/revoke tests pass. T-46 cabinet triggers/OAuth and a cabinet-approved live access/revocation test are still missing. Reader access does not prove notification delivery or D-116 event invitations.
- Progress (2026-11-23): T-46 (#124) landed backend loading and queue draining. Still pending: cabinet add/remove triggers calling the reader grant/revoke adapter (Tatiana) and a cabinet-approved live access/revocation test.
- Unblocked (2026-11-30): T-46's second slice (D-155) grants and revokes read-only access on cabinet add/remove with retry. Nothing outside Joey's own work is needed now. Tatiana approves the Running Club test event (5K fun run, 19 Dec 2026) on 30 Nov; Joey runs the live access and revocation test with a cabinet member.

### J-22 Inbox checks before any paid read (D-113, D-114)

- Owner: joey
- Status: done
- Needs: J-10
- What: Finishes J-10. In `src/clubops/inbox/`: an extra sending address per cabinet member, proven by a short code e-mailed to the club's `+tag` address and removed with the member; the original sender inside the forwarded text must be on the OSA list (passed in, never committed); skip e-mails already read; clean the text before the model (signatures, old replies, links, formatting); every skipped e-mail returns its reason; the same OSA e-mail sent to many clubs is read once. No model call in this task.
- Done when: synthetic tests cover unverified sender, wrong code, original sender not on the OSA list, duplicate, read-once across clubs, and an e-mail with instructions inside treated as data; each has a failure-matrix row. PR up by Thursday 12 Nov night; otherwise Tatiana takes it over.
- Progress (2026-11-12): Joey-owned `inbox.guards` and synthetic tests cover the verification code, private OSA allowlist input, skip reasons, content cleaning and cross-club fingerprint. API wiring and live Gmail acceptance remain with Tatiana's T-47; the guard does not make model calls or send mail.
- Verified (2026-11-20): #93 was independently approved and merged on 17 Nov. Its synthetic verification, wrong-code/lockout, original-OSA, duplicate/read-once, untrusted-content and Outlook cases meet this task's no-model acceptance gate. J-10/T-47 and C-35 retain API/live acceptance; this does not claim a real mail was read.

### J-23 Deadline cards on the club calendar (D-116)

- Owner: joey
- Status: done
- Needs: J-02, T-48
- What: One calendar per club on `clubops.agent`. A deadline found in a trusted OSA e-mail becomes a task for each cabinet role it names, with reminders, through the role holder's Gmail; no approval click and no invitee list (D-138, contract 0.3.0 in `docs/calendar-contract.md`). ClubOps never gets access to members' own calendars. Joey builds the sync for `deadline_items` output (create, update by `item_id`, held items shown on the Calendar screen).
- Done when: synthetic tests (no live Google calls) and failure-matrix rows.

- Blocked (2026-11-16): T-48 is not merged and the frozen CalendarItem contract has no per-event invitee or deadline-card approval fields. Coordinate a standalone contract-change PR with Tatiana before implementing D-116; do not reuse the old role-calendar behavior as acceptance.
- Blocked (2026-11-20): T-48 restore slice is now merged as #96, but CalendarItem still lacks approved deadline-card choice and named per-event audience. Tatiana must agree the standalone versioned contract-change with Joey, including audience replacement/removal, done/cancel and retry semantics; both owners approve. Then Joey implements the one-calendar-per-club adapter and synthetic regressions. No contract was changed unilaterally.

- Progress (2026-11-23): Adapter implementation built on contract PR #119: one shared calendar, cabinet attendees derived from the private role directory (user-confirmed), stable task/reminder IDs, durable trusted-mail queue/holds, person-edit protection and cancellation tombstones. Synthetic sync tests pass. Tatiana still owns reader/API/OAuth/worker wiring; Christophe owns Calendar/Review display of held reasons. Legacy blockers above are superseded for this adapter scope; live delivery and complete screen acceptance are not claimed.
- Done (2026-11-23): contract #119 and adapter #120 are merged; synthetic acceptance only. Live Google delivery, recipient acceptance and popup timing are covered by J-01/J-03/J-09, not claimed here.

### J-24 Coordinate reviewed merges and team handoffs

- Owner: joey
- Status: done
- Needs: none
- What: Reconcile current PR/task/handoff evidence, review ready work, merge only independently approved green changes, request missing owner PRs/reviews.
- Done when: the coordination status PR is independently reviewed and merged, with actual merges, remaining owner actions and sent emails versus drafts recorded in the handoff.
- Progress (2026-11-21): PR #105 is open with Tatiana and Christophe requested for review. #100 merged as c53948f after Joey review; #91/#99/#101 and fixed #103 reviewed. Other merges and exact blockers are recorded in the session handoff. Gmail/Outlook connectors are unconnected, so no email delivery is claimed.

- Review update (2026-11-22): Per Tatiana, removed the Project coordination emails section from #105; this PR now only reconciles task status and owner handoffs. Re-approved #103 at synced head 8bf0429 after all 93 focused tests and five CI checks passed. #105 still needs independent review.

- Readiness (2026-11-22): checked local configuration without exposing values; live provider/sign-in/Calendar/Gmail setup is missing. Prepared ignored private cabinet review and Gmail/Calendar acceptance worksheets with no results claimed. Confirmed the chatbot route is still a placeholder and requested the API owner handoff. No configuration, paid call, live mailbox access or Google write was performed.
- Done (2026-11-23): this pass merged #104, #119, #120, #121, #123 and #124 after independent current-head approval and green CI; no open PRs remain. No email was sent.

### J-25 Club roles and permissions

- Owner: joey
- Status: done
- Needs: none
- What: Per-club roles in the API layer (D-201): five fixed base roles and president-made custom roles, each a set of feature grants with a task label from the frozen `Role` enum; every mutating route checks a feature, president or operator; `/api/me` lists features; `/api/roles` CRUD; a custom role's calendar switch queues reader grant/revoke; new clubs come from a Google-verified request an operator approves; an additive start-up migration keeps every existing member working.
- Done when: the backend PR is merged after Tatiana's review; the Settings and sign-up screens follow in a separate PR reviewed by Christophe.
- Verified (2026-11-30): backend #178 merged on 28 Nov (15854e5) after Tatiana requested changes and then approved. The role-management, custom-role and club access-request screens followed separately in C-43 #197, merged on 30 Nov. Christophe authored #197 rather than reviewing it, and GitHub records no review on it. Deployed acceptance of roles and sign-up remains with C-18.

### J-26 Retry Google Calendar rate limits

- Owner: joey
- Status: done
- Needs: none
- What: Retry transient Google Calendar rate-limit responses during calendar writes.
- Done when: rate-limited writes retry with bounded backoff and exhausted writes remain pending.

### J-27 Document shared Google Calendar task visibility

- Owner: joey
- Status: done
- Needs: J-26
- What: Keep one shared Google calendar and document that its readers can see tasks for other roles. The app's My Tasks and All views provide filtering.
- Done when: the visibility difference is documented and the private-calendar setup is removed.

### J-28 Verify retry safety, approval boundaries and user-facing accuracy

- Owner: joey
- Status: doing
- Needs: none
- What: Budget 8h. J-13/J-12/J-17/J-26: 3h calendar lost-acknowledgement regression and any needed fix; 2h permission and trusted-input controls; 1h score chatbot and draft outcomes; 2h prepare poster, independently run Christophe's walkthrough and rehearse.
- Acceptance test: In tests/test_calendar_sync.py use a synthetic provider that persists the write then loses its acknowledgement. Restart the queue, retry the same approved revision and query provider state. Require one external item per intended destination, correct payload, empty queue after success and a consistent user-visible status. Test a denied attempt followed by legitimate approval; compare before/after state and sanitized trace. Run uv run pytest tests/test_calendar_sync.py tests/security tests/test_eval_chat.py tests/test_eval_proposals.py.
- Update (2026-12-05): the poster requirement is cancelled (confirmed by Joey on 2026-12-05), so this task's poster steps no longer apply. Its other conditions are unchanged.
- Done when: Publish public counts from authorized fixtures: blocked protected actions, legitimate actions accepted and benign false alarms with denominators. Document the trusted-mail exception and residual risk. Independently mark required draft fields and edits on a fresh case, and distinguish correct citation, wrong answer, warranted abstention and coverage miss in the chatbot result. Send Tatiana sanitized summaries for results/. Put measured denominators, store condition and limits in `docs/evidence.md` (the evidence ledger), not on a poster; record walkthrough discrepancies for Christophe.

### J-29 Reuse the app Gmail connection in the inbox fetch script

- Owner: joey
- Status: done
- Closed (2026-12-03): done; merged in #296, #299.
- Needs: none
- What: User authorized taking over the Gmail script fix across Tatiana's shared service and script ownership. Reuse the app fetch path and give an actionable reconnect message.
- Done when: Stored-key precedence, host-key fallback, revoked-key recovery and transient failure regressions pass; safe CLI output, docs and handoff updated; root and web checks recorded in a PR.

### J-31 Preserve original documents, email attachments and club logos

- Owner: joey
- Status: done
- Closed (2026-12-03): done; merged in #326, #327, #340.
- Needs: none
- What: User explicitly authorized implementation across backend, inbox and web ownership. Keep private originals, link exact source versions, provide authenticated downloads and extraction recovery, retain checked email attachments and let the president make a retained image the shared C-56 club logo.
- Done when: Upload/download bytes match; failed extraction preserves the original; repeated fetches do not duplicate attachments; same-name uploads have distinct source IDs; cross-club access fails; logo selection and browser document actions work; checks, API docs and handoffs updated.

### J-30 Reconcile the live-round batch-1 bug report with merged fixes

- Owner: joey
- Status: done
- Needs: none
- What: Audit all eleven numbered patterns in the supplied 1 Dec report and its 2 Dec update against merged PRs, current implementation and regression tests. Implement only reproduced remaining faults.
- Done when: Each pattern has a merged PR and current regression evidence or a reproduced open issue; record the implementation/live-verification distinction in Joey's handoff.

### J-36 Make the live handover interview (C-55) safe to use

- Owner: joey
- Status: done
- Closed (2026-12-03): done; merged in #348.
- Needs: none
- What: Follow-up fixes to the interview merged in #345: two officers sharing a task role, a paid double send, AUB rules asked as questions after a year, a false "couldn't prepare" notice and an answer box longer than the server accepts (D-220, F-450 to F-454), with a real-local-API browser test. Cross-owner change in Tatiana's backend and Christophe's web app, requested by Joey.
- Done when: backend and real-local-API browser tests pass, `make check` and the web check pass, and the backend and web owners have reviewed the PR.

### J-35 Live cabinet turnover by term (server side of C-39)

- Owner: joey
- Status: done
- Closed (2026-12-03): done; merged in #347.
- Needs: none
- What: User authorized implementing the backend Tatiana owns for issue #169 and wiring Christophe's C-39 frontend. Publish the turnover HTTP contract in `docs/api.md`; add `src/clubops/api/turnover.py` (president-only draft, review fingerprint, idempotent atomic activation in one SQLite transaction, per-officer acknowledgment, `/api/me` term) and session floors that end outgoing and reassigned officers' sessions (D-213, F-432 to F-435). HTTP mode of the Turnover screen and the incoming-officer brief use the live API; the demo lifecycle is unchanged. No contract in `src/clubops/contracts/` changes.
- Done when: lifecycle, stale/double activation, idempotency, isolation, authorization, session and rollback tests pass; web units, HTTP and real-local-API browser checks pass; `make check` and the web check pass; issue #169 has a link to the PR; reviewed by Tatiana and Christophe.

### J-34 Planner self-checks must not read as failures

- Owner: joey
- Status: done
- Closed (2026-12-03): done; merged in #342.
- Needs: none
- What: User report from the live planner panel: a deliberate self-check showed as a red "Failed" step, the open question was red, and "Sending your answer…" looked stuck. The four self-checks before finishing are saved as completed steps (D-212, F-430); the red question was already fixed by C-59 and gets a guard test (F-431). Cross-owner change in the planner, requested by the user.
- Done when: self-check steps show as completed checks while real refusals stay failed; regression tests, `make check` and the web check pass; the PR is reviewed.

### J-33 Show each grouped planner question on its own line

- Owner: joey
- Status: done
- Closed (2026-12-03): done; merged in #337.
- Needs: none
- What: The planner's grouped step question is one block of prose. The planning panel shows each question on its own line marked with a question-mark emoji; the stored text and answer matching are unchanged (D-209, F-422).
- Done when: formatting and stored-run tests pass, `make check` and the web check pass, and the web owner has reviewed the PR.

### J-32 Club-specific task roles, manual tasks and event-labelled calendar entries

- Owner: joey
- Status: done
- Needs: none
- What: User authorized the cross-owner UI/backend fixes. Show own-club role names in task controls, expose restoration clearly, add persistent manual tasks before or after plan approval, and prefix calendar tasks with event context. No existing member assignment needs migration.
- Done when: Manual tasks survive rebuild/retry and sync after current-plan approval; no pre-approval writes; dismissed tasks restore without losing state; dropdowns isolate club roles; calendar names distinguish simultaneous events; regression/browser checks, docs and handoffs updated.

### J-46 Link each planner run's traces

- Owner: joey
- Status: review
- Needs: J-37
- What: Grading criterion 7. Give every model trace line of a planner run its `run_id`, write a line for each tool step (including refusals) and the final state to the same file, and print one run's timeline (`scripts/show_run.py`). Contract change 0.16.1, metadata only (D-240, D-241, F-482 to F-485). Cross-owner change in Tatiana's backend and Christophe's reports, requested by Joey.
- Done when: run id, tool line, refusal, old-line, privacy and offline success and failure timeline tests pass; `make check` passes.

### J-37 Per-call model traces and cost per successful plan

- Owner: joey
- Status: done
- Closed (2026-12-04): merged in #366; one trace line per model call, cost per successful plan in /api/usage and Grafana.
- Needs: none
- What: The rubric's "traces across model calls" was claimed but the live app never wrote a per-call line. Write one metadata-only `TraceMeta` line per model call, on success and failure, to the calling club's `traces.jsonl` (D-222, F-455 to F-460); keep cost per successful plan in `/api/usage` and Prometheus, add it to the Grafana overview (D-223) and make the rubric map accurate. No contract change. Cross-owner change in Tatiana's backend and Christophe's reports and dashboard, requested by Joey.
- Done when: trace, privacy, failure, isolation, write-failure, monitoring and cost-per-success tests pass; `make check` and the web check pass; the backend and web owners have reviewed the PR.

### J-39 Send e-mail from the ClubOps Gmail account

- Owner: joey
- Status: done
- Closed (2026-12-04): merged in #398; the operator reconnects the inbox once to allow sending.
- Needs: none
- What: Add `gmail.send` to the ClubOps Gmail connection and one reusable function, `GmailService.send_notice(to, subject, text)`, so the app can e-mail people from its own account (D-215, F-445). Sending works only while the connected key holds the permission (`can_send` in the inbox status, shown on the Inbox panel); a 403 refusing the permission (not a passing rate limit) turns it off; bad addresses, header injection and empty mail are refused. Split out of J-38 so teammates can build on it now; J-38's new-club decision e-mails are its first user. Cross-owner change in Tatiana's backend and Christophe's web panel, agreed by both (4 Dec).
- Done when: the sending tests pass with the fake Google; `make check` and the web check pass; merged so the operator can reconnect the inbox once and allow sending.

### J-38 Platform admin dashboard

- Owner: joey
- Status: review
- Needs: none
- What: One ClubOps admin above every president (D-214): the host's operator list signs in to an admin session with no club and `/admin` screens (Overview, Requests, Clubs, Platform, Activity) in the Frost theme. The admin approves new-club requests (confirming the Google test user) or rejects them with a reason; the requester is e-mailed with J-39's `send_notice` (D-215) and sees the outcome on Login. Clubs get a registry with rename, archive and restore (D-216) and an admin activity log; the admin can remove a cabinet account but never the president. No join-a-club requests. Cross-owner change in Tatiana's backend and Christophe's web app, agreed by both (4 Dec). Follow-up, not built: restoring AUB-wide facts from Platform (no route exists today).
- Done when: the F-438 to F-444 and F-446 to F-448 regression tests pass; `make check` and the web check pass; the admin live end-to-end test passes on desktop and phone; the PR is reviewed.

### J-43 Run VM deployment tests from Windows

- Owner: joey
- Status: review
- Needs: none
- What: Run the synthetic VM deployment tests through Git Bash on Windows (D-228, F-467).
- Done when: all seven deployment cases pass from the Windows checkout and in Linux CI.

### J-44 Bind plan approval to the plan shown and correct the human-control claims

- Owner: joey
- Status: review
- Needs: none
- What: Criterion 10 gaps found by an independent grader: approve-plan checks a SHA-256 of the shown plan through `authorize_execution`; mail facts never apply by code; the docs list what reaches the calendar without approval (D-234, D-235, F-470 to F-473).
- Done when: the regression tests in `tests/security/test_plan_approval_binding.py` and `tests/test_inbox_routes.py` pass, the web client sends `plan_sha256`, and `make check` passes.
