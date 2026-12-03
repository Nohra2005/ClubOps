# C-26 production monitoring

Grafana and Prometheus run alongside ClubOps on its existing VM. No new public
ports or external monitoring account are needed. The live deployment was verified on 1 December 2026.
`production-check.json` records the deployed revision, authenticated dashboard,
real-request ingestion and observer alert firing/recovery without private data.

Open https://clubops-aub-chris.swedencentral.cloudapp.azure.com/monitoring/d/clubops-production.
Administrator credentials stay in the private host settings and local access
receipt; they are never committed. C-26 remains doing for the report screenshot
and detailed model metrics that depend on feature-owner traces.

The main dashboard has seven widgets: monitoring status, server error rate,
recorded planner spend this month, successful plans this month, API response-time
trend, active alert count, and cost per successful plan (D-223, added after the
1 December verification). Status refers to the exporter, not a synthetic
claim that every app feature works. Missing data stays unavailable; an idle API
shows "No traffic" rather than an invented error rate. Detailed model/route
series remain available in Prometheus without crowding the overview.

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
