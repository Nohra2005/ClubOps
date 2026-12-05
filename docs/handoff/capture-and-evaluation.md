# Handoff log — Capture from chats/emails, evaluation datasets

Owner: Tatiana Nohra (since 2026-10-21, D-08; previously Christophe El Chabab). Covers the `capture` capability (turning untrusted chat/email text into know-how proposals), and the evaluation datasets/harness in `eval/`.

See `docs/handoff/TEMPLATE.md` for the entry format. Append new entries at the bottom.

No entries yet — `capture`'s contract (`CaptureRequest`/`CaptureResult` in `src/clubops/contracts/knowhow.py`) and its slot in the registry exist and are contract-tested, but the capability itself isn't implemented. Start your first entry here once you begin.

## 2026-10-21 — Tatiana Nohra, with Claude (feat/model-client-and-redaction)

**Did:** Prepared the first D1 labelling pack: 40 cabinet-chat episodes (6 h silence split, D-17), redacted (D-09 plus links, D-36), selected by a fixed-seed script (D-37). Wrote `eval/d1-labelling-guide.md`. Pack and empty label sheet are in git-ignored `data/private/d1/`.

**State:** Docs only, no code changed. The episode script is a throwaway prep script; the tested parser is step 2.

**Next:** Tatiana labels 5 episodes, calibration check, then the remaining 35. Freeze the hash in `eval/FROZEN.md` before any capture code.

**Open questions / blockers:** Only `cabinet.txt` is on disk so far; members-group, tala-dm, triathlon and presidents chats still need copying into `data/raw/chats/` (presidents chat: only OSA staff messages, D-15). D-36 to D-39 are proposed, awaiting Tatiana.

## 2026-10-22 — Tatiana Nohra, with Claude (chore/team-plan)

**Did:** Scope settled (D-40 to D-49). The 40-episode chat labelling is dropped; evaluation is now the past-events test (21 events drafted in the private `clubops-raw/eval/d5-events.csv`), a 30-question chatbot test and a learning test. Added `TASKS.md`, `AGENTS.md`, `docs/plan.md`, `docs/calendar-contract.md`, `scripts/tasks.py`.

**State:** `make check` passes. Branch `chore/team-plan` pushed, PR to open.

**Next:** T-01 (correct the past-events table), then T-02, T-03.

**Open questions / blockers:** D-36 and D-38 still need Tatiana's OK. T-33 (handover test) keep or drop by 8 November.

## 2026-10-22 — Tatiana Nohra, with Claude (feat/model-client)

**Did:** Built the model client (`src/clubops/model/`): any OpenAI-compatible provider, replay/record/live, schema validation, cost per call, per-plan budget ($0.05, 8 steps). 19 tests on a fake provider; failure rows F-41 to F-46; D-52. Running Club tests frozen (eval/FROZEN.md).

**State:** `make check` passes (135 tests). Branch `feat/model-client` pushed, on top of `chore/team-plan`.

**Next:** T-11 redaction, then T-12 storage, T-13 contract changes. API key from the professor needed only from T-14/T-17.

**Open questions / blockers:** Which provider the professor's key is for; confirm it doesn't train on inputs (D-03).

## 2026-10-22 — Tatiana Nohra, with Claude (feat/redaction)

**Did:** `src/clubops/redaction.py`: hides links (keeps site name), e-mails, AUB IDs, Lebanese and international phones; leaves money ranges, dates, times, prices, distances, CRN alone. 29 tests on made-up data; private check on the real cabinet chat found nothing personal left. Failure rows F-47 to F-50.

**State:** `make check` passes. Branch `feat/redaction` pushed.

**Next:** T-12 SQLite storage, then T-13 contract changes.

**Open questions / blockers:** D-36 (hide links) and D-38 (French) still "proposed": Tatiana to confirm. Standalone AUB usernames not caught (F-50).

## 2026-10-22 — Tatiana Nohra, with Claude (feat/sqlite-store)

**Did:** SQLite storage behind the existing store (`knowhow/backends.py`): memory, single file, and split layout (`general.db` + `clubs/<club>.db`); full-text search (`store.search`). All 20 store tests run on all three backends; 7 new tests (restart, club separation, search, rollback). F-51 to F-54, D-53, ADR 0004 updated.

**State:** `make check` passes (212 tests). Branch `feat/sqlite-store` pushed.

**Next:** T-13 contract changes (not-sure answers, agent runs, event status, calendar items, drafts, contacts, assets, event history + their tables).

**Open questions / blockers:** F-54 (two files, no shared transaction) left as a known limit.

