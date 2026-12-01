# Known limitations

What ClubOps does not do, or does not do well yet, stated plainly. Each item was checked against the code
or the docs on 1 December 2026 (main `2da7823`). A fix in progress is marked as such; nothing here is
claimed fixed until it is merged and deployed.

## Outside our control (AUB, OSA, Google, Microsoft)

1. **ClubOps uses Google, not AUB's official Microsoft 365.** AUB accounts, mail and calendars are on
   Microsoft (Outlook). ClubOps signs people in with Google, writes to Google Calendar and reads OSA e-mail
   from its own Gmail inbox. Connecting to Microsoft 365 needs AUB IT's approval, which we did not have
   (D-28, D-56, D-68). In practice: each cabinet member needs a Google account on the cabinet list,
   presidents must forward OSA e-mail from Outlook to the ClubOps address by hand or with a rule they set
   up themselves (D-113), and calendar entries land in Google Calendar, not in Outlook.
2. **The Google app stays in Testing mode** (D-122, office hours Q8). Only people the operator adds as test
   users (up to 100) can sign in; anyone else is refused by Google. Google cancels the Gmail inbox key and
   any connected calendar key every 7 days, so the operator renews the inbox key before each demo or
   evaluation, and a club reconnects its calendar when asked (F-207, F-324). Publishing the app would need
   Google's review and a paid yearly security check for Gmail read access. Dr. Mohanna accepted Testing
   mode on condition that this limit is stated.
3. **ClubOps cannot fill or submit the OSA event proposal.** It is a Microsoft Form behind AUB sign-in, and
   Microsoft Forms has no way for an app to fill it. ClubOps prepares every answer; the president copies
   them into the form and presses submit (D-177).
4. **OSA decides approvals and how clubs pay.** ClubOps lists which approvals and bookings apply, with the
   rule it read, but who approves, whether a request is accepted, and how money is paid or reimbursed are
   OSA's decisions. When ClubOps does not know a rule, it says who to ask; it does not invent one.

## Planning and knowledge

5. **Until the planned fix lands, an event with no known start time is planned at 00:00.** On main
   (`2da7823`) the planner still records a missing time as midnight (`src/clubops/agent/planner.py`, the
   "time is unknown" message). The fix was decided on 1 December: the planner asks for the time, and
   Approve is blocked until every missing proposal field is answered or marked "ask OSA". This item will be
   removed when that fix is merged.
6. **Facts learned before 30 November may show `[PHONE]` or `[EMAIL]`.** Until D-174 (30 Nov), phone numbers
   and e-mail addresses were replaced with these placeholders before the text reached the model, so facts
   learned then were saved that way. New facts keep them (D-174, D-267), but old facts were not rewritten:
   the number is only recovered if someone re-teaches the fact or edits it in Review.
7. **Links in chats and uploaded documents are lost when ClubOps learns from them.** Before a chat export or
   handover document reaches the model, each link becomes `[LINK site]` (only the website name) and each
   9-digit AUB ID becomes `[AUB_ID]` (`src/clubops/redaction.py`, called in `learning/capture.py`). So a fact
   learned from such a source keeps only the website name, and the chatbot cannot give the full link back.
   Links in e-mail forwarded from a verified OSA sender are kept, and a link already stored in a fact is
   put back into chat answers that cite it (F-321).
8. **The separate contacts list is not used.** Storage has a contacts table (D-10, `knowhow/directory.py`),
   but nothing in the app writes to it and the planner never reads it. Contacts reach the planner only
   as approved know-how items (people, offices, partners) that it finds with `search-memory`.
9. **Wrong entries in the AUB rulebook.** Some rulebook entries were found wrong in live tests on
   1 December (poster approval, Hostler, route venue, a room-contact tip shown as a rule). The fix is
   in progress (failure-matrix rows F-366 to F-369, open PR); until it is deployed, plans can show those rows.
10. **One model, one provider.** Every model call goes to Claude Haiku 5.5 through OpenRouter (D-90). A passing
    provider error is retried twice (D-97); if OpenRouter or that model is down, planning, learning and chat
    stop. The client accepts any OpenAI-compatible provider, but there is no automatic switch to another one.
11. **A plan can stop early.** Each plan has a $0.05 cost cap and a 60-step ceiling. A plan that hits the cap
    stops and must be continued by a person; it is not finished silently.

## Evaluation

12. **Small samples, mostly one club.** The final evaluation uses 6 held-out Running Club events, 10 synthetic
    events and 13 ASME events, 3 runs each, on one model. Most real data comes from the Running Club;
    ASME has less. These numbers show direction, not statistical significance, and may not carry over to
    other clubs.
13. **Labels come from the clubs, not OSA.** Which approvals each event needs was labelled by club
    presidents (D-83, eval/README.md). OSA did not review those labels.
14. **Most automated tests use recorded model answers.** CI runs in replay mode, which is free and
    repeatable but checks code against answers recorded once. Quality with the live model is measured only
    in the final evaluation (T-26).

## Operations

15. **Deploys are manual.** No CI job deploys. The operator runs a tested script on the Azure VM
    (`clubops-prod`) through the Azure serial console: it backs up the databases, builds a merged commit, and
    switches only if the new container is healthy, keeping the old image to roll back to.
16. **One small server and SQLite.** The app runs as one API worker behind Caddy on one VM, with SQLite
    files on its disk. There is no second server and no automatic failover.
17. **The debug log is off in production.** `CLUBOPS_DEBUG_LOG` is empty in prod, so a failed live run leaves
    only the normal traces and error messages; reproducing it needs the debug log switched on and the run
    repeated.
18. **OSA e-mail is not yet read daily.** The decided design (D-138) is that trusted OSA e-mail is fetched and
    read every day without a click. That schedule is not built yet: today fetching and reading run only when a
    person clicks. This item will be removed when the daily job is merged and deployed.

## Reproducing our results

Anyone can run the app locally, the tests and the synthetic evaluation without a key (see the README
Quickstart and [eval/README.md](../eval/README.md)). The private Running Club and ASME event files and their
recordings are not in the repo, because they hold real club data; their file hashes are in
`eval/FROZEN.md`, so a grader with access can check they were not changed.
