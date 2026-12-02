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
