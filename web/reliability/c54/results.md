# Generated C-54 engineering results

Run `python web/reliability/c54/summarize.py` from the repository root.

These are synthetic contract assertions. A pass does not establish a usable or officer-accepted plan.

| Controlled phase     | Attempts | Passed | Not passed | Local test p50 ms | p95 ms | Max ms |
| -------------------- | -------: | -----: | ---------: | ----------------: | -----: | -----: |
| primary_before       |      144 |    126 |         18 |              1442 |   5202 |   6398 |
| primary_after        |      144 |    144 |          0 |              1186 |   3212 |   3976 |
| response_loss_before |       24 |      0 |         24 |              2461 |   6488 |   6607 |
| response_loss_after  |       24 |     24 |          0 |              1573 |   2716 |   4277 |
| fresh_followup       |       72 |     72 |          0 |              1366 |   3403 |   3452 |
| merge_rebuild_before |        2 |      0 |          2 |              6889 |   6908 |   6908 |
| merge_rebuild_after  |        2 |      2 |          0 |              1883 |   1960 |   1960 |
| merge_save_followup  |        2 |      2 |          0 |              1833 |   1886 |   1886 |

All local timings include browser interaction and deliberate fault injection; they are not provider latency or matched speed measurements.

| Preserved batch                                                            | Attempts | Passed | Not passed | Classification                                         |
| -------------------------------------------------------------------------- | -------: | -----: | ---------: | ------------------------------------------------------ |
| [harness-smoke](evidence/harness-smoke.json)                               |        1 |      1 |          0 | harness smoke                                          |
| [baseline-http](evidence/baseline-http.json)                               |      120 |     97 |         23 | initial primary, original P07 timing fault retained    |
| [baseline-http-p07-repaired](evidence/baseline-http-p07-repaired.json)     |        6 |      6 |          0 | pre-fix P07 valid precondition                         |
| [baseline-live](evidence/baseline-live.json)                               |       24 |     24 |          0 | initial primary real API                               |
| [baseline-supplemental-v2](evidence/baseline-supplemental-v2.json)         |       18 |      0 |         18 | initial response-loss V01-V03                          |
| [baseline-supplemental-v04](evidence/baseline-supplemental-v04.json)       |        6 |      0 |          6 | initial response-loss V04                              |
| [fix-smoke-http](evidence/fix-smoke-http.json)                             |        6 |      6 |          0 | dirty-source targeted smoke                            |
| [fix-smoke-live](evidence/fix-smoke-live.json)                             |        8 |      6 |          2 | dirty-source smoke including V03 setup fault           |
| [fix-smoke-v03-repaired](evidence/fix-smoke-v03-repaired.json)             |        2 |      2 |          0 | dirty-source V03 corrected setup                       |
| [fixed-http](evidence/fixed-http.json)                                     |      120 |    120 |          0 | full primary fixture retest                            |
| [fixed-live](evidence/fixed-live.json)                                     |       48 |     47 |          1 | full retest, final V04 script exhaustion retained      |
| [fixed-live-capacity-repaired](evidence/fixed-live-capacity-repaired.json) |       48 |     48 |          0 | full real-API retest with adequate scripted capacity   |
| [followup-initial](evidence/followup-initial.json)                         |       72 |     66 |          6 | fresh practice, R02 message expectation fault retained |
| [followup-r02-repaired](evidence/followup-r02-repaired.json)               |        6 |      6 |          0 | R02 safe-message assertion corrected                   |
| [integration-before](evidence/integration-before.json)                     |        2 |      0 |          2 | merged F-645 entry point before C-54 guard extension   |
| [integration-after](evidence/integration-after.json)                       |        4 |      4 |          0 | merged save/rebuild recovery after guard extension     |

Total completed attempts in the preserved JSON batches: **491**. Setup/interruption observations without JSON are listed separately in [harness diagnostics](harness-diagnostics.json).

| Case | Before pass / attempts | After pass / attempts |
| ---- | ---------------------: | --------------------: |
| P01  |                  6 / 6 |                 6 / 6 |
| P02  |                  6 / 6 |                 6 / 6 |
| P03  |                  6 / 6 |                 6 / 6 |
| P04  |                  6 / 6 |                 6 / 6 |
| P05  |                  0 / 6 |                 6 / 6 |
| P06  |                  0 / 6 |                 6 / 6 |
| P07  |                  6 / 6 |                 6 / 6 |
| P08  |                  6 / 6 |                 6 / 6 |
| P09  |                  6 / 6 |                 6 / 6 |
| P10  |                  6 / 6 |                 6 / 6 |
| P11  |                  6 / 6 |                 6 / 6 |
| P12  |                  6 / 6 |                 6 / 6 |
| P13  |                  6 / 6 |                 6 / 6 |
| P14  |                  6 / 6 |                 6 / 6 |
| P15  |                  6 / 6 |                 6 / 6 |
| P16  |                  6 / 6 |                 6 / 6 |
| P17  |                  6 / 6 |                 6 / 6 |
| P18  |                  0 / 6 |                 6 / 6 |
| P19  |                  6 / 6 |                 6 / 6 |
| P20  |                  6 / 6 |                 6 / 6 |
| P21  |                  6 / 6 |                 6 / 6 |
| P22  |                  6 / 6 |                 6 / 6 |
| P23  |                  6 / 6 |                 6 / 6 |
| P24  |                  6 / 6 |                 6 / 6 |
| V01  |                  0 / 6 |                 6 / 6 |
| V02  |                  0 / 6 |                 6 / 6 |
| V03  |                  0 / 6 |                 6 / 6 |
| V04  |                  0 / 6 |                 6 / 6 |

Actual provider spend: **$0 / $5**. Scripted fixture meter values are configuration, excluded from real spend. No held-out data, production mutations or external sends.

Unavailable: semantic approval recall/precision; silent rule misses and uncertainty accuracy; officer-accepted packets; human review time; live model latency/tokens; external Google delivery; held-out final evaluation.
