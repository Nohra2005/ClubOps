# ADR 0005: One approval gate in front of every side effect

**Status:** accepted · 2026-10-05

**Decision.** Agents produce `ProposedAction`s. Execution is allowed only by `authorize_execution`: an authenticated member of the same club with an allowed role approved this exact payload (SHA-256) before expiry, and the idempotency key has not been used.

**Consequences.** An approved email cannot be altered afterwards, a retry cannot send twice, and the model never holds credentials. Approval burden (approvals and minutes per packet) is measured as a real-world constraint.

**Where it runs (2026-12-05, D-234).** Until then no route called `authorize_execution` (F-473). Today one does: `POST /api/events/{id}/approve-plan` builds an `ApprovePlanPayload` from the plan as it is now and passes the approver's `plan_sha256` through the gate, so a plan that changed after the approver looked is refused (409). The other action kinds (sending e-mail, submitting the proposal, sharing a reminder, signing off a handover, transferring a role) have no executing route: drafts are copied and sent by a person, the app's own fixed e-mails go through one Gmail function (T12), and turnover has its own checks (`api/turnover.py`). The gate's "once" check is not used for plan approval: approving the same content again is harmless because calendar items have stable ids. Calendar writes that need no approval are listed in [limitations](../limitations.md#human-control).
