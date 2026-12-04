# C-26 production monitoring

Grafana and Prometheus run alongside ClubOps on its existing VM. No new public
ports or external monitoring account are needed. The original deployment was verified on 1 December 2026.
`production-check.json` records the deployed revision, authenticated dashboard,
real-request ingestion and observer alert firing/recovery without private data.

C-72 live acceptance on 4 December is recorded in `c72-production-check.json`:
52 widgets in six groups, every panel query successful, readable inventory and
reports, observer up, and anonymous dashboard/API access denied. Grafana login
responded in 0.73 seconds in that observation; this is not a latency guarantee.
The earlier six-panel and alert firing/recovery receipt remains historical.

Open https://clubops-aub-chris.swedencentral.cloudapp.azure.com/monitoring/d/clubops-production.
Administrator credentials stay in the private host settings and local access
receipt; they are never committed. C-26 remains doing for the report screenshot
and detailed model metrics that depend on feature-owner traces.

The checked-in overview defines 52 widgets in six numbered sections:

1. **Clubs & events:** registered clubs and members, clubs with open events, all events,
   draft/planned/approved/closed/cancelled counts, upcoming events, debriefs due,
   and event counts by their currently linked planning run (completed/failed/waiting/limited).
2. **Planning outcomes:** recorded runs, completed plans, failure transitions, latest
   recorded state counts and a state history chart.
3. **Costs & efficiency:** planner spend, cost per completed plan, steps, steps per
   run and model spend by feature. Planner and trace costs overlap; never add them.
4. **Model usage & reliability:** calls, failures, retries, input/output tokens,
   mean latency, trace coverage and feature charts.
5. **HTTP traffic:** request rate, client/server error shares, p95 API latency and
   route charts using fixed sanitized route categories.
6. **Monitoring health:** scrape availability, alerts, report/log readability,
   snapshot freshness and rejected log records.

The time picker applies to chart history and HTTP rate evaluation. Planning and model
figures always cover the current Beirut calendar month. Inventory is a current snapshot.
Dashboard refresh is 30 seconds; reporting/inventory scans are cached for 30 seconds,
while request-log ingestion continues every five seconds. Cached aggregate reads do not
block `/metrics`, which serves the last complete snapshot.

Current clubs means distinct club IDs in the registered cabinet-member roster, not
pending requests or currently logged-in clubs. Members includes advisers and is not
concurrent users. Inventory reads `general.db`'s member counts/club IDs and each
registered club's `clubs/<id>.db` event metadata using query-only SQLite connections.
It exports only counts and fixed lifecycle labels. Club IDs, event titles, member
names/emails, prompts and document bodies never become monitoring labels or values.
The adapter selects only event status/date metadata inside SQLite; it imports no
backend implementation. Reads are capped at 100 clubs and one million VM instructions
per connection, with a 250 ms lock timeout. Missing stores, schema drift, corruption,
unsafe paths or exceeded bounds suppress the entire inventory rather than publish
partial counts. A new club whose store has not been initialized is unavailable until
that store exists. Synthetic HTTP integration guards the existing storage layout.

An approved event dated before today in Beirut counts as `done` (debrief due), matching
the EventStatus contract. Closed means an after-event form was completed. Neither is
proof of real-world success; cancellation is not a model failure. Planning failures
and successful plan completions have separate panels. Latest recorded planner states
are not guaranteed to describe live workers. Recovered runs can contribute both a
failure transition and a later completion. No success rate for real-world events is
invented from these records. Missing traces remain unavailable, and idle HTTP ratios
are undefined rather than a measured zero. Status means exporter reachability, not
proof that every app feature works.

`alerts.yml` defines observer-down, server-error and input-read alerts. These are
local alert states; outbound email notification is not configured.

`request-log.caddy` maps routes and methods to fixed categories and removes the
entire request, response headers and user/error identifiers before writing a
private rotating log. Paths, queries, cookies, addresses, bodies and account IDs
are not metric labels. The exporter independently validates every category and
number. It never exports arbitrary diagnostics. See `tests/test_live_monitoring.py`.

Planner figures come from the existing reports, using Beirut calendar months.
Planner and model spend overlap and must not be added together. Detailed model
metrics come from the per-call trace lines the app writes to each club's
`reports/<club>/traces.jsonl` (J-37): `clubops_month_model_*{feature=...}` and
`clubops_detailed_model_metrics_available 1`. Until a month has a traced call the
coverage metric shows zero and the token and model-latency measurements are omitted.
`latency_ms` is a monthly sum per feature, not a percentile. HTTP latency is measured
at Caddy, not inferred to be model latency. HTTP counters restart with the observer.
Cost per successful plan is `clubops_month_cost_per_successful_plan_usd`; it is absent
until a plan completes in the month.

The installer runs on the Linux host after deploying the exact verified main
image and taking consistent SQLite backups. It preserves `production.env`,
creates a separate mode-600 `/opt/clubops/monitoring.env`, backs up Compose and
the HTTPS proxy, validates configuration and exposes only Grafana through the
existing HTTPS proxy at `/monitoring/`. Grafana requires its own administrator
login; anonymous access and public sign-up are disabled. Prometheus and the
exporter remain internal. Dashboard retention is seven days, capped at 512 MB.
Memory limits total 768 MiB for the three monitoring services.

Deployment acceptance requires healthy app/sign-in, a real public request visible
in Prometheus within a minute, an alert firing and recovering during a controlled
observer-only stop, a privacy check, and an authenticated dashboard screenshot for the report. The 1 December
check used HTTPS APIs because Chris requested no further browser use; the
report screenshot remains outstanding.
Never run synthetic mutation workflows against the production API.