## 2026-10-22 — Tatiana Nohra, with Claude (feat/contracts-v0.2)

**Did:** Contracts 0.2.0 (D-54): Answer with `ask`/`look_in`; agent run; calendar item; draft; event status and history; contact; asset. New provisional capabilities `plan-event`, `draft`, `calendar-items`; `ask` 0.2.0. Directory store (contacts, assets, events) in the shared/club SQLite files. Schemas regenerated. F-55 to F-60.

**State:** `make check` passes (233 tests). Branch `feat/contracts-v0.2` pushed; PR should carry the `contract-change` label.

**Next:** tell Christophe (UI examples updated to the new fields; `schemas/` is the source of truth) and Joey (`schemas/calendar-items.*`, `schemas/draft.*`). Then T-14 planner agent (needs the API key soon) or T-15 rules.

**Open questions / blockers:** none.

## 2026-10-23 — Tatiana Nohra, with Claude (feat/planner-agent)

**Did:** T-14 planner agent in `src/clubops/agent/` (D-63): `planner.py` (loop, tools, guard rails, prompt `planner-v1`), `rules_check.py` (plain-code rule check until T-15), `runs.py` (runs saved in the club file). 19 tests with a scripted model, plus one through the real model client with a fake provider. F-80 to F-86.

**State:** `make check` passes (284 tests). No recordings yet: a real run needs the API key (record once, then replay for free).

**Next:** T-15 (model-judged rules, approvals, deadlines) and T-16 (proposal draft as a new tool). Web API endpoints /events/plan, /runs/{id}, /runs/{id}/answer can wrap `Planner.start/answer/keep_going` + `RunStore`.

**Open questions / blockers:** API key for recorded runs.

## 2026-10-23 — Tatiana Nohra, with Claude (feat/planner-tools-v2)

**Did:** Planner tools 8 → 6 (D-64): past events folded into search-memory, check-calendar removed; prompt `planner-v2`. Deadlines on AUB holidays move to the day before (`agent/holidays.py`, 2026-27 list). `ClubProfile.kind` (club/society) and `faculty`; contracts 0.2.1, `draft-proposal` 0.1.1. ASME material (4 proposals, 12 expense forms) summarised privately in `clubops-raw/asme/`.

**State:** `make check` passes (300 tests).

**Next:** T-15 rules; ASME test events (T-36).

**Open questions / blockers:** how event spaces are booked (WebReserve confirmed for West Hall; Green Field unknown); academic calendar (exam weeks).

## 2026-10-23 — Tatiana Nohra, with Claude (feat/planner-tools-v2, continued)

**Did:** T-08 rulebook (25 AUB rules with quoted sources, `scripts/build_rulebook.py`, `scripts/load_rulebook.py`); T-15 rule check: code for facts + one model call for description-only triggers (`agent/rules_judge.py`, prompt `rules-judge-v1`); working-day lead times (`Requirement.working_days`), holidays moved to `clubops/holidays.py`. ASME test events (15) drafted privately. D-65; F-88 to F-92. `apply-rules` 0.1.1, `plan-backward` 0.1.1.

**State:** `make check` passes (315 tests).

**Next:** Tatiana reviews the 25 rules; Alexis fills real approvals for ASME; then T-16 proposal draft (both form versions: 33 and 39 questions).

**Open questions / blockers:** none new.

## 2026-10-24 — Tatiana Nohra, with Claude (feat/backend-api)

**Did:** T-22 part 1: FastAPI app (`src/clubops/api/`: `app.py` routes, `security.py` sessions + members + Google sign-in, `store.py`, `views.py`), `docs/api.md` for Christophe, `scripts/add_member.py`. Planner gained `on_step` (progress saving) and re-planning an existing event. D-67; F-93 to F-98. T-10 to T-15 marked done (merged).

**State:** `make check` passes (331 tests). C-13 unblocked.

**Next:** T-17 chatbot (replaces the placeholder `/api/chat/ask`), T-16 proposal, T-18 learning; deploy (T-25) needs `CLUBOPS_SESSION_SECRET` and the Google client id.

**Open questions / blockers:** Google client id (Christophe + Tatiana); API key for real runs.

## 2026-10-29 — Tatiana Nohra, with Claude (feat/learning)

**Did:** T-18 learning: `src/clubops/learning/capture.py` (extract with quote check, match with known facts, injection flags, outdated-document flag, expense-form price list); API routes `/api/chat/teach`, `/api/events/{id}/after-event`, `/api/documents`; Review cards show merges and disagreements with the known fact. D-73; F-109 to F-115. Added python-multipart and openpyxl.

**State:** `make check` passes (376 tests).

