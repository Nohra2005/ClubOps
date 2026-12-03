# Handover interview ? C-55

Product source: Tatiana's handover-interview-spec-2026-12-03.md, supplied by Chris
on 3 December. The live backend is built (src/clubops/api/handover_interview.py); the notes below were written before it
and are partly out of date. The demo mode still uses synthetic fixtures. Frontend view
models and synthetic fixtures are implementation aids, not new backend contracts.

The interaction is a single optional-answer form with one submission action,
clear reasons and sources, honest waiting/failure states, preserved unsent drafts
and in-place follow-ups. Existing role-reference knowledge remains read-only;
only approved answers belong there. Raw code-found gaps are not officer questions.

Design references: [GOV.UK question pages](https://design-system.service.gov.uk/patterns/question-pages/)
(ask only what is needed, explain why, preserve answers/back behavior) and
[WAI form progress](https://www.w3.org/WAI/tutorials/forms/multi-page/)
(accessible progress and completion). The supplied single-page/single-Send flow
is retained; these guides inform interaction details rather than replace it.

## Owner integration questions

- GET /api/handover/{role} currently returns HandoverGuide. Does the interview
  extend that response, or use a distinct route? Existing references must survive.
- Publish start/read/answer sample JSON, permission rules for the assigned outgoing
  officer, durable interview/round identity, saved/skipped answers, pending Review
  and fallback states, and read-back after an unconfirmed start/submission.
- Confirm how the live Turnover page obtains the saved next-term/outgoing roster;
  it currently has no production term-preparation API. A browser-only demo term
  is not server authorization or a production notification.

No paid call, notification, real officer answer or production mutation is needed
for frontend implementation and synthetic acceptance.

## Implemented frontend behavior

- After saving a demo term, each actual outgoing cabinet member has one Start
  handover action. Duplicate starts reuse the open example interview.
- `/handover/interview/:role` shows questions, reasons, valid example source chips,
  optional answer boxes and a single Send answers action. No per-card Send/Skip.
- Unsent answers survive a refresh in that tab. Draft keys separate club, member,
  interview and round; changed question text cannot reuse an old answer. Storage
  failure is explicit and the in-memory form remains usable.
- Accepted batches show their real acknowledged count, then at most two further
  example follow-up rounds. Skipped questions remain open, including when every
  answer is blank. Only the named outgoing member can send in the mock.
- A lost response freezes the same submission identity until a saved-state read;
  failed extraction retains the form and does not advance the round. Review gets
  pending example proposals, never silently approved facts. Contact text is kept.
- Model-failure/cost-stop examples have explicit simple-check wording; the mock
  derives fallback hints from exact synthetic club metadata, excludes AUB scope,
  and does not add a paid allowance. These are not backend planner tests.
- Source chips return to their real originating view with the tab draft intact.
  The interview hides the floating dock, keeps a back link and header navigation,
  and moves keyboard/screen-reader focus to the heading after acknowledged rounds.
- In HTTP mode, the existing approved reference remains functional and raw gaps
  are removed from both screen and download. Turnover exposes real read-only
  current officers, role references and work. No guessed interview request is sent.

## Reproduction

From a fresh checkout with Node 22.12+ and the documented browser prerequisites:

```sh
cd web
npm ci
npx playwright install chromium
npm run check
npx playwright test handover-interview.spec.ts handover.spec.ts
npx playwright test --config playwright.http.config.ts handover-reference-http.spec.ts role-learning.spec.ts
```

Use `PLAYWRIGHT_CHANNEL=bundled` if selecting the installed Playwright Chromium.
The real local API regression also checks the cleaned reference without the raw
gap box: `npm run test:e2e:live -- live-api.spec.ts`. It uses scripted model output,
temporary synthetic storage and no Google configuration/provider key.

Screenshots and intermediate logs are ignored local artifacts under output/.
Browser checks verify interface behavior; they do not establish interview quality,
production extraction, notification delivery or independent human acceptance.

## Verification snapshot

Frontend quality passes: 195 unit tests, 43 tooling tests, strict source and
rehearsal/e2e types, lint/format and production build. Preview plus reference
browser run: 24 passed, desktop/phone, including clean axe scan and keyboard use.
Four actual-local-API approval/reference cases pass. These are author-run
engineering checks using synthetic data, not independent officer acceptance.
The original harness failures and corrected fixture expectations are recorded
in the area handoff and ignored output logs; no model outcome is inferred.

Production interview integration remains pending in [#321](https://github.com/Nohra2005/ClubOps/issues/321).
The typed frontend state at `src/handover/interview.ts` is a view model, not a
request to change the frozen capability contract without its owner's process.
