# C-54 initial failures (pre-fix)

Application code: fb62137; baseline harness: 8a57b6d. These are synthetic contract
cases, not held-out planner-quality cases or officer acceptance tests.

| Priority | Case | Observed result                                                                                  | Consequence                                                                                                                 | Owner / next step                                                                           |
| -------- | ---- | ------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| High     | P05  | 6/6 trials sent two start POSTs when following the displayed retry after an unconfirmed response | Could create a second paid run after the server accepted the first; this HTTP fixture counts requests, not real model spend | Christophe: reconcile before repeat; Tatiana: confirm durable idempotency/recovery contract |
| High     | P18  | 6/6 trials sent two continuation POSTs after an unconfirmed response                             | Could grant a second paid allowance after an accepted continuation                                                          | Christophe: status check before repeat; Tatiana: confirm server deduplication semantics     |
| Medium   | P06  | 6/6 malformed start acknowledgements produced no visible error                                   | The screen silently remains in intake after an accepted-looking response with no usable identifier                          | Christophe: validate start acknowledgement and show explicit recovery                       |

P07's initial timing outcome (1 pass, 5 failures) is a harness fault: the injected
outage could precede rendering of its working-state precondition under React
StrictMode. All six original observations are preserved. The case is rerun with
an explicitly observed precondition before any application fix. See
harness-diagnostics.json; do not count these as application failures.

All 24 real-local-API attempts passed, covering date edits, repeated rebuilds,
stale approvals and foreign-club denial followed by legitimate approval. No
Google provider was configured; this proves local state and boundary behavior,
not external delivery or semantic rule accuracy.

## Verified fixes and remaining priorities (interim)

All six frontend failure modes now pass their matched retests. Primary valid
attempts: 126/144 before, 144/144 after. Response-loss attempts: 0/24 before,
24/24 after. Fresh follow-up: 72/72 after the documented R02 harness correction.
The original batches remain available in evidence; results.md includes every
completed JSON attempt and explicitly selects valid controlled replacements.

| Priority | Owner                    | State / action                                                                                                                                                                                                                  | Evidence                                         |
| -------- | ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| High     | Christophe               | Fixed: uncertain start, continuation, approval and rebuild recovery now read before ordinary repeat; malformed start is visible.                                                                                                | P05/P06/P18/V01/V02/V04, results.md; F-565?F-570 |
| Medium   | Christophe               | Fixed: reachable API clears stale connectivity banner; known domain rejection still permits an intentional corrected retry.                                                                                                     | V03, R02, R08                                    |
| High     | Tatiana                  | Pending #298: specify durable mutation idempotency and discoverable recovery for an unknown start/rebuild. A state read alone cannot prove an in-flight write will not later finish. No backend implementation changed.         | https://github.com/Nohra2005/ClubOps/issues/298  |
| High     | Tatiana ? T-64           | Pending frozen authorization, paired semantic baseline results, correction/uncertainty counts, officer inspection and review time. No key/model configured locally; no held-out input accessed.                                 | campaign-report.md limits; TASKS.md T-64         |
| High     | Joey ? J-28              | Pending independent external-provider acknowledgement-loss evidence. Local calendar IDs do not prove Google exactly-once delivery.                                                                                              | TASKS.md J-28; V02 explicitly excludes Google    |
| Medium   | Joey / Christophe ? C-53 | Pending independent clean-clone reproduction and timed team rehearsal. The author assistant's run cannot satisfy independence.                                                                                                  | web/GRADING_GUIDE.md                             |
| Medium   | Christophe               | Publication, complete GitHub gates and deployment verification pending at this interim snapshot. Local frontend gates pass; native-Windows Python gate has seven Bash-launch failures, 1367 passed, 1 skipped, 94.09% coverage. | output/c54 local logs; CI publication to follow  |

No packet was labelled officer-accepted. No synthetic script result is counted
as approval recall, required semantic correction rate or model latency.
