# Presentation readiness, updated 1 December

The shipped core includes event planning, sources and Review, knowledge with
expiry, Google sign-in, Calendar and Inbox connections, and the bottom dock.
The user has confirmed the live Chat, Calendar connection and Inbox.

Chris reports that Tatiana tested event creation and corrected unrelated rule
selection through classification and prompt changes. This is partial event-flow
acceptance; it does not confirm a complete approved plan, phone use, tasks or
Calendar connection in that test. Earlier Calendar/Inbox confirmations remain
separate historical evidence.

Monitoring acceptance was recorded on 1 December against deployed revision
`ccc6fda337d03fe050a8f7681bc189605e692986`: six authenticated Grafana panels
returned samples, a public request appeared within a minute, and the observer
alert fired and recovered. See the [sanitized receipt](observability/live/production-check.json).
This dated observation does not establish the current running revision. The report
screenshot, detailed model metrics and outbound email alerts remain unavailable.

## Remaining work that requires another input

| Task      | Current result                                        | Required next evidence                                                       |
| --------- | ----------------------------------------------------- | ---------------------------------------------------------------------------- |
| C-13/C-18 | Published adapters and deployed app                   | Cabinet acceptance of an entire real plan and all relevant screens           |
| C-14      | HTTPS app and phone layout verified                   | Cabinet phone-use confirmation                                               |
| C-20      | Real November planner report is available             | Owner-produced token, latency and feature trace coverage                     |
| C-21/C-33 | President interview and starter checklist implemented | Actual ASME onboarding acceptance                                            |
| C-22      | Evaluation depends on T-26                            | Frozen results and thresholds from Tatiana, plus assigned workflow ownership |
| C-26      | Six-panel live monitoring acceptance recorded         | Report screenshot and feature-owner detailed model metrics                   |
| C-28/C-15 | Timed synthetic screenplay and silent backup exist    | Team rehearsal, narration and live demo acceptance                           |
| C-29      | Owned report/setup sections prepared                  | Joey's successful fresh setup and Tatiana's report incorporation             |
| C-30      | Rubric evidence guide prepared                        | Final evaluation/report and independent final assessment                     |
| C-31      | Board reconciler and four Monday iterations recorded  | Team verification of actual weekly review evidence                           |
| C-39      | Synthetic lifecycle shipped; live API in J-35 review  | Merge and deploy J-35; invitations and term-aware chat stay out of scope     |
| C-41      | Event/General conversation preview in #183            | Server conversation history and event context API in issue #184              |

## Recommended live demonstration sequence

1. Open the saved Events view and explain the cabinet continuity problem.
2. Plan one authorized demonstration event. Answer a missing fact and inspect sources.
3. Review the result and approve only the intended plan.
4. Ask an answerable question, show its source, then ask an unknown question.
5. Teach one demonstration fact and show that it waits in Review.
6. Show the Calendar and Inbox connection statuses.
7. Close with the recorded planner cost and the known limits above.

Use [the timed script](../docs/demo-script.md) and
[the grading guide](GRADING_GUIDE.md) for the evidence links. Keep private club
messages, account credentials and personal details out of the recording.
