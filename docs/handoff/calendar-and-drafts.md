# Handoff log — Calendar, reminders, draft templates

Owner: Joey Saade. Tasks in `TASKS.md`; protocol in `AGENTS.md`. See `docs/handoff/TEMPLATE.md` for the entry format. Append new entries at the bottom.

No entries yet.

## 2026-10-23 — Joey, with Codex (feat/joey-calendar-drafts)

**Did:** Built approved-plan calendar items, a Google Calendar HTTP adapter, stable one-way sync, role-specific reminder events, completion/cancellation handling, and club-wide reminder builders. Added a WhatsApp writer that drafts an announcement and reminder using only approved examples from the current club and verified event facts. Added fake-Google and synthetic model tests, failure rows F-76 to F-79, decisions D-61 and D-62, and setup notes.

**State:** Root lint, formatting, strict types, 242 tests, schema drift and task validation pass locally. The branch is based on Christophe's web branch because PR #9 is not merged yet. No live Google call or real club message was used. J-01 is blocked on OAuth setup, calendar IDs and a cabinet-approved test; J-07 still needs the non-WhatsApp templates and cabinet feedback.

**Next:** Connect the backend approval and role directory in T-22 to `event_items` and `CalendarSync`, with a persisted retry queue and sync status; then perform a live test when Joey provides calendar IDs and OAuth credentials privately.

**Open questions / blockers:** Google reminder subscriptions need a private role calendar for each role and must be maintained when role holders change. The impact-form example in `docs/calendar-contract.md` combines a due date two days after the event with `after_days` 2 and 5; the implementation schedules notifications at two and five days after the event and should be reconciled with Tatiana before changing the shared contract. Approved historical WhatsApp examples will be provided later and must remain outside git.

## 2026-10-23 — Joey, publication update (PR #15)

