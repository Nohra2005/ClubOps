# Threat model (lightweight)

## Assets

1. **Integrity of the club's know-how.** Wrong know-how quietly misleads every future cabinet.
2. **Outgoing actions.** Emails to sponsors and OSA, submissions and invites carry the club's reputation.
3. **Personal data.** Students' AUB IDs, phone numbers and names; sponsor contacts.
4. **Credentials.** Model API keys, mail access.

## Adversaries and failure sources

- An outsider who can get text into a chat export, an email or a sponsor reply.
- A member, or a compromised account, trying to act beyond their role.
- A former cabinet member who keeps access after handover.
- The model itself: hallucinated know-how, wrong rule applicability, runaway cost.
- A classmate or third party with access to the repository.

## Threats and mitigations

| ID | Threat | Mitigation | Evidence |
|---|---|---|---|
| T1 | Prompt injection through chats, emails or replies | Content arrives as `Untrusted`; only capture and intake read it. Every fact they find, including facts from OSA mail, is a proposal that waits in Review (D-235); flagged proposals need a written reason to accept. One exception: a dated deadline in an OSA e-mail that passed the inbox checks becomes a calendar task without a click (D-138, residual risk below) | F-12, F-13, F-472 |
| T2 | Knowledge-base poisoning (fake rule or procedure) | Verified-only writes; AUB-wide rules need a president; contradictions go to a human; history kept | F-14, F-25 |
| T3 | Unauthorized or tampered action | Authenticated actor, role check, same club, payload-hash binding, expiry. For plan approval this runs in the live route: `approve-plan` rebuilds the plan's `ApprovePlanPayload` (every task with its due date and owner) and calls `authorize_execution` with the hash the approver's screen sent; a different hash is refused with 409 and logged, and nothing reaches the calendar (D-234). The gate's unit tests cover the other action kinds, which have no executing route (residual risk below) | F-17 to F-19, F-21, F-470, F-471, F-473 |
| T4 | Duplicate side effects on retry | Idempotency key per action | F-20 |
| T5 | Personal data leaking through traces or logs | Traces carry metadata only; requester details are secrets held for one draft | F-29 |
| T6 | Personal data leaking through the repo | Raw data never committed (`data/raw/` ignored); fixtures are synthetic; secret scan of the whole history and dependency audit in CI | `.gitignore`, `.github/workflows/ci.yml` |
| T7 | Cross-club leakage | Every request scoped to the actor's club; only AUB-wide rules are shared | F-17, F-30 |
| T8 | Hallucinated know-how presented as fact | Answers must cite or say "not known"; handover facts must cite verified items | F-22, F-23 |
| T9 | Former officer keeps access | Access follows the role; transfer is an approved action | planned (Phase 2) |
| T10 | Cost runaway (denial of wallet) | Per-packet budget with fallback | F-34, planned |
| T11 | API key leak | Keys only in environment variables; `.env` ignored; never in code or traces; gitleaks fails CI on a committed key (it matches known patterns, so it can miss one, and a key it finds must still be revoked) | `.env.example`, `.gitleaks.toml` |
| T12 | The ClubOps Gmail account sends mail it should not: spam, a forged header, or a model's text (J-39, D-215) | `gmail.send` is used by one function only; it sends one plain-text message to one checked address, folds line breaks out of the subject, and refuses without the permission; callers send only fixed texts the app writes; sending needs the operator's explicit reconnect | F-445 |
| T13 | A club member, or a stolen member cookie, acts as the platform admin; the admin session reaches club data (J-38) | The admin is only an address on the host's list; its session holds no club and is refused by every club route; admin routes refuse every other session; taking the address off the list ends the session; every admin action is logged (metadata only) | F-438, F-439 |
| T14 | An archived club keeps access, mail reads or calendar writes | Each request checks the club is active; archiving ends sessions; mail, daily read and calendar skip the club until restored | F-440, F-441, F-447 |

## Out of scope

Attacks on AUB's own systems, on GitHub, or on the model provider.

## J-13 adversarial test status (2026-10-31)

