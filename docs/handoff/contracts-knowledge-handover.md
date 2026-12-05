# Handoff log — Contracts, knowledge base, handover

Owner: Tatiana Nohra. Covers `src/clubops/contracts/`, `capabilities/registry.py`, `capabilities/runner.py`, `knowhow/`, the five ADRs, and the handover capabilities (`build-handover`, `plan-interview`).

See `docs/handoff/TEMPLATE.md` for the entry format. Append new entries at the bottom.

```
## 2026-10-06 — Tatiana (PR #1, feat/contracts-and-core)

**Did:** Built the whole contracts-first foundation: all contract models (common, knowhow, handover, event, club, forms, rules, planning, approvals, sponsors), the 12-entry capability registry, the runner, the knowledge store with verified-write semantics, the deterministic capabilities (validate, plan-backward, approve, build-handover, gap-detection fallback), the OSA form data file, schema/docs generation, the five ADRs, the Failure Matrix (34 rows) with a test that checks it against real test functions, the evaluation protocol doc, and CI (lint/types/tests/schema-drift + dependency audit). 93 tests passing, ~94% coverage.

**State:** Pushed, PR #1 open against `main`, both CI checks green. Not yet reviewed or merged — needs a teammate's approval per `CONTRIBUTING.md` before it can land. `main` currently only has the README stub.

**Next:** Get PR #1 reviewed and merged first — Christophe and Joey's areas (capture/evaluation, event packet) both build directly on these contracts, so nothing else should branch off `main` until this lands. After merge: start on `capture` and `plan-interview`'s agentic implementations (currently only contract-tested, not implemented), and start collecting/labelling real AUB Running Club chat history for the evaluation sets, per the "labels before systems" rule in `eval/README.md`.

**Open questions / blockers:** `suggest-replacement` and the sponsor contracts are still marked provisional (v0.0.1) — they may change once real sponsor-history data shapes it. The Expense Form (separate from the 33-question OSA proposal form) isn't modelled yet at all; flagged in `docs/evidence.md` as an open gap, not yet assigned to anyone.
```

```
## 2026-10-12 — Tatiana, with Claude (fix/core-integrity)

**Did:** PR #1 squash-merged into main (no teammate review; branch protection is unavailable on a free private repo). Fixed four core bugs found by probing, each with a failing-first regression test and a Failure Matrix row (F-35 to F-40): (1) verify now trusts only the queued proposal, so a request can't swap content or drop injection flags under the same id, and a refused decision leaves the proposal queued; (2) the runner scopes every `club_id` anywhere in a request (apply-rules, draft-proposal, plan-backward were unscoped), with a test requiring every request type to name its club; (3) the runner now runs a supplied fallback after retries or on budget_exceeded (result marked degraded), discards attempts slower than policy.timeout_s, and sums tokens/cost over every attempt; (4) an accepted contradiction that reuses the loser's id becomes its next version instead of a duplicate v1. F-08 and F-17 reworded to match what is actually enforced. `ReplacementRequest` gained `club_id` (provisional, suggest-replacement 0.0.1 -> 0.0.2).

**State:** `make check` green locally (108 tests, 93% coverage). Pushed as `fix/core-integrity`, PR open against main. The old `feat/contracts-and-core` branch still exists on GitHub; delete it from the merged PR page.

**Next:** Build the model client layer (central config from `.env`, one client that validates output against the contracts and raises CapabilityError with usage attached, record/replay cassettes, per-packet budget that raises BUDGET_EXCEEDED). Every agentic capability plugs into it, and it closes F-34. In parallel (human, not code): export Running Club chats and record consent, so D1/D5 can be labelled and frozen before capture/intake are written.

**Open questions / blockers:** The runner's timeout check discards late answers but cannot interrupt a running call; the model client must set its HTTP timeout from the policy. A `ValidationError` raised directly by a capability still loses that attempt's usage; the model client should catch it and re-raise as MALFORMED_MODEL_OUTPUT with usage. Fallbacks are passed per call (`run(..., fallback=...)`); each agentic capability should ship its fallback function next to it.
```

## 2026-12-02 - Team grading follow-up (T-64)

