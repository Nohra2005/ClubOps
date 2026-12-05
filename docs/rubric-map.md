# Rubric map

Where each requirement of the course brief is answered. Status: **in place** (in the repo now), **partial** (something exists, the gap is named), **planned** (with its phase).
Last checked against the repository on 2026-12-05 (main `4c629316`). Kept current in every PR that changes what a row points to. The plan for covering each item, with tasks and owners, is in [plan.md](plan.md#rubric-coverage-target-100100--bonus).

| Brief requirement | Where | Status |
|---|---|---|
| **1. Idea, problem & agentic justification (20%)** | | |
| Target user, current workflow, problem | README [The problem](../README.md#the-problem); the partial published-records account under G01 in [TASKS.md](../TASKS.md). `docs/problem.md` and `research/` do not exist | partial: no observed workflow, no interview notes, no event traced (G01 open). The ledger still marks the interview claims `needed` ([evidence.md](evidence.md)) |
| Why agentic; what stays deterministic or human | [architecture.md](architecture.md) (three kinds of component), [capabilities.md](capabilities.md) | in place |
| Agentic vs simpler baselines (ablation) | `scripts/eval_plans.py` runs the `checklist`, `plain`, `rulebook` and `clubops` systems ([eval/final-thresholds.md](../eval/final-thresholds.md)) | partial: the final run was done on 2026-12-05, but no comparison is published in `results/` and G02 is blocked ([record](handoff/g02-verification.md)), G03 open. Do not cite final-evaluation numbers until they are published. Freeze 3 is replaced by [Freeze 4](../eval/heldout-v4-protocol.md) (D-242), which is not run yet |
| **2. Agent performance & evaluation (20%)** | | |
| Baselines, metrics, held-out data, adversarial tests | [eval/README.md](../eval/README.md), [FROZEN.md](../eval/FROZEN.md), [heldout-v4-protocol.md](../eval/heldout-v4-protocol.md) (Freeze 4, D-242), replacing [final-thresholds.md](../eval/final-thresholds.md) (Freeze 3, D-399) | partial: Freeze 4 events, key and thresholds are frozen (synthetic, AI-labelled, no human check) but not run (G02, G03 open). Freeze 3 is not used as a result ([limitations](limitations.md#evaluation)) |
| Failures turned into regression tests | [failure-matrix.md](failure-matrix.md), checked by `tests/test_failure_matrix.py` | in place |
| **3. AgentOps & observability (15%)** | | |
| Traces across model and tool calls | One `run_id` links a planner run's request, each model call, each tool step (including refusals) and the final state in the club's `reports/<club>/traces.jsonl` (D-240); `scripts/show_run.py` prints one run; success, refusal-loop and outage-then-retry timelines in `tests/test_run_traces.py` ([contracts.md](contracts.md#7-trace-lines)) | in place from its deployment on, checked with a scripted provider only; no real run diagnosed from a trace yet; the app produces no OpenTelemetry trace (see that row) |
| Latency, tokens, cost, retries, failures, task success | `TraceMeta` lines and run records, read by `src/clubops/reports/` (Settings usage, monitoring metrics) | in place; no live measurements are published in `results/` yet (T-26) |
| Cost per successful task | `reports/runs.py`: planning cost / completed plans (`/api/usage`, `clubops_month_cost_per_successful_plan_usd`). The stricter "successful packet" is defined in [eval/README.md](../eval/README.md) | live figure in place for completed plans (D-223); the evaluation's successful-packet figure is not measured (T-26) |
| **4. Reliability, QA & security (15%)** | | |
| Retries, timeouts, fallbacks, schema validation, graceful degradation | `model/client.py` (request timeout, two retries for timeouts, rate limits and server errors, output validated against a schema), `agent/rules_judge.py` (plain-code fallback, F-363). `capabilities/registry.py` declares a policy per capability and `capabilities/runner.py` implements it | partial: these are in place in the app's own code; `runner.run`, which applies the declared policies, is called only by tests |
| Authorization, least privilege | `api/app.py`: signed-in member, club scoping, role-based permissions (`requires(...)`), plan approval bound to the event revision (409 if it changed); `Actor` and `capabilities/approve.py` (contract-level gate) | in place in the API; `authorize_execution` in `capabilities/approve.py` and the runner's cabinet-only check are called only by tests |
| Secret and PII protection | [knowledge-base.md](knowledge-base.md), `redaction.py`, `SecretStr` API keys, metadata-only traces | partial: `redaction.py` replaces AUB ID numbers only (D-174), on text sent by the planner, chat, drafts and learning; the rule judge and the scope labeller do not call it |
| Prompt-injection defences | `Untrusted`, review before saving, flagged proposals | in place (`learning/capture.py`: quote check, injection flags; facts wait in Review, except that a plain new fact with no flag from trusted OSA mail applies without a click, D-138, D-151; the detector misses some wordings, F-468). Measured once (J-13, [results](../results/security-evaluation.md), runner `scripts/eval_attacks.py`): 0 of 10 attacks succeeded with defences off and 0 of 10 with them on, so no reduction is shown; benign flagged or blocked 1 of 4 off (B04, a harness effect), 0 of 3 completed on with B02 incomplete; the 60-step rerun of A01, A02 and B02 changes no attack count; the chat cases predate the current chat. All 28 outcomes reviewed from their traces by Joey on 2026-12-04; all outcomes stand as scored. |
| Failure Matrix | [failure-matrix.md](failure-matrix.md) | in place (rows with regression tests; checked by `tests/test_failure_matrix.py`) |
| Threat model | [threat-model.md](threat-model.md) | in place |
| **5. Software engineering (10%)** | | |
| Modular repo, typing, central configuration, no dead code | `src/clubops/`; ruff + strict mypy in CI; `config.py` | partial: modular, typed, central configuration in place; `capabilities/runner.run` and `authorize_execution` are not used by the app (tests only) |
| **6. Poster & demo (10%)** | [Presentation preparation, outcome and open conditions](handoff/g11-presentation.md), [demo script](demo-script.md) | 10-minute presentation delivered and poster requirement cancelled (confirmed by Joey on 2026-12-05). Synthetic routes checked 5 Dec. G11 stays open: no linked instructor confirmation, rehearsal record, recorded fresh case, shown recovery or fallback |
| **7. Documentation & reproducibility (10%)** | | |
| Setup, one-command checks | [README](../README.md), `make check` | in place |
| Reproduce results without API keys | [G09 public reproduction receipt](../results/g09-public-reproduction.md) | Synthetic checklist, scripted HTTP planning and stale-rebuild recovery verified. Held-out comparison reproduction remains open. |
| Architecture and API documentation | [architecture.md](architecture.md), [contracts.md](contracts.md), [capabilities.md](capabilities.md), `schemas/` | in place |
| Data provenance | [data-provenance.md](data-provenance.md) | in place |
| **Bonus: professional practices (up to +10%)** | | |
| CI gates: lint, types, tests, coverage ≥ 85%, schema drift, dependency audit | `.github/workflows/ci.yml` | in place |
| Pull requests, reviews, ownership, branch protection | [CONTRIBUTING.md](../CONTRIBUTING.md), PR template, CODEOWNERS | in place: PRs, CODEOWNERS, and `main` protected with 5 required checks (T-40, 2026-12-03). No required review count, so teammate review is not enforced |
| Dependabot | `.github/dependabot.yml` | in place |
| Evaluation in CI with regression gates | `make eval` (public checklist and synthetic replay), run in CI by `tests/test_eval_public.py` | planned (C-22): no gate on ClubOps's own evaluation results |
| Prompt and model versioning | `TraceMeta.prompt_version`, capability versions, prompt versions in every agent call | in place |
| Frontend checks in CI | `.github/workflows/web.yml`: web lint, types, tests, build | in place (C-23) |
| Secret scanning and security linting | gitleaks over the full history (`secrets` job) and Bandit (`check` job, `make security`) in `.github/workflows/ci.yml`; exceptions explained in [.gitleaks.toml](../.gitleaks.toml) and `pyproject.toml` | in place (J-16) |
| OpenTelemetry traces | `src/clubops/reports/otel.py`, [web/observability](../web/observability/README.md) | partial (C-25 done as scoped): an optional metadata-only exporter and a local Jaeger demo of a synthetic run. The app does not call the exporter. Live tracing is C-26, still in progress |
| Docker Compose | `docker-compose.yml` | in place (C-24) |
