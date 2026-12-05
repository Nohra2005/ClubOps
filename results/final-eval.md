# Final planning evaluation (5 Dec 2026)

ClubOps has two held-out planning evaluations, reported side by side:

- **Freeze 4** (D-242, `eval/heldout-v4-protocol.md`): 10 public synthetic events. Every input, recording and result is published, so anyone can replay it. Its result goes in `results/freeze4/` when the run is published.
- **Freeze 3** (this page): 15 real past events of two clubs, labelled by their presidents. It is the only result on real club events. Its inputs are private, so only an authorized reviewer can replay it. The planner was changed after some of its runs failed (F-730, D-413): the runs this affected are listed below.

Read Freeze 4 for what a reader can check, and Freeze 3 for how ClubOps does on real events.

Counts only. The event texts, the answer key (`final-key.csv`) and the run records stay private (`data/private/`), as in `eval/FROZEN.md`.

## Method

- **Events:** the 15 held-out events of Freeze 3: 6 Running Club (E06, E07, E08, E13, E17, E19) and 9 ASME (A01–A07, A13, A15). None was used while ClubOps was built.
- **Systems:** each event was planned by four systems on the same text and the same model, Claude Haiku 5.5 through OpenRouter, live:
  - a keyword checklist (no model);
  - plain Haiku (one call);
  - Haiku with the 25 AUB rules pasted in (one call);
  - ClubOps (the planner as in the app, $0.05 cap per plan).
- **Runs:** 3 per model system.
- **Planner version:** frozen `37091958`.
- **Scoring:** by code, against the club presidents' labels.
- **Usable plan:** finished, no required approval missing (a missing approval raised as a question counts as caught), at most one extra approval. The other two checks of `eval/final-thresholds.md` §4 (blocking rows, a quote or question on every row) were not machine-checked in this run.
- **Thresholds:** acceptance targets were written and frozen before the run (`eval/final-thresholds.md`). The tables below report measured values against the two baselines and are read as results, not as a verdict against those targets.

## Result

| Measure | ClubOps | Rulebook | Plain Haiku | Checklist |
|---|---|---|---|---|
| Usable plans per run (of 15) | 9.7 (runs: 11, 8, 10) | not measured | not measured | not measured |
| Required approvals caught, strict | 79.7% | 90.3% (runs 87.0, 91.3, 92.8) | 80.2% | 82.6% ¹ |
| Caught, counting a question as caught | 98.6% | 90.3% | 80.2% | 82.6% ¹ |
| Required approvals missed with no question (all runs) | 3 (1 per run) | 20 | 41 | 12 ¹ |
| Extra approvals per plan | 1.31 | 2.16 | 4.22 | 2.40 ¹ |
| Cost per plan | $0.020 (max $0.046) | under $0.001 | under $0.001 | $0 |
| Cost per usable plan, all ClubOps spend | $0.042 | – | – | – |
| Seconds per plan, p50 / p95 | 88 / 191 | a few | a few | 0 |

¹ Checklist rescored with the keyword fix F-735; its first scoring matched field labels such as "Sponsors or prizes:" and reported 6.20 extra approvals per event.

**Reading.**
- **ClubOps asks where the others guess.** It commits to fewer approvals than the rulebook baseline (79.7% strict against 90.3%), but raises almost all the rest as questions: 98.6% are caught or asked, and only one approval per run is missed with no question.
- **It adds far fewer wrong rows.** It averages 1.31 extra approvals per plan, against 2.16 for the rulebook baseline and 4.22 for plain Haiku.
- **The cost is time and a few cents.** About two thirds of the plans were ready to approve as they came. Each plan costs about 2 cents and takes about a minute and a half, against seconds for a single call.
- **The sample is small.** 15 events. Three runs of the same event are not independent.

**Runs repeated.** 8 of the 45 ClubOps runs were repeated:
- 2 after a script failure (connection lost while the PC slept), on the frozen code: A15 r1 and E08 r3.
- 6 after the planner stopped on three identical refusals (F-730), on the fixed planner `6a1c2d0` (PR #432): E17 r1, E19 r2, E19 r3, E06 r3, A06 r2 and A06 r3. Of these, E06 r3 and A06 r2 still did not finish.

With A03 r3, which ended waiting for an answer, 3 of 45 plans did not finish.

## Follow-up: when the president answers the planner's questions

In the run above, a script answered ClubOps's questions by repeating the event text (`evaluation/plans.py`, before F-734). So any question the text left open (posters, filming, the room) stayed open.

On 5 December all 15 events were run again: 2 runs per system, on main `f539a38`, with the planner fix included. This time the president answered the questions: one answer per event and per point asked, the same for every run. Where she did not remember a detail, she checked her own records of the event.

The Running Club event texts were rewritten in her words before any ClubOps run, and every system got the same texts. Dates were moved to upcoming dates.

| Measure (2 runs) | ClubOps | Rulebook | Plain Haiku | Checklist |
|---|---|---|---|---|
| Usable plans per run (of 15) | 8.5 (runs 9, 8) | – | – | – |
| Strict recall | 89.6% | 86.6% | 78.3% | 84.1% |
| Caught or asked | 98.5% | 86.6% | 78.3% | 84.1% |
| Missed with no question | 2 | 18 | 30 | 11 |
| Extra approvals per plan | 1.24 | 1.52 | 3.37 | 2.40 |
| Cost per plan / per usable plan | $0.021 / $0.037 | $0.0005 | $0.0002 | $0 |

Usable plans here also require every row to rest on a quote, a question or an every-event rule (F-733), and unfinished runs are not scored. One run, A05 r2, stopped at the $0.05 cap.

**Reading.**
- **Answers raise recall.** With the president's answers, ClubOps's strict recall rose from 79.7% to 89.6%, above the rulebook baseline.
- **They do not raise usable plans.** Usable plans did not rise: the remaining failures are approvals the plan lists that the president's records show were not needed:
  - E13 had permission from OSA by message in the summer;
  - E17 was covered by the semester's weekly-runs proposal;
  - E08 is a sponsored coffee run;
  - E19 misses the room booking in both runs.
- **What a fix needs.** Telling the planner about an existing proposal or permission is the change these cases point to. This was not a frozen run and is not part of the result above.