**Next:** T-09 seed the Running Club know-how through these inputs; Joey's J-10 calls `Learner.learn` for e-mails; J-15 chatbot answers from what is approved.

**Open questions / blockers:** the API key, to measure extraction quality on real material.

## 2026-11-24 — Tatiana Nohra, with Claude (feat/t46-calendar-connect)

**Did:** T-46 second slice (D-155): `calendar/connect.py` (encrypted key vault, one-use connect proof, reader-access retry list), `CalendarService` connect/disconnect/per-club drain/reader grants, routes `GET /api/calendar/connection`, `POST` and `DELETE /api/calendar/connect`, `GET /api/calendar/callback`, `POST /api/calendar/share-cabinet`; cabinet add/remove queue read-only access. `SyncQueue.pending` and `drain` take an optional club. `cryptography` added to dependencies (it was already in the lock file). Tests `tests/test_calendar_connect.py`; rows F-322 to F-326.

**State:** Passes with a fake Google. Not tried against real Google.

**Next:** Set the Google client values on the host and add the redirect address in Google Cloud; Christophe adds Connect, Disconnect and a status line to the Calendar screen; then one live connect and one cabinet add/remove with a test address.

**Open questions / blockers:** Google cancels keys of apps in Testing mode every 7 days; publish the app or accept reconnecting weekly.

## 2026-11-24 — Tatiana Nohra, with Claude (feat/t47-gmail-connect)

**Did:** T-47 in-app Gmail (D-156): `gmail_connect.py` (operator-only connect, encrypted key shared with the Calendar vault, free fetch with a 20 second guard), routes `GET /api/inbox/gmail`, `POST` and `DELETE /api/inbox/gmail/connect`, `GET /api/inbox/gmail/callback`, `POST /api/inbox/fetch`. Tests `tests/test_gmail_connect.py`; rows F-327 to F-330.

**State:** Passes with a fake Google. Not tried against real Google.

**Next:** Host settings (`CLUBOPS_OPERATOR_EMAILS`, `CLUBOPS_GMAIL_REDIRECT_URI`, `CLUBOPS_OSA_SENDERS`, `CLUBOPS_INBOX_SENDERS`, optional `CLUBOPS_GMAIL_ADDRESS`); add the redirect address to the "ClubOps inbox" client in Google Cloud; Christophe adds Connect and Fetch to the Inbox screen; one live connect and one fetch.

**Open questions / blockers:** Testing mode still cancels the key every 7 days; renewing is now one click by the inbox owner.

## 2026-11-25 — Tatiana Nohra, with Claude (fix/chat-malformed-and-long-text)

**Did:** After the second chatbot run (30 of 40 right, one error: Q34), a badly formed model reply to a chat question now returns a safe "ask again" answer instead of an error (F-331), and a text over its limit gets a plain 422 message with the limit and the length (F-332). D-157. The Q32 link placeholder is left as it is (several links on one site look the same to the model).

**State:** `make check` result in the PR. No contract changed.

**Next:** Pull main, run the chatbot test once more, report both runs.

**Open questions / blockers:** None.

## 2026-12-01 - T-53 recurring reminders taught in chat

**Did:** Added a Teach the club prompt and grounded extraction for explicit recurring calendar reminders. The candidate goes through Review and keeps the stated audience in its task text and the stated lead time. Plan tasks still use the existing single calendar owner.

**Next:** After release, teach and approve a synthetic reminder, then create a matching event to check the Review and planning flow.

## 2026-12-02 - Team grading follow-up (T-64)

