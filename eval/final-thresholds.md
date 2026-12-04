# Final evaluation: acceptance thresholds (frozen 2026-12-04)

Written fresh on 4 Dec 2026, before any final run, and frozen when this file merges (Freeze 3 in `FROZEN.md`). Not a copy of earlier drafts.

## 1. Claim under test

On events ClubOps never saw while it was built, with Haiku 5.5 and the $0.05 cap per plan, the planner gives a plan a cabinet member can approve, with every required OSA approval in it, for a few cents a plan.

It does NOT claim: other models, other clubs beyond ASME, vague input, or that it never errs.

## 2. The held-out set: 15 events

- 6 Running Club events, held out since 22 Oct: E06, E07, E08, E13, E17, E19.
- 9 ASME events (second club, labelled by Alexis, frozen 4 Nov): drawn from the 13 by Python `random.Random(503).sample`: A01, A02, A03, A04, A05, A06, A07, A13, A15.
- Synthetic events and the 10 UI-test events are NOT in the set (they were used to fix bugs).
- The draw is fixed by the seed and not changed after seeing results.

## 3. D-188 recheck of the answer key (done 4 Dec, by Tatiana)

The key was corrected on 7 Nov under D-96 (POST on every event). D-188 (1 Dec) replaced it: POST only when posters or flyers are used. The president re-read every held-out event that had POST. Kept: E06, E19, A01, A03, A04, A07. Dropped: E13, A02, A13, A15. The final key (`final-key.csv`, private) is the answer key as amended.

## 4. What counts as a usable plan (per event)

All four must hold (the 3 Dec stop benchmark, now stated exactly):

1. No crash or error, and the plan can be approved.
2. No required approval missing. "Required" = the codes in the key. A missing code that the plan raised as a question to the user counts as caught.
3. At most 1 wrong or extra row, and it is not blocking. Blocking = it sends the club to do a paid, external or forbidden step the key does not need, or says an approval is not needed when it is.
4. Every row has a quote from the event text or a question to the user.

A run that hits the $0.05 cap before a finished plan is not usable.

## 5. Pass thresholds

Three runs per event (spread reported). The claim holds only if ALL of these hold:

| Measure | Threshold |
|---|---|
| Usable plans | mean over 3 runs at least 12 of 15 (80%); no single run below 11 of 15 |
| Crashes / unapprovable plans | 0 in 45 plan runs |
| Required approvals caught (pooled) | at least 90% |
| Missing approvals not flagged | at most 1 per 15 events, per run |
| Wrong or extra rows | mean at most 1 per event |
| Cost | no plan over $0.05; mean at most $0.03 per plan |
| Cost per usable plan (total spend / usable plans) | at most $0.04 |
| Beats the rulebook baseline | recall of ClubOps at least the "rulebook" baseline (one model call, 25 rules pasted), same events, same model |

Also report, with no threshold: plain baseline, 95% intervals (n=15 is small: 12/15 has a lower bound near 55%), latency p50/p95, and the failures in words.

## 6. Rules once frozen

- Freeze first: thresholds, event list, key, planner commit SHA and prompts, model. Record SHA-256 of the key in `eval/FROZEN.md` as Freeze 3.
- Planner stays frozen. No fix between freeze and the last run.
- Missing a threshold is reported as missed. Thresholds are not moved after seeing results. A key correction found later is a dated amendment, with the run reported both ways.
- Facts: only those learned from earlier events, as in the earlier protocol (no leakage).
- Synthetic or labelled data only; spend counted against the $50 budget (estimate: 45 plans at about $0.03 = $1.4, plus baselines).
