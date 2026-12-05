# Secondary evaluations, 5 Dec 2026 (counts only)

Runs made on Tatiana's PC from a local checkout at commit 37091958 (not main), model anthropic/claude-haiku-5.5, live. Private inputs and sheets stay in `data/private/`.
**Who rated:** the learning ratings and the chatbot-baseline marks were filled by Claude Opus 5.5 at Tatiana's request (model-judged, not human-rated, an exception to D-152). For the scope reference labels, see the scope section.

## Learning (taught fact reused later)

- Set: 10 new cases (N01-N10) written on 5 Dec by the wrap-up agent from real club chats, with facts not yet in the store: 5 by chat, 3 by forwarded e-mail, 2 by the after-event route (run as source kind `retrospective`). This is **not** the frozen L01-L10 set, which was not found on the PC.
- Each case runs in its own empty sandbox store, with sandbox approval.

| Metric | ClubOps after teaching | Before teaching (baseline) |
|---|---|---|
| Fact saved correctly | 8 of 10 (2 no) | n/a |
| Later answer correct | 8 of 10 (2 no) | 0 of 10 already known |

- By route: chat 4 of 5, e-mail 2 of 3, after-event 2 of 2.
- The 2 misses (one chat, one e-mail) proposed nothing that could be approved ("approval" error). That is a model result, not a script failure.
- Cost $0.0071 in all, about $0.0009 per successful case.
- Reading: when a fact is taught and approved, the next answer uses it. About 1 in 5 taught facts were not picked up at all.

## Scope labeller (rule sorted as event, club or both)

- Labeller run on a copy of the store: 59 shared rules sorted (28 event, 28 club, 3 both, 0 unsure). Cost $0.0017.
- Reference: a fixed random sample of 30 (random.Random(503)), hand-labelled by the club president using a short written guide (a rule of thumb and a note on each rule).

| Metric | Labeller | Baseline: all "event" (before the labeller) |
|---|---|---|
| Agreement with the president's labels | 28 of 30 | 16 of 30 |
| Event and club swapped | 0 | 12 club and 2 both rules labelled event |
| Disagreements | 2, both "both" vs "club" (general conduct rule; mid-year evaluation plus impact-report deadline) | n/a |

- Reading: the labeller never put a club-running rule onto events, which is the failure that used to add 60+ tasks to a plan. The only disagreements are about "both".

## Not measured this time

- **Handover questions:** no separate 10-question set was ever frozen. See the chatbot baseline section below.
- **Capture (D1):** the episodes and labels were not on the PC. Precision, recall and quote grounding were not measured.
- **Proposal drafts:** dropped on 5 Dec.
- **Inbox and calendar:** Joey's part.

## Chatbot and handover: plain-Haiku baseline with no memory (added 5 Dec, 23:50)

- Same frozen question file as the 24 Nov chatbot test: `chatbot-questions.csv`, amended Freeze 1, sha256 `bc880d81…3473` (checked). There are 40 questions: Q14 was removed by the 25 Nov amendment, and Q18 is excluded as in the chatbot test. 29 have a known answer and 11 should get "not sure".
- Plain Haiku 5.5 gets one call per question with no club facts. The system prompt names the club and allows "not sure". Cost $0.0028. Q02 and Q37 were cut off at 300 tokens, which counts as a script failure, so both were rerun once at 1,200 tokens.
- Answers were marked by Claude Opus 5.5 (model-judged), using the same categories as the chatbot test.

| System | Known-answer questions | Correct | Partly | Wrong | Said "not sure" | Unknown questions answered "not sure" | Invented |
|---|---:|---:|---:|---:|---:|---:|---:|
| Plain Haiku, no memory (5 Dec) | 29 | 0 | 2 | 1 | 26 | 10 of 11 | 1 |
| ClubOps, enriched store (24 Nov, president-marked) | 30 | 13 | 1 | 0 | 16 | 11 of 11 | 0 |
| ClubOps, real approved store (24 Nov) | 30 | answered 8 | | | | | |

- The 24 Nov run counts Q14, so its known-answer total is 30 and the baseline's is 29.
- Reading: without the club's memory the model knows none of these club-specific answers. When it does answer, it guesses (a wrong sponsor rule; a lead time and a film-licence reason that are not the club's). The ClubOps answers come from the stored facts.
- **Handover questions:** the 10-question handover set was meant to be drawn from this same frozen file, but the 10 were never selected or frozen. Handover answer correctness is therefore read from this table. The blinded volunteer study (time saved, old chats vs ClubOps, `eval/handover-test.md`) was not run.
