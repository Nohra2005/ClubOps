# Demo: handover, then the cabinet changes (2 minutes, repeatable)

Uses the built-in sample workspace (no server, no AI call, no real club data), so it works instantly and
can be reset. Say "sample workspace" out loud: nothing here is sent to anyone.

**Start (once):** in `web/` run `npm ci` (first time only) then `npm run dev`. Open http://127.0.0.1:5173 in a
**private window** (a fresh private window is the reset: close it and open a new one to start over).
You are Alex Morgan, the sample president.

1. **Draft the next term.** Settings, then Cabinet turnover (`/settings/turnover`).
   - Term name: `2027-28`. Starts: today. Ends: any later date.
   - Officer 1: name `Jordan Example`, email `jordan@example.com`, role President.
   - Add officer: `Taylor Incoming`, `taylor@example.com`, role Treasurer.
   - Save and review.
2. **The old officer answers.** Under the current cabinet press *Start handover for Alex Morgan, President*.
   Type an answer in two boxes, leave the rest empty, press **Send answers**.
   You see "Thanks, 2 answers sent" and the answers listed. The empty questions stay below and can still be answered.
   Open **Review**: the answers wait there as proposed facts for the president.
3. **The handover.** Back to Cabinet turnover. Tick "I reviewed the incoming cabinet...", press *Mark ready*,
   then *Activate demo term*, type `2027-28`, *Confirm activation*.
4. **Where roles changed.**
   - Cabinet turnover now shows "Active term: 2027-28"; open *Previous cabinet* to see who left.
   - Settings, Cabinet: Jordan Example and Taylor Incoming are listed with their new roles.
   - Account menu (top right), *Preview role* = treasurer: the "Your new cabinet term" welcome appears with
     inherited work and role references.

Reset: close the private window. (Or DevTools, Application, Clear site data.)

On the real site the same flow needs the outgoing officer to sign in with their own account to answer; for a
live demo use the sample workspace above, or a second browser signed in as that officer.
