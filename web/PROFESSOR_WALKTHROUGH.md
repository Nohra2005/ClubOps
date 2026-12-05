# ClubOps: two-hour professor walkthrough

Welcome. This guide is the starting point for exploring ClubOps with the real Running Club. Your arranged Google account can choose President or Admin after sign-in. Choose President first for the Running Club review. Follow the connected workflow below or change the input at any step. Three short videos mark the beginning, middle and end; they guide the review, but the live app is the main experience.

**Beginning video (2 min):** [Start here](VIDEO_LINK_START)

| Need        | Details                                                                                                                             |
| ----------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| App         | https://clubops-aub-chris.swedencentral.cloudapp.azure.com                                                                          |
| Sign in     | Your Gmail is already registered with Google test users. Continue with Google, then choose **President** at the role-choice prompt. |
| AI provider | Before planning, open **Settings → AI provider key**, paste your own live OpenRouter key and choose **Save and check key**.         |
| Help        | CONTACT_NAME · CONTACT_PHONE · CONTACT_EMAIL · REVIEW_WINDOW                                                                        |
| Evidence    | [Grading guide](GRADING_GUIDE.md) · [Final report](report/submission/report.pdf) · [Repository](../README.md)                       |

## Your sign-in choice

Ammar, your Gmail is already configured for this review. After Google sign-in, ClubOps asks **Test as president or as admin?** Choose **President** to enter the Running Club workspace and follow the route below. **Admin** opens the separate platform-management workspace. To switch later, sign out and sign in again; the chooser is part of sign-in, not a separate public page. No second account is needed. This setup is confirmed by the team; the instructions were checked against the frontend flow, not by signing in as you.

## Before you begin

The course OpenRouter key has expired. Add your own key in Settings before any AI-powered step. A few dollars of provider credit should be enough for this session; each plan has a $0.05 limit and can ask before continuing if it reaches that limit. The key is stored encrypted and the app shows only its final four characters. Remove it in Settings or at OpenRouter when you finish.

You may explore and make changes in the Running Club workspace. The one boundary is the real OSA form: you may open it and inspect populated fields, but **do not press Submit**. Google Calendar writes are optional: approving a plan can add tasks to the club's shared calendar, visible to its readers. ClubOps does not write to your personal calendar. If you prefer not to make a shared-calendar change, stop before approving; inspect the already approved example event and its Calendar view instead.

## Route (120 minutes)

| Time         | Activity                                                                                             | Video            |
| ------------ | ---------------------------------------------------------------------------------------------------- | ---------------- |
| 0:00–0:02    | Beginning: purpose and how to use the guide                                                          | Start · 2 min    |
| 0:02–0:10    | Sign in and add your provider key                                                                    | —                |
| 0:10–0:20    | Inspect one finished event; ask Chat a known and an unanswered question                              | —                |
| 0:20–0:45    | Describe and plan a new event; answer questions, inspect sources, edit and decide whether to approve | —                |
| 0:45–1:04    | Review proposal answers and drafts; optionally inspect the real form without submitting              | —                |
| 1:04–1:05:30 | Middle: teaching and evidence limits                                                                 | Middle · ~90 sec |
| 1:05:30–1:18 | Teach the unanswered question, review the proposed fact, approve it, and ask again                   | —                |
| 1:18–1:28    | Inspect role handover information and the interview workflow                                         | —                |
| 1:28–1:40    | Review trust boundaries, measured results and limitations                                            | —                |
| 1:40–1:58    | Your exploration time (18 minutes)                                                                   | —                |
| 1:58–2:00    | Closing reflection and cleanup                                                                       | End · ~90 sec    |

## Follow the chain

### 1. See the club's current work

On **Events**, open **TEAM: insert a verified finished Running Club event title**. Inspect its tasks, proposal, drafts and tips. Open **How this plan was made** to see the recorded steps. In **Knowledge**, open a fact and check **Where it came from** for its source. The event title and its visible contents should be checked by the team before sharing this guide.

### 2. Ask, then plan

In **Chat**, ask a question covered by approved club knowledge, then keep one question the club may not know, for example: “Where do we usually go for breakfast after the Sunday run, and who arranges it?” Treat the response as an observation of the current store; it may not answer as expected.

Open **Events → New event** and describe an event in your own words. You can paste this suggested description and change any detail:

> Sunrise run on the Corniche on Saturday 23 January 2027. Meet at AUB Main Gate at 06:30, run about 5 km, then have breakfast in Hamra. Around 40 AUB students and friends from outside AUB. A sports-drink company offered free water bottles and wants its logo on the poster. Prepare the required approvals, tasks, OSA proposal answers, WhatsApp announcement and Instagram caption. The cafe is not confirmed.

These are proposed event details for this review, not a record of an actual booking. If you review later, choose a future date. Watch the planner's questions and choices. Check the cited rules and any values marked for review, edit details if needed, and decide whether to approve. Approval is a separate human action. If approved, the tasks appear in ClubOps Calendar and may also be written to the shared club calendar.

