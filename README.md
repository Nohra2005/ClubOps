# ClubOps

**Sourced event preparation and reviewed club knowledge for student-club cabinets.**

EECE 503P / 798S, Agentic Systems - American University of Beirut - Fall 2026
Tatiana Nohra - Christophe El Chabab - Joey Saade

## Start the review

1. Open the [two-hour guided review](web/PROFESSOR_WALKTHROUGH.md). Three short videos introduce the beginning, midpoint and conclusion; the written checkpoints guide the app activities.
2. Sign in to the [hosted ClubOps app](https://clubops-aub-chris.swedencentral.cloudapp.azure.com) using the Google account arranged with the team. The review uses the **Running Club**. Ammar's Gmail is already on Google's test-user list and configured for both views. At **Test as president or as admin?**, choose **President** first. Choose **Admin** on a later sign-in to inspect platform management; switching requires signing out and back in.
3. Before planning, Chat or learning, open **Settings - AI provider key**, paste your OpenRouter key and choose **Save and check key**. The course key was scheduled to stop on 5 December at noon. Never put a key in this repository. Remove your saved key after the review.
4. Read the [submission report (PDF)](web/report/submission/report.pdf), its [LaTeX source and build instructions](web/report/submission/README.md), and the [evidence and reproduction index](web/GRADING_GUIDE.md).

Video URLs, contact details and the selected example events still need the team's final publication check in the [preparation checklist](web/WALKTHROUGH_PREP.md). The written route is available now. The ten-minute presentation has been delivered; the two-hour review is a separate activity.

The [dated live screenshot gallery](web/evidence/live-2026-12-05/README.md) documents authenticated interface observations. Selected privacy-reviewed images are included in the report appendix.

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

## Team workflow and data

Contributors and AI assistants: read [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md), the relevant handoff log and [TASKS.md](TASKS.md). Changes go through pull requests and CI. Real club records and secrets stay outside Git; public tests and replay fixtures use synthetic data. See [data provenance](docs/data-provenance.md) and [knowledge-base documentation](docs/knowledge-base.md).
