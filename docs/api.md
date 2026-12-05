# Backend API (T-22) — what the web app can call

Code: `src/clubops/api/`. Tests: `tests/test_api.py`. Interactive list of endpoints: `/api/docs` on a running server.

Run it locally (dev sign-in on, no Google, recorded/fake model):

```bash
CLUBOPS_DEV_LOGIN=1 CLUBOPS_COOKIE_SECURE=0 uv run uvicorn clubops.api.app:build --factory --reload
uv run python scripts/load_rulebook.py --data-dir data/app      # the 25 AUB rules
uv run python scripts/add_member.py running-club "Your Name" you@mail.aub.edu president
```

## Conventions (answers to `web/API_NOTES.md`)

| Topic | Decision |
|---|---|
| Response shape | Bare JSON, no `Result` envelope. Screens get the view models of `web/src/api/types.ts`; `/api/runs/*` returns the `AgentRun` contract as is (`schemas/plan-event.response.json`). |
| Errors | HTTP status + `{"detail": "<plain sentence>"}`: 401 not signed in, 403 not allowed (or missing header), 404 not found (also another club's data), 409 changed since loaded, 422 bad input, 501 not built yet. |
| CSRF | **Every** POST, PATCH and DELETE needs `X-Requested-With: ClubOps`, including bodiless POSTs (`rebuild`, `continue`) and file uploads. The frontend now sends it in all these cases; the browser sets multipart boundaries. |
| Sign-in | Google (D-56), any Google account: AUB accounts are Microsoft, and Microsoft sign-in would need AUB IT's approval, so the president puts each member's Google e-mail on the cabinet list (D-68). The browser gets Google's ID token (Google Identity Services, client id from `CLUBOPS_GOOGLE_CLIENT_ID`) and posts it to `POST /api/auth/google {credential}`. The server checks it with Google and matches the e-mail to the cabinet list. Session = HttpOnly, SameSite=Lax cookie, 7 days. `POST /api/auth/logout` ends it. `POST /api/auth/dev {email}` exists only when `CLUBOPS_DEV_LOGIN=1`. |
| Who may do what | J-25 (D-201): any signed-in member, the adviser included, reads events, calendar, knowledge, review list, handover and usage. Changing anything needs a **feature** of the member's club role (see "Roles and features" below), else 403. The adviser has no features. Managing members and roles, connecting/disconnecting/sharing the calendar and restoring expired knowledge are president only. Ordinary members have no account. |
| Club | Always from the session, never from the URL. Another club's ids return 404. |
| Ids in paths | `task_id` contains a slash (`ev-x/osa-proposal`); both `%2F` and a raw slash work. |
| Starting a plan | `POST /api/events/plan` answers 202 `{run_id}` at once and the agent runs in the background. Poll `GET /api/runs/{run_id}`; before the first step it shows `status: running` with no steps. |
| Questions | The agent asks plain text questions (`steps[-1].state == "question"`, text in `steps[-1].text`). Answer with `POST /api/runs/{id}/answer {text}`; the response is the updated run. The structured "details" confirmation in the demo is not in the backend: send the edited details as plain text, or edit them on the event page (PATCH) afterwards. |
| Limits | At 8 steps or $0.05 the run stops with `status: at_limit`. `POST /api/runs/{id}/continue` gives one more allowance only when the user clicks it. There is no "stop": an `at_limit` run simply stays stopped. A `failed` run whose last step is `reach-model` (the AI service could not be reached) resumes through the same call with no new allowance (F-614). |
| Approving | `POST /api/events/{id}/approve-plan {revision, plan_sha256}`. `plan_sha256` is the value `GET /api/events/{id}` returned with the plan the approver saw (null while the plan is outdated or the event has no title or times); it is required (422 without it). 409 if the details changed after the plan (`plan_outdated: true`), the revision is old, or the plan changed since that hash (a task added, edited or marked not needed, a rebuild, a new due date or owner; D-234). On success the event is `approved`, its calendar items exist (`GET /api/calendar`) and, when the club has a Google calendar, they are queued and sent to it after the reply (T-46). |

## Endpoints

| Screen | Method and path | Status |
|---|---|---|
| All | `GET /api/me` | live (`setup_complete` is always true until C-21) |
| Events | `GET /api/events` | live |
| Events | `POST /api/events/plan {description}` | live (202, background) |
| Events | `GET /api/runs/{run_id}` | live |
| Events | `POST /api/runs/{run_id}/answer {text}` | live |
| Events | `POST /api/runs/{run_id}/continue` | live (new path, not in the UI spec) |
| Events | `GET /api/events/{id}` | live; `warnings` lists restriction rules (read, not approved); `not_needed` lists event rules the plan dropped, with why (`lifted`: removed by a cabinet answer, F-546); `proposal` is the OSA form filled from the event and cabinet (ID and phone blank); `drafts`, `leaders`, `route` are empty until J-07; no nested `agent_run` (use the run endpoint) |
| Events | `PATCH /api/events/{id} {fields}` | live for title, date, time, end_time, venue, audience (`AUB students only` / `AUB and outside guests`), has_prizes, catering (`yes`/`no`), description |
| Events | `POST /api/events/{id}/rebuild` | live (202, background) |
| Events | `POST /api/events/{id}/approve-plan {revision, plan_sha256}` | live |
| Events | `PATCH /api/tasks/{task_id} {state, owner_role, needed}` | live; `owner_role` must be the task label of one of the club's roles (422 otherwise, F-423); `needed: false` marks the task not needed, `true` restores it with its state and owner |
| Events | `POST /api/events/{id}/tasks {request_id, revision, title, due, owner_role}` | live (J-32): a member's own task, before or after approval; returns the task (`manual: true`). `request_id` is a client UUID: the same request again returns the same task, a different body 409. A new task on an old `revision` or a cancelled event 409; a role the club lacks or a due date more than a year past or two years ahead 422. Sent to the calendar at once only while the current plan is approved |
| Events | `GET /api/tasks/late` | live: own club's late tasks `[{task_id, event_id, event, title, owner_role, due, days_late}]`, most late first (D-282) |
| Events | `POST /api/events/{id}/drafts/{type}` | 501 until J-07 is wired |
| Events | `POST /api/events/{id}/after-event {answers}` | live: closes the event, sends the facts to Review, returns `{draft, review_count}` (a plain impact-report draft until J-07) |
| Chat | `POST /api/chat/ask {text}` | cabinet only (the read-only adviser gets 403: a question will cost a model call); placeholder: always "not known, ask the club president" until J-15 |
| Chat | `POST /api/chat/teach {text}` | live: returns `{kind: "learned", text, review_id}`; `review_id` is empty when no fact was found |
| Review | `GET /api/review?filter=` | live; card types `fact`, `rule` and `merge` (same or newer version of a known fact), with `alternative` = the known fact; `updated: true` when approving replaces the known fact (a real conflict is an update; no `disagreement` type since F-589; the screen shows one list, `filter` stays for API callers); optional `warning` (the source had hidden instructions) and `outdated` |
| Review | `POST /api/review/{id} {decision: approve|reject|edit|keep_a|keep_b|merge|both|keep_both, edited_text?, reason?, shared?, valid_to?, lead_time_days?}` | live. `keep_a` and `merge` = approve (the new version wins or is merged); `keep_b` = reject; `both` (reason required) and `keep_both` = add this fact next to the known one, which stays unchanged (`both` appends the reason as "Context: ..."). `edited_text` sent with `approve` counts as `edit`. `valid_to` sets the end date (`"YYYY-MM-DD"`), `""` clears it, absent keeps ClubOps' guess; a bad date is 422. `lead_time_days` (rules only; the card carries the current number) sets the longest notice period (F-309) |
| Review | `GET /api/review/deadlines`, `POST /api/review/deadlines/{deadline_id} {decision: approve or reject}` | List the club's pending mail deadlines. A permitted member approves or rejects the version shown. Approval queues the task for Google. A stale card returns 409. |
| Calendar | `GET /api/calendar?month=2026-11` | live; `connected` is false until Joey's Google sync is wired |
| Calendar | `GET /api/calendar/sync` | live, cabinet only, own club: `{connected, waiting, problem}`. `waiting` = approved items not yet in Google; `problem` is a short plain sentence or null. Never returns the calendar id, key or an address. |
| Calendar | `POST /api/calendar/sync` | live, cabinet only: retry now, same reply as above. It sends only what an approved plan queued; it cannot create anything. |
| Calendar | `GET /api/calendar/connection` | live, cabinet only, own club: `{state, source, can_connect, access_changes_waiting}`. `state` is `not_set_up` (the host has no Google app or no calendar for this club), `not_connected`, `connected` or `reconnect`; `source` is `app`, `host` or null. Never returns a key, calendar id or address. |
| Calendar | `POST /api/calendar/connect` | president only: `{url}`, the Google address to open (501 when not set up). Nothing is stored yet. |
| Calendar | `GET /api/calendar/callback?code=&state=` | president only, the page Google sends the president back to; answers with a redirect to `/calendar?google=connected`, `denied` or `failed`. |
| Calendar | `DELETE /api/calendar/connect` | president only (204): forgets the key and asks Google to cancel it; queued items stay queued. |
| Calendar | `POST /api/calendar/share-cabinet` | president only: `{queued}`; gives the current cabinet read-only access. Adding or removing a cabinet member does this by itself. |
| Calendar | `POST /api/calendar/clean-up` | president only: `{reminders, orphans, kept}`; deletes the "Reminder: ..." and orphaned entries ClubOps made on the club calendar (tagged only, D-400). |
| AI key | `GET /api/model-key` | live (C-75), signed in: `{source, last4, set_by, set_at}`. `source` is `app` (a key pasted in Settings), `host` (`CLUBOPS_API_KEY`) or `none`. The key itself is never returned. |
| AI key | `POST /api/model-key {key}` | president only (CSRF): checks the key with the provider (`GET {CLUBOPS_BASE_URL}/key`), then stores it encrypted. Every AI call of this server then uses it instead of the host key. 422 when the provider refuses it or it has spaces; 502 when the provider cannot be reached; 409 when no provider URL is set. Adds `credit: {limit, usage}` as the provider reported it. |
| AI key | `DELETE /api/model-key` | president only (CSRF): forgets the pasted key; the host key applies again. |
| Knowledge | `GET /api/knowledge?tab=&q=` | live (tabs rules, tips, contacts, sponsors, documents) |
| Knowledge | `GET /api/knowledge/{item_id}` | live |
| Handover interviews | `GET /api/handover-interviews`, `GET /api/handover-interviews/{role}` | live (C-55): the president sees every interview, an officer only theirs; `null` when none started. `?member_id=` on the role route picks one officer when two share a task role (president only; an officer always gets their own) |
| | `POST /api/handover-interviews/start` `{role, member_id, retry}` | president only; three standard questions plus the role's deterministic gaps, no model call; never the shared AUB rules; repeating returns that officer's open interview |
| | `POST /api/handover-interviews/{role}/answers` `{id, interview_id, round, revision, answers[]}` | the assigned outgoing officer only; optional answers; one learner call puts quote-checked facts in Review; each answer at most 1500 characters; a repeated `id` returns the saved result with no second call; 409 while the first send is still being read, or on a stale revision |
| Handover overview | `GET /api/handover-overview` | live: per cabinet role held in the club, `tasks`, `approvals` (open OSA requirement tasks) and `events` that move to the next officer, plus `knowledge: {count, expiring[]}` and `needs_interview`; read-only, no model call |
| Handover | `GET /api/handover/{role}` | live (C-19): current approved knowledge, all citations and explicit gaps; deterministic, no model call |
| Settings | `GET /api/cabinet`, `POST /api/cabinet`, `DELETE /api/cabinet {member_id}` | live |
| Settings | `GET /api/turnover`, `PUT /api/turnover/draft`, `POST /api/turnover/draft/review`, `POST /api/turnover/draft/cancel`, `POST /api/turnover/activate`, `POST /api/turnover/acknowledge` | live (C-39, J-35): cabinet turnover by term; see "Cabinet turnover (C-39)" below |
| Settings | `POST /api/documents` (multipart `file`) | Original-library v1 below. Retains the original before reading; 10 MB maximum. Returns a document knowledge item; unsupported or unreadable input returns 422 with the saved original available in Documents. |
| Settings | `GET /api/usage` | live (monthly model cost of every feature, with `by_feature`; optional `run_metrics`, `trace_metrics`, `trace_metrics_available`, `metrics_note` explain C-20 outcomes and recorded coverage) |
| Setup | `POST /api/setup/next` | 501 until C-21 |
| Inbox | `GET /api/inbox/gmail` | live, cabinet only: `{state, source, can_connect, can_manage, daily}`. `state` is `not_set_up`, `not_connected`, `connected` or `reconnect`; `can_manage` is always false here (only the ClubOps admin manages the inbox, from `/api/admin/gmail`, J-38); `can_send` is true when sending is allowed (D-215); `daily` is the last daily read `{day, at, fetched, read, failed, left, problems}` (D-272), or `null` when the daily read is off or has not run. Never returns a key, address or mail. |
| Inbox | `POST /api/inbox/gmail/connect` | admin only (J-38): `{url}`, the Google address to open, asking for `gmail.readonly` and `gmail.send` (501 when not set up). |
| Inbox | `GET /api/inbox/gmail/callback?code=&state=` | admin only, the page Google sends the admin back to; redirects to `/admin/platform?gmail=connected`, `denied` or `failed`. |
| Inbox | `DELETE /api/inbox/gmail/connect` | admin only (204): forgets the key and asks Google to cancel it. |
| Inbox | `POST /api/inbox/fetch` | live, cabinet only, free (no model call): `?auto=1` is the page's own 30 s check (the server shares one Gmail check per 20 s); `{queued, skipped, not_for_a_club, refreshed}` counts only; 409 with a plain sentence when the key is missing or ended or the OSA sender list is empty. |
| Inbox | `GET /api/inbox` | live (cabinet only, own club): `[{id, subject, date, forwarded_by}]` for forwarded e-mails waiting to be read; metadata only, no model call |
| Inbox | `GET /api/inbox/read` | live (cabinet only, own club): `[{id, subject, date, forwarded_by}]` for e-mails already read by a model; metadata only |
| Inbox | `POST /api/inbox/{id}/capture` | live (cabinet only, CSRF): one paid model read; `{proposals: [review ids], applied: [], skipped}`: every fact waits in Review (`proposals`, D-235); `applied` stays for older clients and is always empty; 404 if the id is not waiting for your club; 409 if the e-mail did not pass J-22's checks or is already being read (or was read for another club); 502 if the read failed (the e-mail stays waiting, retry); budget errors as usual. The read is claimed in J-22's ledger before the model and marked read only after Review has the proposals |
| Inbox | `GET /api/inbox/skipped` | live (cabinet only, own club): `[{id, subject, reason, why}]` for forwarded e-mails the free checks refused, e.g. `why`: "ClubOps only reads e-mails forwarded from OSA staff". Never read by a model |
| Inbox | `POST /api/inbox/{id}/allow` | live (cabinet only, CSRF): free; releases an e-mail that was skipped only because its original sender is not on the OSA list (`original_sender_not_osa`; every other check had passed). It joins the waiting list; no model reads it until someone confirms the paid read. Cards from it carry `unlisted: true`, keep no links or contacts, and are excluded from batch approval. 404 if the id is not releasable for your club |
| Knowledge | `POST /api/knowledge/{id}/restore {valid_to: date or null}` | live (president only, CSRF): brings an expired club fact back as a new version (an AUB-wide fact answers 403: operator only); facts whose end date passed show `status: may_be_outdated` and are not used by the planner; 409 if not expired, 422 if the new date is past |
| Knowledge | `POST /api/knowledge/{id}/edit {text, lead_time_days?}`, `POST /api/knowledge/{id}/retire`, `POST /api/knowledge/{id}/undo` | live (cabinet only, CSRF). `lead_time_days` (rules only) changes the longest notice period, the number the planner enforces; the words alone do not (F-309). Each applies at once as a new version, the old one stays in history (D-138); undo goes back to the version before the last change. A shared fact needs a president unless code added it from trusted mail. Returns the fact; 404 if the club cannot see it; 409 when undo has no earlier version |

The demo-only actions in `client.ts` (`/__ui/*`) stay demo-only for now.

## Roles and features (J-25, D-201)

Every club has five base roles, created automatically and not editable: `president`, `vice_president`, `treasurer`, `secretary`, `social_media` (task label `communications`). The president can add custom roles. The frozen `Role` enum is still each member's task label (`role` in responses); `role_key` is the club role.

| Feature | Routes | president | vice_president | treasurer | secretary | social_media |
|---|---|---|---|---|---|---|
| `plan_events` | plan, rebuild, runs answer/continue, PATCH event | ✓ | ✓ | ✓ | ✓ | ✓ |
| `approve_plans` | approve-plan, POST /api/calendar/sync | ✓ | ✓ | – | – | – |
| `tasks` | PATCH /api/tasks/{id}, POST /api/events/{id}/tasks | ✓ | ✓ | ✓ | ✓ | ✓ |
| `drafts` | POST drafts | ✓ | ✓ | ✓ | ✓ | ✓ |
| `chat` | chat/ask, chat/teach | ✓ | ✓ | ✓ | ✓ | ✓ |
| `upload` | documents, after-event | ✓ | ✓ | ✓ | ✓ | ✓ |
| `review_approve` | POST /api/review/{id}, POST /api/review/deadlines/{deadline_id} | ✓ | ✓ | – | – | – |
| `knowledge_edit` | knowledge edit/retire/undo | ✓ | ✓ | – | – | – |
| `inbox` | GET /api/inbox, /skipped, fetch, allow, capture; GET /api/inbox/gmail | ✓ | ✓ | – | ✓ | – |
| `calendar_access` | reader access to the shared Google calendar; GET /api/calendar/connection (also president) | ✓ | ✓ | ✓ | ✓ | ✓ |

`GET /api/calendar/sync` stays any cabinet member. Members from before J-25 keep working: `communications` became `social_media`; `events` and `sponsorship` holders got a custom role of that name with treasurer-level grants (calendar access on).

| Method and path | Who | Notes |
|---|---|---|
| `GET /api/me` | signed in | adds `role_key`, `role_name`, `features` (in the order above) |
| `GET /api/roles` | signed in | `{roles: [{key, name, task_label, features, base, editable, holders}], features, task_labels}` |
| `POST /api/roles {name, features?, task_label?}` | president | 201; key is a slug of the name; 409 same name; 422 unknown feature or task label `president`/`member`/`adviser` |
| `PATCH /api/roles/{key} {name?, features?, task_label?}` | president | 403 base role, 404 another club's; switching `calendar_access` queues grant/revoke for every holder; a new task label moves the holders' label |
| `DELETE /api/roles/{key}` | president | 204; 409 while someone holds it |
| `POST /api/cabinet {name, email, role_key}` | president | old `role` field still accepted; `role_key: "adviser"` adds the read-only adviser; calendar reader access only when the role has `calendar_access` |
| `POST /api/clubs/requests {name, club_name, credential}` | anyone with a verified Google ID token (`email` instead only with `CLUBOPS_DEV_LOGIN=1`) | 201 `{id, email, name, club_name, club_id, created_at, status: "pending"}`; no session; 409 already pending or already a member; 403 without a verified token |
| `POST /api/clubs/requests/mine {credential}` | the requester (same proof as above) | `{status, club_name, reason}` of their newest request, or 404; for the Login page (J-38) |

The operator-only `GET /api/clubs/requests` and `.../approve`, `.../reject` moved to `/api/admin/requests` (J-38, below).

## Platform admin (J-38, D-214 to D-216)

The admin is an address on the host's `CLUBOPS_OPERATOR_EMAILS`. Google or dev sign-in with it returns `{kind: "admin", user: {email}}` and an admin session with no club: every club route answers 403 for it, and every route below answers 403 for everyone else (401 when nobody is signed in). `GET /api/me` returns the same admin shape; a member's `/api/me` now has `kind: "member"`, and `club.name` comes from the club registry. Members of an archived club get 403 on sign-in and on every request.

| Route | Answer |
|---|---|
| `GET /api/admin/me` | `{kind: "admin", user: {email}}` |
| `GET /api/admin/overview` | `{counts: {active_clubs, archived_clubs, pending_requests, cabinet_accounts}, recent: [activity row × 10]}` |
| `GET /api/admin/requests?status=pending\|decided` | request rows `{id, email, name, club_name, club_id, created_at, status, decided_at, decided_by, reason, email_status}`; decided newest first |
| `POST /api/admin/requests/{id}/approve {test_user_confirmed: true}` | creates the club (registry row, base roles, requester as president), then e-mails the requester; returns the row plus `email_problem` (null or a sentence) and `president`; 422 without the confirmation, 409 already decided |
| `POST /api/admin/requests/{id}/reject {reason}` | reason 3 to 500 characters (422 otherwise); then e-mails the reason; same answer shape |
| `POST /api/admin/requests/{id}/resend` | tries the decision e-mail again; 409 while pending or once the e-mail was sent |
| `GET /api/admin/clubs?status=active\|archived` | `[{id, name, status, created_at, archived_at, archive_reason, president, cabinet_size, logo: bool}]` |
| `GET /api/admin/clubs/{id}` | the same plus `cabinet: [member + role_name]` and `roles: [role view]`; 404 unknown |
| `GET /api/admin/clubs/{id}/logo` | the club's PNG logo, or 404 |
| `PATCH /api/admin/clubs/{id} {name}` | renames (2 to 80 characters); the slug never changes |
| `POST /api/admin/clubs/{id}/archive {reason}` | reason required; ends the club's sessions; 409 if already archived |
| `POST /api/admin/clubs/{id}/restore` | 409 if already active |
| `DELETE /api/admin/clubs/{id}/members/{member_id} {reason}` | 204; 409 for the president (F-446); 422 without a reason; queues taking back the account's calendar reader access |
| `GET /api/admin/activity` | newest first, up to 200: `{id, at, admin, action, target, reason}`; actions `approve_club`, `reject_club`, `email_sent`, `email_failed`, `rename_club`, `archive_club`, `restore_club`, `remove_member`, `gmail_connect_started`, `gmail_connected`, `gmail_disconnected` |
| `GET /api/admin/gmail` | the inbox state as `GET /api/inbox/gmail`, with `can_manage: true` and `can_send` |

## Usage reporting (C-20)

Planning save/finish callbacks record cumulative run metadata under
`<data-dir>/reports/<club>/runs.jsonl`, including continued runs. No prompts, questions,
answers or step text are stored there. Old monthly API totals are retained; detailed
run outcomes cover activity recorded since C-20 was added. `calls` and `cost_usd` count
every model call: planning, drafts, Teach the club, e-mail reading, club setup and chat
answers, each also listed in `by_feature` (F-601, D-301).

`run_metrics` includes recorded run, successful-plan and failure counts, planner steps,
cost, and cost per successful plan (including failed spend). Without a successful plan,
the last metric is null, not zero. Recorded metrics use Asia/Beirut months. A
"successful plan" is a run that reached `done` (D-223).

Every model call writes one metadata-only line (`TraceMeta` plus `status` and `error`) to
`<data-dir>/reports/<club>/traces.jsonl` (J-37, D-222): capability and version, prompt
version, model, start time, latency, tokens, cost, retries, `replayed` and, for a planner
run's calls, `run_id`; never request or answer text. The planner also writes its request,
step and final-state lines there, marked with `event`; `trace_metrics` counts model calls
only. Line shapes and `scripts/show_run.py`: [contracts.md](contracts.md#7-trace-lines). `trace_metrics` groups the month's lines by capability (`plan-event`,
`apply-rules`, `ask`, `capture`, `draft`); `latency_ms` is a sum. Calls made with no club
(evaluation scripts) go to `CLUBOPS_TRACE_PATH`, which reports never read. No trace rows,
or a damaged file (`metrics_note` says so), means `trace_metrics_available: false`.
Trace cost and run cost overlap and must not be added together.

```sh
python -m clubops.reports --data-dir data/app --club running-club --month 2026-10 --output results/tmp/usage.json
```

Keep real reports private. Current regression and browser runs use scripted/synthetic
activity; a real-provider pilot report remains part of C-20 validation.

### Inbox: exact responses (answers Chris on #95)

`GET /api/inbox`. All four values are always strings; `date` or `forwarded_by` can be `""` when the e-mail lacked them (show "Not supplied"). Subject is cut at 200 characters, date at 40.

```json
[{"id": "msg-001", "subject": "Campus closed on Monday", "date": "2026-11-19", "forwarded_by": "Name"}]
```

`GET /api/inbox/skipped`, all strings:

```json
[{"id": "msg-002", "subject": "Hello", "reason": "original_sender_not_osa", "why": "ClubOps only reads e-mails forwarded from OSA staff"}]
```

`POST /api/inbox/{id}/capture` (CSRF header, president or cabinet, one paid model call). Whether its cards are AUB-wide (`shared: true` in Review) or club-only comes from how many people the original went to: 10 or more is AUB-wide (D-126), not from the model:
- Success with cards: `{"proposals": ["p-1", "p-2"], "skipped": []}`. The ids are Review card ids.
- No fact found: `{"proposals": [], "skipped": []}`. The e-mail is still marked read.
- Content the model could not use: `{"proposals": [], "skipped": ["<plain reason>"]}`.
- Errors `{"detail": "<plain sentence>"}`: 404 not waiting for your club; 409 not checked yet (fetch again) or already being read; 502 read failed, still waiting, retry.
### Sending e-mail from the ClubOps account (J-39, D-215)

There is no HTTP route for sending. Backend code calls `GmailService.send_notice(to, subject, text)` (`src/clubops/gmail_connect.py`); in `create_app` the service is `gmail_service`. It sends one plain-text e-mail from the connected ClubOps inbox account and returns nothing, or raises `GmailConnectError` with a sentence safe to show a person: no send permission ("reconnect ... and allow sending"), an ended key, Gmail failing, or a bad address, subject or text (nothing sent). It never retries; offer the person a Resend. Check `gmail_service.can_send()` (or `can_send` in `GET /api/inbox/gmail`) to show whether sending works. Send only texts the app writes; a model's or a club's text needs a person's approval first. Tests use the fake Google in `tests/test_gmail_connect.py` (`FakeGoogle.sent` holds each raw message).

### Restore: exact responses (answers Chris on #96)

`POST /api/knowledge/{id}/restore` with body `{"valid_to": "2027-06-30"}` (or `{"valid_to": null}` for no end date) returns the **same projection as `GET /api/knowledge/{id}`**, now current:

```json
{"item_id": "k-123", "title": "Venue booking lead time", "statement": "...", "tab": "tips", "kind": "fact",
 "scope": "club", "sources": [], "last_checked": "2026-11-19", "valid_to": null, "status": "current",
 "history": [{"date": "2026-11-19", "description": "version 3: verified", "actor": "president@example.org"}], "used_in": []}
```

How the screen tells an expired club fact from other items (no new field is needed):
- `status == "may_be_outdated"` means **only** that the end date has passed (`valid_to < today`). A source warning never sets it.
- Restore is offered when `status == "may_be_outdated"` **and** `scope == "club"`. An AUB-wide fact (`scope == "aub"`) answers 403 (the ClubOps admin's, not built yet), so hide the button for it.
- A disputed fact whose date passed also shows `may_be_outdated` but answers 409 (not a verified expired fact). Show the server's plain `detail` sentence.
- Errors are `{"detail": "<plain sentence>"}`: 403 not president or AUB-wide, 404 not this club's item, 409 not expired, 422 past date.

## Original-library HTTP contract v1 (J-31)

This additive view contract covers original retention, authenticated downloads and explicit logo selection.
The implementation PR follows this contract PR. Existing knowledge, calendar and capability schemas keep
their published shapes. The club logo itself is the C-56 shared logo; this contract only adds a way to pick it from a retained image. Tatiana and Christophe review the API/view additions before integration.

All routes are scoped to the signed-in club. An ID from another club returns 404. Mutating routes require
the existing upload feature and CSRF header. GETs require sign-in and make no model calls.

| Route | Behavior |
|---|---|
| POST /api/documents | Multipart file, up to 10 MB. Persist exact bytes, sanitized filename, SHA-256, byte size, uploader and timestamp before extraction. Text-bearing PDFs, TXT, MD, CSV, EML and XLSX use existing extraction and Review. Recognized PNG/JPEG/WebP images are saved without AI. Unsupported or unreadable files remain saved and return an actionable 422. |
| GET /api/documents/{id}/download | Original bytes with attachment disposition, private/no-store caching and nosniff. No public filesystem paths or unauthenticated URLs. Legacy or unavailable originals return 404. |
| POST /api/documents/{id}/extract | Explicit paid-read action for retained supported documents. Ready documents return their existing view without a second read. Active extraction returns 409. Transient failed reads can retry; unsupported formats keep their original with an explanation. Completed batches are checkpointed. An interrupted extraction lease can be reclaimed after 15 minutes. |
| POST /api/documents/{id}/logo | President only. Makes a retained PNG/JPEG/WebP image the club's one shared logo (C-56 `/api/club/logo` store, same image checks); other types return 422. Returns `{club_id, logo}` like `POST /api/club/logo`. The original file stays retained; `GET /api/club/logo` is the only way to read the current logo. |
| GET /api/documents/{id}/image | Authenticated raster-image response for a retained PNG/JPEG/WebP. Other inputs return 404. SVG/HTML are attachment downloads. |

Document knowledge items retain item_id, title, uploaded_at, uploaded_by, facts_sent and learned.
Optional added fields are file_status (saved, extracting, failed, unsupported, ready, legacy, unavailable), mime_type,
size_bytes, sha256, origin (upload or email), purpose (document or logo), note and download_url (relative
path or null). Newly learned source views may include original_id pointing to the exact upload version;
filenames are display labels. Repeated uploads create distinct version IDs, even with the same filename.

A legacy upload record remains visible with file_status=legacy and no download. Discarded originals need
re-uploading. Metadata and original bytes are private runtime data, excluded from repository and traces.

Accepted email attachments, including named files and embedded MIME images with Content-ID, are saved
without AI and deduplicated by checked message and MIME-part identity. Previously accepted messages still
in Gmail are backfilled once after their sender/fingerprint checks pass. Refused mail and remote image
URLs are excluded. Attachments over 10 MB produce an unavailable record with the actual size/hash and
an explanatory note. Images never select themselves as the club logo. Facts still follow Review rules.

## Club identity (C-56)

`GET /api/me` includes `club.logo` as null or `{url, revision, width, height}`. `GET /api/club/logo` reads the current club identity; `POST /api/club/logo` accepts a multipart `file` for the signed-in president, and `DELETE /api/club/logo` removes it. Both return `{club_id, logo}` and require the standard ClubOps request header. `GET /api/club/logo/{revision}` returns the current image only to members of the same club, with private no-store caching. PNG, JPEG and WebP inputs are limited to 2 MiB, 4096 pixels per side and 8 megapixels; animated images are refused. Images are decoded and rewritten as PNG without metadata. Replacing or deleting is atomic and repeating the same operation is safe.

## Cabinet turnover (C-39)

Published for issue [#169](https://github.com/Nohra2005/ClubOps/issues/169) (J-35, D-213). Code: `src/clubops/api/turnover.py`; tests: `tests/test_turnover.py`, `web/e2e/turnover-live.spec.ts`. Preparing a term changes nothing; only an explicit activation does. Dates never activate a term by themselves, and nothing is scheduled.

Authority comes from the session only: the acting president, the acknowledging member and the club are never read from a body, URL or browser setting. Officers named in a draft are the president's proposal, checked against the club's own roles and cabinet. Every change needs the CSRF header. No invitation or e-mail is sent; incoming officers sign in with Google as usual once activation has added them.

| Method and path | Who | Body | Notes |
|---|---|---|---|
| `GET /api/turnover` | signed in | | The state below. `draft` and `advisers` are `null`/`[]` and `acknowledged` lists only your own id unless you are the president |
| `PUT /api/turnover/draft` | president | `{revision, draft_id?, label, start_date, end_date, officers: [{name, email, role_key}], keep_advisers?}` | Creates the club's one draft or replaces it; always clears its review. `role` (the old enum) is accepted instead of `role_key`, as on `/api/cabinet`. `keep_advisers`: member ids of current advisers who stay; omitted or `null` = all stay. `draft_id`, when sent, must be the pending draft |
| `POST /api/turnover/draft/review` | president | `{draft_id, revision}` | Marks this revision reviewed |
| `POST /api/turnover/draft/cancel` | president | `{draft_id, revision}` | Removes the draft; the active cabinet is unchanged |
| `POST /api/turnover/activate` | president | `{draft_id, revision, request_id}` | One atomic switch (below). `request_id`: 8 to 80 of `A-Z a-z 0-9 _ -`, new for each activation attempt and reused for its retries |
| `POST /api/turnover/acknowledge` | cabinet member (never the adviser) | `{term_id}` | The signed-in officer read their introduction to the active term. Idempotent; not proof of training. Returns the `/api/me` `term` object. Does not change `revision` |

Each president action returns the full state:

```json
{
  "revision": 3,
  "today": "2026-10-05",
  "can_manage": true,
  "draft": {
    "id": "term-3f2a9c1d0e4b", "label": "Spring 2027", "start_date": "2026-10-05", "end_date": "2027-06-30",
    "officers": [{"name": "Example Name", "email": "next@example.org", "role": "president", "role_key": "president",
                  "role_name": "President", "member_id": null}],
    "keep_advisers": null, "phase": "ready", "review_outdated": false, "activation_open": true,
    "updated_at": "2026-10-05T09:00:00+00:00"
  },
  "active": null,
  "history": [],
  "advisers": [{"member_id": "m-example-adviser", "name": "Example Adviser", "email": "adviser@example.org"}]
}
```

- `revision` is one club-wide counter. Every president action sends the number it last read; an older number answers 409 and changes nothing.
- `today` is the server's date (Asia/Beirut). `activation_open` is true when it falls within the draft's dates.
- `phase` is `ready` only when this revision was reviewed **and** the cabinet and the draft's roles are as they were at review. `review_outdated: true` means it was reviewed but the cabinet or a role changed since (a member added, removed or reassigned; a role deleted or relabelled): review again (F-432). Edits to events, tasks or knowledge do not invalidate a review, because activation never changes them.
- `officers[].member_id` is the existing member with that e-mail, who keeps their id; `null` is a new person.
- `active` and each `history` entry: `{id, label, start_date, end_date, status: "active"|"archived", activated_at, activated_by, ended_at, members: [member], previous_members: [member], acknowledged: [member_id]}`. A member is `{member_id, name, email, role, role_key, role_name}`. `previous_members` is the whole cabinet just before activation, so an id in older history always maps to the person who held it.

**Draft rules (422 with a plain sentence):** term name 1 to 80 characters; ISO dates, end on or after start; when a term is active, the new one starts after it ends. 1 to 20 officers, each with a name, a valid e-mail and one of the club's roles other than adviser; different e-mails; at least one `president`. An officer's e-mail must not be a current adviser (change that in Cabinet first) or on another club's list. `keep_advisers` may name only current advisers.

**Activation.** Checked in this order inside one transaction:

1. The same `request_id` was already used by this club: the same `{draft_id, revision}` returns the original response again (200, nothing changes); a different one answers 409.
2. `revision` and `draft_id` are current (409), the draft is reviewed (409) and the review is not outdated (409).
3. The server's date is within the draft's dates (422).

Then, all at once or not at all: the active term is archived; officers whose e-mail is already a member keep their id (name, role and role key are updated); new officers get a new id that was never used before (a removed member's id is never reused, also through `DELETE`/`POST /api/cabinet`, F-437); members who are not in the new cabinet, and advisers not kept, are removed; the sessions of everyone removed, reassigned or added are ended (`session_floors`: a session issued before activation is refused with 401 "Your cabinet changed. Please sign in again."); the draft becomes the active term with its roster. A failure answers 503 "Activation could not be saved. The current cabinet is unchanged; try again." and leaves members, sessions, the draft and its review as they were. Tasks belong to role labels, and knowledge with its validity dates lives in the club's own store; activation changes neither. Calendar reader access follows the new cabinet through the existing `/api/cabinet` queue (nothing is queued when the club has no calendar).

The response is the state above plus `activated_term_id` and `session_ended`. `session_ended: true` means the president's own place changed (they left or changed role): their session is over and they sign in again.

Errors: 401 not signed in or session ended by a turnover, 403 not the president (or the adviser acknowledging, or a missing CSRF header), 409 stale or changed, 422 invalid input or outside the term's dates, 503 not saved.

**`/api/me`** adds `term`: `null` when the club has no active term, else `{id, label, start_date, end_date, officer, acknowledged}`. `officer` is true when the signed-in member is one of the term's officers (never the adviser); `acknowledged` is that member's own acknowledgment.

**Not in this contract:** invitations or acceptance before activation (incoming people sign in after it); vacancies are allowed (roles nobody holds stay open); overlapping terms are refused; term context for chat and retrieval is not added (chat is unchanged).
