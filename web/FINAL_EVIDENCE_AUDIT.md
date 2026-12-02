# Final evidence audit, 1 December 2026

Task: C-30. Repository snapshot: main `592fef2`. This is a dependency audit,
not a grade, an independent final assessment, or proof of live product acceptance.

Source: the user-supplied six-page `503N_798S.pdf` (Project Announcement:
Agentic Systems, 503N / 798S, Fall 2026). All six pages were read through text
extraction. Page 4 lists final deliverables and technical expectations; page 5
contains bonus practices and suggested weights; page 6 requires realistic edge
cases, failures, invalid input and security challenges in the demo. The supplied
PDF remains outside Git. No layout or poster visual assessment was performed.

## Rubric and completion evidence

| Suggested weight (PDF p. 5)            | Available evidence                                                                                                                                                                                            | Remaining evidence and owner                                                                                                                                                                                                                                |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Idea and agentic justification, 20%    | [Architecture](../docs/architecture.md), [plan](../docs/plan.md), recorded design decisions                                                                                                                   | Tatiana: source the interview/time-saving claims still marked needed in the [evidence ledger](../docs/evidence.md), or remove/reword them.                                                                                                                  |
| Performance and evaluation, 20%        | [Frozen protocol](../eval/FROZEN.md), [practice model trial](../results/model-trial.md), [dated chatbot result](../results/chatbot-evaluation.md), evaluation runners                                         | Tatiana T-26: publish final baseline/ClubOps tables, repeated-run spread, failure analysis and reproduction instructions. The two tracked files in `results/` do not establish the complete final evaluation.                                               |
| AgentOps and observability, 15%        | [Reporting guide](report/architecture-and-operations.md#cost-reporting-and-observability), [synthetic OTLP proof](observability/README.md), [November planner report](report/host-planner-usage-2026-11.json) | Chris C-20 and feature owners: bounded real-run token/model/tool latency/retry coverage and cost per successful task. No tracked `traces/samples/` directory was found. Supply sanitized representative traces or an explicit accessible evidence location. |
| Reliability, QA and security, 15%      | [Failure matrix](../docs/failure-matrix.md), [threat model](../docs/threat-model.md), [security corpus](../tests/security/CORPUS.md), CI                                                                      | Joey J-13 and evaluation owners: publish measured adversarial outcomes and their exact setup. Regression tests and an attack corpus alone do not establish an attack success rate.                                                                          |
| Software engineering, 10%              | [Contracts](../docs/contracts.md), [schemas](../schemas/), typed/linted checks, PR/review history                                                                                                             | Inspect final submitted head's checks and review history. Avoid inferring final quality from one historical green head.                                                                                                                                     |
| Poster and live demo, 10%              | [Demo script](../docs/demo-script.md), [synthetic rehearsal evidence](demo/evidence/local-proof.json)                                                                                                         | Chris C-28 and team: real rehearsal, narration/backup recording, actual phone use and edge-case outcomes. Joey/Tatiana: check final poster claims against bounded results.                                                                                  |
| Documentation and reproducibility, 10% | [Setup](../README.md), [API contract](../docs/api.md), [owned report sections](report/architecture-and-operations.md)                                                                                         | Chris C-29 and team: successful fresh README-only setup; final assembled report and incorporation of owned sections. The [20 November setup attempt](report/setup-attempt-2026-11-20.md) records a prerequisite blocker, not successful setup.              |

The weights are explicitly suggested and subject to change. Do not translate this
table into an earned score. Final C-30 completion still needs T-27, C-22 and C-29.

## Submission blockers and claim corrections

1. **Reproduction command:** `docs/rubric-map.md` and `eval/README.md` refer to
   `make eval`; the tracked [Makefile](../Makefile) has no such target. Tatiana
   should correct those documents, or agree a real entry point with Chris for
   C-22 after T-26 supplies results and thresholds. The
   [grading guide](GRADING_GUIDE.md) already directs readers to individual runners.
2. **Final evaluation:** a practice-set model selection result is not held-out
   final-system performance. Keep model-trial and final-evaluation claims separate.
3. **Bounded safety claims:** the chatbot table reports zero invented answers in
   its evaluated sample. Its headline "It never invents" must not become a
   universal guarantee on the final poster/report. Cite the date, sample and
   exclusions instead. Tatiana owns the result document; no edit is made here.
4. **Trace/metric deliverable:** sanitized metadata samples must cover actual
   producers and identify gaps; synthetic OTLP proof is separate. Missing tokens
   or latency must not be presented as measured zero. Do not add overlapping
   planner and model spend.
5. **Final report:** the tracked report sections are draft components. This audit
   did not locate a final assembled technical report in the tracked files.
   Tatiana T-27 should provide the final deliverable and evidence links. A private
   or separately submitted report may exist; absence from Git does not disprove it.
6. **Live acceptance:** cabinet phone use, a full real approved event flow, actual
   ASME onboarding, Calendar delivery and the final narrated backup still need
   dated acceptance records. Route availability and a Connected badge are partial
   evidence. C-39/#169 and C-41/#184 remain explicit scope decisions/dependencies.

## Engineering bonus (PDF p. 5)

The brief offers up to +10% for demonstrated depth and impact; it does not require
every listed practice, a particular monitoring vendor or a fixed meeting count.
CI, reviewed PRs, Compose, contract testing, security automation, observability
and controlled model selection each need their own evidence of use.

[PR #238](https://github.com/Nohra2005/ClubOps/pull/238) holds dated live monitoring
acceptance and corrected report text; it is separate from this snapshot until
merged. The report screenshot and detailed-model metrics remain open. Four
owner-reported Monday dates and retrospective commit summaries are not proof of
attendance or contemporaneous meeting decisions. Branch protection must be
verified from actual repository settings rather than inferred from workflow docs.

## Recheck before submission

Re-run the inventory against the final SHA, inspect each cited result's date and
scope, and review final claims against the evidence ledger. Keep raw club data,
marking sheets, credentials and sensitive traces out of Git. A fresh independent
assessment can follow once the final report and evaluations are available.
