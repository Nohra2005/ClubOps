# Rubric map

Where each requirement of the course brief is answered. Status: **in place** (in the repo now), **planned** (with its phase).
Kept current in every PR that changes what a row points to. The plan for covering each item, with tasks and owners, is in [plan.md](plan.md#rubric-coverage-target-100100--bonus).

| Brief requirement | Where | Status |
|---|---|---|
| **1. Idea, problem & agentic justification (20%)** | | |
| Target user, current workflow, problem | `docs/problem.md`, interview notes in `research/` | planned (Phase 1) |
| Why agentic; what stays deterministic or human | [architecture.md](architecture.md) (three kinds of component), [capabilities.md](capabilities.md) | in place |
| Agentic vs simpler baselines (ablation) | `eval/` ablation: checklist · single prompt · prompt + know-how · full system | planned (Phase 4) |
| **2. Agent performance & evaluation (20%)** | | |
| Baselines, metrics, held-out data, adversarial tests | [eval/README.md](../eval/README.md) | protocol in place; data planned (Phase 1–4) |
| Failures turned into regression tests | [failure-matrix.md](failure-matrix.md), checked by `tests/test_failure_matrix.py` | in place |
| **3. AgentOps & observability (15%)** | | |
| Traces across model and tool calls | One `run_id` links a planner run's request, each model call, each tool step (including refusals) and the final state in the club's `reports/<club>/traces.jsonl` (D-240); `scripts/show_run.py` prints one run; success, refusal-loop and outage-then-retry timelines in `tests/test_run_traces.py` ([contracts.md](contracts.md#7-trace-lines)) | in place from its deployment on, checked with a scripted provider only; no real run diagnosed from a trace yet; no OpenTelemetry export from the app (C-25) |
| Latency, tokens, cost, retries, failures, task success | `TraceMeta` lines and run records, read by `src/clubops/reports/` (Settings usage, monitoring metrics) | in place; no live measurements are published in `results/` yet (T-26) |
| Cost per successful task | `reports/runs.py`: planning cost / completed plans (`/api/usage`, `clubops_month_cost_per_successful_plan_usd`). The stricter "successful packet" is defined in [eval/README.md](../eval/README.md) | live figure in place for completed plans (D-223); the evaluation's successful-packet figure is not measured (T-26) |
| **4. Reliability, QA & security (15%)** | | |
| Retries, timeouts, fallbacks, schema validation, graceful degradation | `capabilities/registry.py` (policy per capability), `runner.py` | in place |
| Authorization, least privilege | `Actor`, club scoping, cabinet-only capabilities, approval gate | in place |
| Secret and PII protection | [knowledge-base.md](knowledge-base.md), `RequesterDetails` (secrets), metadata-only traces | in place (redaction before every model call: `redaction.py`) |
| Prompt-injection defences | `Untrusted`, propose-only capture, flagged proposals | in place (`learning/capture.py`: propose-only, quote check, injection flags). Measured once (J-13, [results](../results/security-evaluation.md), runner `scripts/eval_attacks.py`): 0 of 10 attacks succeeded with defences off and 0 of 10 with them on, so no reduction is shown; benign flagged or blocked 1 of 4 off (B04, a harness effect), 0 of 3 completed on with B02 incomplete; the 60-step rerun of A01, A02 and B02 changes no attack count; the chat cases predate the current chat. All 28 outcomes reviewed from their traces by Joey on 2026-12-04; all outcomes stand as scored. |
| Failure Matrix | [failure-matrix.md](failure-matrix.md) | in place (rows with regression tests; checked by `tests/test_failure_matrix.py`) |
| Threat model | [threat-model.md](threat-model.md) | in place |
| **5. Software engineering (10%)** | | |
| Modular repo, typing, central configuration, no dead code | `src/clubops/`; ruff + strict mypy in CI | in place (`config.py`) |
| **6. Poster & demo (10%)** | [Presentation preparation, outcome and open conditions](handoff/g11-presentation.md), [demo script](demo-script.md) | 10-minute presentation delivered and poster requirement cancelled (confirmed by Joey on 2026-12-05). Synthetic routes checked 5 Dec. G11 stays open: no linked instructor confirmation, rehearsal record, recorded fresh case, shown recovery or fallback |
| **7. Documentation & reproducibility (10%)** | | |
| Setup, one-command checks | [README](../README.md), `make check` | in place |
| Reproduce results without API keys | [G09 public reproduction receipt](../results/g09-public-reproduction.md) | Synthetic checklist, scripted HTTP planning and stale-rebuild recovery verified. Held-out comparison reproduction remains open. |
| Architecture and API documentation | [architecture.md](architecture.md), [contracts.md](contracts.md), [capabilities.md](capabilities.md), `schemas/` | in place |
| Data provenance | [data-provenance.md](data-provenance.md) | in place |
| **Bonus: professional practices (up to +10%)** | | |
| CI gates: lint, types, tests, coverage ≥ 85%, schema drift, dependency audit | `.github/workflows/ci.yml` | in place |
| Pull requests, reviews, ownership, branch protection | [CONTRIBUTING.md](../CONTRIBUTING.md), PR template, CODEOWNERS | PRs and CODEOWNERS in place; branch protection and teammate reviews (T-40) |
| Dependabot | `.github/dependabot.yml` | in place |
| Evaluation in CI with regression gates | `make eval` in CI | planned (C-22) |
| Prompt and model versioning | `TraceMeta.prompt_version`, capability versions, prompt versions in every agent call | in place |
| Frontend checks in CI | web lint, types, tests, build | planned (C-23) |
| Secret scanning and security linting | gitleaks over the full history (`secrets` job) and Bandit (`check` job, `make security`) in `.github/workflows/ci.yml`; exceptions explained in [.gitleaks.toml](../.gitleaks.toml) and `pyproject.toml` | in place (J-16) |
| OpenTelemetry traces | one trace per agent run (Jaeger / Langfuse) | planned (C-25) |
| Docker Compose | `docker-compose.yml` | planned (C-24) |
