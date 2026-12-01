# Google Calendar setup for each club

## Trusted-mail adapter (J-23, contract 0.3.0, D-138/D-139)

This implementation builds on contract PR #119. Use one shared Google calendar
per club: `CalendarSync(gateway, calendar_ids)` with no role-calendar map. Google
attendees are derived from the backend's private cabinet role directory, never
from mail text or a user-selected invitee list. The user confirmed this delivery
choice on 23 November. Each role task invites its current holder; an unfilled
role falls back to the president and is reported in `SyncResult.missing_roles`.
Member/adviser roles are refused, guest invitations/modifications are disabled,
and cabinet audience changes replace the attendees on the same Google event.

The shared calendar holds the task plus stable reminder events two days before
and at 08:00 on the day, in Asia/Beirut. Each reminder event invites only that
task's derived recipient, unless that person already sees the shared calendar
(owner, writer or reader in its sharing rules; D-274). The task itself is written
with `sendUpdates=all`; reminder events use `sendUpdates=none`.
This requests invitation/update delivery; recipient acceptance, Google settings
and actual popup delivery still need live acceptance. ClubOps never accesses
members' own calendars. Done keeps the task without attendees/reminder events;
cancelled deletes the task and its reminder events.

### Backend integration (Tatiana)

- Construct a `SyncQueue` in durable private host storage. It retains authoritative
  task state even after the pending Google write has succeeded.
- After every mail trust check passes, build `DeadlineTasksRequest` from contract
  0.3.0 and call `queue.enqueue_deadlines(request, source_key=stable_mail_key)`.
  This calls the contract builder against persisted state and atomically saves
  generated items, pending writes and holds. It does not call Google. A false
  trust flag is refused without saving anything. Never accept this flag from the
  browser; it asserts the reader's verified trust decision.
- The queue owns the authoritative `existing` snapshot; import previously stored
  items with approved `enqueue` calls before adopting it. An old pending queue
  migrates automatically. Already synced items absent from that old queue need
  explicit import; they cannot be reconstructed from Google alone.
- Drain with `queue.drain(sync, roles_for_club)`, supplying a fresh private
  `Mapping[Role, str]` for each club. One directory address is supported per role.
  Provider failures stay pending across restart. Missing/invalid configuration
  raises before that item's first write; fix configuration before retrying.
- Authenticated edit/remove routes call `queue.change(item, approved=True)` or
  `queue.remove(club_id, item_id, approved=True)`. They mark a protected personal
  edit; removal retains a cancellation tombstone so mail replay cannot resurrect
  it. The backend authorizes the club and person before these calls.
- Re-enqueue current items after cabinet changes so Google receives the new
  audience. Expose only own-club state; never expose the unscoped worker queue.
  A single worker drains the queue; multi-worker leasing is not implemented.

### Host settings and status (T-46, first slice, D-141)

Approving a plan queues its calendar items (`CalendarService.enqueue_approved`) and, after the reply, drains the
queue to the club's shared calendar. Set these private values on the host; never commit them:

- `CLUBOPS_GOOGLE_CALENDAR_IDS_JSON`: club slug to calendar id.
- `CLUBOPS_CALENDAR_CLIENT_ID`, `CLUBOPS_CALENDAR_CLIENT_SECRET`, `CLUBOPS_CALENDAR_REFRESH_TOKEN`: a Google OAuth
  client and a refresh token for the account that owns the calendar, scope `calendar.events`. This key is separate
  from the Gmail key and from sign-in. In Testing mode Google cancels it every 7 days.

`GET /api/calendar/sync` returns `{connected, waiting, problem}` for the signed-in club; `POST /api/calendar/sync`
retries now. Attendees come only from the private cabinet directory (`cabinet_addresses`). Deadlines from clean OSA
mail are queued by `enqueue_mail_deadlines` (D-150). The in-app connect, disconnect, encrypted key and cabinet reader
access are described below.

### Calendar and Review integration (Tatiana / Christophe)

`queue.items(club_id)` supplies persisted tasks, including cancellation tombstones
which the view should hide. `queue.held(club_id)` supplies held deadlines grouped
by stable mail key, with the contract's title and reason. These hold records are
never sent to Google. Reprocessing the same mail replaces its holds rather than
duplicating them; a successful corrected read clears that mail's holds. Pending
items identify tasks that must display not-synced status.

The contract says holds appear in Review; J-23 also requests Calendar visibility.
The API and frontend owners must agree that presentation and publish the API
shape. `HeldDeadline` currently has no task/fact identifier or proposed date:
the grouped mail key supports source-level review, not an invented per-task
resolution endpoint. No API, reader, worker schedule, OAuth, or screen wiring
is implemented by this adapter PR. T-46 retains token storage/refresh ownership.

## Implemented legacy adapter reference
`CalendarSync` is a one-way copy from approved ClubOps items. Configure a **separate
Google calendar ID per club** and pass a short-lived OAuth access token to
`GoogleCalendarGateway`. Configure a **private role calendar for each cabinet role**;
only its current holder subscribes. No credentials, calendar IDs, or real event data
belong in git.

The backend can parse `CLUBOPS_GOOGLE_CALENDAR_IDS_JSON` with
`calendar_ids_from_json` and pass the returned club-to-ID map to `CalendarSync`.
The `.env.example` value stays blank. On each machine, put the actual IDs only in
private `.env` or host configuration. If an older local `.env` still uses
`CLUBOPS_GOOGLE_RUNNING_CLUB_CALENDAR_ID`, move that value privately into the
new map under `running-club`; add other clubs by slug. Never commit the map or
print it in logs. T-46 owns loading this backend setting and OAuth tokens.

