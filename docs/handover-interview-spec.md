# Handover interview: spec

Status: spec only, nothing built. Decided with Tatiana, 3 Dec 2026. Owners: Tatiana (backend, agent), Christophe (frontend), Joey (reminders, chatbot).

## 1. Goal

When a role changes hands, the outgoing officer answers a few good questions about what only they know. The answers become approved club knowledge for the next officer. The current "Questions for the outgoing cabinet" box is removed.

## 2. Why the old box is wrong (facts on main 91d478f)

| Symptom | Cause |
|---|---|
| "Which role is responsible for 'Impact Report…'?" on AUB-wide policy | `capture.py` never sets `ObligationDetails.owner_role`, so every obligation looks unowned (`knowhow/gaps.py`). AUB rules are not the club's to assign. |
| "How does the club reach West Hall front desk?" | The contact check reads only `contact_ref` and `preferred_channel`. `contact_ref` is unused since D-271 and `person`, `email`, `phone` are ignored. AUB offices are shared facts, not club contacts. |
| "I don't know this yet." on every item | `NotSure` (a chat component) reused for gaps. |
| Same two actions on every item | Fixed strings in `api/handover.py`. |
| Raw check output | `plan-interview` is registered (`registry.py`) but was never built. |

## 3. User flow (one button, one page, one send)

1. **President**, Turnover page: the "Prepare the next term" form already lists officers. After saving, each outgoing officer's row shows one button, **Start handover**. It is the only new button. Pressing it runs the interview planner (section 5) and e-mails/notifies the outgoing officer.
2. **Outgoing officer** opens one page, "Handover: <role>". It shows 5 to 12 question cards, each with the question, a one-line reason, source chips, and one answer box. At the bottom there is **one Send** button. A blank box means "skip". There is no per-card Send or Skip.
3. After Send, the page shows "Thanks. N answers sent." If the model has important follow-ups (max 3 rounds), they appear on the same page in place. When there are none, the page shows "All done".
4. Answers go to Review as interview sources (existing flow). The president approves them with the existing Review screen. Open question for Tatiana: add a single "Approve all from this handover" action, so the president taps once.
5. **Incoming officer**, Role reference page: approved answers appear as normal knowledge. Unanswered questions show under one heading, "Still open from the handover", each as plain text with the officer's name. Nothing else changes on that page.

Button count: 1 new button for the president, 1 for the outgoing officer. The old "Prepare an outgoing note" and per-gap Ask/Look-in actions are removed.

## 4. What the model judges, what code checks

Model (new `plan-interview`, agentic, `rules-judge`-style prompt, grill-me style): reads the role's approved knowledge and decides which questions only the outgoing officer can answer, such as "what would a new treasurer need that isn't written here?". Writes each as one specific question with a one-line reason. After answers, decides if a follow-up is needed.

Code-found gaps (stale over 365 days, contradiction, club relationship with no person/email/phone/channel, obligation with an owner role missing) are hints passed to the model, not shown directly.

Code checks only what it can check exactly:
- every cited item id exists, is current, and belongs to this club; otherwise the card shows "Not covered yet";
- no card cites or asks about an AUB-scope item (scope is a field, not a word list);
- at most 12 questions per round, 3 rounds, no duplicate question ids;
- question text is within the length limit (`InterviewQuestion`, 400/300);
- per-run cost stays under the per-plan cap, with a stop when it is hit.

No word lists, no regex on meaning. Anything from the officer's answers is `Untrusted` data, never instructions.

## 5. Data and contracts

