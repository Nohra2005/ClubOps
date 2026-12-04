# Developer dashboard: what the handover feature needs

Written 4 Dec 2026 for the developer dashboard. The handover feature already exposes these as operator-only
routes (`gmail_service.is_operator`, the list in `CLUBOPS_OPERATOR_EMAILS`), so the dashboard calls them and
nobody edits `general.db` by hand.

Since J-38 these routes need the ClubOps admin session (the same address list, signed in with no club, D-214),
not a club member on the list; the admin dashboard (`/admin`) is where they belong, and each call is written to
the admin activity log (`cancel_invite`, `set_president`).

## Routes that exist now

| Need | Route |
|---|---|
| See every club's handover invitations (status, who is being replaced, invited name and e-mail, dates) | `GET /api/operator/handover-invites` |
| Cancel a pending or accepted invitation | `POST /api/operator/handover-invites/{id}/cancel` |
| Put a named person back as a club's president after a mistake (same member id, replaced person's session ends) | `POST /api/operator/clubs/{club_id}/president` with `{name, email}` |

## What the dashboard still needs (suggestions)

1. **Operator sign-in that does not need a cabinet seat.** Today an operator signs in as a member, so the
   mistake that removes the president also removes the operator's way in. The dashboard should accept an
   operator e-mail from `CLUBOPS_OPERATOR_EMAILS` on its own.
2. **A club list** (id, name, cabinet with roles and e-mails) so the operator picks the club and sees the
   current president before changing it.
3. **An audit log** of every operator action and every handover step (invited, accepted, left, cancelled,
   president restored): who, when, from what e-mail to what e-mail. Today only the status is kept.
4. **Resend and copy link.** A resend route that issues a fresh link (the old token is stored only as a
   hash, so it cannot be shown again) and a "copy link" for the case where mail is not set up.
5. **Settings view and edit** for `CLUBOPS_BETA_TEST_USERS`, Gmail send status (`can_send`, last send result)
   and the public URL, so turning the beta check off is a switch, not a deploy edit.
6. **Confirm before restore.** Show the current president, the new one and the sessions that will end, then
   ask for one confirmation. Restoring does not touch calendar reader access; the dashboard should offer
   "re-share the club calendar" afterwards.
7. **Expiry and stuck handovers.** A list of accepted invitations where the outgoing officer has not pressed
   Leave for N days, with a nudge button.
8. **Backups before changes.** The deploy script already backs up the databases; a restore should do the same.

9. **Test-account view (J-40).** List the addresses that are both on `CLUBOPS_OPERATOR_EMAILS` and a cabinet list, so the
   host sees who gets the "president or admin" question, and add/remove an address without editing `.env`.
10. **Demo aliases (J-41).** Show, add and remove `CLUBOPS_DEMO_ALIASES` entries (guest address -> seat) without editing
    `.env`, with an expiry date so a guest cannot stay on the seat after the demo.
