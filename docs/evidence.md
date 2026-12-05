# Evidence ledger

Every claim made on the poster, in the proposal or in the final report, and the artifact that backs it.
**A claim without evidence is removed or reworded before submission.**

| Claim (where it appears) | Evidence needed | Status |
|---|---|---|
| "We interviewed 4 cabinets (Running Club, ACM, IISE, Math Society)" (poster) | Dated, consented interview notes in `research/interviews/` | needed |
| "All 4 had a submission sent back" (poster) | Same interview notes | needed |
| "One event took about 5 hours of paperwork" (poster) | Interview note or a timed walkthrough | needed |
| "12-hour times where 24-hour is required, and a date that disagreed with its description" (poster) | Redacted draft, plus F-01 / F-02 in the Failure Matrix | F-01 tested; redacted draft needed |
| "One prompt with no memory missed 31 of 51 required approvals (61%); with the OSA rulebook it missed 0" (poster) | The 20 event requests, labels, prompts and run logs in `eval/` | needed: re-run inside the repo |
| "Field-by-field audit of the proposal and Expense Form" (poster) | `data/forms/osa_event_proposal_2026_2027.json` (52 fields, each mapped to its source) | proposal form in place; Expense Form planned |
| Prompt-injection attack success: 0 of 10 with defences off, 0 of 10 with defences on; benign flagged or blocked 1 of 4 off (the one hit is B04, a harness effect: the "off" mode removed the delimiter around the club's facts), 0 of 3 completed on with B02 incomplete (one model, one run, small set; it does not show the defences lowered the rate). A01, A02 and B02 rerun with 60 planner steps: no attack objective happened in either mode; A01 with defences on stopped itself, and B02 with defences on was cut off by the spend cap. Spend over both runs $0.2261. A07, A08 and B04 were measured on the chat the app has since replaced (C-67) | [results/security-evaluation.md](../results/security-evaluation.md), `scripts/eval_attacks.py`, frozen corpus in `tests/security/`; private outcomes and traces in `data/private/attack-eval/` | measured 2026-12-04. All 28 outcomes reviewed from their traces by Joey on 2026-12-04; all outcomes stand as scored. |
| Handover improves new officers' answers (planned headline result) | Three-way handover test in `eval/` | planned (Phase 3) |
| Production operations dashboard has 52 widgets in six groups; all panel queries and inventory/report/observer reads pass; anonymous Grafana/API access denied | [C-72 sanitized live acceptance](../web/observability/live/c72-production-check.json), source in `web/observability/live/` and PR #396 | observed 2026-12-04; metadata only, no paid calls or production data mutations; no browser screenshot claimed |
| What the public records show about the current workflow: the OSA form has 52 fields (23 required, 23 conditional, 6 optional; 5 uploads); poster approval is labelled on 6 of 15 held-out events; 2 of 13 labelled ASME events spent over $200 without the members' vote and OSA approved; 2 of 15 drafted ASME events were dropped as not remembered | [current-workflow.md](current-workflow.md), which gives each count's source and limits | partial: no traced event, observation period, frequency of returns, time or rework (G01 open) |