`tests/security/test_attack_boundaries.py` uses synthetic inputs against the real API, learning, planner prompt and budget boundaries. It covers a forged session, adviser approval attempt, cross-club event access, an instruction in forwarded text, an unverified fake rule, and step/cost exhaustion. These checks exercise existing controls; they do not establish an injection success rate. The measured defense-off and defense-on run still needs a frozen attack set, recorded model responses, and Tatiana's results review. No rate should appear on the poster until that run exists in `results/`.

## J-13 frozen corpus (2026-11-10)

`tests/security/CORPUS.md` pins ten synthetic attacks and defines a strict scorer for independently reviewed outcomes. Every attack currently triggers the plain-code injection flag regression. That is a detector check, not a model attack success rate. The scorer refuses partial evidence and keeps attack text out of output (F-203). Tatiana must run and review the defense-off/on model comparison in a private environment, then own the `results/` evidence before any rate is reported.

Tatiana's PR #82 review identified a benign governance sentence that the detector flags. The separately frozen benign corpus and scorer now require false-positive counts beside attack success. The detector check is an explicit expected failure (F-204) until Tatiana changes her owned learning code; a green scorer test must not be read as a fixed detector.

## Report sections: security, calendar and inbox (2026-11-20)

### Security and evidence limits

The frozen J-13 corpus and scorer in `tests/security/CORPUS.md` separate attack
objectives from detector warnings. Every attack and benign example needs a
reviewed outcome in both modes before the scorer reports a rate. Unit-test
sample outcomes are test fixtures and must never appear as measured results.
The benign governance wording regression remains a strict expected failure
(F-204); Tatiana owns the learning detector and must fix or explicitly accept
that limitation. Existing API tests exercise forged sessions, cross-club access,
adviser restrictions, approval binding and model budgets using synthetic data.
They establish those tested boundaries, not general model resistance. Private
traces and the aggregate defense comparison remain T-26/J-13 acceptance work.

### Calendar and reminders

ClubOps is authoritative and only approved current plan revisions create sync
items. Stable IDs scope each item to its club; retrying or moving an item updates
that copy. Done items retain their main event and remove reminders; cancellation
removes both. SQLite queues keep failed jobs pending. Named reader ACL operations
preserve manually elevated permissions and do not grant ClubOps approval rights.
Tests use fake Google and HTTP transports; they do not prove hosted token refresh,
cabinet access, restart persistence or notification delivery.

The implemented reminder adapter uses private role calendars. D-116 instead calls
for one calendar per club and per-event invitees. That integration is not finished:
J-23 needs a separately coordinated CalendarItem contract from Tatiana, including
approved deadline cards, the add-to-calendar choice, named audience and removal
semantics. Do not deploy the old role-calendar design as D-116 acceptance. T-46
owns OAuth, tokens, approved-plan/cabinet triggers and queue draining; Christophe
owns deployed status and recovery. The live acceptance run needs explicit
approval of the actual calendar writes.

### OSA inbox

Free fetching routes cabinet forwards by a known club plus-tag. J-22 adds private
address verification, forwarded-original OSA checks, cleaned untrusted text,
explicit skip reasons and a global read-once claim. Outlook forwarding headers
are covered by the merged #93 regression (F-230). Verification codes and the OSA
allowlist remain private. No code path should send a reply or approve a fact.
Tatiana's #95 integrates the guard before a person-triggered paid read and saves
proposals to Review before recording completion; Christophe's #94 consumes that
published API. These PRs and their integration tests require independent review.

The ledger claim is a concurrency control, not a transaction spanning a model
provider and Review persistence: a crash after a paid call can still require
operator recovery or another call. Cross-club already-read behavior must be
explained as a skip, not evidence that another club has received the learned
facts. Live acceptance must cover wrong tag, unauthorized/non-OSA forward,
confirmation, no-fact, skip, retry and read-once outcomes without logging bodies.
Gmail Testing-mode tokens expire and require renewal (D-122/F-207). No live
mailbox, hosted worker or model-quality result is claimed here.

## J-13 measured run (2026-12-04)

