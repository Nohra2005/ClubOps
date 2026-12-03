# C-54 synthetic planner reliability campaign

The controlled primary comparison improved from **126/144 passing attempts to
144/144**. An additional response-loss comparison improved from **0/24 to 24/24**.
Fresh recovery and waiting-state practice passed **72/72** after correcting one
test-message expectation. These results concern interface contracts and saved
synthetic state. They do not measure semantic planning quality or officer acceptance.

The campaign began at 21:59:13 UTC on 2 December 2026 and runs until 02:59:13 UTC
on 3 December. This report is an interim publication during that five-hour window;
publication and deployment status are recorded separately when observed.

## Design and accounting

Before execution, [protocol.json](protocol.json) declared 24 primary practice cases,
three repeats and desktop/phone projects. The [supplemental protocol](supplemental-protocol-v3.json)
declared four real-API response-loss variants before their respective execution.
The [fresh-practice protocol](followup-protocol-v1.json) declared 12 additional
cases after the fixes, before that batch. None uses the frozen final evaluation set.

The unit is one case × browser size × repeat. Repeats of deterministic scripts are
not independent events or repeated model samples. Passing means every stated
contract assertion passed. Failures, timeouts and incomplete receipts are retained.
The [generated table](results.md) and [machine summary](results.json) show attempted
denominators, all preserved batches, per-case results and local elapsed time.

The initial application was `fb62137`. Full HTTP fixes were tested at `8e64960`;
the final real-API capacity correction was tested at `469f2f4`. Each batch receipt
pins its exact source SHA; newer reporters also record dirty state and hashes of
the six relevant application files. Dirty smoke runs are explicitly labelled.
Harness corrections do not change the six fixed application files.

The 20 HTTP-fixture cases isolate browser decisions under prescribed responses.
The four primary real-local-API cases use the actual HTTP application, SQLite,
planner and existing scripted model with the public sourced rulebook. The four
response-loss variants forward the actual POST, observe its accepted response,
then deliberately drop only the response to the browser. No Google provider is
configured. Cases use temporary synthetic clubs, members and events.

## Findings and fixes

| Failure                    | Before                                                                         | Verified recovery                                                                                                                  |
| -------------------------- | ------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| Lost start response        | P05 sent two start POSTs in 6/6 attempts; V01 produced two saved events in 6/6 | Save an uncertainty marker before the POST; offer saved-events read, block ordinary repeat, require explicit separate-run consent. |
| Malformed start response   | P06 silently remained in intake in 6/6                                         | Validate the run acknowledgement, retain description and show recovery.                                                            |
| Lost continuation response | P18 repeated a paid allowance in 6/6                                           | Disable another answer/continuation until a valid status read; failed reads keep the guard.                                        |
| Lost approval response     | V02 repeated approval POST in 6/6                                              | Load latest state before another approval; accepted approval survives reload with one POST.                                        |
| Stale connection warning   | V03 retained unreachable banner after successful reads in 6/6                  | Clear connectivity warning on an API response while retaining endpoint errors.                                                     |
| Lost rebuild response      | V04 repeated rebuild POST in 6/6                                               | Check the saved plan; unresolved separate rebuild requires explicit cost consent.                                                  |

Date changes and two sequential rebuilds preserve expected state. Stale approval
returns 409 and preserves the exact current event, zero event calendar items and
unchanged sync status. Explicitly approving the refreshed revision survives
reload with the same task list. Foreign-club read and approval return 404, followed
by a successful legitimate approval. Each primary real-API case passed 6/6 both
before and after these fixes. See P21–P24 receipts for revision and count facts.

Fresh variants verify pending-start reload, uncertainty persistence, permission
denial and corrected retry, cancellation without another write, explicit separate
start, failed reconciliation reads, known continuation rejection, visible waiting
during start/answer, an empty working step list, keyboard focus and Escape, and
serious/critical accessibility checks of the recovery dialog on both screen sizes.

## Original failures and harness corrections

All original JSON batches are preserved under [evidence](evidence). The explicit
[harness diagnostic log](harness-diagnostics.json) records excluded observations:

- The first interceptor also caught Vite source-module URLs: four failed, two
  interrupted and 114 unstarted observations; no JSON reporter was enabled.
- Initial P07 outage timing raced its working-state precondition: retain all six,
  replace them with six pre-fix attempts using an observed precondition.
- V03 smoke asserted a global banner that another successful read could clear:
  retain the two failures and test endpoint error plus final successful recovery.
- The expanded real-API batch needed 66 scripted responses but had 64: retain
  its 47 passes and one failed setup, then rerun all 48 with capacity 256.
- R02 expected raw server detail instead of the safe permission message: retain
  all six failures, correct that assertion and rerun six. Retry assertions stay.

Controlled tables explicitly select replacements; raw batch counts remain visible.
No failing attempt was silently relabelled as passed. Timing distributions include
deliberate outages and interaction waits; they are not live-model latency and are
not used to claim a speed improvement.

## Limits and owner dependencies

Actual live-provider spend is **$0 of $5**, including failures and retries. No local
provider key/model is configured. Scripted cost meter metadata is configuration,
not real consumption. Model tokens and provider latency are unavailable.

No packet was inspected by an officer. Completion, required semantic corrections,
silent rule misses, uncertainty accuracy and unexpected approval/task accuracy
cannot be inferred from fixed scripted output. These remain T-64 work under an
explicitly frozen and authorized protocol. The published simpler checklist and
model baselines are not fairly comparable to this interface campaign; no such
comparison or agent benefit is claimed.

Client read-before-repeat guards reduce accidental repeats. They cannot establish
durable exactly-once handling, correlate an unknown start/rebuild to its run, or
prove an in-flight write will not finish after a read. Tatiana owns the recovery
contract request in [#298](https://github.com/Nohra2005/ClubOps/issues/298).
Google acknowledgement loss and delivery remain Joey's J-28 scope. No production
club data was changed, and no email or calendar invitation was sent.

The author's assistant ran these checks. This is not independent teammate
reproduction. C-53 still needs that reproduction and the team rehearsal; T-64
still needs officer review and its assembled final report. Grading claims must
remain limited to the linked files. [Bugs and next steps](bugs.md) name owners.

## Reproduce

See [README.md](README.md) for exact key-free commands, expected counts, the
deliberate broken-interface check and summary regeneration. The campaign cases
also run once per screen size in the regular HTTP/live browser suites, and their
strict TypeScript check is part of `npm run check`.

## Merge validation with Tatiana's 3 December fixes

Synced the latest event-field, approval-readiness and proposal fixes, including
merged PR #319 (361ae1a). Retained its Q21 missing-field behavior, complete-detail
approval dialog and Save and approve flow. Combined approval blocking includes
both missing title and uncertain/stale state.

The new Save and approve entry point exposed the same F-570 lost-rebuild risk.
A separately predeclared I01 regression failed on both screen sizes before the
guard extension. After extending recovery to this dialog, I01 passed 2/2;
additional uncertain-save I02 passed 2/2. Both retain input and perform a saved-plan
read before another write. Original integration failures remain in evidence.
These integration cases are separate from the historical matched primary campaign.
