# Secondary capability assessment (G08)

## Chatbot

In the 24 November live test, Chat answered **8 of 30 answerable questions** with the club's **115 approved facts** and **14 of 30** with an **enriched evaluation copy containing 151 facts**, including 35 president-stated facts that had never been approved into the real store. The enrichment did not change the real store. [Published chatbot results](chatbot-evaluation.md)

On the enriched copy, the 14 answers comprised 13 correct and one partly correct, with supporting citations for all 14. Chat abstained on 16 of the 30 answerable questions and on all 11 questions labelled unknown that remained in scoring. The report excluded one of the 42 frozen questions because the enrichment supplied an answer to a question labelled unknown, leaving 41 scored. This comparison covers one club, one model and one marker who also supplied the added facts. The citation and correctness breakdown applies to the enriched copy. [Scoring and exclusions](chatbot-evaluation.md)

## Learning

Teach can queue a fact for Review. After an individual approval, Chat can use the saved fact in a follow-up answer. The checked-in replay exercises **two synthetic cases**, one teachable fact and one greeting, each starting with an empty in-memory store. It uses fake-model recordings, compares the answer before teaching with the follow-up after sandbox approval, and exports blank human ratings. The ten-case human-rating protocol has no published scores here, so the evidence supports the approval and reuse workflow. [Teach regression](../tests/test_learning.py) · [Replay fixture](../tests/fixtures/learning.README.md) · [Rating protocol](../web/LEARNING_EVALUATION.md)

## Handover

An outgoing officer can send interview answers to Review as proposals and return to skipped questions. Synthetic API regressions cover the assigned-officer and Review boundaries, and the sample workspace shows an incoming officer a welcome view with inherited work and role references. The planned blinded comparison of **8 volunteers answering 10 questions each** did not run. Time savings and improved answer accuracy remain unmeasured. [Interview regressions](../tests/test_handover_interview.py) · [Sample walkthrough](../docs/demo-handover.md) · [Protocol](../eval/handover-test.md) · [Limitations](../docs/limitations.md)

## Proposal drafts

The proposal draft fills known event and profile fields and leaves unresolved conditional answers for the cabinet. Synthetic regressions exercise the official form template. The separate J-19 scorer test uses **one synthetic proposal with four applicable non-file fields** deliberately spread across four scoring categories: one correct, one wrong, one left for a person and one filled without a verified answer. It also produces two form-validation errors. The scorer uses normalized text matching and labelled conditions. These counts exercise the scoring categories, and the repository provides no published comparison with real submissions or cabinet acceptance rate. [Draft regressions](../tests/test_proposal_draft.py) · [Scorer fixture](../tests/test_eval_proposals.py) · [Scoring code](../scripts/eval_proposals.py)

## New-club onboarding

A president can complete setup questions without chat history. The synthetic setup tests exercise shared approved rules, isolated club stores and proposed setup facts waiting in Review. The J-20 checklist evaluates **three synthetic clubs across five stages** (15 club-stage rows over six distinct event labels): shared rules only, then one, three and four assumed-approved interview answers, then starter documents as well. This checks the staged pipeline. Matching model replays for the ClubOps curve are missing. The ASME freeze lists 13 events, and its onboarding leak-check table remains unfilled. The evidence supports the setup workflow, with no measured gain from adding club knowledge or verified ASME acceptance in these artifacts. [Setup guide](../web/CLUB_SETUP.md) · [Setup endpoint tests](../tests/test_setup_endpoint.py) · [Synthetic freeze](../eval/new-club-FROZEN.md) · [ASME freeze and leak check](../eval/FROZEN.md)
