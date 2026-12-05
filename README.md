# ClubOps

**[Watch the welcome video - about 2 minutes](VIDEO_LINK_START)**

Then open **[the timed review guide: web/PROFESSOR_WALKTHROUGH.md](web/PROFESSOR_WALKTHROUGH.md)** beside the [live app](https://clubops-aub-chris.swedencentral.cloudapp.azure.com). The guide contains all sign-in steps, suggested inputs, challenges and time allocations; this README describes the project.

[Report PDF](web/report/submission/report.pdf) | [LaTeX and build instructions](web/report/submission/README.md) | [Evidence index](web/GRADING_GUIDE.md) | [Live screenshots](web/evidence/live-2026-12-05/README.md)

**Sourced event preparation and reviewed club knowledge for student-club cabinets.**

EECE 503P / 798S, Agentic Systems - American University of Beirut - Fall 2026
Tatiana Nohra - Christophe El Chabab - Joey Saade

For design questions, see [How ClubOps works: agentic design, alternatives and evidence](web/HOW_IT_WORKS.md).

## What problem it addresses

Cabinet members prepare events from policies, past records and the experience of outgoing officers. ClubOps brings those sources into a shared workspace, prepares a plan and proposal answers, and retains reviewed knowledge for future cabinets. This workflow description comes from the team's experience; the repository does not establish a measured time saving or a completed real-event pilot.

The app combines:

- **An event-planning agent:** selects tools, checks sourced requirements, asks questions and produces tasks and draft material.
- **Human control:** approving a plan requires the `plan_sha256` of the tasks shown. Facts and dated deadlines from OSA mail wait for approval in Review, including mail read by the daily job. [Calendar updates and approval limits](docs/limitations.md#human-control).
- **Club knowledge and Chat:** approved sources support club-specific answers; missing knowledge remains a limitation. Conversation and event-context replies have different evidence conditions from the older strict chatbot evaluation.
- **Continuity:** role references, handover interviews, unfinished work and new-club setup.
- **Operations:** local calendar/task state, configured Google integrations, usage reporting, monitoring and recovery controls.

More relevant, correct, reviewed knowledge can support additional answers. Elapsed weeks alone do not guarantee improvement, and no measured longitudinal learning curve is published.

## Evidence and limits

| Question                                           | Evidence                                                                                                                                                                                                           |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| What are the grading criteria and runnable checks? | [Grading guide](web/GRADING_GUIDE.md)                                                                                                                                                                              |
| What did the final evaluation require?             | [Frozen thresholds](eval/final-thresholds.md), [freeze record](eval/FROZEN.md), [verification status](docs/handoff/g02-verification.md)                                                                            |
| What results are published?                        | [Practice model trial](results/model-trial.md), [chatbot evaluation](results/chatbot-evaluation.md), [secondary-capability assessment](results/secondary-capabilities.md)                                          |
| How are failures and security handled?             | [Recovery/security verification](results/recovery-security-verification.md), [security evaluation](results/security-evaluation.md), [Failure Matrix](docs/failure-matrix.md), [threat model](docs/threat-model.md) |
| Can a reviewer reproduce an example?               | [Public reproduction receipt](results/g09-public-reproduction.md), [C-54 recovery instructions](web/reliability/c54/README.md)                                                                                     |
| Where are architectural decisions and contracts?   | [Architecture](docs/architecture.md), [API](docs/api.md), [contracts](docs/contracts.md)                                                                                                                           |
| What remains unverified?                           | [Limitations](docs/limitations.md), [evidence ledger](docs/evidence.md), [grading checklist G01-G12](TASKS.md)                                                                                                     |

Tatiana is completing the final held-out evaluation. No final comparison table is integrated in this edition; the published verification record remains blocked until the necessary evidence is checked. Practice/model-selection results, scripted recovery tests, and live task-quality evidence are different measurements. The report states those boundaries; this README does not claim a final success rate.

The app prepares OSA answers; official approval and external form submission remain the person's responsibility. Follow the walkthrough's instructions before changing the real club cabinet or writing to its shared calendar. Google Testing-mode access and connection expiry can require operator assistance.

## Run locally

Requires Docker with Compose 2.24+:

```sh
docker compose up --build
```

Open **http://127.0.0.1:8080/login**, choose **Sign in locally** and use the documented synthetic `president@example.com` account. This local development target runs the API and SQLite on loopback and keeps its data/session key in a named volume. `docker compose down` stops it while retaining the volume.

Local sign-in and reading screens need no provider key. **A new model-generated plan needs a matching replay recording or explicit live-provider configuration.** See [deployment/setup](web/DEPLOYMENT.md), [web setup](web/README.md) and the [public replay receipt](results/g09-public-reproduction.md). Copy `.env.example` to ignored `.env` only when configuring it; never commit credentials or private club records.

## Checks

Requires uv/Python and Node 22.12+ for the web app:

```sh
uv sync --locked
make check
cd web
npm ci
npm run check
```

Browser checks, Chromium prerequisites and isolated real-local-API tests are documented in [web/README.md](web/README.md#checks). Do not target synthetic mutation suites at production. The Makefile has no `make eval` target; use the documented runners in [eval/README.md](eval/README.md) and the capability-specific evidence guides.

## Traces

Each planner run's request, model calls, tool steps and final state share one `run_id` in the club's `reports/<club>/traces.jsonl` (metadata only, never text). Print one run's timeline:

```sh
uv run python scripts/show_run.py <trace.jsonl> [--run-id run-...]
```

Line shapes and a worked failure and retest: [docs/contracts.md](docs/contracts.md#7-trace-lines).

## Team workflow and data

Contributors and AI assistants: read [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md), the relevant handoff log and [TASKS.md](TASKS.md). Changes go through pull requests and CI. Real club records and secrets stay outside Git; public tests and replay fixtures use synthetic data. See [data provenance](docs/data-provenance.md) and [knowledge-base documentation](docs/knowledge-base.md).
