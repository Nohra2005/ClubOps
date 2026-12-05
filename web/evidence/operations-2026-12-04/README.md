# Grafana operations snapshot

[Open the readable four-page PDF](operations-snapshot.pdf).

Christophe supplied a one-page Grafana print export during submission preparation. Its PDF metadata records 4 December 2026, 17:05:53 UTC. This is an export timestamp, not an independently established capture time or deployed revision. The original is retained privately outside Git.

The readable edition adds a clearly labelled transcription of selected metrics, then enlarges all six original dashboard sections across three pages. Crops preserve the original vector text, charts, values, unavailable states and visible table rows. Sidebar/toolbar chrome and the large empty canvas were removed. No missing rows were reconstructed. Source/output hashes, crop rectangles and source metadata are in [manifest.json](manifest.json).

The displayed snapshot includes 66 recorded planning runs, 53 completed plans, $1.07 planner spend, $0.02 displayed cost per completed plan, 56 model calls, two failed calls, zero retries and 4.71 seconds mean model-call latency. These figures describe different operational populations; they are not a held-out task-success rate or an officer-acceptance score. Model-call latency is distinct from end-to-end planning time and HTTP latency. The source's global time filter is not legible; some sections explicitly say this month. The older November host receipt is a separate snapshot and should not be combined with these counts.

The panels display Ready for observer/report/log access and zero firing alerts at that instant. This is not evidence of continuous uptime. Detailed traces available is an availability indicator, not an inspected trace-to-outcome example. Use the final evaluation and [recovery/security receipts](../../../results/recovery-security-verification.md) for those questions.