1. In a Google Cloud project, enable the Calendar API and configure an OAuth consent
   screen. Create a web OAuth client for the backend's redirect URI. The backend owner
   (T-22) must store and refresh tokens server-side; the browser never receives a
   Calendar API token. Request only the Calendar events scope needed for event writes.
2. Create each club's shared calendar and private role calendars in Google Calendar.
   Store their IDs in the backend's private club configuration. Grant the connecting
   account permission to change events on all of them. The cabinet subscribes to the
   shared calendar; each role holder subscribes only to their role calendar. Change
   role-calendar access when the cabinet changes.
3. After a cabinet member approves the current plan revision, call `event_items`, then
   `CalendarSync.sync(item, approved=True, role_emails=...)` for each item. Never call it
   from page load or an unapproved plan. `SyncQueue` saves approved items in SQLite;
   drain it after approval and on a retry schedule. A `SyncError` leaves the item pending.
   Show the item as not synced until retry succeeds. Store the queue in private host data,
   outside the repository.
4. Member addresses for role checks come from the backend's private club directory.
   A missing holder sends the reminder to the president's private role calendar and
   returns `missing_roles` so Review can ask the cabinet to assign the role. Deployment
   must verify private calendar subscriptions and popup delivery with test accounts.

Google limits a normal event's reminders to offsets **before** its start. ClubOps creates
separate, stable reminder events on role calendars for before, on-day, and after-day reminders. An item
marked done keeps its main event and deletes those reminder events. Cancellation deletes
both. The sync is safe to repeat after network failures.

The implementation and fake-Google tests are ready. Live setup still needs the Cloud
project, OAuth callback, per-club calendar IDs, and a cabinet member's test approval.

Shared-calendar cabinet access can be managed by `GoogleCalendarSharing`: the backend
calls `grant_reader(calendar_id, email)` after adding a cabinet member and
`revoke_reader(calendar_id, email)` after removal. Both require a server-held token
authorized as the calendar owner with the separate `calendar.acls` scope. Reader
access does not grant ClubOps approval rights. Existing writer or owner access is
left for a person to review. Google may send a sharing notification, and the member
may still need to add the calendar to their own Calendar list. The backend API and
Settings wiring are owned by Tatiana and Christophe respectively; this adapter
does not create or refresh OAuth tokens.

API references: [Events insert](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert),
[Events update](https://developers.google.com/workspace/calendar/api/v3/reference/events/update),
[Reminders](https://developers.google.com/workspace/calendar/api/concepts/reminders).

## Live acceptance receipt (J-01/J-09/J-21)

Keep the real calendar ID, accounts, approval record and screenshots only in
ignored private storage. Publish only a dated aggregate receipt with tested
commit, environment, pass/fail per step and generic failure category. A local
adapter test is not deployed acceptance.

1. Obtain approval for the actual test event, audience and cleanup. Confirm
   separate Calendar authorization and reconnect behavior; Google sign-in alone
   grants no Calendar access.
2. Show that an unapproved/stale plan makes no Google write. Approve the current
   plan in ClubOps; verify one copy in the correct club calendar and isolation
   from a second club.
3. Repeat the sync and move the date using the same item ID. Verify one copy,
   the new date/time in Asia/Beirut and pending-to-synced status.
4. Verify only the approved audience receives the intended reminders; mark done
   and verify reminders stop. Cancel and verify the event/tasks disappear.
5. Interrupt provider access, observe pending/error without lost work, restart
   the host and retry. Confirm durable queue storage and no duplicate copy.
6. Add/remove a cabinet test member; verify reader grant/revoke and preservation
   of elevated rules. Verify audience changes separately after J-23 lands.
7. Record each result privately, clean up only approved test artifacts, and
   report unresolved token, scheduler, ACL or audience failures to the owner.

Joey's 20 November README startup attempt stopped at the prerequisite check:
`docker version` could not reach `dockerDesktopLinuxEngine` (named pipe absent).
Starting the installed Docker Desktop app made its engine pipe available, but the
version API then returned HTTP 500. No fresh Compose startup, browser login or
hosted persistence outcome is claimed.

### In-app connect, encrypted key and reader access (T-46, D-155)

The president presses Connect on the Calendar screen (`POST /api/calendar/connect`, then Google, then
`GET /api/calendar/callback`). Set these private host values once; never commit them:

- `CLUBOPS_CALENDAR_CLIENT_ID`, `CLUBOPS_CALENDAR_CLIENT_SECRET`: the Google OAuth client (type Web application).
- `CLUBOPS_CALENDAR_REDIRECT_URI`: exactly `https://<the deployed site>/api/calendar/callback`, also added under
  "Authorized redirect URIs" for that client in Google Cloud.
- `CLUBOPS_GOOGLE_CALENDAR_IDS_JSON`: club slug to calendar id, as before.
- `CLUBOPS_CALENDAR_TOKEN_KEY` (optional): a Fernet key. Without it the key is derived from `CLUBOPS_SESSION_SECRET`;
  changing that secret then means each club connects again.

The refresh key is stored encrypted in `calendar-auth.db` (private host data). Each club drains with its own key, else
the host key. Google cancels keys of an app in Testing mode after 7 days: the status then says `reconnect`.
Adding a cabinet member queues a read-only rule on the club calendar; removing one queues its removal. A rule that is
not reader (set by hand) is never changed. Nothing here sends an event or an e-mail of its own.