**Did:** Added the T-64 work package, effort estimate, verification steps and evidence requirements to [TASKS.md](../../TASKS.md#t-64-measure-planner-acceptance-and-publish-the-application-report).

**State:** Assigned for implementation. Acceptance checks and final evidence are pending.

**Next:** Freeze the submission SHA and models before the first held-out run. Keep practice reruns and final cases separate.

**Open questions / blockers:** Begin with synthetic data. Record any unavailable officer, private labels or provider access in the final report. Each owner should bring one measured result, one technical decision and one observation that would change their recommendation to the joint rehearsal.

## 2026-12-02 - J-29 Gmail script handoff

**Did:** Joey took over fetch_inbox.py under explicit user authorization. It now uses GmailService.fetch, retaining app-key precedence, reconnect state and existing free intake. A stored revoked key never falls back to the host token. Synthetic CLI regressions cover successful stored/host keys, revoked-key recovery and temporary outage.

**State:** Awaiting checks and PR review. No production changes or private inbox fetches.

**Next:** Review this shared-service/script fix before starting another implementation of the same change.

**Open questions / blockers:** CLI and app need the same data directory and session/token encryption settings.

## 2026-12-03 - J-31 original document library

**Did:** Implemented private original retention and authenticated downloads, exact-version source links, retained checked email attachments/embedded MIME images and one-time backfill, explicit logo selection, and extraction recovery. File bytes and metadata commit together in per-club originals/*.db libraries. Settings, Knowledge details and source chips expose the originals; the onboarding upload check now agrees with the 10 MB/PDF support. Unsupported reading keeps the file with an explanation; transient failures offer retry. D-207/D-208, F-414 through F-420. User explicitly authorized the cross-owner backend/inbox/web work.

**State:** API contract v1 is in PR #326; implementation is on its dependent branch. Twelve original-storage tests plus the existing Gmail/CLI cases passed (27 focused tests). Permission/storage/matrix run passed 84 tests before the final storage-error case was added. Real local API browser tests passed on desktop and phone, including an interrupted-read retry, unreadable PDF download, explicit logo selection and reload. No paid model calls, production writes, deployment or real inbox fetch in this feature's verification.

**Checks:** Full make check initially reported 1434 passed, 1 skipped, seven native Windows /usr/bin/env deployment-test failures and one missing new-route entry in the permission-test table. Both new routes are now listed and the 84-test permission/storage/matrix rerun passed. Lint, strict types, formatting, task validation and schema drift checks passed separately. Final-head CI is required. Final web check passed with 186 unit tests, 43 tooling tests, lint, type checks, formatting and production build. The spreadsheet price-list regression also verifies that its approved facts link to the retained XLSX version.

**Next:** Review contract #326 with Tatiana and Christophe, then review the implementation and merge it into the contract branch first. Verify deployed upload/download, intended Gmail attachment backfill and logo selection after an explicitly approved deployment.

**Open questions / blockers:** Existing discarded upload bytes cannot be recovered from extracted text; re-upload them. Attachments can be backfilled only while their checked email remains in Gmail. No OCR, malware certification, automatic retention purge or individual-file removal UI. Originals have no application-layer encryption. Store and back up the runtime directory privately. The selected logo is displayed in Settings and downloadable; OSA form submission remains manual.

## 2026-12-05 — Joey (t3/preregister-freeze-4-evaluation)

**Did:** pre-registered Freeze 4 (D-242): 10 public synthetic events, key with rationale, protocol and thresholds, hashes in `eval/FROZEN.md`; restored the Freeze 3 planner-change limitation.

**State:** no paid system has been run; only the free `checklist`, as a format check after the files were committed. PR open, not merged.

**Next:** have a person check the labels without opening the planner, then run protocol §4 once on one pinned commit and publish everything under `results/freeze4/`.

**Open questions / blockers:** labels are by an AI labeller, second-reviewed before merge by another session of the same model (one debatable pair added, V06 `MAJOR`); no person has checked them. Any label change before the first run needs a dated amendment and new hashes. Do not use V01-V10 for planner work before the run.

## 2026-12-05 - Freeze 4 Codex label review

Codex re-derived the policy triggers and compared all ten scenarios with the key. The scored codes stay at 86. The rationale records three more debatable pairs, removes two unsupported security pairs from sensitivity analysis, and distinguishes the fundraising clearance from collaboration paperwork. No human reviewed the labels. The new rationale and protocol are recorded in the freeze hashes.

## 2026-12-05 — Tatiana, with Claude (t/secondary-evals-2026-12-05, T-26)

**Did:** ran three small live checks on Haiku 5.5 from Tatiana's PC and published the counts in `results/secondary-evals-2026-12-05.md`. Short notes were added to `results/secondary-capabilities.md` and `results/chatbot-evaluation.md`. (1) Learning: 10 new cases, because the frozen L01-L10 file was not found: 8 of 10 saved and answered, 0 of 10 known before teaching, $0.0071. (2) Scope labeller, run on a store copy: 28 of 30 agreement with the president's labels, against 16 of 30 for all-"event", $0.0017. (3) Plain-Haiku no-memory baseline on the frozen chatbot questions: 0 of 29 correct, $0.0028.

**State:** the learning ratings and the baseline marks were filled by Claude Opus 5.5 at Tatiana's request; the results file says so. Private sheets stay in `data/private/` on Tatiana's PC.

**Next:** capture (D1) was not run because the d1 files were not on the PC. No ten-question handover set was ever selected. Proposal drafts were dropped. Inbox and calendar are Joey's.

**Open questions / blockers:** in the learning run, the two after-event cases were sent as source kind `retrospective` rather than `form`.