**Did:** Added the T-64 work package, effort estimate, verification steps and evidence requirements to [TASKS.md](../../TASKS.md#t-64-measure-planner-acceptance-and-publish-the-application-report).

**State:** Assigned for implementation. Acceptance checks and final evidence are pending.

**Next:** Use the existing handover protocol with a fresh officer; if unavailable, record the blocker and limit the continuity claim.

**Open questions / blockers:** Begin with synthetic data. Record any unavailable officer, private labels or provider access in the final report. Each owner should bring one measured result, one technical decision and one observation that would change their recommendation to the joint rehearsal.

## 2026-12-03 - J-31 original document library

**Did:** Implemented private original retention and authenticated downloads, exact-version source links, retained checked email attachments/embedded MIME images and one-time backfill, explicit logo selection, and extraction recovery. File bytes and metadata commit together in per-club originals/*.db libraries. Settings, Knowledge details and source chips expose the originals; the onboarding upload check now agrees with the 10 MB/PDF support. Unsupported reading keeps the file with an explanation; transient failures offer retry. D-207/D-208, F-414 through F-420. User explicitly authorized the cross-owner backend/inbox/web work.

**State:** API contract v1 is in PR #326; implementation is on its dependent branch. Twelve original-storage tests plus the existing Gmail/CLI cases passed (27 focused tests). Permission/storage/matrix run passed 84 tests before the final storage-error case was added. Real local API browser tests passed on desktop and phone, including an interrupted-read retry, unreadable PDF download, explicit logo selection and reload. No paid model calls, production writes, deployment or real inbox fetch in this feature's verification.

**Checks:** Full make check initially reported 1434 passed, 1 skipped, seven native Windows /usr/bin/env deployment-test failures and one missing new-route entry in the permission-test table. Both new routes are now listed and the 84-test permission/storage/matrix rerun passed. Lint, strict types, formatting, task validation and schema drift checks passed separately. Final-head CI is required. Final web check passed with 186 unit tests, 43 tooling tests, lint, type checks, formatting and production build. The spreadsheet price-list regression also verifies that its approved facts link to the retained XLSX version.

**Next:** Review contract #326 with Tatiana and Christophe, then review the implementation and merge it into the contract branch first. Verify deployed upload/download, intended Gmail attachment backfill and logo selection after an explicitly approved deployment.

**Open questions / blockers:** Existing discarded upload bytes cannot be recovered from extracted text; re-upload them. Attachments can be backfilled only while their checked email remains in Gmail. No OCR, malware certification, automatic retention purge or individual-file removal UI. Originals have no application-layer encryption. Store and back up the runtime directory privately. The selected logo is displayed in Settings and downloadable; OSA form submission remains manual.

## 2026-12-03 — Joey, with Claude (`feat/c55-live-handover-interview`, J-36)

**Did:** fixed five problems in the live handover interview from #345 (D-220, F-450 to F-454) without changing its design, and added `web/e2e/handover-interview-live.spec.ts`, which runs the flow against the real local API.

**State:** committed and pushed, PR open for review. Not merged, not deployed. Synthetic people and a scripted model only.

**Next:** backend owner review. Then decide whether #321's remaining asks are wanted: model-written follow-up rounds, resumable sends, a cost-limit state, Review progress on the page and showing saved answers.

**Open questions / blockers:** none for these fixes.

## 2026-12-04 - Tatiana, with Claude (`feat/handover-invitations`, T-65)

**Did:** handover is now an invitation (D-397, F-392): invite e-mail, accept page, outgoing officer notice and Leave, beta test-user list, operator routes, `docs/dashboard-spec-handover.md`. Backend in `src/clubops/api/invites.py`; web changes are small additions to the handover page, the shell notice and a public `/accept-invite` page (Christophe to review the web part).

**State:** full Python checks and web checks run locally; `web/e2e/turnover-live.spec.ts` was updated but not run here. Not deployed. Invitations are e-mailed through J-39 (`GmailService.send_notice`); the beta check needs `CLUBOPS_BETA_TEST_USERS`.

**Next:** deploy, then try one invite end to end with a second Google test user.

**Open questions / blockers:** none.

## 2026-12-04 - T-65 instant handover and signed-out invite links

**Did:** Moved the invitation route outside the workspace session provider. Verified sign-in completes a current invitation and starts the successor's session. The login fallback skips past club requests while an invitation is active.

**State:** Local desktop and phone tests reproduce the original redirect and pass with the fix. The synthetic successor has a previously rejected club request and takes the role on acceptance. Focused Python handover checks pass. Production verification remains pending.

**Next:** Review the backend and web changes together and verify a fresh invitation on the deployed build after deployment approval.

## 2026-12-05 — Joey, with Claude (`t3/1026cc71`, J-46)

**Did:** contract 0.16.1: `TraceMeta.run_id`, planner `request`/`tool`/`run` trace lines, refusal reason codes, `scripts/show_run.py` (D-240, D-241, F-482 to F-485).

**State:** PR open; not merged, not deployed. Scripted provider and synthetic data only.

**Next:** after deployment, print one real run's timeline from the club's `traces.jsonl` and record what it shows.

**Open questions / blockers:** a build older than this cannot read the new lines (see limitations); a new `Refused(...)` raise should pass a `code=`, otherwise its trace reason is just `refused`.