**Checkpoint:** your saved event is identifiable, questions and sources are inspectable, and its approval state survives reload. An unfinished run or missing requirement should be recorded as such.

### 3. Inspect the paperwork

On the event's **Proposal** tab, compare populated answers, answers that need checking, and fields left for a person. The draft answers are not a substitute for checking the official form. If you open the real OSA form, inspect the fields and close it without submitting. In **Drafts**, review the announcement, social caption and sponsor email; edit them if useful. ClubOps prepares drafts for a person to use.

**Checkpoint:** distinguish filled, unresolved and human-checked proposal answers; the real form remains unsubmitted.

### 4. Teach and check

**Middle video (~90 sec):** [Continue here](VIDEO_LINK_MIDDLE)

In Chat, use **Teach your club** to propose an answer to the question you kept. Open **Review** and inspect the proposed fact and its source. It does not become approved knowledge until you approve it. Then ask the same question in **Ask your club** and inspect the response. A fact you just approved may inform that answer; this demonstrates the review-and-reuse path, not a guarantee that more elapsed time always improves every answer.

Other intake paths include handover interviews, after-event forms and trusted OSA mail. Trusted OSA mail has its own route; do not assume every outside source always waits for human Review.

**Checkpoint:** compare the same question before and after your explicit fact approval, including the source actually used.

### 5. Handover, trust and evidence

Open **Handover** to inspect role information, sources, gaps and work carried forward. You may explore the interview workflow and its Review proposals. This session shows how information can be prepared for an incoming cabinet; it does not establish measured time savings or accuracy gains. New-club onboarding is a separate workflow, not a measured growth forecast.

For the failure exercise, open the [C-54 recovery report](reliability/c54/campaign-report.md). Follow the lost-approval response case: the local API accepted the approval, the test dropped its response, and the client checked saved state before allowing another write. Inspect the [public recovery/security verification](../results/recovery-security-verification.md) for final-state and authorization evidence. These faults run against isolated synthetic tests, while your main review remains in the real Running Club; do not disconnect the live server to manufacture a failure.

Open [monitoring](https://clubops-aub-chris.swedencentral.cloudapp.azure.com/monitoring/d/clubops-production) if viewer access was supplied privately. Inspect completed runs and cost accounting; a dashboard total is not an officer-accepted packet success rate. API, schema and trace limits are in the report.

For trust and evaluation details, use the linked evidence rather than relying on a broad headline:

- [C-54 reliability results](reliability/c54/results.md): approval-only replay was **0/6 → 6/6**. The combined four lost-response cases were **0/24 → 24/24**. These are controlled regression results, not a general live reliability rate.
- [Chatbot evaluation](../results/chatbot-evaluation.md): the approved store answered **8/30** answerable questions; the enriched evaluation copy answered **14/30**. Its extra 35 president-stated facts were not approved in the real store. The enriched-copy correctness breakdown does not describe the approved store.
- [Prompt-injection evaluation](../results/security-evaluation.md): the tested model achieved **0/10** attack objectives with defences off and **0/10** with defences on; the small test does not show the defences lowered attack success. The detector flagged six tested fact-learning attack inputs, but do not expect every hostile-looking sentence to show a warning.
- [Secondary capability assessment](../results/secondary-capabilities.md): learning and handover evidence describes workflow coverage; measured human outcome gains remain unavailable.
- [Known limitations](../docs/limitations.md) and [full report](report/submission/report.pdf).

**Checkpoint:** identify one actual agent choice, one demonstrated recovery with saved-state proof, one protected action, and the limits of the published measurements.

### 6. Your time and close

Use 18 minutes to try another event, ask a difficult question, inspect a source, or explore another workflow. You can use about five of these minutes to sign out, sign in again and choose **Admin**. Inspect Overview, Requests, Clubs, Platform and Activity to see the platform-owner side; sign out and choose **President** again to return to club work. The sample inputs are optional; you can change the content at every step. Before leaving, cancel or delete any test event you no longer want. If you approved a plan that wrote to the shared calendar, canceling the event removes its calendar entries.

**End video (~90 sec):** [Close here](VIDEO_LINK_END)

Thank you for exploring ClubOps. Please tell us what felt useful, confusing or unsupported, and what you would want to verify before relying on it for a real event.

## More detail

- [Architecture](../docs/architecture.md), [API](../docs/api.md), [tool contracts](../docs/contracts.md) and [capabilities](../docs/capabilities.md)
- [Design decisions](../docs/design-log.md), [Failure Matrix](../docs/failure-matrix.md) and [threat model](../docs/threat-model.md)

## Dated live screenshots

The [5 December live evidence gallery](evidence/live-2026-12-05/README.md) shows the provider-key panel, proposal controls, source detail, pending Review and task roles. Public crops omit private record content. These images document observed screens, not a new planning-quality evaluation.

![Where to enter the OpenRouter key](evidence/live-2026-12-05/ai-key.png)