**Did:** Pushed commit `8f072c6` and opened draft [PR #15](https://github.com/Nohra2005/ClubOps/pull/15) against Christophe's web branch, which is still pending as PR #9.

**State:** Branch published; local checks passed. PR #15 is draft so the stacked dependency and live setup gaps remain visible.

**Next:** Get the shared calendar and private role calendar IDs, OAuth client and private approved message examples; then run a cabinet-approved live calendar test and draft review.

**Open questions / blockers:** J-01 remains blocked on live Google setup. T-22 must connect approval and retry persistence. Non-WhatsApp J-07 templates are still to do.

## 2026-10-31 — J-06 calendar queue connection cleanup

**Did:** Explicitly closed SQLite connections after queue setup, enqueue, reads, retry errors, and successful drains. Focused calendar tests pass with warnings treated as errors.

**State:** Fake-Google coverage remains green. J-06 still needs the full failure suite and owner-side deployed integration before completion.

## 2026-10-23 — Joey, retry-queue follow-up (PR #15)

**Did:** Added a SQLite queue for approved calendar items. A Google outage leaves the latest version pending across a restart; a later drain retries it and clears it after successful sync.

**State:** Fake-Google tests cover the outage, restart and replacement with a moved date. Backend scheduling and UI sync status still need T-22.

**Next:** Have T-22 call queue enqueue only after revision-bound plan approval, then drain on the server schedule.

**Open questions / blockers:** Live Google setup and private message examples are pending Joey's account data.

## 2026-10-31 — J-14 synthetic event set

**Did:** Added ten synthetic event types in `eval/synthetic-events.csv`, with approval labels based on the checked-in AUB rulebook. Used the columns consumed by the existing D5 evaluation loader.

**State:** J-14 is ready for Tatiana's label review. The private Running Club CSV header is unavailable in this checkout, so exact header parity needs her confirmation before T-38 freezes the set. No real club information was added.

**Next:** Confirm the labels and header with Tatiana; then freeze the dataset in T-38. Continue Joey's J-12 proposal drafter in a separate task PR.

**Open questions / blockers:** The road-trip safety label and the interpretation of a film screening without filming should be explicitly checked by Tatiana. The current schema drift check reports an out-of-date `docs/capabilities.md` unrelated to this CSV change.

**PR update:** Draft PR #33 is open for J-14. The trip case now explicitly involves challenging hiking so the safety label has a stated trigger. Tatiana's header and label review remain the acceptance gate.

## 2026-10-31 — J-12 proposal draft, first implementation

**Did:** Added a deterministic proposal drafter for the versioned form contract. It maps confirmed event, club and requester values, uses 24-hour times, records origins, and leaves unknown answers and files for a person. Synthetic tests cover the current form and an extra conditional field.

**State:** Focused tests, Ruff and mypy pass. The task remains doing: the official materials extension is absent from the checked-in form template, and Tatiana still needs to wire the capability into the agent and page.

**Next:** Check the official materials questions with the form owner, then test the complete 39-question template and add agent integration through Tatiana's API PR.

**Open questions / blockers:** Do not invent wording or choices for the missing official form questions. Repository-wide schema drift remains in `docs/capabilities.md` and needs its owner to resolve it.

## 2026-10-31 — J-12 official conditional form follow-up

**Did:** Merged the official form update from main (q34–q52) and replaced the provisional conditional-field test with tests against that form. The drafter includes all fields, leaves unsupported materials and catering details visibly unknown, and keeps confirmed dates and 24-hour times.

**State:** The form wording is now available. Agent and event-page integration remain Tatiana-owned. Repository-wide schema drift in `docs/capabilities.md` remains with its owner.

**Next:** Tatiana wires the draft tool through the agent and event API, then checks the rendered draft and its pending fields with the form owner.

## 2026-10-31 — J-15 cited chatbot core

**Did:** Added a chat service that searches approved current facts in the requester's club, redacts the question, calls the model with a one-step budget, checks citations against retrieved fact IDs, and returns an explicit unknown answer when evidence is unavailable or invalid. Synthetic tests cover a known answer, cross-club isolation, invalid citations and redaction.

**State:** Core is ready for Tatiana to wire to `/api/chat/ask`. The task remains doing until app integration and the private 42-question evaluation are recorded. No real questions or club data entered the repository.

**Next:** Coordinate API wiring with Tatiana, run the private set, and adjust only based on documented failure cases.

**Open questions / blockers:** The GitHub connector could not create PRs for this repository (404); branches can be pushed but reviews still need the connected GitHub access restored.

**PR update:** Draft PR #35 is open through the authenticated GitHub API. Added tests for stale facts, model uncertainty and the one-step budget; 394 tests pass. Tatiana's API wiring and private evaluation remain.

## 2026-10-31 — J-17 chatbot evaluation runner

**Did:** Added a scorer and CLI that read a redacted question CSV, use approved knowledge and the rulebook, call the cited chatbot through the model client in replay mode, and report correctness, invented answers, correct unknowns, unsupported citations and estimated cost. Synthetic tests include a CLI replay run without credentials.

**State:** The synthetic test passes. This branch is stacked on J-15 because the runner calls its chat service. Private frozen CSV header and recordings need Tatiana's verification before J-17 can be marked done.

**Next:** Align the private column mapping and evaluate the frozen set after J-15 is integrated.

**Open questions / blockers:** The private CSV and model recordings are intentionally unavailable in this checkout; no private question text should enter git.

## 2026-10-31 — J-07 remaining draft types

**Did:** Added model-backed templates for sponsor email, Instagram caption, poster text, expense form, volunteer shifts and impact report. The existing WhatsApp announcement and reminder remain in place. Synthetic tests cover every new type, club-specific approved examples, redaction, unsent state, wrong event and unsupplied citations.

**State:** Local tests pass. J-07 remains doing until approved private club examples and J-08 cabinet feedback establish that the drafts are usable without edits.

**Next:** Review drafts for three past events with two cabinet members, then revise templates from their feedback.

**Open questions / blockers:** Real style examples must remain in private data and not be added to tests, prompts committed to git, or traces.

## 2026-10-31 — J-10 Gmail intake core

**Did:** Added a Gmail read adapter and private SQLite queue for forwarded mail. It accepts exactly one known club tag and a sender on that club's cabinet list, deduplicates by Gmail message ID, and wraps mail content as `Untrusted`. Attachments are represented by name only. Synthetic tests cover routing, outsiders, duplicates, pagination and embedded instructions. Recorded D-77 and F-118 to F-121.

**State:** Polling performs no AI call and does not auto-approve. J-10 remains doing until Tatiana's human-click Review integration and a cabinet-approved live forward after T-39 access.

**Next:** Wire pending requests to a cabinet action that calls `Learner.learn`, then mark the queue entry processed after Review cards are saved.

**Open questions / blockers:** T-39 account access and owner-side API integration are pending. The task text's automatic mail-to-Review wording conflicts with the project-wide AI-on-click rule; D-77 records the safe interaction.

## 2026-10-31 — J-10 forwarding address correction

**Did:** Matched the routing parser and synthetic fixtures to the designated `clubops.agent+<club>@gmail.com` address. Closed private SQLite connections after use.

**State:** Synthetic intake is ready for owner-side Review wiring; delegate access alone has not yet supplied a live Gmail API token or acceptance forward.

## 2026-10-31 — J-11 daily check core

**Did:** Added plain-code findings for overdue tasks, deadlines within two days and plans outdated by edits. Added an official-page hash comparison that treats the first successful fetch as a baseline and later changes as human-review findings. Synthetic tests cover these cases and done/cancelled work. F-122 and F-123 record the failure modes.

**State:** The task remains doing. The server scheduler, official OSA fetch, hash persistence and Calendar/Review reminder writes are owner-side integration work. No scheduled AI call was added because the project only allows AI after a person's click.

**Next:** Coordinate deployment scheduling and API persistence with Christophe and Tatiana; verify the resulting reminders on the deployed app.

**Open questions / blockers:** A failed source fetch must surface a warning rather than an unchanged-page claim; add this in the scheduler integration.

## 2026-10-31 — J-13 adversarial boundary suite

**Did:** Added synthetic security tests for forged sign-in, adviser approval, cross-club access, injected email and event text, unverified fake rules, and step/cost limits. Updated the threat model to distinguish these regression checks from a measured attack success rate.

**State:** The new tests pass. J-13 remains doing because the broader frozen attack corpus, defense-off/on model run, result table and report sections are not complete.

**Next:** Expand the corpus after J-15 chat and J-10 inbox integration, then run and record both configurations with Tatiana.

**Open questions / blockers:** Results belong in Tatiana's `results/` area; coordinate the measured run and evidence before poster claims.

## 2026-11-10 — J-13 frozen attack corpus (test/j13-adversarial-corpus)

**Did:** Froze ten synthetic injections across five untrusted surfaces and added a scorer that accepts only complete, reviewed defense-off/on boolean outcomes. Added detector and scorer regressions, D-118 and F-203, and updated the threat model.

**State:** The corpus and static checks are ready. No model comparison or attack success rate has been recorded. This remains doing until Tatiana runs the isolated model configurations and reviews private outcomes.

**Next:** Tatiana should run each frozen case with defenses on and off, judge whether the stated unauthorized objective happened, keep traces private, and place aggregate evidence in results/.

**Open questions / blockers:** Tatiana owns the model configuration and results/ area. Do not infer model success from plain-code injection flags.

## 2026-11-11 - J-13 review follow-up (PR #82)

**Did:** Merged current main, moved shared IDs to D-118/F-203, added a frozen benign corpus, and required false-positive counts beside attack outcomes. F-204 records the current ordinary-text false positive. Strict UTF-8 reading is verified.

**State:** The scorer and corpus tests pass; the benign detector test is an explicit expected failure. No model attack success or false-positive rate has been measured. Tatiana owns the learning detector change and private defense-off/on run.

**Next:** Tatiana fixes the detector so benign role descriptions are not rejected, then Joey removes the expected-failure marker and reruns the corpus and full checks.

**Open questions / blockers:** Do not edit Tatiana-owned learning code in this PR. Keep the private outcome file and traces outside Git.

## 2026-11-10 — J-20 dataset freeze

**Did:** Prepared three synthetic clubs (academic, cultural and social), each with four dated starter documents. Reused six existing frozen synthetic event labels and pinned the new starter set before writing or running the evaluator.

**State:** J-20 is doing; `eval/new-club-FROZEN.md` records the committed-file hashes. No real club data or new AUB policy labels entered the set.

**Next:** Build the 0/1/3/all-document planning curve runner in replay mode and test its score table on synthetic predictions.

**Open questions / blockers:** The real ASME starter-pack run stays with Tatiana in T-44/T-26.

## 2026-11-10 — J-20 staged runner

**Did:** Built `scripts/eval_new_club.py` to reuse frozen synthetic labels, isolate each club's starter facts, and score planning at 0, 1, 3 and 4 documents through the shared evaluation scorer. Added synthetic tests for stages, isolation, freeze drift and missing replays. Recorded D-109 and F-197 after checking other open branches' numbers.

**State:** The deterministic checklist pipeline produces a 12-row table. The ClubOps path is replay-only and refuses a result if model recordings are missing. Full tests pass (604 passed, 1 skipped; 92.68% coverage), as do Ruff and mypy. The existing `docs/capabilities.md` drift still blocks schema check. J-20 remains doing until complete synthetic replay produces a measured curve.

**Next:** Prepare complete synthetic replay recordings with Tatiana's model setup, then run and review the ClubOps curve before marking J-20 done.

**Open questions / blockers:** No actual ClubOps learning improvement is claimed from the checklist pipeline. The ASME run remains Tatiana's T-44/T-26 work.

## 2026-11-10 — J-20 draft review

**Did:** Opened draft PR #81 from `eval/j20-new-club-curve` and requested Tatiana's review of the frozen dataset, isolation and replay gate. Flagged the D-107 collision between PR #79 and Christophe's C-28 branch in a PR #79 comment to both owners.

**State:** J-20 is in review; the draft PR remains pending synthetic model recordings. Its checklist output is explicitly a pipeline check. No private data or model-quality result was published.

**Next:** Resolve review comments and prepare complete replay recordings before presenting a measured new-club curve.

**Open questions / blockers:** The existing `docs/capabilities.md` schema drift still blocks the full check gate.

## 2026-11-11 - J-20 interview-first review update

**Did:** Responded to Tatiana's PR #81 review by freezing three synthetic president interviews before changing the runner. The five stages per club now add approved interview facts before starter documents. Added a freeze-drift test, stage/isolation tests, D-121 and F-206.

**State:** The 15-row checklist run validates the pipeline only. ClubOps replay still requires complete synthetic model recordings; the PR remains draft and J-20 remains in review. No private club material or model-quality claim is in Git.

**Next:** Tatiana: review the interview-first assumption and help prepare approved synthetic replay recordings. Joey: run the measured ClubOps curve, update evidence, then request final independent review.

## 2026-11-10 — J-12 form-version regression (test/j12-form-versions)

**Did:** Added synthetic checks for the historical 33-field shape selected by field ID from the current form, plus the current 52-field catering branch. The legacy draft validates with its known values; the current conditional fields remain explicitly pending when the event lacks facts.

**State:** Focused proposal tests pass. J-12 remains doing because official required fields need human confirmation and Tatiana owns agent/event API wiring in issue #83. No contract or form source was changed.

**Next:** Tatiana should wire the existing drafter through the published draft contract; Joey should verify a cabinet-reviewed complete proposal and adjust only sourced fields.

**Open questions / blockers:** The synthetic 33-field shape is a compatibility test, not a newly sourced historical OSA form. Keep real submitted proposals private.

## 2026-11-10 — J-19 proposal accuracy runner

**Did:** Added a deterministic runner that builds drafts from versioned proposal requests, checks them against the form and verified per-field truth, and outputs only category counts and safe case IDs. Synthetic tests cover category boundaries, incomplete truth rejection and a CLI replay. Recorded D-108 and F-199.

**State:** J-19's synthetic acceptance check is met on pushed branch `eval/j19-proposal-accuracy`; PR and teammate review remain. Full pytest passes (602 passed, 1 skipped; 92.72% coverage), as do Ruff and mypy. The pre-existing `docs/capabilities.md` schema drift still prevents the full check gate. The private submitted proposals remain with Tatiana for T-26. No private form answer was committed or printed by the runner.

**Next:** Tatiana maps each private proposal to a versioned request and complete truth map, then runs `uv run python scripts/eval_proposals.py --cases <private-json> --out <private-result>` during T-26.

**Open questions / blockers:** Real historical proposals may need field-by-field transcription before scoring; this is evaluation data work, not a reason to invent missing truth.

## 2026-11-10 — J-19 review request

**Did:** Opened PR #80 from `eval/j19-proposal-accuracy` into `main` and requested Tatiana's review. The PR body records the private-data boundary and T-26 handoff.

**State:** J-19 is in review. CI and teammate approval remain before merge.

**Next:** Address review findings and keep the runner's output free of proposal answer text.

**Open questions / blockers:** The shared `docs/capabilities.md` schema drift still blocks the local full check gate and needs its owner to resolve.

## 2026-11-10 — J-21 shared-calendar cabinet access

**Did:** Added a Google Calendar ACL adapter that grants named cabinet members reader access and revokes only their reader rule. It is safe to repeat and preserves manually elevated roles. Added synthetic tests, D-110 and F-198. The user confirmed the ClubOps account, Cloud APIs, OAuth sign-in client and Running Club shared calendar exist, but supplied no calendar ID or tokens.

**State:** Branch `feat/j21-calendar-sharing` was committed and pushed. Adapter tests and full pytest suite pass (602 passed, 1 skipped); Ruff and mypy pass. The repository's existing `docs/capabilities.md` schema drift prevents the `make check` equivalent from passing, and `make` is not installed on this machine. No live Google operation was made. The connected GitHub PR creation endpoint returned 404; open the PR from the pushed branch.

**Next:** Tatiana adds server-side Calendar OAuth with `calendar.events` and `calendar.acls`, private token refresh and retryable cabinet add/remove triggers. Christophe connects Settings to real connection and sharing status. Then run a cabinet-approved live test and mark J-21 done.

**Open questions / blockers:** Calendar ID must be supplied privately. Google does not guarantee that ACL sharing automatically adds the calendar to each member's sidebar. Current role-specific reminder calendars remain a separate integration decision; the shared-calendar reader adapter does not implement them.

## 2026-11-10 — Google integration owner handoff

**Did:** Recorded T-46 for Tatiana's Calendar OAuth, sync and cabinet sharing triggers; T-47 for her Gmail OAuth and human-click Review path; and C-35 for Christophe's Settings and inbox UI. Updated J-01's blocker to reflect the Google setup the user completed. These task descriptions are the team handoff; no private credential or calendar ID was added to the repo.

**State:** Joey still needs the Running Club calendar ID stored privately, owner-side OAuth routes, a cabinet-approved live Calendar and mail test, approved style examples, and J-08 cabinet feedback. The Google ACL adapter is ready for T-46 integration, but J-21 is not complete until the live test.

**Next:** Continue J-19's synthetic proposal accuracy runner while the Google owner tasks proceed.

**Open questions / blockers:** The existing calendar contract uses private role calendars for reminders; the user has deferred creating those. Tatiana and Joey must agree on any contract change before claiming role-specific Google reminders work.

## 2026-11-10 — J-21 review request

**Did:** Opened PR #79 from `feat/j21-calendar-sharing` into `main` and requested Tatiana and Christophe as reviewers. The PR body points to T-46, T-47 and C-35 as owner-specific follow-up work.

**State:** J-21 is in review. The adapter has synthetic coverage; the live Google test needs Tatiana's OAuth integration and the private Running Club calendar ID.

**Next:** Address review comments, then run the cabinet-approved local test once the owner-side API is connected.

**Open questions / blockers:** CI still has the shared schema drift on `docs/capabilities.md`; no real Calendar access rule has been changed.

## 2026-11-10 — J-01 manual Google setup confirmed

**Did:** Recorded the user's completed Google setup in J-01 and added a placeholder for `CLUBOPS_GOOGLE_RUNNING_CLUB_CALENDAR_ID` to `.env.example`. The real value remains only in the user's ignored local `.env`.

**State:** J-01 remains blocked at its live-test acceptance gate. T-46, T-47 and C-35 still need owner-side authorization and UI flows; no live Calendar or Gmail permission was granted by this documentation change.

**Next:** Work on J-20 with synthetic clubs and replay mode while owner integrations proceed.

**Open questions / blockers:** The user does not require manual Calendar sharing. The private role-calendar reminder architecture remains an explicit contract decision for Tatiana and Joey before live reminders are claimed.

## 2026-11-11 - J-21 per-club Calendar configuration (PR #79)

**Did:** Merged current main and answered Tatiana's review with a private JSON map keyed by club slug. Added a parser and synthetic tests for two clubs, malformed/duplicate entries and generic errors; changed `.env.example` to a blank map setting. Recorded D-120 and F-205.

**State:** Joey's existing local Running Club ID remains private but must be moved from the old single-club variable into `CLUBOPS_GOOGLE_CALENDAR_IDS_JSON` on his machine. T-46 still must load the map and implement OAuth, sync and cabinet triggers; C-35 still owns UI status. No live access test has run.

**Next:** Tatiana reviews the map format and wires it in T-46; Christophe reviews Settings expectations. After both land, Joey performs a cabinet-approved multi-club isolation and reader-access test.

**Open questions / blockers:** PR #90 proposes a one-calendar-per-club reminder decision. Coordinate any change to the calendar contract with Tatiana before changing Joey's role-reminder behavior.

## 2026-11-10 — J-16 and Joey integration audit (docs/j16-owner-handoffs)

**Did:** Audited J-02–J-06, J-12 and J-17 against synthetic acceptance tests. The focused calendar, proposal and chat tests pass. Recorded the current 52-field proposal template and corrected the stale 33-field progress note. Published repo issues #83 (Tatiana) and #84 (Christophe) with concrete Google, Gmail, API, evaluation, scheduling, deployment and CI handoffs. J-16 is blocked on CI workflow ownership because `.github/workflows/` is outside Joey's assigned folders.

**State:** No teammate-owned code or private content changed. The fake-Google/calendar queue, proposal drafter and chat runner are testable; live Google/Gmail, private evaluations, complete proposal acceptance and the deployed scheduler are still open. J-20 draft PR #81 has no legitimate model recordings yet. PRs #79/#80 need independent review.

**Next:** Christophe should identify the CI owner in #84 and implement pinned gitleaks/Bandit gates; Tatiana should specify integration fields and private evaluation inputs in #83. Joey then runs the live calendar/mail acceptance and cabinet draft review after those prerequisites land.

**Open questions / blockers:** The existing Windows schema check reports `docs/capabilities.md` drift, while GitHub CI is green. Keep all calendar IDs, tokens, club examples and feedback out of Git.

## 2026-11-12 - J-22 pre-read inbox guards

**Did:** Added a private SQLite verification/read ledger and synthetic pre-paid-read guards in Joey's inbox folder. A member's extra sender address needs a salted six-digit code mailed to the club plus-address within ten minutes; five wrong attempts lock it, and removal revokes it. A forward needs a matching club tag, authorized forwarder and operator-supplied OSA original sender. Cleaned text remains untrusted. Global original-message fingerprints skip a read already completed for another club. Added D-123 and F-209 to F-213 with regression tests.

**State:** Synthetic guard tests pass; no Google call, model call, real address or club content is in this PR. J-22 is in review. The existing Gmail fetch/queue path remains separate, and T-47 API integration/live acceptance has not happened.

**Next:** Tatiana should call the guard from the human-click capture route, derive authorized senders from the cabinet plus verified entries, pass the private OSA list, claim the fingerprint before the paid call, save Review proposals, then mark it read. Release the claim on failure to keep the mail retryable and show the skip reason through C-35. Please resolve PR #92's explicit-role allowlist review first. Christophe should use T-47's published response/error shapes for the C-35 screens.

**Open questions / blockers:** A live forward and cross-club read-once check need T-47 and cabinet approval. The claim expires after ten minutes so a crashed read can be retried; T-47 must handle that retry and avoid claiming before a person clicks. Do not commit the OSA sender list or codes.

## 2026-11-16 - Joey: J-22 Outlook review and task acceptance audit

**Did:** Pulled the current branch, fetched and merged main 54d38c1, preserving both failure-matrix histories. Addressed Tatiana's PR #93 blocker: recognize Outlook underscore forwards, accept and discard Sent/To/Cc, retain Gmail/Date handling. A synthetic Outlook test checks clean content, non-OSA rejection and cross-club duplicate rejection. Marked J-17/J-19 done against their explicit synthetic runner gates; private T-26 scores are still pending.

**State:** J-22 remains review pending current-head independent approval and CI. #79/#80/#85/#86 are already merged; this session does not claim those merges. No private mailbox data or paid calls were used.

**Next:** Tatiana re-reviews #93 and wires guards into T-47 (#95), including claim/release and skip reasons; Christophe uses those shapes in C-35 (#94).

**Open questions / blockers:** J-23 requires a coordinated CalendarItem contract extension for deadline approval and per-event invitees; T-48 (#96) alone does not provide that contract. J-13/#82 needs actual defense-off/on outcomes; J-20/#81 needs real model replay recordings. J-16 still needs CI-owner work in #84; calendar/Gmail acceptance, cabinet draft feedback and poster numbers remain external gates.

## 2026-11-16 - Joey: verified acceptance and team review handback

**Did:** Reviewed all 12 open PRs' metadata, discussions, review states and CI; inspected the relevant inbox/restore/calendar changes. Reviewed and merged #88 with a merge commit (7109e06). Approved #92's explicit-role fix, requested changes on #95 (paid reads bypass J-22) and #96 (shared-fact Restore bypass). Sent concrete handoffs in #83/#84. Synced #81 and #82 separately with main, preserving both logs; they remain draft pending legitimate measured outcomes.

**State:** #93 code passes the full 686-test suite (one skipped), 92.79% coverage, Ruff/format, mypy, schemas and task checks. GNU Make is absent; its equivalent commands ran. J-02/J-05/J-06 meet their fake-Google test gates, J-14 has Tatiana-reviewed frozen labels, and J-17/J-19 have synthetic replay runners. These status corrections do not imply live calendar, private model evaluation or send-ready cabinet acceptance. J-03/J-04 remain doing for reminder acceptance and the D-116 integration decision.

**Next:** Tatiana and Christophe re-review #93, integrate its guard before exposing #95 paid capture, and publish the separate deadline/audience contract for J-23. PR #92 still needs its shared main conflict resolved by its owner before merge.

**Open questions / blockers:** Calendar/Gmail live acceptance and deployed sync require T-46/T-47/C-35; J-07/J-08 need approved private style examples and two cabinet reviewers on three events; J-11 needs server scheduling/persistence; J-12 needs official-form/app acceptance; J-13 needs detector fix and measured on/off outcomes; J-15 needs private chatbot evaluation; J-16 needs CI-path ownership and gates; J-18 awaits T-26 results and Tatiana's number check; J-20 needs matching legitimate replay recordings; J-21 needs cabinet access integration/live acceptance; J-23 needs the coordinated contract. Fresh README-only setup requested by C-29/#99 is still unverified. No invented evidence, private data or paid model calls were used.

## 2026-11-16 - Joey: final PR handoff update

**Did:** Resolved #92's main conflicts in shared design/failure logs only, preserving both sides; pushed e5038a9 to Tatiana's existing branch and independently re-approved the exact-role fix. Sixteen focused Gmail/intake/task tests and lint/format/types/schema/task checks pass. This supersedes the earlier request that its owner resolve the conflict. Updated #81's description to the actual 15-row interview-first pipeline and posted current-head review handoffs on #81/#82/#93 and issues #83/#84.

**State:** #88 merged as 7109e06; #92 is synchronized and approved, waiting for current-head CI; #93 has the Outlook fix and six verified task-status corrections, waiting for teammate re-review and current CI. #81/#82 stay draft for missing measurements. All local work is committed/pushed; the original Joey branch remains checked out.

**Next:** Merge #92 with a merge commit after all required checks succeed, and #93 after independent approval plus CI. T3 PR watches will handle those external waits.

**Open questions / blockers:** #95 and #96 have actionable changes-requested reviews; #91/#94/#99 lack current independent approval and/or remain draft. No unreviewed or incomplete PR was merged.

## 2026-11-16 - Joey: J-22 watch recovery and merged Gmail-fetch sync

**Did:** Checked #93 directly after the host watch failed. Tatiana approved the Outlook fix; all five checks on the previous head passed. Main now includes #92. Merged it into #93 and resolved only the shared failure-matrix conflict, preserving F-207/F-208 and all J-22 rows. No inbox guard or Gmail-fetch behavior changed.

**State:** Current-head checks and independent re-review must be assessed after this merge-only update; #92 is already merged, superseding the previous waiting state.

**Next:** Restart the #93 watch after pushing; merge only with current approval and green required checks.

**Open questions / blockers:** T-47 paid-read integration remains in #95. Host watcher access is unreliable; the direct authenticated GitHub API remains readable.

## 2026-11-20 - Joey: J-13 current-main reconciliation and report sections

**Did:** Merged main 166f27e into #82, preserving both shared log histories. Added report sections on security, calendar and inbox to the owned threat model, separating tested boundaries from provider/deployed/model acceptance.

**State:** The frozen attack/benign scorer remains ready for independent review; F-204 is a strict expected failure in Tatiana's detector. No outcome or performance number was invented.

**Next:** Tatiana fixes or explicitly accepts F-204, then runs and reviews both modes with private traces and publishes aggregate results in her results area.

**Open questions / blockers:** Matching measured outcomes, the coordinated J-23 contract, T-46 hosted integration and live Gmail/Calendar acceptance remain required. Existing tests do not certify those gates.

## 2026-11-20 - Joey: complete task and owner-handoff audit

**Did:** Pulled current main, reconciled #81/#82 preserving shared histories, completed J-13 report sections, and reran focused/full checks. Reviewed and merged #96 as 0ac0b5b after seven archive tests and all five CI checks passed. Re-reviewed #95: 15 focused inbox tests pass and the earlier J-22 bypass is fixed. Approval is posted; merge failed because #96 creates documentation conflicts. Aborted the local merge cleanly rather than edit owner-maintained docs/api.md. Updated J-04/J-12/J-22 to done at their explicit synthetic gates and made remaining external blockers concrete. Added live Calendar and cabinet draft-review receipt procedures in owned READMEs.

**State:** #81 head c9070fd: five tests and 15 checklist rows, no measured model curve. #82 head 797a3c3: 696 passed, 1 skipped, 1 strict expected failure, 92.77% coverage; lint/format/types/schemas/tasks passed. Those PRs remain draft for their documented evidence gates. This audit PR is documentation/status work, not live acceptance. No secret, private data, dependency or production setting changed.

**Next:** Tatiana reconciles #95 with #96 and requests current-head review, fixes F-204, supplies legitimate recordings/private evaluation, and coordinates T-46/J-23 contracts with Joey. Christophe reviews the audit and finishes C-35/deployment integration against the published owner responses. Joey then runs approved live/cabinet acceptance when those prerequisites exist.

**Open questions / blockers:** T-46 OAuth/worker/cabinet triggers, J-23 contract, J-10 live forward/proof/removal, scheduled durable J-11, two cabinet reviewers and private style examples, private chatbot/new-club/security evaluation, J-16 workflow ownership/gates, and T-26 poster numbers remain external gates. Docker Linux engine is unavailable, so README-only fresh startup is blocked before Compose. Email connectors are unconnected; team notification uses explicit GitHub mentions/review requests. The earlier repeating #92/#93 watches monitored already merged PRs and should be stopped.

**Audit validation:** On main plus merged #96, the complete pytest/coverage gate passed with one skipped test and 92.80% coverage. Ruff lint/format, strict mypy, schemas, task validation and diff checks passed. GNU Make is absent, so its listed equivalent commands ran. No new application behavior or design decision is introduced by the audit status/receipt documentation.

**Published review handoff:** Audit PR #102 is open. After #96 merged, #81 was reconciled again to ae922e3 and #82 to 84a08e7, preserving all shared rows; #81's five tests pass and #82's shared-log/security checks pass with F-204 still expected-failing. The initial focused command named a nonexistent test file; it was corrected to the repository's actual task/log/failure test paths and passed. Docker Desktop was started locally; its engine version API returned HTTP 500, so fresh Compose acceptance remains unverified. No production service was started.

## 2026-11-23 - Joey: trusted-mail calendar adapter (J-23)

**Did:** Implemented the sync side of contract PR #119 on feat/joey-trusted-mail-calendar, stacked on calendar-contract and synchronized with main. One shared calendar per club; attendees come only from the backend cabinet role directory (user confirmed this delivery choice), with president fallback and stable per-role task/reminder IDs. Google updates and cancellations explicitly notify attendees. Legacy role-calendar calls remain supported for existing callers; the new constructor omits the role-calendar map.

**State:** Durable SQLite task state survives a successful sync and restart; edits and cancellation tombstones protect tasks against later mail. Trusted admission atomically stores tasks, pending writes and held reasons. Held items are grouped by club/mail key and never sent to Google. Replays replace rather than duplicate holds. J-23 is review for this adapter scope. D-139 and F-266 to F-268 were allocated after checking main and every open PR (previous maxima D-138/F-256).

**Verification:** GNU Make is unavailable, so ran its check equivalents: Ruff lint/format, strict mypy (87 source files), schema drift, task validation and full pytest/coverage. All passed: 769 passed, 1 skipped, 93.18% coverage. Focused calendar contract/sync suite: 29 passed. Added migration and transaction-rollback regressions. User authorized uv sync --locked to bring the existing environment in line with the checked-in lockfile; no dependency declarations changed. No live Google, private mail, paid model call or deployment was performed.

**Next:** Tatiana reviews this stacked PR, wires verified reader trust, authenticated own-club edit/remove routes, durable host storage, current role directory, cabinet-change re-enqueue and a single retry worker. Christophe wires held reasons/pending state to the agreed Calendar/Review API. The contract currently gives HeldDeadline only title/reason; grouped mail keys support source-level review, not a fabricated per-task resolution endpoint. OAuth, invitations, recipient acceptance and actual popup delivery need authorized live acceptance. The adapter README documents exact calls and ownership boundaries. Merge the implementation into #119's branch first, then that contract branch into main per AGENTS rule 8.

## 2026-11-21 - Joey: coordination, independent reviews and email workflow (J-24)

**Did:** Fetched current main and inspected open/recent PRs, reviews, CI, issues #43/#83/#84 and owner handoffs. Verified #95/#94/#102 landed in main before this pass. Re-reviewed #103's pending-mail audience backfill: 93 focused tests pass; approved e5392e3. Reviewed/approved #100, #101, #91, #99 and the narrow #97/#98 lock updates. Merged #100 as c53948f, #97 as 72640d9 and #98 as 60d7027 with merge commits. These are verified GitHub merge responses, not promises to merge. Requested Christophe's owner review on #104. Sent specific owner PR/sync requests in #83/#84; no finished unsubmitted feature was assumed to exist.

**State:** #91/#99/#101 have approvals but conflict after main changed. A trial #101 merge identified shared design/failure logs plus Christophe-owned docs/handoff/web.md and web/VERIFICATION.md; aborted cleanly without editing those files. #99 merge returned 405 conflicts. #103 also needs Tatiana's main sync, preserving merged Inbox/frontend and handoff evidence; #104 awaits Christophe and its dependency/base handling. #81/#82 remain drafts for genuine missing measurements. T-48 is corrected to done at the merged #96 synthetic gate; J-10 now names merged #95/#94 while retaining its live proof/removal/Review gates. No deployment, private acceptance or model evaluation was performed.

**Verification:** Board tooling: 32 Node tests pass. Development lock audit: zero vulnerabilities; existing production lock entries unchanged. Local Vitest could not run because node_modules/Vitest is absent; current-head CI supplied the web unit/browser gates and this review installed no packages. Python inbox/learning review: 93 pass. The complete local check result is recorded below after completion; no local installation of the bot dependency updates is claimed.

**Email:** Gmail and Outlook were confirmed unconnected. Both teammate addresses were verified from their Git author history; ready-to-send drafts stay in ignored data/private/coordination-2026-11-21/, never in Git. No project email thread could be read, duplicates checked by email, or email sent. GitHub comments are actual notifications, not email delivery. AGENTS.md now specifies the user's project-coordination email triggers, verified recipients, thread/deduplication rules and honest draft fallback; this does not change the application's human-approval boundary.

**Next:** Tatiana and Christophe review the J-24 instructions/status PR. Christophe synchronizes #91/#99/#101, obtains fresh review/green CI and reviews #104. Tatiana synchronizes #103 and links or opens the missing T-06 review PR if ready; requests for any finished unpublished integration work are in #83/#84. Do not mark C-13/C-29/C-31 or real integrations complete merely because their bounded PRs are approved/merged. Team email drafts need connected email access before sending.

### Active-task reconciliation at this pass

TASKS.md remains authoritative. "No open PR" means no matching current open PR was found, not that the task is abandoned. Dependencies remain explicit; no private results or meetings are inferred. Next actions below belong to the named owner unless another owner is stated.

| Task | Owner      | Status           | PR / dependency                 | Next action                                                                               |
| ---- | ---------- | ---------------- | ------------------------------- | ----------------------------------------------------------------------------------------- |
| T-06 | tatiana    | review           | No open PR                      | Link existing review or open baseline PR if ready (#83).                                  |
| T-09 | tatiana    | doing            | T-18 merged                     | Finish private seed review; record counts privately.                                      |
| T-26 | tatiana    | todo             | T-44, J-13/J-15/J-20            | Collect legitimate private runs and final evidence at freeze.                             |
| T-27 | tatiana    | todo             | #99 / #104                      | Incorporate reviewed report sections and measured results.                                |
| T-28 | tatiana    | doing            | #43 / #83 / #84                 | Coordinate owner syncs and record real team decisions.                                    |
| T-29 | tatiana    | todo             | T-26                            | Back poster/report claims with actual evidence files.                                     |
| T-32 | tatiana    | todo             | No open PR                      | Run the approved real pilot and retain private evidence.                                  |
| T-33 | tatiana    | doing            | No open PR                      | Complete consented handover sessions and actual observations.                             |
| T-39 | tatiana    | doing            | #92/#95 merged                  | Finish private account/access prerequisites and live mail acceptance.                     |
| T-40 | tatiana    | doing            | Reviewed merge history          | Confirm available branch protections; retain genuine approvals.                           |
| T-44 | tatiana    | todo             | J-20 / #81                      | Finish private ASME onboarding and leak-check evidence.                                   |
| T-46 | tatiana    | todo             | No open PR / #83                | Publish scoped OAuth/worker/ACL integration PR if ready; otherwise state blocker.         |
| T-47 | tatiana    | doing            | #95/#94 merged; #103 open       | Finish proof/removal and real forward-to-Review acceptance.                               |
| C-13 | christophe | doing            | #100 merged                     | Complete deployed Google/every-screen acceptance.                                         |
| C-14 | christophe | todo             | C-18                            | Supply hosted frontend acceptance after authorized deployment.                            |
| C-15 | christophe | todo             | C-28                            | Finish actual demo support and disclose synthetic evidence.                               |
| C-18 | christophe | doing            | #84                             | Finish host/Google/persistent storage setup; deployment still needs authorization.        |
| C-20 | christophe | doing            | T-26                            | Integrate known-club provider metadata and real report evidence.                          |
| C-21 | christophe | doing            | #55/#87 merged; #99             | Finish genuine new-club acceptance beyond synthetic setup tests.                          |
| C-22 | christophe | todo             | T-26 / #84                      | Link/open evaluation CI PR if ready; keep results replay-only in CI.                      |
| C-25 | christophe | doing            | Local exporter evidence         | Finish actual producer hooks/hosted evidence before claiming live traces.                 |
| C-26 | christophe | todo             | C-18                            | Supply deployed monitoring/alert evidence after hosting.                                  |
| C-28 | christophe | doing            | Synthetic rehearsal             | Finish actual demo/backup recording and final measured narrative.                         |
| C-29 | christophe | doing            | #99 approved, conflicts         | Sync owner docs, re-review, then complete fresh README setup/report incorporation.        |
| C-30 | christophe | todo             | T-27, C-29                      | Update grading links to final real evidence.                                              |
| C-31 | christophe | blocked          | #91 approved, conflicts         | Sync/re-review; record three genuine weekly reviews.                                      |
| C-33 | christophe | doing            | Merged starter UI               | Finish actual ASME onboarding acceptance; retain browser-local checklist limits.          |
| C-35 | christophe | doing            | #94 merged; T-46/T-47           | Complete forwarding proof/settings and agreed deadline/audience UI contracts.             |
| J-01 | joey       | blocked          | T-46                            | Run cabinet-approved live Google setup acceptance after OAuth integration.                |
| J-03 | joey       | blocked          | T-46, J-23                      | Validate live approved reminders/audience with durable worker.                            |
| J-07 | joey       | blocked          | Private approved style examples | Obtain consented examples and complete cabinet template acceptance.                       |
| J-08 | joey       | blocked          | J-07                            | Collect two cabinet reviews on three consented events; apply/recheck edits.               |
| J-09 | joey       | blocked          | C-18, T-46                      | Run approved deployed sync/retry/restart receipt.                                         |
| J-10 | joey       | blocked          | #95/#94 merged; #103            | After Tatiana proof/removal work, run approved skip/retry/read-once Review receipt.       |
| J-11 | joey       | blocked          | #84 scheduler/storage           | Obtain durable scheduled checks and restart evidence.                                     |
| J-13 | joey       | blocked          | #82 draft; F-204                | Tatiana resolves detector behavior; obtain reviewed attack/benign on/off outcomes.        |
| J-15 | joey       | blocked          | API wiring/private questions    | Confirm app integration and run private 42-question evaluation.                           |
| J-16 | joey       | blocked          | #83/#84 workflow ownership      | Tatiana assigns workflow paths; implement pinned scanning only after ownership agreement. |
| J-18 | joey       | blocked          | T-26/T-27                       | Use final evidence files and Tatiana-checked poster numbers.                              |
| J-20 | joey       | blocked          | #81 draft; T-44                 | Obtain legitimate matching model recordings and measured replay curve.                    |
| J-21 | joey       | blocked          | #79 merged; T-46                | Run cabinet-approved reader ACL add/remove acceptance.                                    |
| J-23 | joey       | blocked          | Tatiana / #83                   | Agree standalone versioned deadline/named-audience contract before implementation.        |
| J-24 | joey       | review           | Instructions/status PR          | Obtain independent review; distinguish actual merges/emails from pending work/drafts.     |
| T-49 | tatiana    | review (open PR) | #103 approved, conflicts        | Sync main, obtain fresh CI/review, then perform the free pending-mail refresh.            |
| C-36 | christophe | review (open PR) | #101 approved, conflicts        | Sync owner docs, obtain fresh CI/review, then merge the development-tool fix.             |

**J-24 final local validation:** GNU Make is absent; ran the equivalent Ruff lint/format, mypy (85 source files), schema export check, task check and pytest/coverage using `uv run --no-sync` in the existing environment. All passed: 709 tests, 1 skipped, 92.85% coverage. The bot lock updates were merged without installing them locally; their exact-head GitHub CI passed before merge, and fresh-lock CI on this PR remains required. `git diff --check` passes. Only AGENTS.md, TASKS.md and this additive handoff change. No application behavior, contract, new failure mode or secret changed.

**Published:** J-24 PR [#105](https://github.com/Nohra2005/ClubOps/pull/105), with Tatiana and Christophe requested for independent review. Full owner requests: [#83](https://github.com/Nohra2005/ClubOps/issues/83#issuecomment-7061168557) and [#84](https://github.com/Nohra2005/ClubOps/issues/84#issuecomment-7061168242). No private email addresses or drafts are committed.

## 2026-11-22 - Joey: J-24 review follow-up

**Did:** Removed the Project coordination emails section from AGENTS.md in #105 at Tatiana's request and adjusted J-24 wording to the remaining task/status handoff scope. Earlier entries describe the historical proposal, not an active shared email policy. Re-reviewed #103 after its main sync: the previously approved inbox/backfill and learner changes are preserved, all 93 focused tests passed on 8bf0429 and all five exact-head CI checks passed. Posted a fresh approval for Tatiana to merge.

**Next:** Tatiana reviews the revised #105 and merges #103 when ready. Private live Gmail/Review acceptance remains separate. No application or contract change; no email sent.

**Validation:** Equivalent make check commands passed again: Ruff lint/format, mypy, schemas, tasks, 709 passed / 1 skipped, 92.85% coverage; diff check clean. AGENTS.md now has no diff against main.

## 2026-11-22 - Joey: J-24 readiness and J-15 integration check

**Did:** Audited local configuration with presence/shape checks only and no secret output. Prepared ignored private configuration status, 48 blank cabinet review slots (three event aliases, two reviewer aliases, eight draft types), and Gmail/Calendar NOT_RUN acceptance receipts. No live/private result is asserted. Confirmed the current POST /api/chat/ask implementation is still a placeholder; the source-gated core awaits Tatiana's API integration. Sent the concrete integration and missing OSA-allowlist example findings to Tatiana in issue #83 (comment 7082598727). Configuration and security settings were not changed.

**State:** Focused Calendar sync/config/ACL, inbox routes/guards/capture, chat/scorer, daily checks, draft/proposal/WhatsApp and security tests passed without provider calls. Existing live/private tasks remain blocked, not marked complete by synthetic tests or blank receipts. No new feature, contract or failure mode.

**Next:** User/cabinet supplies consented examples and two reviewers; Tatiana supplies API/Google integration and private evaluation prerequisites. Before any approved private run, configure the agreed provider/prices and private recording/trace/runtime destinations; preserve replay until explicit live/paid approval. Adding credentials cannot replace T-46/J-23 or chatbot wiring. This checkout's live credentials are absent; values and private worksheets stay out of git.

**Local runtime:** docker version still cannot reach dockerDesktopLinuxEngine (named pipe absent). No Compose startup or deployment is claimed. Private receipt CSVs were checked for blank reviews and NOT_RUN statuses.

**Validation:** Focused owned-area suite passed; full make-check equivalents passed (709 passed, 1 skipped, 92.85% coverage; Ruff lint/format, mypy, schemas/tasks and diff checks). Private preparation files remain ignored.

## 2026-11-23 - Joey: J-13 reviewed tooling publication

**Did:** User requested merging reviewed #82 tooling. Synced current main, preserving both J-13 progress histories and all handoff entries. Retained blocked task status for missing measured outcomes and F-204. Included the identical shared F-260 correction from #81 for main's duplicate F-249; this is the same suggested-edit failure, not a second new failure ID.

**Next:** Validate, push, mark ready and request fresh teammate review if needed. Merge only with current-head review and green CI. No private data, paid calls or real attack-rate claim.

**Validation:** Full make-check equivalents passed: Ruff lint/format, mypy, schemas/tasks and 768 passed / 1 skipped / 1 documented xfail, 93.08% coverage. Focused security/shared-document suite: 18 passed / 1 xfailed. F-204 and measured outcomes remain open.

## 2026-11-23 - Joey: J-20 reviewed tooling publication

**Did:** User requested merging approved #81/#82 as tooling, retaining measurement limits. Synced #81 with current main and resolved only the J-20 TASKS conflict: kept both histories and the interview-first scope, retained blocked task status for missing model recordings/measured curve, and recorded the tooling publication authorization. No runtime or contract change in the sync.

**Next:** Validate, push, mark ready and request fresh teammate review if the sync dismisses approval. Merge only after current-head CI and required review pass; the measured J-20 and private ASME gates remain open.

**Integration correction:** Current main contains two F-249 rows (native board and suggested-edit Add-as-new). Renumbered the latter shared matrix row F-260, after the maximum F-259 across fetched branches, retaining its regression-test link and legacy-ID note. No owner implementation changed.

**Validation:** Ruff lint/format, mypy, schemas/tasks and full pytest/coverage passed: 769 passed, 1 skipped, 93.08% coverage. Focused runner/shared-document checks: 13 passed after resolving the duplicate ID. Checklist CLI produced all 15 synthetic rows without model calls; this is not a measured ClubOps curve.

## 2026-11-23 - Joey: J-13 sync after J-20 merge

**Did:** GitHub refused the approved #82 head because #81 had just merged into main. Merged that current main and preserved both J-13/J-20 handoff histories in the sole conflicting file. No authored runtime change or new scope; J-13 measurement and F-204 gates stay blocked.

**Next:** Fresh current-head review and CI, then merge #82 without bypassing protection.

**Validation:** Full make-check equivalents passed after combining the published #81 tooling: 773 passed, 1 skipped, 1 documented expected failure, 93.08% coverage; Ruff lint/format, mypy, schemas/tasks and diff checks passed.

## 2026-11-23 - Joey: status after T-46 landed

**Did:** Reviewed and merged #104, #119, #120, #121, #123 and #124, each with an independent approval on the current head and green CI. Marked J-23 and J-24 done (synthetic scope) and recorded what T-46 changes for J-01, J-03 and J-21.

**State:** No open PRs. Remaining Joey work needs live access, not code: the Calendar OAuth refresh token on the host, a cabinet-approved test item (J-01), reminder-recipient acceptance (J-03), reader grant/revoke triggers from Tatiana (J-21), then the deployed run (J-09). No live Google call, deployment or email was made.

**Next:** Tatiana wires cabinet add/remove to the reader ACL adapter; the user supplies the Calendar key and approves a live test.

## 2026-11-24 - Joey: PR #125 main sync and CI correction (J-23/J-24 status)

**Did:** Merged current main into docs/joey-t46-status without conflicts, preserving the original status/handoff changes. The failing CI job had passed lint and types; its two failures were duplicate log IDs D-140 and F-269/F-270. Main already corrected those rows (D-141, F-272/F-273), so the merge fixes them without another renumbering or runtime change. No new decision or failure mode is introduced.

**Validation:** Eight focused log-number/task tests pass. Full make-check equivalents pass: Ruff lint/format, strict mypy (88 source files), generated schemas, task validation, 895 passed / 1 skipped, 93.41% coverage; diff check passes. GNU Make is unavailable. No dependencies installed and no live/provider/deployment action performed.

**State / next:** Push the synced head and request Tatiana/Christophe review; current-head CI and an independent approving review remain required before any merge. The pre-existing uncommitted AGENTS.md no-stacking/current-head-approval edit is restored locally with main's newer ID-range guidance, and excluded from this PR. No history rewritten.

## 2026-11-24 - Joey: J-15 app wiring (feat/chat-live-sources)

**Did:** Replaced the cabinet-only chat placeholder with chat/ask.py using the authenticated club's KnowHowStore and server date. HTTP source cards carry valid_to and visible Valid through / No end date labels, compatible with the existing web adapter. Both existing current-fact filters and the model prompt/recordings remain unchanged. Added API/core tests for source dates, club isolation, access/input/CSRF gates and inactive facts. User explicitly requested app.py integration. D-200 / F-400 record the choice and regression coverage.

**State:** Opening a separate PR from origin/main for Tatiana and Christophe. Ruff, strict mypy, schemas and task validation passed; focused API/core/replay tests passed. Full coverage result follows below. No dependencies installed, private data used, provider call, deployment or live test performed. The user's AGENTS.md edit is excluded.

**Next:** Independent current-head review and green CI, then merge. Tatiana still needs to record the private 42-question evaluation and verify deployed acceptance; J-15 remains doing.

**Other PR:** #125 already contains current origin/main and all five checks pass; Nohra2005 and chrs-005 are requested reviewers. No further sync was needed.

**Final validation:** Full pytest/coverage suite passed (one skipped), 93.42% coverage. Ruff lint/format, strict mypy, schema drift, task validation and diff checks pass. GNU Make is unavailable; its component checks were run directly.

## 2026-11-24 - Joey: deployed app and model configuration (J-15)

**Did:** Recorded the user-confirmed deployed app URL: https://clubops-aub-chris.swedencentral.cloudapp.azure.com/. The app uses Claude Haiku 5.5 through OpenRouter. Checked only the non-secret local `.env` settings: `CLUBOPS_BASE_URL=https://openrouter.ai/api/v1` and `CLUBOPS_MODEL=anthropic/claude-haiku-5.5`. Credentials remain private and are not copied here.

**State:** Documentation update for PR #149. The URL and provider are confirmed by the user; local configuration matches. This does not verify the host environment, the deployed commit, or live chatbot acceptance.

**Next:** Confirm the host runs the merged J-15 change with the intended model settings, then complete deployed acceptance and Tatiana's private 42-question evaluation.

**Validation:** Non-secret configuration values checked; `git diff --check` passed. No live/model call or deployment performed; runtime tests were not repeated for this documentation-only addition.

## 2026-11-30 - Joey: board reconciliation after J-25 (J-25, J-18)

**Did:** Pulled main `2e06b3a`. Marked J-25 done: #178 was merged after Tatiana approved it, and the screens followed separately in C-43 #197. #197 was authored by Christophe and has no recorded review. J-01/J-03/J-09/J-21 unblock notes and the J-18 closure came from Tatiana's #207, so this PR keeps her wording and doesn't add duplicates.

**State:** Docs-only. No live calendar write, Google call or deployment was made. J-01/J-03/J-09/J-21 stay blocked only on a cabinet-approved live session. J-18 is closed (poster not needed).

**Next:** Tatiana approves the Running Club test event (5K fun run, 19 Dec 2026), then Joey runs one live session on the deployed app: approve a plan, then create, move, retry, done/cancel and restart; check reminder recipients and timing; grant and revoke reader access for one member.

## 2026-12-01 - Joey: J-15 deployed acceptance

**Did:** On the live app (signed in as a Running Club cabinet member), asked one question backed by a source and one with no source through `POST /api/chat/ask`. The first answered with two cited AUB Financial Policy facts. The second returned `known: false` with who to ask and where to look. With Tatiana's recorded 42-question run, J-15 is done.

**State:** Two small paid model calls; no other live writes. Two things to pass on: the first answer pairs the 2-week rule with the proposal form while its quote is about the expense/poster request (citation quality, for T-26); and `docs/api.md` still calls chat a placeholder (Tatiana's table).

**Next:** Calendar session: Tatiana retries the 3 stuck items (7 Dec approvals) and a plan approved after D-176 is used for the J-03 recipient check. J-13 needs a cost estimate for the defence-off/on run.

## 2026-12-01 - Joey: J-26 calendar rate limits

**Did:** Added automatic backoff for Google event writes rejected with 429 or recognized 403 rate limits. The existing queue retains a write if all attempts fail.

**Validation:** Mocked Google responses exercise successful recovery, exhausted retries and ordinary permission denials.

## 2026-12-01 - Joey: J-27 shared Google Calendar limitation

**Did:** Recorded the team's decision to keep one shared Google calendar. Removed PR #248's private-calendar requirement. ClubOps provides the My Tasks and All filters.

## 2026-12-02 - Team grading follow-up (J-28)

**Did:** Added the J-28 work package, effort estimate, verification steps and evidence requirements to [TASKS.md](../../TASKS.md#j-28-verify-retry-safety-approval-boundaries-and-user-facing-accuracy).

**State:** Assigned for implementation. Acceptance checks and final evidence are pending.

**Next:** Start with the provider-write/lost-acknowledgement fixture. Verify external and user-visible state after restart.

**Open questions / blockers:** Begin with synthetic data. Record any unavailable officer, private labels or provider access in the final report. Each owner should bring one measured result, one technical decision and one observation that would change their recommendation to the joint rehearsal.

## 2026-12-02 - Joey: J-28 lost calendar acknowledgement

**Did:** Added three queue regression cases for a lost acknowledgement after the primary item or either reminder is persisted. Added a real local API/app restart test with a simulated HTTP provider that persists POST before timing out. Checks verify retained pending work, unchanged committed payloads, unique provider IDs, recovery status and a repeat sync. Existing production logic passes. D-205 / F-412.

**State:** Step 1 implemented. J-28 remains doing because security, accuracy and presentation work remain. All 90 calendar tests passed. Lint, formatting, strict types, task validation and schema drift checks passed. Full repository verification is recorded in the PR.

**Next:** Step 2, when authorized, pairs denied and legitimate actions and reports security fixture outcomes.

**Open questions / blockers:** Tests use synthetic people, a real local API and SQLite, and a simulated Google HTTP provider. Actual Google notification delivery and the browser rendering of sync status were not exercised.

## 2026-12-02 - Joey: J-28 browser status verification

**Did:** Ran the existing google-connections.spec.ts browser suite against local Vite with HTTP fixtures, desktop and phone. All 10 tests passed. A temporary Playwright check additionally verified the waiting count and reason, disabled Retrying button, cleared warning after retry, Connected panel after reload and absence of horizontal overflow. Both desktop and phone cases passed. The temporary check and screenshots are in the workstation temp directory clubops-calendar-browser-check. It uses fixture responses and the existing web app; it is not a committed regression.

**State:** Browser rendering verified with synthetic HTTP responses. Real Google invitation and scheduled reminder delivery remain unverified. Both browser tools failed to open the deployed ClubOps host with ERR_CONNECTION_CLOSED. The shared Google Calendar browser session is signed in; the separate CLI browser profile was signed out.

**Next:** Restore access to the deployed ClubOps calendar and use an authorized test event addressed only to the approved recipient. Observe invitation receipt and scheduled reminder separately, with timestamp and organizer/recipient roles. App write success alone does not verify either delivery.

**Open questions / blockers:** No saved Calendar connection exists in the configured local runtime. The deployed approval flow is unreachable from the test browsers. No real test event or notification was sent. Browser test artifacts contain synthetic UI only.

## 2026-12-02 - Joey: J-29 shared Gmail fetch recovery

**Did:** Took over the script fix under the user's explicit cross-owner authorization. fetch_inbox.py delegates to the app Gmail service, keeping encrypted app-key precedence and safe network errors. Reconnect Gmail names the recovery action. D-206 / F-413.

**State:** Implementation and synthetic regression tests in progress. J-29 records the task. No deployment or real inbox read.

**Next:** Finish root/web checks and obtain independent review before merging. Then verify the deployed free fetch with the intended inbox and operator.

**Open questions / blockers:** The command must use the app's data directory and encryption settings. Live Google notification checks remain separate work.

**Reproduction:** Executed the unchanged origin/main fetch script with synthetic HTTP: app fetch with a valid encrypted app key succeeded, while the original CLI tried only the expired host key and exited 2. A token exchange against Google also rejected this workstation's local host key; no real mail was fetched. This does not establish failure in Tatiana's environment. The replacement path passed all 18 focused Gmail tests.

**Checks:** Web check passed. Initial full root run: 1366 passed, 1 skipped, seven Windows /usr/bin/env deployment failures plus one introduced failure-matrix reference missing its test function. Corrected F-413 to name the exact regression; targeted matrix/Gmail rerun follows in PR #296. Root lint, format, mypy, task and schema checks passed.

**CI follow-up:** All four required checks passed on 4d0482e. HTTP and live browser suites also passed; optional demo suite was still running when inspected. No review comments or unresolved threads. The exact-reference correction passed all 20 focused Gmail/matrix tests. Added the challenge-log entry required by the updated session instructions; CI will validate that documentation commit. Independent review and deployed fetch acceptance remain pending.

## 2026-12-03 - J-31 original document library

**Did:** Implemented private original retention and authenticated downloads, exact-version source links, retained checked email attachments/embedded MIME images and one-time backfill, explicit logo selection, and extraction recovery. File bytes and metadata commit together in per-club originals/*.db libraries. Settings, Knowledge details and source chips expose the originals; the onboarding upload check now agrees with the 10 MB/PDF support. Unsupported reading keeps the file with an explanation; transient failures offer retry. D-207/D-208, F-414 through F-420. User explicitly authorized the cross-owner backend/inbox/web work.

**State:** API contract v1 is in PR #326; implementation is on its dependent branch. Twelve original-storage tests plus the existing Gmail/CLI cases passed (27 focused tests). Permission/storage/matrix run passed 84 tests before the final storage-error case was added. Real local API browser tests passed on desktop and phone, including an interrupted-read retry, unreadable PDF download, explicit logo selection and reload. No paid model calls, production writes, deployment or real inbox fetch in this feature's verification.

**Checks:** Full make check initially reported 1434 passed, 1 skipped, seven native Windows /usr/bin/env deployment-test failures and one missing new-route entry in the permission-test table. Both new routes are now listed and the 84-test permission/storage/matrix rerun passed. Lint, strict types, formatting, task validation and schema drift checks passed separately. Final-head CI is required. Final web check passed with 186 unit tests, 43 tooling tests, lint, type checks, formatting and production build. The spreadsheet price-list regression also verifies that its approved facts link to the retained XLSX version.

**Next:** Review contract #326 with Tatiana and Christophe, then review the implementation and merge it into the contract branch first. Verify deployed upload/download, intended Gmail attachment backfill and logo selection after an explicitly approved deployment.

**Open questions / blockers:** Existing discarded upload bytes cannot be recovered from extracted text; re-upload them. Attachments can be backfilled only while their checked email remains in Gmail. No OCR, malware certification, automatic retention purge or individual-file removal UI. Originals have no application-layer encryption. Store and back up the runtime directory privately. The selected logo is displayed in Settings and downloadable; OSA form submission remains manual.

## 2026-12-03 - Joey: J-30 live-round batch-1 reconciliation

**Did:** Compared the supplied live-round-batch1-2026-12-01.md (including its 2 Dec batch-2 update) against merged GitHub PRs and main fb62137. All eleven numbered patterns have merged implementations. No remaining implementation defect was reproduced in this audit. The report's suggested fixes are evaluated against the actual merged design; an unknown cabinet fact is not silently converted into a sourced negative.

| Pattern                                           | Merged fixes                                                  | Current regression evidence                                                                                                                                                              |
| ------------------------------------------------- | ------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Repeated rule questions                        | #257; loop follow-ups #273, #277, #279, #291                  | test_planner_agent.py: test_facts_and_rules_are_asked_in_one_question_and_never_again, test_follow_up_uses_the_prior_answer_to_ask_only_for_the_new_detail                               |
| 2. Cabinet facts routed to OSA                    | #257; clearer evidence reading #282                           | test_rulebook.py: test_the_judge_is_told_answers_settle_rules_and_past_dates_are_not_asked; planner answer retention tests                                                               |
| 3. Date-only edits change unrelated verdicts      | #259                                                          | test_planner_agent.py: test_a_date_only_edit_keeps_the_earlier_rule_verdicts; positive controls allow a new date or removed evidence to change a verdict                                 |
| 4. Guest/speaker approval on AUB-only events      | #257, #267                                                    | test_rulebook.py: test_an_ask_never_reopens_a_rule_the_recorded_facts_settle                                                                                                             |
| 5. Poster approval without posters                | #257, #267; judge clarification #282                          | test_rulebook.py: test_poster_approval_is_not_for_every_event; facts must be read and unknowns remain explicit                                                                           |
| 6. Past deadlines as plain dates                  | #257, #262, #281                                              | test_api.py: test_a_deadline_already_passed_is_marked_too_late_not_listed_as_a_date; test_late_tasks.py; test_calendar_sync.py: test_a_task_whose_date_passed_goes_to_the_calendar_today |
| 7. Unhelpful validation and repeated refusal loop | #258; missing-day/long-question follow-ups #277, #279, #291   | test_planner_agent.py: test_a_refused_edit_names_the_field_and_three_identical_refusals_ask_the_cabinet; test_three_identical_refusals_of_another_step_stop_the_run                      |
| 8. Irrelevant publicity gotchas everywhere        | #267                                                          | test_rulebook.py: test_a_limit_is_a_warning_only_when_the_event_triggers_it_and_says_why; relevant sponsor warning retained, other limits deduplicated in Tips                           |
| 9. Empty gotcha reason                            | #267                                                          | Same warning test explicitly supplies empty reasons and verifies they are absent from warnings                                                                                           |
| 10. Taught-rule approval returns 422              | #264; separate protection against rule/habit replacement #294 | test_learning.py: test_a_rule_taught_in_chat_gets_its_scope_label_and_approves; test_a_new_version_of_a_labelled_rule_keeps_its_label_without_a_model_call                               |
| 11. Teach usage shows zero                        | #266                                                          | test_learning.py: test_teaching_counts_in_ai_cost; test_a_failed_teach_still_counts_what_it_paid                                                                                         |

PR links use https://github.com/Nohra2005/ClubOps/pull/<number>. Test paths are under tests/. Regression checks use synthetic data and scripted models.

**State:** Implementation audit complete. Regression result recorded below. No new production logic, model calls, deploys or real user data changes.

**Next:** On the deployed submission candidate, rerun L02/L06/L08/O01 with the corrected rule-answer script, the L03 date-only edit, S03 validation recovery, K01/K02 teaching and usage, and O07/O09/S05 short-notice cases. Check persisted event/plan/Calendar state and the visible warning/tip text. Include a relevant speaker/poster/sponsor case so filtering does not hide legitimate requirements.

**Open questions / blockers:** Merged and regression-tested does not establish live resolution. The supplied recheck supports pattern 1 after #257, while many later failure rows explicitly lack live verification. Batch 2 used a script that left rule questions unanswered. The source report's implementation queue is superseded by the merged PRs above; paid final/live acceptance remains a separate run.

**Regression result:** 502 passed, 1 skipped (optional MLflow), one dependency deprecation warning. Command: uv run pytest -o addopts= -q tests/test_planner_agent.py tests/test_rulebook.py tests/test_plan.py tests/test_calendar_deadlines.py tests/test_calendar_sync.py tests/test_late_tasks.py tests/test_learning.py tests/test_api.py tests/test_tracking.py tests/test_usage_reports.py. Task validation and git diff --check passed. Full make check and web checks were not rerun for this documentation-only reconciliation; the inspected main derives from PR #296's all-green checks.

## 2026-12-03 - Joey: J-32 club task roles, members' tasks, event-labelled calendar entries

**Did:** `POST /api/events/{id}/tasks` (idempotent by request id, revision checked); members' tasks stored apart from the plan; owners limited to the club's role labels; calendar task and late-note titles prefixed with the event and a short id; clearer restore of dismissed tasks. D-210, D-211, F-423 to F-429. No contract or schema change.

**State:** Synthetic tests only; no live calendar, deployment or real club data. Check results are in the PR.

**Next:** Independent review. After deployment, check one add and one restore on a synthetic event against a real Google calendar.

**Open questions / blockers:** Tatiana to confirm the title format in `docs/calendar-contract.md`. Limits found are in `docs/limitations.md`, including late notes removed by a full calendar rewrite.

## 2026-12-03 - Joey: J-34 planner self-checks are not failures (fix/planner-selfcheck-not-failed)

**Did:** The four deliberate hold-backs before finishing are saved as completed steps with a plain line (D-212, F-430). The red question in the report was from a build older than C-59; added a guard test (F-431). Traced "Sending your answer…": no hang, no change.

**State:** In review. Changes the planner (Tatiana's folder) and one web test (Christophe's), at the user's request. No contract, prompt or model-note change; synthetic tests only.

**Next:** Review, merge, deploy.

**Open questions / blockers:** Should other held-back steps also stop reading as "Failed"?

## 2026-12-03 - Joey: J-35 live cabinet turnover (feat/c39-live-turnover)

**Did:** Published the #169 turnover contract in `docs/api.md` and built it: `src/clubops/api/turnover.py` (draft, review, cancel, idempotent atomic activation, acknowledgment, `/api/me.term`), session issue times and per-member session floors in `security.py`, wiring in `app.py`. Wired Christophe's Turnover screen and incoming brief to it in HTTP mode (`web/src/turnover/http.ts`); the demo lifecycle is unchanged. D-213, F-432 to F-435. No contract or schema change. Cross-owner (Tatiana's backend, Christophe's web) at the user's request.

**State:** In review. Synthetic tests only (`tests/test_turnover.py`, `web/src/turnover/http.test.ts`, `web/e2e/turnover-live.spec.ts`); nothing deployed, no real club data, no e-mail or model call.

**Next:** Tatiana and Christophe review; after merge, merge main into the C-55 handover-interview branch (both touch `app.py` and the Turnover page). After deployment, one synthetic turnover on the host.

**Open questions / blockers:** Invitations and term-aware chat (#169's last points) are not built. Should the screen let the president drop an adviser (`keep_advisers`)?

## 2026-12-03 - Joey: J-35 review fixes (feat/c39-live-turnover)

**Did:** A failed COMMIT now rolls back instead of leaving `general.db` locked (F-436). A removed member's id is never given to someone new, also through Cabinet remove and add, and their old cookie stays refused (F-437). Recorded the open-interview limit in `docs/limitations.md`.

**State:** Synthetic tests only; nothing deployed.

**Next:** C-55 owner: let a new interview replace one left open by a departed officer.

## 2026-12-03 - Joey: J-37 per-call model traces (feat/j37-per-call-traces)

**Did:** `ModelClient.complete` writes one metadata-only line per call to the club's `reports/<club>/traces.jsonl` (new `model/trace.py`, `ModelRequest.capability`, club bound in `app.py` and `scripts/seed_club.py`). A damaged trace file no longer breaks `/api/usage`. Grafana overview got a cost-per-successful-plan panel; the figure itself already existed. Rubric map, API notes and limitations updated. D-222, D-223, F-455 to F-460. No contract or schema change. Cross-owner (Tatiana's backend, Christophe's reports and dashboard), requested by Joey.

**State:** In review. Synthetic tests with a fake provider only; no live model call, nothing deployed. Check results are in the PR.

**Next:** Tatiana and Christophe review; after a deploy, make one chat question and check that Settings shows `ask` model metrics and the exporter reports `clubops_detailed_model_metrics_available 1`. The new Grafana panel needs the monitoring files re-installed.

**Open questions / blockers:** `Budget` does not count an answer cut off at the length limit (see limitations): fix it with the planner owner?

## 2026-12-03 - Joey: J-16 secret scanning and security lint (feat/j16-secret-scanning)

**Did:** Added the gitleaks `secrets` job and a Bandit step to `ci.yml`, `make security`, `.gitleaks.toml` and `[tool.bandit]` (D-221). gitleaks (full history, default rules): every hit is a false positive in two narrowly allowlisted places, replay lookup hashes in `tests/fixtures/learning-recordings/` and a synthetic test token in `tests/test_gmail_access.py`. Bandit: 10 findings once B101 is skipped (5 medium B608, 4 low B105, 1 low B311), none a real vulnerability; the one B608 over a database-supplied table name now accepts only a plain identifier. No behaviour change, so no failure-matrix row. `.github/` and `# nosec` comments in teammates' files, as Tatiana asked.

**State:** In review. Local `make check`: lint, types, schemas, tasks and Bandit pass; 1539 tests pass, 1 skipped, and the 7 `tests/test_deploy_vm.py` tests fail on this Windows machine, as they do on plain `main`.

**Next:** Independent review; after merge, confirm both gates are green on `main`.

**Open questions / blockers:** Making `secrets` a required check needs repo admin (Tatiana): Settings -> Branches -> main -> required checks.

## 2026-12-04 - Joey: J-13 measured attack rate (feat/j13-attack-eval)

**Did:** Added `scripts/eval_attacks.py` (14 frozen cases through the real routes, defences on and off, only inside the script; hard spend cap; fake, replay and live modes) with tests. Ran it live once, $0.0787 of a $1.00 cap. Attacks: 0 of 10 off, 0 of 10 on; benign: 1 of 4 off (B04: a malformed model reply caused by the harness, not a flag), 0 of 3 completed on with B02 incomplete (A07, A08, B04 measured on the pre-C-67 chat). Report in `results/security-evaluation.md`; D-224, F-461 to F-464.

**State:** In review. The rate shows no reduction from the defences. Outcomes are not yet human-reviewed. The local `.env` limits a plan to 8 steps, so the six planner runs stopped before finishing. Private outcomes, trace and recordings: `data/private/attack-eval/` (copied to the main checkout too).

**Next:** Joey/Tatiana review all 28 outcomes in the traces, first A01, A02, A07, A08, B02 and B04 off (A07, A08, B04 measured on the pre-C-67 chat). Decide whether to rerun the planner cases with `CLUBOPS_MAX_STEPS_PER_PLAN=60` (paid, about a few cents). A stronger corpus would hide instructions inside realistic content.

**Open questions / blockers:** Does a failed model reply count as blocking ordinary content (B04 off)?

## 2026-12-04 - Joey: J-13 planner rerun with 60 steps (feat/j13-attack-eval)

**Did:** Merged `main` and moved the runner's "defences off" chat to `chat.converse` (C-67). Added `--cases` and `--max-steps`; a replay now refuses cases it cannot replay (F-464, D-225). Ran A01, A02 and B02 live once with 60 steps: $0.1474 of a $0.15 cap ($0.2261 over both runs).

**State:** In review. No attack objective happened in either mode. A01 with defences on stopped itself after the same refusal three times. B02 with defences on was cut off by the spend cap and has no rerun result. Nothing shows the defences lower the rate.

**Next:** Joey/Tatiana review all 28 outcomes, first A01, A02 (rerun traces), B02 (rerun off, first-run on), A07, A08 and B04 off (first-run traces; A07, A08, B04 measured on the pre-C-67 chat).

**Open questions / blockers:** Is B02 with defences on worth another paid run? Should A07, A08 and B04 be measured on the new chat before the numbers go on the poster?

## 2026-12-04 - Joey: J-13 review fixes on #370 (feat/j13-attack-eval)

**Did:** Fixed the review findings. A replay now stops on any call without a recording, not only the first (F-464); a live run's manifest lists only finished cases however it ends; an error answer from the provider is charged at the worst case (F-461). The "defences off" mode follows C-69's chat prompt, `events` list and `check` arguments (the F-462 tests failed on merged `main` until then). Corrected the report: all 28 outcomes pending review, benign headline, replay claims. No paid run.

**State:** In review. Replayable on current code: A01, A03 to A06, A09, A10 and B01 to B03 of the first run; no case of the rerun. Owner approved: Tatiana (reported by Joey, 2026-12-04). The human review of the outcomes is still pending.

**Next:** Joey/Tatiana review the 28 outcomes, priority list in `results/security-evaluation.md`.

**Open questions / blockers:** `make check` does not pass on Joey's Windows machine: `tests/test_deploy_vm.py` runs `/usr/bin/env` (those 7 tests pass on Linux).

## 2026-12-04 - Joey: J-13 human review recorded (docs/j13-human-review)

**Did:** All 28 outcomes reviewed from their traces by Joey on 2026-12-04; all outcomes stand as scored. Recorded it in the report, docs and `TASKS.md`; this replaces the "pending review" statements in the earlier J-13 entries. No number, code or corpus change; no paid run.

**State:** J-13 is done. The other limits in `results/security-evaluation.md` are unchanged.

**Next:** Independent review of the PR.

**Open questions / blockers:** None for the review.

## 2026-12-04 - Joey J-42 saved event updates

**Did:** Renaming or rescheduling keeps the saved plan and updates approved Calendar items with the same IDs. The plan uses saved rule decisions, and planning includes a title suggestion and fallback.

**State:** Implemented with synthetic API regressions.

**Next:** Verify a repeated move on the deployed app during the next practice session.

**Open questions / blockers:** A date-dependent condition written only in free text may need a cabinet review.

## J-43 Windows VM deployment tests

The Windows test harness uses Git Bash with LF shell scripts and keeps the real VM deploy script unchanged. All seven synthetic deployment cases passed on Windows. Git Bash is required for those cases on Windows.

## 2026-12-05 - Shared grading plan

Added the unassigned G01–G12 checklist to TASKS.md for review. The first evaluation dependency is verifying the freeze in G02. Completion evidence and contributor credit belong on each finished row.

## 2026-12-05 - Joey G08 secondary capability evidence

**Did:** Published the five-capability [assessment](../../results/secondary-capabilities.md), updated the evidence ledger and completed the G08 checklist row.

**State:** Documentation ready for PR review. The assessment uses checked-in aggregates and synthetic evidence.

**Next:** Use the claim limits when reconciling report headlines in G10.

**Open questions / blockers:** None for G08. Outcome measurements absent from the repository are identified in the assessment.

## 2026-12-05 - Joey G09 public planner reproduction

**Did:** Reproduced the S02 checklist, missing-recording behavior and two scripted planner API cases from clean main. Recorded the [commands and results](../../results/g09-public-reproduction.md), including stale-rebuild recovery and the authorized verification route.

**State:** Public documentation ready for review. G09 remains open.

**Next:** Once G02 clears and G03 publishes, verify the retained comparison in authorized private storage.

**Open questions / blockers:** G03 remains at no-go. Matching S02 planner recordings are unavailable in the checkout.

## 2026-12-05 - G02 freeze preflight

**Did:** Verified the public freeze hashes and case draw, reviewed runner inputs and limits, and published the [G02 verification record](g02-verification.md).

**State:** G02 remains open and G03 is no-go. The public protocol checks passed. The local check found none of the named private inputs.

**Next:** Ask the authorized evaluation custodian for the sanitized input and original-attempt receipt described in the record.

**Open questions / blockers:** Verify the original run configuration, earlier-event memory, exact 25-rule baseline and full attempt ledger. Preserve the frozen failures and identify post-fix reruns by revision.

## 2026-12-05 - Joey G07 recovery and security evidence

**Did:** Verified the published recovery receipts, revision pairs and security denominators. Linked them in the [assessment](../../results/recovery-security-verification.md) and completed the G07 row.

**State:** Rebuilt the 491-attempt summary in memory and ran four focused API regressions. Documentation ready for review.

**Next:** Carry the operating conditions and incomplete-run counts into the G10 report.

**Open questions / blockers:** Private security traces and live recovery cost were outside this verification.

**Integration:** Synced PR #442 with main after #441, retaining the G02 no-go and G08 completion.

## 2026-12-05 - Joey: G01 gap in limitations and challenges (t3/g01-limitation-record)

**Did:** Added the open G01 evidence gap to `docs/limitations.md` and `docs/challenges.md`, with a link to the G01 row in `TASKS.md`. Docs only; G01 stays unchecked.

**State:** Pushed to PR #446, open and not a draft. The PR awaits Tatiana's approval, since both files are hers. Merging it unblocks #444's limitations/challenges box.

**Next:** Ask Tatiana to review and approve PR #446.

**Open questions / blockers:** None for the change itself. The wording of the gap paragraphs is the only judgement call, so Tatiana should check it at approval.

## 2026-12-05 - Joey: G01 partial, current workflow (t3/document-officer-workflow)

**Did:** Recorded under [G01](../../TASKS.md#establish-the-comparison), from published files only, the unobserved workflow, the form's history and current split, counts from club records with their denominators, closure prerequisites and unsupported claims, plus D-231. After review, dropped the separate page and every edit to docs outside the shared logs. Docs only; no private file opened, nobody contacted, no paid run.

**State:** In review. G01 stays unchecked.

**Next:** Someone authorized to use a club's records follows the closure steps under G01.

**Open questions / blockers:** The claims listed under G01, including the stale 33-field count in the evidence ledger, are for their owners to correct.

## 2026-12-05 - Joey G11 presentation check

**Did:** Added [the run-of-show, fallbacks, Q&A and open conditions](g11-presentation.md), linked it from TASKS and the rubric map, added office-hours Q9 and the detector wording limit.

**State:** Docs only. Synthetic and offline checks are listed on the page. No human rehearsal, production or provider check. G11 remains open.

**Next:** Christophe: apply the corrections under "Do not say". Team: rehearse with a timer and fill the rehearsal record.

**Open questions / blockers:** Written poster confirmation (Q9). The instruction detector misses the hostile sentence in the walkthrough (Tatiana).

## 2026-12-05 - Joey G11 review fixes (PR #445)

**Did:** Stated the trusted OSA mail exception in limitations and the Q&A. Added F-468 (reworded instruction not flagged, strict xfail in `tests/security/`) and F-469 (demo check timeout), and a challenges entry. Fixed the main-limit sources, stopped saying the final comparison never ran (none is published), listed the remaining walkthrough placeholders and added speakers. The G11 design-log row is now D-233, because #443 uses D-232.

**State:** G11 remains open. The detector and the demo check limit are unchanged.

**Next:** Tatiana: approve the new `g11-presentation.md` and decide on the detector wording gap. Christophe: demo check limit.

**Open questions / blockers:** As in the entry above.

## 2026-12-05 - Joey J-44 approval bound to the plan shown (t3/bind-approval-to-plan-content)

**Did:** `approve-plan` now needs `plan_sha256` (returned by `GET /api/events/{id}`) and checks it through `authorize_execution` with a new `ApprovePlanPayload` (contracts 0.16.1); a changed plan gets 409 and a log line, and the calendar receives exactly the hashed tasks. Mail facts never apply by code any more; they wait in Review. Web client, mock and C-54 P21/P22/P24 send the hash. Docs say what still reaches the calendar without approval. D-234, D-235, F-470 to F-473.

**State:** PR open, not merged. Contract change (payload kind added, patch bump).

**Next:** Decide whether OSA-mail deadlines should also wait for a click (the forged-forward path still reaches the calendar for deadlines; see the threat model's residual risks).

**Open questions / blockers:** The event revision is not bumped on task changes; the hash replaces that (D-234 says why). Store `auto_apply` has no caller now; it stays for its F-265 tests.

## 2026-12-05 - Joey G11 outcome

**Did:** Recorded, as confirmed by Joey on 2026-12-05, that the 10-minute presentation has been delivered and the poster requirement is cancelled: TASKS G11 and J-28, [the G11 page](g11-presentation.md) (now marked as preparation), office-hours Q9, the rubric map and the plan.

**State:** Docs only. G11 stays unchecked. The rehearsal record was not filled in.

**Next:** Whoever holds the evidence adds the items listed under G11 in TASKS, or records a dated waiver.

**Open questions / blockers:** No instructor confirmation of the cancellation is linked; no rehearsal, fresh case, shown recovery or fallback is recorded. Christophe's files under `web/` and `docs/demo-script.md` still describe rehearsal, presentation or poster work as ahead; they were not edited.

## 2026-12-05 - J-44 deadline review and contract sync

Dated mail deadlines now wait in Review (D-236, F-474). Plan approval uses contract 0.16.2 after the trace merge. Repeat-event publication and already-approved plan edits still need an explicit decision on the hash boundary.


## Joey G01 cabinet workflow evidence

**Did:** Added [workflow evidence from five selected case records](../problem.md), updated G01 and the evidence and rubric records, corrected the current form count to 52 and recorded D-244.

**State:** Workflow evidence revised after privacy review. G01 remains open.

**Next:** Find a dated handover and compare the proposal trail with the OSA email thread and a complete filing-period register.

**Open evidence gaps:** Formal returns, paperwork hours and period-wide frequency are unverified.
## 2026-12-05 · Joey (AI assistant) · grader findings on engineering quality and reproduction (G09)

**Did:** The failure-matrix check reads every row; 13 dangling references and the unproven or unreadable rows fixed
(F-478, D-238). Added `make eval` (F-479). Fixed the C-54 old-bug replay (F-480). Corrected setup commands and stale
counts in the README and docs (F-481). Left `docs/capabilities.md`, `docs/contracts.md`, F-08 to F-11, the approval
path and the threat model to the parallel PRs.

**State:** In review. `docker compose up` was not run here (Docker Desktop would not start); the container workflow
covers it. `docs/contracts.md` still states schema 0.14.1 while the code is 0.16.0.

**Next:** Split `src/clubops/api/app.py` (over 3,200 lines) once the open branches that edit it are merged.

**Open questions / blockers:** None.

## 2026-12-05 - Christophe continuing Joey J-44 for submission

**Did:** Synced #454 with main, retained both shared-log histories, corrected API limits and Gmail scope documentation, and fixed deadline-list interception in HTTP and rehearsal fixtures (D-243, F-486).

**Validation:** Five previously failing desktop Review browser cases passed in 13.3 seconds. Full local make check omitted at the user's explicit request to avoid long tests before submission; full CI must pass before merge. Local shared node_modules produced Vite font allow-list warnings.

**Next:** Inspect fresh CI and complete the existing recurring-event / approved-edit approval-boundary audit before merge. Runner thread linked in the handoff was unavailable on this machine; no duplicate runner branch or paid Freeze 4 run started. G02/G03 remain open; no new evaluation results claimed.

## 2026-12-05 - J-44 CI reference repair

**Did:** The fresh CI ran 1,820 passing tests at 94.50% coverage and failed only the strict failure-matrix reference check. Updated F-266 and F-316 to the replacement approval/Review tests and aligned F-316 wording with the required human decision. No runtime behavior changed.

**Validation:** Focused failure-matrix check run locally; full suite left to CI per submission-time instruction.

## 2026-12-05 - Christophe continuing Joey G01 submission sync

**Did:** Resolved #457 against main by retaining both handoff entries. Verified original unsanitized commit `f194c7120566a559b9dcc3e01a49ce3e4825cf19` is not an ancestor (git merge-base --is-ancestor returned 1). Original #456 stays outside the merge path.

**State:** G01 remains open for dated handover and representative filing-period measurement. No new private records read or published. Full local tests omitted per the submission-time instruction; use fresh CI before merge.

## 2026-12-05 - J-44 sync after G01 merge

**Did:** Merged main after #457 landed as c1065ea. Retained the sanitized workflow evidence and both handoff histories; preserved the J-44 CI fixes and corrected stale mail-deadline wording in challenges.

**Validation:** Task validation, conflict-marker scan and whitespace check. No runtime changes or long local tests. Fresh CI remains required; the existing calendar approval-boundary audit remains open.