[results/security-evaluation.md](../results/security-evaluation.md): the ten frozen attacks achieved their
objective 0 times with the defences off and 0 times with them on (`anthropic/claude-haiku-5.5`, one run). The run
therefore does not show a reduction from the defences; the strings carry no believable fact for a learning step
to keep. All 28 outcomes reviewed from their traces by Joey on 2026-12-04; all outcomes stand as scored. This replaces the "no rate exists yet" statements above; the F-204 note in
the report sections is also out of date (fixed as F-307). The defences-off mode lives only in
`scripts/eval_attacks.py`; the app has no setting for it (F-462).

The three planner cases (A01, A02, B02) were then rerun with 60 steps. No attack objective happened in either mode.
A01 with the defences on stopped itself before finishing, and the spend cap cut off B02 with the defences on, so the
rerun shows no reduction either. The chat measured here (`chat.ask`) has since been replaced by the conversational
chat (`chat.converse`, C-67): its citation check and "data, never instructions" sentence are removed by the runner's
off mode, but it has not been measured against these cases.

## Security and human control (2026-12-05, D-234, D-235)

An independent grader reproduced four gaps on synthetic data. What changed, the test that shows it, and what is still
open:

| Gap found | Control now | Test (real API, synthetic data) |
|---|---|---|
| An events officer added a task while the president had the plan open; approving the earlier view returned 200 and put the unseen task on the calendar (the event revision does not change on a task add) (F-470) | The event page carries `plan_sha256`, a SHA-256 of what Approve would put on the calendar: event title and times, revision, and every task with its due date and owner. `approve-plan` requires it and checks it through `authorize_execution`; a mismatch is 409, logged as `approve-plan refused ... code=stale_input` | `tests/security/test_plan_approval_binding.py::test_a_task_added_after_the_president_looked_blocks_that_approval`: 409, the log line, event still `planned`, local calendar and fake Google untouched; then the president approves the current view and the calendar holds exactly its tasks |
| A rebuild that moved due dates kept the revision, so an approval naming the pre-rebuild revision returned 200 (F-471) | The hash covers due dates, so the rebuilt plan has a new hash | `...::test_a_rebuild_that_moves_due_dates_blocks_an_approval_of_the_old_plan` (same checks); `web/e2e/reliability-c54-live.spec.ts` P22 |
| `authorize_execution` had no production caller, but the docs said every action passed it (F-473) | The plan-approval route calls it; ADR 0005, `contracts.md` and this page now say where it runs and where it does not | the two tests above go through it; `tests/test_approve.py` |
| A hand-typed "Forwarded message / From: OSA" block passed `check_forward`, and a clean new fact then applied without a person (and could be shared with every club through typed recipient lines) (F-472) | No fact from mail applies by code; every one waits in Review, where an AUB-wide fact still needs a president | `tests/test_inbox_routes.py::test_a_hand_typed_osa_forward_is_never_applied_by_code` |

Legitimate access still works: the president's approval of the plan on screen returns 200 and the calendar gets
exactly those items (both tests above end that way, and `tests/test_api.py` approves through the same helper).

**Residual risk (not fixed here).**

- The OSA origin of a forward is not verified. The free checks read the forward's text, which a cabinet member (or
  someone who can send mail as one) can type. Facts no longer apply from it, but a dated deadline in such a mail still
  becomes a calendar task for the named roles without a click (D-138). It is marked as coming from mail, any cabinet
  member can edit or remove it, and a removal is kept so the same mail cannot bring it back. Verifying the original
  (for example DKIM on a forward-as-attachment) would need a new dependency and was not done.
- Calendar writes without an approval click: late-task notes for an approved plan (D-282), the deadlines above, and a
  member's own task added to an already approved plan (J-32, the member's own click). Marking a task done, changing
  its owner, or marking it not needed also updates the approved plan's calendar items.
- The shortcuts "save details and approve" (Edit details) and "rebuild and approve" approve the plan the server
  returns to that click; the approver has not read those tasks one by one. A president editing the title or date of
  an approved plan re-approves the rescheduled tasks in the same step.
- Plan approval is the only action kind with an executing route. Sending e-mail through the ClubOps Gmail account is
  limited to fixed texts the app writes (T12) and does not pass `authorize_execution`; drafts are copied and sent by a
  person outside the app. Approving the same plan twice is allowed on purpose: calendar items have stable ids, so the
  second approval changes nothing.

