# How ClubOps works: questions and evidence

Use this alongside the [two-hour walkthrough](PROFESSOR_WALKTHROUGH.md). The videos introduce the experience; this file explains the technical choices and what the evidence supports. It complements the grading guide rather than replacing its criterion-by-criterion mapping.

## What problem does it solve, and for whom?

Club officers prepare events using information scattered across policies, messages, past events and outgoing officers' knowledge. ClubOps connects an event description to a saved plan, source-linked tasks, proposal answers and communication drafts. Reviewed contributions can remain available to the next cabinet. The immediate outcome is a reviewable preparation workspace with context attached.

The ordinary baseline is an officer finding those sources and moving information between checklists, forms and messages. Wrong answers can create unnecessary work or miss an approval. ClubOps makes sources and uncertainty inspectable; the officer still checks the result. The saved demo shows an actual planning artifact, not a successfully held event. See the [verified live route](PROFESSOR_WALKTHROUGH.md#0008-0018---inspect-the-saved-demo-event-10-minutes).

## Does it actually solve the problem?

It implements useful parts of that workflow: saved event preparation, source access, proposal and draft controls, Review and role references. The walkthrough lets you exercise them with your own inputs. The [dated live gallery](evidence/live-2026-12-05/README.md) documents observed interfaces; screenshots alone do not establish answer quality.

The broader claim needs more evidence. Real officer time saved, accepted event packets and longer-term cabinet continuity are not established by having a working interface or passing synthetic tests. The report separates those intended benefits from published results. The current [Freeze 4 protocol](../eval/heldout-v4-protocol.md) replaces Freeze 3 with ten public synthetic held-out events. Its labels are AI-generated and reviewed by other AI sessions, without a human label check. No completed final results table is published in this checkout; current practice results are not its substitute. See [limitations](../docs/limitations.md) and the [report](report/submission/report.pdf).

## What makes it agentic?

The planner works through an incomplete event description using bounded actions. It can choose which information to retrieve, what clarification to ask and what next step to take before constructing a plan. In the new-event exercise, inspect the available run steps to see a particular choice and what it produced. The design rationale is adaptation to combinations of event details and missing information, rather than one fixed sequence for every event.

A model-written checklist alone would not establish agentic behavior. A trace must connect an actual model choice to a tool result or question and then to the saved outcome. The saved demo currently has no visible step-history section; use the new run and published evaluation artifacts where available. See [architecture](../docs/architecture.md), [capabilities](../docs/capabilities.md) and [API](../docs/api.md).

## Why not just RAG?

Retrieval-augmented generation is useful here: retrieving approved club facts and sourced rules helps ground answers. We use retrieval as part of the workflow. A question-answering RAG system could be sufficient if the only task were finding a policy paragraph.

Our target task also includes clarifying incomplete inputs, maintaining event state, assigning tasks, preparing related materials, revising them when details change and capturing reviewed knowledge. Retrieval alone does not specify those steps or their approval boundaries. An agent is one way to coordinate them. This rationale does not prove it beats a well-designed retrieval pipeline on every task.

## Why not a fixed checklist, workflow or one large prompt?

Rules are appropriate for stable validation, authorization and known conditions. A fixed workflow may be cheaper and easier to test when the input and branches are predictable. We keep deterministic enforcement around the planner rather than asking the model to enforce access permissions.

The proposed advantage of the planner is flexible clarification and source use for varied descriptions. That advantage must justify its added latency, cost and failure opportunities. The [historical model-plus-rulebook comparison](../results/model-trial.md) reports tradeoffs: the rulebook caught more approvals for the selected model, while producing more wrong extras, at lower cost and latency. It is a five-practice-event comparison, not evidence of universal superiority or a pure RAG ablation. A strong simpler system matching final task quality at lower cost would weaken the case for using an agent.

## What does the person control, and what do rules enforce?

The model proposes work within the tool contracts. Authorization and validation are application responsibilities. The officer reviews the plan and explicitly approves it; drafts remain reviewable, and the real OSA submission is a separate human action. Ordinary teaching creates candidates for Review; trusted OSA intake has a separately documented exception. See [contracts](../docs/contracts.md), [threat model](../docs/threat-model.md) and [security evidence](../results/recovery-security-verification.md).

## Does the system learn or retrain the model?

The demonstrated learning path grows reviewed club knowledge with provenance. Ask an unanswered question, contribute a genuine answer, review it, and ask again. Retrieval may then use that contribution. This does not update model weights. More relevant approved knowledge can help; stale or incorrect knowledge can also hurt. The proposed adoption period in the report is a plan for contributing and reviewing information, not a measured timeline to guaranteed improvement.

## What failed, what changed, and what was retested?

One tested failure occurred after the server accepted an approval but its response was lost. The earlier client repeated the approval request in all six V02 trials. The fix checks saved state before offering another approval. In the six retests, the trace contained one approval POST and the approved state survived reload. Both versions had an approved final event; the improvement was avoiding the repeated request after an ambiguous response.

These are synthetic local-API results, not a production incident rate. Follow the [failure/fix/receipts](../results/recovery-security-verification.md), [campaign protocol and counts](reliability/c54/campaign-report.md), [reproduction instructions](reliability/c54/README.md) and [Failure Matrix](../docs/failure-matrix.md).

## What evidence covers security and operating constraints?

The [recovery/security summary](../results/recovery-security-verification.md) pairs a denied cross-club action with a legitimate president's approval and verifies saved state. It also records incomplete attack runs and residual risks; a small corpus with no observed successful attacks does not establish general immunity.

Each plan has a $0.05 spend limit and can stop for continuation. The [dated host usage receipt](report/host-planner-usage-2026-11.json) records planner-only usage: nine recorded runs, seven marked successful, two failed and $0.0206742 total cost. Its cost per successful plan is based on recorded status, not officer acceptance. Trace timing was unavailable in that receipt. C-54 used scripted models and $0 provider calls; its elapsed times cannot stand in for live-model latency. A separately supplied [4 December Grafana export](evidence/operations-2026-12-04/README.md) provides a later operational snapshot, including displayed model-call latency and retries. Its global time filter is not legible; it is not a paired evaluation. The final evaluation must supply the relevant task-quality, latency, retry and cost denominators together.

## How does this address the professor's slides?

| Slide emphasis                                                     | Where to look                                                                             |
| ------------------------------------------------------------------ | ----------------------------------------------------------------------------------------- |
| One entry point; inputs and expected results (3)                   | README welcome video, timed walkthrough and example event input                           |
| User, baseline and difficult case within the first ten minutes (4) | Walkthrough's opening orientation, saved demo route and linked baseline/recovery evidence |
| Recovery after an accepted action; verified final state (6)        | V02 failure/fix/receipts and local reproduction instructions above                        |
| Agent decisions, enforcement and human approval (8)                | New-run steps, architecture, API and contracts; agentic explanation above                 |
| Traces, latency, retries, usage, cost and a real constraint (8)    | Published receipts and campaign accounting; missing live measurements remain explicit     |
| Protected action and residual risk (8)                             | Denied/legitimate action pair and security evaluation                                     |
| Usefulness, failure-to-fix depth and a fresh case (9)              | Connected live workflow, V02 retest and free exploration with editable inputs             |

Joey is handling the raw-65-point optimization/rubric mapping. This file addresses the design questions and the professor's review route; it does not assign or promise a grade.

## What are the main limitations?

1. **Planner latency.** Planning can take time because the agent makes several model/tool calls and may ask follow-up questions. That wait can be reasonable compared with manually finding policies, assembling tasks and preparing paperwork. We have not measured total officer time saved, so this is the intended tradeoff rather than a proven speed advantage.
2. **A learning and adaptation period for each club.** A new club starts with limited club-specific context. Officers need to contribute useful documents, correct information and review proposed knowledge; they also need to learn the workflow. The Running Club you see is partway through that process. Improvement depends on relevant, accurate contributions, not simply on weeks passing.
3. **Incomplete or outdated knowledge.** Missing facts, ambiguous policies or stale sources can lead to questions, omissions or unsuitable suggestions. Source links and visible uncertainty help officers review the result, but important requirements still need checking with the source or OSA.
4. **External-service dependence.** AI features need an available provider and credit; Google test-user access and AUB form/sign-in requirements can affect the experience. Changes to the official form can require extension updates. The app cannot decide official OSA acceptance.
5. **Limited validation of long-term benefits.** Existing evidence covers specific practice cases, interface workflows and controlled recovery/security tests. It does not yet establish reliable performance across every club, sustained time savings or better cabinet handovers. Final evaluation and observed club use are needed to test those broader benefits.

See the [recorded limitations](../docs/limitations.md) and [report](report/submission/report.pdf) for scope and evidence.
