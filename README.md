# ClubOps

> **Team and AI assistants, start here:** [`AGENTS.md`](AGENTS.md) (protocol) · [`docs/plan.md`](docs/plan.md) (big picture and rubric coverage) · [`TASKS.md`](TASKS.md) (who does what; `make tasks WHO=<name>`).

**An AI agent that keeps a student club's know-how alive across cabinet handovers, and uses it to prepare the club's event paperwork.**

EECE 503N / 798S Agentic Systems · American University of Beirut · Fall 2026
Tatiana Nohra · Christophe El Chabab · Joey Saade

## The problem

AUB club cabinets are volunteers who change every year. How things actually get done (which form, how far ahead, who to call, what went wrong last time, why a decision was made) lives in old WhatsApp chats and people's heads, and leaves when they graduate. Meanwhile every event needs a 52-question OSA proposal (including conditional sections), a venue booking, an Expense Form, sponsor confirmations and reminders, and small mistakes get submissions sent back.

## What ClubOps does

- **Captures know-how** from the club's chats, handover material, retrospectives and OSA emails. The model proposes; a cabinet member verifies. Nothing is learned silently.
- **Builds handover packs** per role, every line citing its source, after interviewing the outgoing officer about the gaps it finds.
- **Prepares event packets**: works out which AUB rules apply, drafts the proposal form, plans deadlines backward from the event date, and surfaces the club's own lessons at the moment they matter.
- **Never acts alone.** Every email, submission and invite waits for an approval bound to its exact content.

Start with [docs/architecture.md](docs/architecture.md). Contracts: [docs/contracts.md](docs/contracts.md) and the generated [docs/capabilities.md](docs/capabilities.md).

## For a reviewer: start here

1. Read [docs/architecture.md](docs/architecture.md) (what the model decides, what code decides, what a person decides),
   then [web/GRADING_GUIDE.md](web/GRADING_GUIDE.md), which maps the course rubric to evidence.
2. Run `make setup`, `make eval` and `make check` (below). None needs an API key, a Google account or private data.
3. Run the representative case.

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

For a second case with a scored result, run the keyword checklist baseline on one synthetic event:

```sh
uv run python scripts/eval_plans.py --events eval/synthetic-events.csv --systems checklist --only S02
```

Input: event S02 (an invited-speaker conference) in [eval/synthetic-events.csv](eval/synthetic-events.csv).
Expected: recall 1.00, precision 0.60, 0 missed, 4 false alarms, 0 model calls. This is the baseline ClubOps is
compared against, not ClubOps itself.

## Quickstart

### Run the complete app locally

Requires Docker with Compose 2.24+ (no Google account or model key needed for local sign-in):

```sh
docker compose up --build
```

Open **http://127.0.0.1:8080/login** and choose **Sign in locally**, using the synthetic
`president@example.com` account. The local target runs the real API and SQLite; it
stores data and a random local session key on a named volume. It binds to loopback.
This is a development setup; public deployment uses the separate production target.

Copy `.env.example` to ignored `.env` only when configuring a provider or recordings.
Replay is the default: reading screens/signing in needs no provider calls, while a new
model-generated plan requires a matching recording or deliberate provider setup.
`docker compose down` stops the app and retains its volume. See
[deployment and proxy trust setup](web/DEPLOYMENT.md) for production requirements,
optional local CA configuration, checks and storage limits.

### Work without Docker

Requires [uv](https://docs.astral.sh/uv/) (it installs Python 3.11+ if needed) and GNU Make. The web app also
needs Node 22.12+.

```sh
make setup     # install the Python dependencies from the lockfile
make check     # the Python checks, below
make eval      # public evaluation, offline
make tasks     # open tasks; WHO=tatiana|christophe|joey for one person
```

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

`make eval` expected results: the checklist baseline on 10 synthetic events scores recall 0.96, precision 0.46
(2 missed, 52 false alarms, no model calls), and the 2-case learning replay reports no errors. Details and limits:
[eval/README.md](eval/README.md).

Without Make, run the commands listed under each target in the [Makefile](Makefile).

Web checks (lint, format, unit tests, types, production build):

```sh
cd web
npm ci
npm run check
```

Browser suites and the local API setup are in [web/README.md](web/README.md) and [docs/api.md](docs/api.md).

## Status

Updated 5 December 2026. The live task list is [`TASKS.md`](TASKS.md); what does not work yet is in
[docs/limitations.md](docs/limitations.md).

| Part | Where |
|---|---|
| Contracts (schema version 0.16.0) | `src/clubops/contracts/`, `schemas/` |
| Planning agent: the model picks its next step from 6 tools; code refuses unsafe steps; $0.05 per plan, 60 steps as a safety ceiling | `src/clubops/agent/` |
| Club memory, learning from chat, documents, after-event forms and OSA e-mail | `src/clubops/knowhow/`, `src/clubops/learning/`, `src/clubops/inbox/` |
| AUB rulebook: 27 rules, each quoting its source | `data/rulebook/aub-rules.json` |
| API, chat, calendar, drafts | `src/clubops/api/`, `src/clubops/chat/`, `src/clubops/calendar/`, `src/clubops/drafts/` |
| Web app | `web/` |
| Evaluation runners and published results | `src/clubops/evaluation/`, `scripts/`, `results/` |

Evaluation results and their limits are in [`results/`](results/) and the [evidence ledger](docs/evidence.md). The
held-out comparison uses private club data and cannot be rerun from this repository alone.

## Documentation

Learning evaluation (C-27): [offline command, CSV mappings and metric limits](web/LEARNING_EVALUATION.md).
The checked-in replay example uses only synthetic data and no API key; real private-set results remain T-26.

| | |
|---|---|
| [Architecture](docs/architecture.md) | Components, agentic vs deterministic vs human, trust boundaries |
| [Contracts](docs/contracts.md) · [Capabilities](docs/capabilities.md) | Schemas, validation, authorization, error behaviour |
| [Knowledge base](docs/knowledge-base.md) | What know-how is; scope, lifetime, retrieval, privacy |
| [Failure Matrix](docs/failure-matrix.md) · [Threat model](docs/threat-model.md) | Failures and their regression tests; threats and mitigations |
| [Evaluation](eval/README.md) | Datasets, baselines, metrics, held-out protocol |
| [Data provenance](docs/data-provenance.md) | Where data comes from, consent, redaction |
| [Rubric map](docs/rubric-map.md) · [Evidence ledger](docs/evidence.md) | Where each course requirement and each claim is backed |
| [Known limitations](docs/limitations.md) | What ClubOps cannot do or does not do well yet |
| [Challenges](docs/challenges.md) | What was hard, what we did about it, and which docs to keep current |
| [Decisions](docs/adr/) · [Contributing](CONTRIBUTING.md) | Why things are the way they are; how we work |

## Limitations

The full, honest list is in [docs/limitations.md](docs/limitations.md). The main ones: ClubOps uses Google (sign-in, Calendar, Gmail), not AUB's official Microsoft 365; the Google app stays in Testing mode, so only listed test users can sign in and the Google connections expire every 7 days; ClubOps prepares the OSA proposal answers but cannot fill or submit the Microsoft Form; OSA, not ClubOps, decides approvals and payments; the evaluation samples are small and mostly from one club.
