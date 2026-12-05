# Developer dashboard: spec notes from the calendar clean-up (D-400)

- Action "Clean up club calendar": calls `POST /api/calendar/clean-up` for a club and shows `{reminders, orphans, kept}`. It is safe to repeat.
- Show per club: ClubOps-made entries on Google (kept / reminders / orphans), last clean-up time, and a count of entries per day above 10, since a day with 40 entries is unreadable.
- The dashboard should never delete by title or date. Only the ClubOps private tag (`clubops_club_id`) marks an entry as ClubOps's own.
- Needs a developer-only route (the current one is president-only).


# Developer dashboard: spec notes from e-mail documents only (D-401)

- Per club, show the e-mail documents kept (count, newest) and how many pictures the last Fetch removed. The removal runs by itself on each Fetch; the dashboard should not delete files by name.
- A per-file "skipped as picture or signature" counter on Fetch would help explain a missing file. It is not built yet.
- A dashboard action that removes a single retained document is needed for mistakes other than pictures (there is no delete route for documents today).


# Developer dashboard: spec notes from the Inbox refresh (D-410)

- Show the Inbox's automatic check per club: last Gmail check time (manual or automatic), how many pages are checking (the server shares one Gmail look per 20 s), and the last failure in plain words. The page stops checking after 3 failed checks; the dashboard should show that state.
- Per club, show the mail states side by side: ready to read, read, skipped (with the plain reason). Today a mail that reached "read" is only listed by id in the club's own Inbox.
- A dashboard "check now" action should call `POST /api/inbox/fetch` (no `auto`), the same free check as the Refresh button. It never starts a paid read.
- Skipped mail has no stored time, so order is by Gmail id. Storing a received time on skipped mail would let the dashboard sort and filter by day.
