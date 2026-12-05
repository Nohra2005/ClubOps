# ClubOps

**[Watch the welcome video - about 2 minutes](https://youtu.be/mE82OYmt1oA)**

Then open **[the timed review guide: web/PROFESSOR_WALKTHROUGH.md](web/PROFESSOR_WALKTHROUGH.md)** beside the [live app](https://clubops-aub-chris.swedencentral.cloudapp.azure.com). The guide contains all sign-in steps, suggested inputs, challenges and time allocations; this README describes the project.

[Report PDF](web/report/submission/report.pdf) | [LaTeX and build instructions](web/report/submission/README.md) | [Evidence index](web/GRADING_GUIDE.md) | [Live screenshots](web/evidence/live-2026-12-05/README.md) | [Operations snapshot](web/evidence/operations-2026-12-04/operations-snapshot.pdf)

**Sourced event preparation and reviewed club knowledge for student-club cabinets.**

EECE 503P / 798S, Agentic Systems - American University of Beirut - Fall 2026
Tatiana Nohra - Christophe El Chabab - Joey Saade

For design questions, see [How ClubOps works: agentic design, alternatives and evidence](web/HOW_IT_WORKS.md).

## What problem it addresses

Cabinet members prepare events from policies, past records and the experience of outgoing officers. ClubOps brings those sources into a shared workspace, prepares a plan and proposal answers, and retains reviewed knowledge for future cabinets. This workflow description comes from the team's experience; the repository does not establish a measured time saving or a completed real-event pilot.

The app combines:

- **An event-planning agent:** selects tools, checks sourced requirements, asks questions and produces tasks and draft material.
- **Human control:** people review and approve plans; content from ordinary teaching and document learning becomes proposals for Review. Trusted OSA-source handling has a separately documented exception.
- **Club knowledge and Chat:** approved sources support club-specific answers; missing knowledge remains a limitation. Conversation and event-context replies have different evidence conditions from the older strict chatbot evaluation.
- **Continuity:** role references, handover interviews, unfinished work and new-club setup.
- **Operations:** local calendar/task state, configured Google integrations, usage reporting, monitoring and recovery controls.

More relevant, correct, reviewed knowledge can support additional answers. Elapsed weeks alone do not guarantee improvement, and no measured longitudinal learning curve is published.

## Evidence and limits

| Question                                           | Evidence                                                                                                                                                                                                           |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| What are the grading criteria and runnable checks? | [Grading guide](web/GRADING_GUIDE.md)                                                                                                                                                                              |
| What did the final evaluation require?             | [Current Freeze 4 protocol](eval/heldout-v4-protocol.md), [freeze record](eval/FROZEN.md), [historical Freeze 3 verification](docs/handoff/g02-verification.md)                                                    |
| What results are published?                        | [Practice model trial](results/model-trial.md), [chatbot evaluation](results/chatbot-evaluation.md), [secondary-capability assessment](results/secondary-capabilities.md)                                          |
| How are failures and security handled?             | [Recovery/security verification](results/recovery-security-verification.md), [security evaluation](results/security-evaluation.md), [Failure Matrix](docs/failure-matrix.md), [threat model](docs/threat-model.md) |
| Can a reviewer reproduce an example?               | [Public reproduction receipt](results/g09-public-reproduction.md), [C-54 recovery instructions](web/reliability/c54/README.md)                                                                                     |
| Where are architectural decisions and contracts?   | [Architecture](docs/architecture.md), [API](docs/api.md), [contracts](docs/contracts.md)                                                                                                                           |
| What remains unverified?                           | [Limitations](docs/limitations.md), [evidence ledger](docs/evidence.md), [grading checklist G01-G12](TASKS.md)                                                                                                     |

The current final protocol is Freeze 4: ten public synthetic held-out events, with AI-generated labels reviewed by other AI sessions and not checked by a person. It replaces Freeze 3. No completed final comparison table is published in this checkout; final results and their run receipts still need integration. Practice/model-selection results, scripted recovery tests, and live task-quality evidence are different measurements. The report states those boundaries; this README does not claim a final success rate.

The app prepares OSA answers; official approval and external form submission remain the person's responsibility. Follow the walkthrough's instructions before changing the real club cabinet. Google Testing-mode access and connection expiry can require operator assistance.

## Run locally

Requires Docker with Compose 2.24+:

```sh
docker compose up --build
```

Open **http://127.0.0.1:8080/login**, choose **Sign in locally** and use the documented synthetic `president@example.com` account. This local development target runs the API and SQLite on loopback and keeps its data/session key in a named volume. `docker compose down` stops it while retaining the volume.

Local sign-in and reading screens need no provider key. **A new model-generated plan needs a matching replay recording or explicit live-provider configuration.** See [deployment/setup](web/DEPLOYMENT.md), [web setup](web/README.md) and the [public replay receipt](results/g09-public-reproduction.md). Copy `.env.example` to ignored `.env` only when configuring it; never commit credentials or private club records.

## Reproduce without a key

Requires [uv](https://docs.astral.sh/uv/) (it installs Python 3.11+ if needed) and GNU Make. None of this needs an
API key, a Google account or private data. Start from a clone of `main`:

```sh
make setup     # install the Python dependencies from the lockfile
make eval      # public evaluation, offline
make check     # the Python checks
```

Without Make, run the commands listed under each target in the [Makefile](Makefile).

### Representative case: plan an event, then approve it

```sh
uv run pytest -q tests/test_api.py::test_plan_then_approve_sends_the_tasks_to_the_calendar
```

- **Input:** the request "Fun run on Green Field, open to friends" against the real API and a temporary SQLite
  store, with the checked-in AUB rules, a fixed clock and a **scripted** sequence of planner decisions in place of
  the model.
- **Expected:** `1 passed`. The test asserts that the run ends `done`; the event is `planned` with OSA proposal and
  Hostler booking tasks; the proposal task is due 2026-11-06 and cites rule `kh-aub-proposal`; approving a wrong
  revision answers 409; approving the current one answers 200 and puts the event and its impact form in the
  November calendar.
- **What it does not show:** the model's own choices. Those need a provider key or recordings
  ([eval/README.md](eval/README.md)).

For a case with a scored result, run the keyword checklist baseline on one synthetic event:

```sh
uv run python scripts/eval_plans.py --events eval/synthetic-events.csv --systems checklist --only S02
```

Input: event S02 (an invited-speaker conference) in [eval/synthetic-events.csv](eval/synthetic-events.csv).
Expected: recall 1.00, precision 0.60, 0 missed, 4 false alarms, 0 model calls. This is the baseline ClubOps is
compared against, not ClubOps itself.

### `make eval`

Expected: the checklist baseline on 10 synthetic events scores recall 0.96, precision 0.46 (2 missed, 52 false
alarms, no model calls), and the 2-case learning replay reports no errors. Details and limits:
[eval/README.md](eval/README.md).

## Checks

`make check` runs, in order:

1. Ruff lint and format check (`src`, `tests`, `scripts`)
2. mypy, strict
3. pytest with a coverage gate of 85%
4. contract drift: the generated `schemas/` and `docs/capabilities.md` match the code
5. `TASKS.md` validation
6. Bandit security lint

It does **not** audit dependencies, scan for secrets or check the web app. CI does:
[`ci.yml`](.github/workflows/ci.yml) adds gitleaks over the full history and `pip-audit`;
[`web.yml`](.github/workflows/web.yml) and [`container.yml`](.github/workflows/container.yml) check the web app, the
browser suites and the container.

Expected, 5 December 2026: no failures and coverage 94%. Linux CI: 1777 passed, 1 skipped, 1 expected failure, tests
in about 3 minutes. A Windows laptop: 1770 passed, 8 skipped, 1 expected failure, tests in 24 to 30 minutes.

Web checks (Node 22.12+: lint, format, unit tests, types, production build):

```sh
cd web
npm ci
npm run check
```

Browser checks, Chromium prerequisites and isolated real-local-API tests are documented in
[web/README.md](web/README.md#checks). Do not target synthetic mutation suites at production. `make tasks`
(`WHO=tatiana|christophe|joey` for one person) lists open tasks.

## Traces

Each planner run's request, model calls, tool steps and final state share one `run_id` in the club's `reports/<club>/traces.jsonl` (metadata only, never text). Print one run's timeline:

```sh
uv run python scripts/show_run.py <trace.jsonl> [--run-id run-...]
```

Line shapes and a worked failure and retest: [docs/contracts.md](docs/contracts.md#7-trace-lines).

## Team workflow and data

Contributors and AI assistants: read [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md), the relevant handoff log and [TASKS.md](TASKS.md). Changes go through pull requests and CI. Real club records and secrets stay outside Git; public tests and replay fixtures use synthetic data. See [data provenance](docs/data-provenance.md) and [knowledge-base documentation](docs/knowledge-base.md).
