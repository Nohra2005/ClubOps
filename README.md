# ClubOps

**[Watch the welcome video - about 2 minutes](https://youtu.be/mE82OYmt1oA)**

Then open **[the timed review guide: web/PROFESSOR_WALKTHROUGH.md](web/PROFESSOR_WALKTHROUGH.md)** beside the [live app](https://clubops-aub-chris.swedencentral.cloudapp.azure.com). The guide contains all sign-in steps, suggested inputs, challenges and time allocations; this README describes the project.

[Report PDF](web/report/submission/report.pdf) | [Evidence index](web/GRADING_GUIDE.md) | [Live screenshots](web/evidence/live-2026-12-05/README.md)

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
| Where are architectural decisions and contracts?   | [Architecture](docs/architecture.md), [API](docs/api.md), [contracts](docs/contracts.md)                                                                                                                           |
| What remains unverified?                           | [Limitations](docs/limitations.md), [evidence ledger](docs/evidence.md), [grading checklist G01-G12](TASKS.md)                                                                                                     |

The current final protocol is Freeze 4: ten public synthetic held-out events, with AI-generated labels reviewed by other AI sessions and not checked by a person. It replaces Freeze 3. No completed final comparison table is published in this checkout; final results and their run receipts still need integration. Practice/model-selection results, scripted recovery tests, and live task-quality evidence are different measurements. The report states those boundaries; this README does not claim a final success rate.

The app prepares OSA answers; official approval and external form submission remain the person's responsibility. Follow the walkthrough's instructions before changing the real club cabinet. Google Testing-mode access and connection expiry can require operator assistance.

For key-free offline reproduction (see [the public evaluation instructions](eval/README.md)):

```sh
make eval
```

The deterministic checklist reports recall 0.96, precision 0.46 on its public synthetic set; these are baseline results, separate from the final evaluation.
