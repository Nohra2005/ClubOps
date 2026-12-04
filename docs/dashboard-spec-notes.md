# Developer dashboard: spec notes from the calendar clean-up (D-400)

- Action "Clean up club calendar": calls `POST /api/calendar/clean-up` for a club and shows `{reminders, orphans, kept}`. It is safe to repeat.
- Show per club: ClubOps-made entries on Google (kept / reminders / orphans), last clean-up time, and a count of entries per day above 10, since a day with 40 entries is unreadable.
- The dashboard should never delete by title or date. Only the ClubOps private tag (`clubops_club_id`) marks an entry as ClubOps's own.
- Needs a developer-only route (the current one is president-only).


# Developer dashboard: spec notes from e-mail documents only (D-401)

- Per club, show the e-mail documents kept (count, newest) and how many pictures the last Fetch removed. The removal runs by itself on each Fetch; the dashboard should not delete files by name.
- A per-file "skipped as picture or signature" counter on Fetch would help explain a missing file. It is not built yet.
- A dashboard action that removes a single retained document is needed for mistakes other than pictures (there is no delete route for documents today).
