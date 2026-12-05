# Current officer workflow: what the records show (G01)

Written 5 December 2026 from files already in this repository (main `b208bfdb`).

**G01 is still open.** No record available for this write-up traces one real event from its request to its handover, or counts how often officers redo work.

## Method and limits

- Sources are public repository files only: the rulebook, the transcribed form, the evaluation records, the design and evidence logs, the task list, the failure matrix, the README and the walkthrough pages.
- The private event tables, proposals and expense forms those files describe are not in Git and were not opened.
- Nobody was interviewed, observed or contacted for this write-up.
- Figures about real events were already published as aggregates or anonymous event codes. This page adds no new detail about a person or an event. The private permission records ([data-provenance.md](data-provenance.md)) were not checked.

## The workflow as written (not as observed)

This is what the published rules require. It does not show what any officer did, in what order, or how long it took. Rule IDs refer to [`data/rulebook/aub-rules.json`](../data/rulebook/aub-rules.json), where each rule cites its source. The list is a selection by stage, not every rule.

| Stage | What the rules require | Rule IDs |
|---|---|---|
| Request | No rule or record says how an event request reaches an officer | none |
| Proposal | OSA Event Proposal for every event, at least 2 weeks ahead (working days); 6 weeks for major events; adviser approval | `kh-aub-proposal`, `kh-aub-major-event`, `kh-aub-adviser` |
| Money | Expense form approved before any commitment; over $200 a recorded majority vote of members; a document per sponsor | `kh-aub-expense-form`, `kh-aub-majority-vote`, `kh-aub-sponsor-document` |
| Bookings and conditional papers | As the event needs: room or Hostler booking, guest list, safety recommendation, speaker details | `kh-aub-room-booking`, `kh-aub-hostler-booking`, `kh-aub-non-aub-guests`, `kh-aub-safety`, `kh-aub-speakers` |
| Publicity | Posters stamped before posting, flyer distribution approved in advance | `kh-aub-poster-approval` |
| Records after approval | Key documentation and approved records go to Student Life and Activities within one week of approval | `kh-aub-records-within-one-week` |
| After the event | Receipts within 1 week (rejected after 4); Post-Event Impact Report | `kh-aub-receipts`, `kh-aub-impact-report` |
| Handover | The rulebook has no handover rule | none |

### The team's own description

The repository also describes how officers work today. These are the team's statements, with no cited observation or note behind them:

- [Professor walkthrough](../web/PROFESSOR_WALKTHROUGH.md), Part 1: a president plans from memory, old WhatsApp messages and the OSA rules PDF, copies answers into the proposal form by hand and asks last year's officers what was forgotten. It also says OSA sends the proposal back when something is missed; no record of that is cited.
- [README](../README.md), "The problem": know-how lives in old chats and in people's heads, and leaves when they graduate.
- [Handover test protocol](../eval/handover-test.md) (D-74, D-82): a new Running Club cabinet receives the cabinet group chat, the members group chat and the club's files, without private one-to-one chats. The test was not run.

### Size of the main form

Counted from [`data/forms/osa_event_proposal_2026_2027.json`](../data/forms/osa_event_proposal_2026_2027.json), version 2026-2027:

- 52 fields: 23 always required, 23 required only under a condition, 6 optional.
- 5 of the 52 are file uploads.
- By the project's own source mapping: 37 come from the event, 6 from the person submitting, 5 are attachments, 3 come from the club profile and 1 is typed by a person.

This is the length of the form, not time spent on it.

## Counts from real club records

None of these measures rework or time. The public files do not give the dates of the past events, so **no observation period can be stated**; the dates below are when the records were labelled or amended.

| What was counted | Count / denominator | Source | What it does not show |
|---|---|---|---|
| Held-out events whose answer key needs poster approval | 6 / 15 (Running Club 2 / 6, ASME 4 / 9) | [final thresholds](../eval/final-thresholds.md) section 3, 4 Dec | A label, not an observed submission. The Running Club president rechecked only the poster label, on the held-out events that had it (6 kept, 4 dropped), ASME events included |
| ASME events that spent over $200 without the members' vote the rulebook asks for, and OSA still approved | 2 / 13 labelled events | [FROZEN.md](../eval/FROZEN.md), Freeze 2, 4 Nov | A gap between the written rule and practice, not a return or rework. The number of events over $200 is not published, so this is not a violation rate |
| Drafted ASME events dropped as "not remembered" | 2 / 15 | [FROZEN.md](../eval/FROZEN.md) Freeze 2; [TASKS.md](../TASKS.md) T-35 | Labelled by one president. The record does not say what was not remembered, whether a written record existed, or what it cost |
| Know-how facts in Running Club cabinet-chat episodes | about 30 facts in 40 episodes | [design log](design-log.md) D-40 and D-37, 21-22 Oct | An approximate figure whose counting method is not recorded. The episodes were chosen mostly for likely know-how, not at random, and the labelling plan was dropped (D-44). It says nothing about loss at handover |

The ASME labels began as a written guess that the ASME president corrected; items they did not edit were kept as guessed, at their request (Freeze 2). Treat the ASME rows with that in mind.

One case of a wrong rule is recorded, with no frequency. [Design log](design-log.md) D-11: on 15 October a rule stated verbally was overruled by an AUB office. The log records no resulting rework.

Two form errors are also recorded as "seen in a real draft": times in 12-hour form on a 24-hour field ([failure matrix](failure-matrix.md) F-01) and an event date that disagreed with the description (F-02). The records do not say whether this was one draft or two, or how many drafts were examined. Nothing says a draft was submitted or sent back.

Raw material exists but has not been counted for this purpose. Freeze 1 records 19 past Running Club events labelled privately (T-01: 2 more were dropped), and T-35 records that the ASME president sent 4 proposals (screen recordings) and 12 expense forms.

## Not measured

| Question | Numerator | Denominator | State |
|---|---|---|---|
| How often is a submission sent back? | none | none | No record of a return in the sources read |
| How much work is redone after a return? | none | none | Not recorded |
| How long does one event's paperwork take? | none | none | No timed walkthrough (T-29 is `todo`) |
| How often is know-how lost at handover? | none | none | The handover test was not run (T-33) |

Statements that these sources do **not** support, and that should not be presented as findings:

- "All 4 cabinets had a submission sent back", "We interviewed 4 cabinets" and "about 5 hours of paperwork": all three are marked `needed` in the [evidence ledger](evidence.md).
- That small mistakes or omissions get a submission sent back, as the [README](../README.md), the [professor walkthrough](../web/PROFESSOR_WALKTHROUGH.md) and the [video script](../web/WALKTHROUGH_PREP.md) say: no return record is cited.

## What would close G01

Someone already authorized to use a club's records would need to do this from records that exist. Estimates from memory must be labelled as estimates.

1. **One event, traced.** For one event with permission recorded privately: the dated request, each form and attachment submitted, each reply, each revision and what was handed to the next officer. Publish stages and elapsed days without names, messages or files. Mark any stage with no record as missing.
2. **A stated period.** Choose it before counting, and count every event in it, so the denominator is not only the events that went wrong.
3. **Counts.** Events in the period; submissions made; submissions returned; resubmissions; reason for each return, grouped; events with no usable record.
4. **Time or rework.** Count revisions or fields changed from versions that exist. Give minutes only where they were recorded.
5. **Provenance.** Record type, date range, who counted, what was excluded and why.