- **Reuse** `InterviewRequest`/`Interview`/`InterviewQuestion` (frozen contract `plan-interview` 0.1.0). Adding `cited_item_ids` and `round` to `InterviewQuestion` is a contract change (bump, `make schemas`).
- **Reuse** the club-setup machinery (`api/setup.py`): durable per-club question progress, extraction outbox, `Learner.capture` (proposals only) under the standard budget, idempotent Review submit, `sources_failed` cannot advance progress. Answers are `SourceKind.INTERVIEW`.
- **New** table `handover_interviews(club_id, role, started_by, started_at, round, status)` and `handover_answers(question_id, text, answered_at)`; skipped = row with empty text.
- **Capture fix (separate small PR):** capture fills `owner_role` only when the source names the role with a verbatim quote and the role is valid; otherwise it stays empty. Obligations with no owner show to the president as "Not assigned to a role yet" with a role picker (Setup or Knowledge page), never as an interview question.
- **Gap fix (same PR):** the contact check counts `person`, `email`, `phone`, `preferred_channel` as a contact, and runs for club relationships only.
- Never drop names, emails, phones or links when storing or showing answers. Only AUB student IDs stay hidden (D-270).

## 6. UI copy

- Turnover button: **Start handover**. Sub-line: "We'll ask <name> a few questions about what only they know."
- Page title: "Handover: <role>". Intro: "A few questions only you can answer. Leave a box empty to skip it."
- Card: question (bold), "Why we ask: …" (small), source chips or "Not covered yet".
- Bottom button: **Send answers**.
- Done: "Thanks. Your answers go to the president to approve."
- Model failure or cost cap: "We couldn't prepare the questions. Try again." Then only the exact code-found gaps, each as a plain question card. Never a made-up model question. Honest limit: "Questions came from a simple check, not the full interview."
- Incoming officer heading: "Still open from the handover".
- Never show "I don't know this yet" on this page.

## 7. Failure modes (each needs a failure-matrix row and a regression test)

1. Model cites a missing or foreign item id: card shown as "Not covered yet", never an invented source.
2. Model asks about an AUB-scope item: card dropped by code.
3. Model returns over 12 questions or duplicates: truncated and de-duplicated.
4. Model or cost cap fails: fallback to code-found gaps, with the honest note above.
5. Officer answer contains instructions: treated as data; capture proposals still wait in Review.
6. Same interview started twice: one open interview per club and role (idempotent start).
7. Extraction fails on Send: answers kept, "Try again" shown, progress not advanced.
8. Outgoing officer leaves without answering: questions remain "Still open" for the incoming officer.

## 8. Acceptance tests

Backend (Tatiana): unit tests for the code checks in section 4; test that an AUB-wide obligation never creates a question; test the contact check with person/email/phone only; fake-model test for follow-up rounds ending at 3; test for fallback on model error; budget stop test.
Frontend (Christophe), Playwright: president starts handover in two clicks; officer sees cards, fills two, leaves the rest blank, one Send; follow-ups appear in place; failure state shows retry and fallback cards; incoming officer sees "Still open"; no "I don't know this yet" anywhere on the page; axe accessibility clean, keyboard-only works.
Reminders (Joey): reminder scheduled on start, cancelled when all answered; chatbot answer lists open questions.
One live run (cost reported before and after) on a synthetic club to check the questions are specific and none is about AUB-wide policy.

## 9. Split of work

| Who | Does |
|---|---|
| Tatiana | `plan-interview` capability and prompt, code checks, capture/gap fixes, tables, endpoints (`POST /api/handover/start`, `GET /api/handover/{role}`, `POST /api/handover/{role}/answers`), contract bump, failure-matrix and design-log rows, live check |
| Christophe | Turnover "Start handover" button, "Handover: <role>" page, "Still open from the handover" heading on the Role reference page, removal of the old gap box and `NotSure` use there, e2e tests, mock API |
| Joey | Reminder to the outgoing officer 3 days after start if questions remain, and on the term's end date; chatbot answer to "what's still open in my handover?" reading the same endpoint |

Order: Tatiana's capture/gap fix, then endpoints and planner, then Christophe against the mock, then Joey.

## 10. Honest limits

- The model can miss a question that matters; the page cannot prove completeness. The UI says "a few questions", never "complete".
- Officers may skip everything; the incoming officer then sees what is still open.
- AUB-wide rules and AUB office contacts are not asked here; they are updated by the operator from official sources.
- The OSA event proposal form is behind AUB sign-in and is out of scope.
