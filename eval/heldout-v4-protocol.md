# Freeze 4: pre-registration of a new held-out planning evaluation

Written and frozen on 2026-12-05, before any paid run on these events. File hashes: [`FROZEN.md`](FROZEN.md). Data: [`heldout-v4-events.csv`](heldout-v4-events.csv) (events and key) and [`heldout-v4-rationale.md`](heldout-v4-rationale.md) (why each label). **No result exists yet; nothing here is a claim about performance.**

It replaces Freeze 3 ([`final-thresholds.md`](final-thresholds.md)): the planner was changed after held-out failures and no Freeze 3 outputs were published ([limitations](../docs/limitations.md#evaluation)).

## 1. Claim under test

On 10 new synthetic AUB club events that ClubOps was not tuned on, with Claude Haiku 5.5 and a $0.05 cap per plan, the planner names the OSA approvals each event needs well enough that an officer can finish the paperwork from its plan after checking what it flags, for a few cents a plan.

It does not claim: real club events, other universities, other models, vague input, correct deadlines, correct form answers, good questions to the user, or that it never errs.

## 2. Events

10 synthetic events V01–V10, all fictional, none copied from S01–S10. Three are marked hard: V03 (spending exactly at the $200 vote threshold), V04 (money and guests unknown; a question is needed), V09 (dinner, speaker and photos that look like triggers and mostly are not). The key has 86 required codes. No event is dropped or replaced after this freeze.

## 3. Systems

| System | What it is | Model | Runs per event | Cap |
|---|---|---|---|---|
| `checklist` | Free keyword baseline in plain code | none | 1 (deterministic) | $0 |
| `rulebook` | One model call with the AUB rules pasted in (the simpler design) | Claude Haiku 5.5 (D-90) | 2 | $0.05 per plan, checked after the call |
| `clubops` | The planning agent | Claude Haiku 5.5 (D-90) | 2 | $0.05 per plan, enforced in code; 60-step ceiling |

`plain` is not part of Freeze 4.

**Same for all:** the events, the description built from the event's seven fields (never the notes or the key), the full start (the whole description up front), no learned club facts (`--facts` is not passed), the key and the scorer (`score()` as run by `scripts/eval_plans.py`). The two paid systems also share the model, provider, prices and reasoning effort.

**Not equal, stated:** `clubops` may make many model calls, use tools, keep the rulebook in its memory store and put questions to a simulated user (who, in a full start, only repeats the description). `rulebook` gets one call with the rule text. `checklist` uses no model. Only `clubops` is stopped by code at $0.05; a single `rulebook` call is checked afterwards. The labeller did not read how each system words its prompt, chooses codes or marks an item "not sure": if a system has no way to flag, its "found or flagged" equals its recall and its flag counts are zero, and the report must say so.

**Known harness limit.** During Freeze 3, some plans ended waiting for the user because the full-start simulated user kept repeating the description until the script's answer limit (F-731, PR #434, closed without merging). Freeze 4 runs the harness as it is on `main`. A plan left waiting did not finish: it counts as an error, and the report says how many ended this way.

## 4. Run procedure

1. **Pin before the first paid call**, in `results/freeze4/run-manifest.md`: `RUN_SHA` (commit of a clean checkout), model name, provider, input and output price per million tokens (both above zero, the provider's published price), reasoning effort, step limit, per-plan cap, prompt versions, date. The model is Claude Haiku 5.5 through OpenRouter (D-90); the manifest records the exact `CLUBOPS_MODEL` ID. A run on another model is a separate cohort, never the primary result. Set `CLUBOPS_BUDGET_USD_PER_PACKET=0.05`, `CLUBOPS_MAX_STEPS_PER_PLAN=60` and `CLUBOPS_REASONING_EFFORT=low` explicitly, so a local `.env` cannot change them.
2. Check the three hashes in `FROZEN.md`.
3. Record the output of `git diff 0a33f4c0 RUN_SHA -- src scripts/eval_plans.py scripts/load_rulebook.py data/rulebook uv.lock` (`0a33f4c0` is the `main` commit this freeze branched from). Every difference is listed in the report.
4. Use a new, empty recordings directory, so nothing earlier can be replayed by mistake: `CLUBOPS_MODEL_MODE=record`, `CLUBOPS_RECORDINGS_DIR=results/freeze4/recordings`, `CLUBOPS_TRACE_PATH=results/freeze4/traces.jsonl`.
5. Run one event and one system per invocation, so cost and time are known per plan and the cap can be checked in between. `uv sync --locked --extra tracking` first.

```bash
uv run --extra tracking python scripts/eval_plans.py --events eval/heldout-v4-events.csv \
    --systems checklist --track freeze4 --tag cohort=primary --out results/freeze4/checklist.md
# then, for ID in V01 ... V10, rulebook first and clubops second:
uv run --extra tracking python scripts/eval_plans.py --events eval/heldout-v4-events.csv \
    --only "$ID" --systems "$SYSTEM" --runs 2 --track freeze4 --tag cohort=primary \
    --out "results/freeze4/$SYSTEM-$ID.md"
```

6. **Budget:** hard cap $2.00 for the whole evaluation, including failed attempts, crashes and reruns. Before each invocation add up the spend so far; if spend + $0.10 would pass $2.00, stop. A cost that could not be read is counted at $0.05. Worst case for `clubops` is 20 × $0.05 = $1.00.
7. **One attempt per (system, event, run).** A crash, provider error or cap stop is a failed attempt and stays in the primary result. If an infrastructure failure is rerun, the rerun is reported in a separate column and never replaces the first attempt. Runs never reached because of the budget are reported as not run and count as unsuccessful. If an invocation dies part way, do not repeat it into the same recordings directory (`record` mode calls the provider again and overwrites). A run that started and left no tracking record is a failed attempt. A rerun uses a new directory under `results/freeze4/` and `--tag cohort=rerun`. Because `--runs 2` repeats both runs, a run that had never started takes its first attempt from the rerun and counts as primary; every other repeated run is reported only in the rerun column.
8. **Publish everything** under `results/freeze4/`: manifest, tables, per-plan rows (missed, false alarms, flagged, error), cost, calls and seconds exported from the tracking store, recordings and traces (after a secret scan). Anyone can then replay for free with `CLUBOPS_MODEL_MODE=replay` and the same directory, model and `RUN_SHA`. Latency is taken only from the original recorded run.

## 5. Metrics

Per system, pooled over its plans (20 for a paid system, 10 for the checklist), with each run also shown apart.

| Metric | Definition |
|---|---|
| Approval recall | caught / (caught + missed) |
| Precision | caught / (caught + false alarms) |
| Misses | key codes not predicted (count, and by code) |
| Silent misses | misses that were not flagged "not sure" |
| Found or flagged | 1 − silent misses / required codes |
| False alarms | predicted codes not in the key (count, and mean per plan) |
| Flagged-unsure rate | mean flagged codes per plan, and share of plans with at least one |
| Errors | plans that crashed or did not finish, including cap and step stops |
| Cost | per plan: mean and maximum |
| Cost per successful plan | all spend of that system, failed attempts included / its successful plans ("none" if zero) |
| Latency | p50 and p95 of wall-clock seconds per plan, nearest-rank (with 20 plans: the 10th and 19th) |

**Successful plan.** All four: (1) finished with no error; (2) cost at most $0.05; (3) no silent miss; (4) at most 1 false alarm. Also reported without a threshold: strictly correct plans (no miss and no false alarm).

**Sensitivity to judgment calls.** The primary result uses the key as written. A second table removes every debatable pair ([frozen list](heldout-v4-rationale.md#debatable-pairs-frozen-list)) from both the key and each system's predictions, and recomputes recall, precision and successful plans. Thresholds are judged on the primary result only.

## 6. Thresholds

Judged for `clubops`; the same pass or fail is also printed for `rulebook` and `checklist` (T1–T9; the checklist has 10 plans, so for it T6 reads at least 8 of 10 and T7 0 of 10). The claim in §1 holds only if **all** of T1–T10 pass.

| # | Measure | Threshold | Why this value |
|---|---|---|---|
| T1 | Approval recall | ≥ 0.90 | A missed approval can get a proposal rejected or an event blocked. At 0.90 about 17 of 172 codes over two runs may be missed, under one per plan on average; below that the officer has to redo the checklist. |
| T2 | Found or flagged | ≥ 0.95 | A silent miss is the harmful kind: nothing tells the officer to look. At most about 8 of 172 over two runs. |
| T3 | Precision | ≥ 0.85 | A wrong row costs officer time or sends the club to do needless work, but rarely blocks an event, so the bar is lower than recall. 0.85 is about one wrong row in seven. |
| T4 | False alarms | mean ≤ 1.0 per plan | One wrong row can be crossed out in seconds; several make the officer distrust and recheck the whole plan. |
| T5 | Flagged codes | mean ≤ 2.0 per plan | Stops T2 being passed by flagging everything. Each flag is a check the officer must do; an average key has under 9 codes, so more than 2 flags hands much of the work back. |
| T6 | Successful plans | ≥ 16 of 20, and ≥ 7 of 10 in each run | An officer should be able to build on 4 plans in 5. The per-run floor stops one good run hiding a bad one. |
| T7 | Errors | 0 of 20 | A crash or unfinished plan gives the officer nothing, near a deadline possibly too late to redo. |
| T8 | Cost | no plan over $0.05; cost per successful plan ≤ $0.05 | $0.05 is the product's own per-plan limit. Counting failures, a usable plan must still fit inside it. |
| T9 | Latency | p50 ≤ 120 s and p95 ≤ 300 s | An officer waits for a plan at the screen for about two minutes; after five they leave or assume it broke. |
| T10 | Against the simpler designs | recall ≥ that of `rulebook` and of `checklist`, and successful plans ≥ those of `rulebook` | The agent's extra calls, cost and code are justified only if it is at least as good as one call and a keyword list. |

If `rulebook` also passes T1–T7 at lower cost per successful plan, the report says that for fully described events the one-call design is the better choice on this evidence, even if `clubops` passes everything.

A missed threshold is reported as missed. No threshold, definition or key entry moves after any run. A key error found later is a dated amendment, with results shown both ways.

## 7. Accept or review

What an officer may do with a plan:

- **Accept as is** only if all hold: it finished with no error and within the cap; it has no "not sure" item; it has no open question or missing required field; it raises no restriction (for example cash prizes or a banned sponsor).
- **Otherwise review:** the officer checks every flagged item, answers the questions, fills the missing fields and compares the plan with the OSA rules before using it.

Accepting a plan does not submit anything: the adviser and OSA still approve, and the app sends nothing without a person's click.

In the evaluation only part of the rule can be observed (error, cost, flagged codes). Report how many plans it would accept, and how many of those still have a miss or a false alarm ("accepted but wrong"). Because open questions and missing fields are not in the scorer output, the measured accept count is an upper bound.

## 8. Bias checks and what the labeller saw

The labeller (Claude Sonnet 5.5, an AI assistant working for Joey Saade) wrote the events and key without seeing the planner (`src/clubops/agent/`), any prompt, recording, planner output or result file.

Read: `AGENTS.md`, `CLAUDE.md`, `eval/README.md`, `eval/FROZEN.md`, `eval/final-thresholds.md`, `eval/synthetic-events.csv`, the public rulebook and OSA form definition under `data/`, and `scripts/eval_plans.py`.

Also seen, beyond that list:

- Parts of `src/clubops/evaluation/plans.py`, needed for the input format and metrics: its description of the four systems, the scored code list, the event-description and simulated-user code, and the scorer. Not the keyword checklist, the one-call prompts or the code that drives the planner. Line numbers of definition names and a few settings lines of `src/clubops/config.py`.
- While finding the entries this change edits: the design-log row D-413, the opening of failure-matrix row F-730, the removed limitation about them, a few `docs/limitations.md` entries about how taught club rules reach plans and about the security evaluation, and the G tasks in `TASKS.md`.

Other limits on independence: the labeller is a model from the same provider as the project's configured model family; it knows the Freeze 3 thresholds; no person has checked the labels. The events are public once this merges, so they stay held out only if nobody working on the planner uses them before the last run.

**Format check.** After the events, key and this protocol were committed, `checklist` alone was run once on them to check the file format (output in the pull request). The later reviews retained the event descriptions, scored key and thresholds. They amended the frozen list used for sensitivity analysis before any paid run. The checklist is code with no model; its official Freeze 4 result is still the one from the run in §4.

**Second label review (2026-12-05, before merge and before any paid run).** A second AI session, also Claude Sonnet 5.5 and also working for Joey Saade, reviewed the labels. **No human has reviewed them.** It re-derived the codes for V01–V10 from the public rulebook and compared them with the key: no code to add or remove. It added one debatable − pair (V06 `MAJOR`). It also made these protocol clarifications: the model is named, the run settings are explicit, the crash and rerun steps, the harness limit in §3 and how T6 and T7 read for the 10-plan checklist. No event, key entry or `clubops` threshold changed.

Limits of that review: it is the same model as the first labeller, so the two are likely to share mistakes and their agreement does not show the labels are right. It was not blind: it saw the events file, with its key and notes columns, and the checklist totals in the pull request before deriving its labels. It did not open `src/clubops/agent/`, any prompt, recording or planner result. Besides the files listed above it read `eval/d1-labelling-guide.md`, `docs/data-provenance.md`, this protocol and the rationale; from `src/clubops/evaluation/plans.py` the scored code list, the event loading and description, the simulated-user code and the scorer, not the keyword checklist, one-call prompts or planner adapter; `src/clubops/evaluation/tracking.py`, `src/clubops/config.py`, `src/clubops/model/recordings.py` and the call and recording code of `src/clubops/model/client.py`; and, to check the Freeze 3 disclosure, the descriptions or commit messages of PRs #432–#435 and #437 and the related log entries. Of the evaluation systems it ran only the free `checklist`.

**Independent Codex label review (2026-12-05, before merge and before any paid run).** Codex independently derived policy triggers for V01?V10 from the scenario fields and public AUB policy before opening the scored key and rationale. The PR synopsis had already disclosed the total number of codes, the earlier checklist aggregate and the V06 budget ambiguity. The same agent reviewed the trace PR earlier, so it had seen planner instrumentation in that unrelated diff. It did not open the planner source directory, prompts, recordings or planner results for the Freeze 4 review. **No human has reviewed the labels.**

The review retained the scored key and thresholds. It marked V01 `PRIZE`, V08 `SPEAK` and V09 `TICK` debatable and removed the V06 and V08 `SEC` entries from the sensitivity list because there is no published triggering rule for the code. It clarified the difference between NGO collaboration documents and clearance to share fundraising revenue (V06). Sources and reasoning are recorded in the rationale.

## 9. No tuning

- The planner is pinned at `RUN_SHA`. All paid runs use that one commit, model and configuration.
- Between this freeze and the last run, nothing in the planner, prompts, rules, scorer or key is fixed or adjusted because of these events or their outputs.
- Every attempt is published, failures included.
- Any fix made after the freeze that responds to these events is run as a separate cohort (`cohort=post-fix`), labelled as such, shown beside the primary result and never instead of it. After the first run these events are practice cases for any later change.

## 10. Uncertainty

- Wilson 95% intervals on pooled recall and precision, and on the share of successful plans: `(p + z²/2n ± z·sqrt(p(1−p)/n + z²/4n²)) / (1 + z²/n)`, `z = 1.96`.
- These treat codes and runs as independent, which they are not (codes cluster within an event, two runs share the event), so the intervals are narrower than the truth. Only 10 distinct events exist, and 10 of 10 successful would still have a lower bound near 72%.
- Run-to-run variation: every metric for run 1 and run 2 apart, and the number of events whose predicted codes differ between the two runs.
- Nothing is claimed as statistically significant.

## 11. Not measured

Deadlines and lead times, the questions asked, form answers, drafts, short or vague input, club memory, and attacks. `eval_plans.py` scores approval codes only.
