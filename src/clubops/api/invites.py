"""Handover invitations: a role changes hands when the invited person signs in with the invited Google account.

"Hand over" does not swap anyone by itself. It saves an invitation (a one-time link sent to the typed e-mail). The
invitee signs in with Google, on the link's page or on the ordinary sign-in page; only the Google account whose
verified e-mail equals the invited address completes it, so a mistyped address never gets the role. That sign-in runs
``TurnoverStore.hand_over`` at once: the successor takes the seat, the outgoing officer's session ends, and no second
confirmation is needed (F-722, D-405). Until then the outgoing officer keeps full access.

States: ``pending`` -> ``done`` (handed over); ``pending``/``accepted`` -> ``cancelled``; a ``pending`` one older than
``INVITE_DAYS`` reads as ``expired``. ``accepted`` is only left by invitations made before D-405 (accepted, waiting
for Leave); the invitee signing in, or Leave, completes them. Only a SHA-256 of the link's token is stored. The same
store backs the operator routes (list every club's invites, cancel one, put a named president back), so a developer
dashboard manages them without touching the database by hand.

Beta only: ``CLUBOPS_BETA_TEST_USERS`` (comma list) limits invitees to Google's Testing-mode test users, which are
the only accounts Google lets sign in. Leave it empty in the final app and the check is off.

Mail: the invitation goes out through ``GmailService.send_notice`` (J-39, the ClubOps inbox account). When that
account cannot send, nothing is sent and the person who pressed Hand over gets the link to pass on.
"""

from __future__ import annotations

import hashlib
import secrets
import sqlite3
import threading
from collections.abc import Mapping
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from clubops.api.security import EMAIL_PATTERN

INVITE_DAYS = 7


class InviteError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def beta_test_users(values: Mapping[str, str]) -> frozenset[str]:
    return frozenset(a.strip().lower() for a in values.get("CLUBOPS_BETA_TEST_USERS", "").split(",") if a.strip())


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class InviteStore:
    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(data_dir / "general.db"), check_same_thread=False, timeout=10)
        with self._lock, self._db:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS handover_invites (invite_id TEXT PRIMARY KEY, "
                "token_hash TEXT UNIQUE NOT NULL, "
                "club_id TEXT NOT NULL, interview_id TEXT NOT NULL, role TEXT NOT NULL, role_name TEXT NOT NULL, "
                "outgoing_id TEXT NOT NULL, invited_by TEXT NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL, "
                "status TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL, accepted_at TEXT)"
            )

    _COLS = (
        "invite_id, club_id, interview_id, role, role_name, outgoing_id, invited_by, name, email, status, "
        "created_at, expires_at, accepted_at"
    )

    def _view(self, row: tuple[Any, ...], now: datetime) -> dict[str, Any]:
        keys = self._COLS.split(", ")
        found = dict(zip(keys, row, strict=True))
        if found["status"] == "pending" and found["expires_at"] <= now.isoformat():
            found["status"] = "expired"
        return found

    def create(
        self,
        *,
        club_id: str,
        interview_id: str,
        role: str,
        role_name: str,
        outgoing_id: str,
        invited_by: str,
        name: str,
        email: str,
        now: datetime,
    ) -> tuple[dict[str, Any], str]:
        """A new invitation (older open ones for the same officer are cancelled) and its one-time token."""
        name = " ".join(name.split())
        email = email.strip().lower()
        if not name or len(name) > 120:
            raise InviteError(422, "Enter the successor's name.")
        if not EMAIL_PATTERN.match(email):
            raise InviteError(422, "Enter a valid e-mail for the successor.")
        token = secrets.token_urlsafe(32)
        invite_id = f"inv-{secrets.token_hex(6)}"
        with self._lock, self._db:
            self._db.execute(
                "UPDATE handover_invites SET status = 'cancelled' WHERE club_id = ? AND outgoing_id = ? "
                "AND status IN ('pending', 'accepted')",
                (club_id, outgoing_id),
            )
            self._db.execute(
                "INSERT INTO handover_invites (invite_id, club_id, interview_id, role, role_name, outgoing_id, "
                "invited_by, name, email, status, created_at, expires_at, accepted_at, token_hash) "
                "VALUES (?,?,?,?,?,?,?,?,?,'pending',?,?,NULL,?)",
                (
                    invite_id,
                    club_id,
                    interview_id,
                    role,
                    role_name,
                    outgoing_id,
                    invited_by,
                    name,
                    email,
                    now.isoformat(),
                    (now + timedelta(days=INVITE_DAYS)).isoformat(),
                    _hash(token),
                ),
            )
        return self.get(invite_id, now), token

    def get(self, invite_id: str, now: datetime) -> dict[str, Any]:
        with self._lock:
            row = self._db.execute(
                "SELECT invite_id, club_id, interview_id, role, role_name, outgoing_id, invited_by, name, "
                "email, status, created_at, expires_at, accepted_at FROM handover_invites WHERE invite_id = ?",
                (invite_id,),
            ).fetchone()
        if row is None:
            raise InviteError(404, "No such invitation.")
        return self._view(row, now)

    def by_token(self, token: str, now: datetime) -> dict[str, Any]:
        with self._lock:
            row = self._db.execute(
                "SELECT invite_id, club_id, interview_id, role, role_name, outgoing_id, invited_by, name, "
                "email, status, created_at, expires_at, accepted_at FROM handover_invites WHERE token_hash = ?",
                (_hash(token),),
            ).fetchone()
        if row is None:
            raise InviteError(404, "This invitation link is not valid.")
        return self._view(row, now)

    def listing(self, now: datetime, club_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT invite_id, club_id, interview_id, role, role_name, outgoing_id, invited_by, name, "
                "email, status, created_at, expires_at, accepted_at FROM handover_invites ORDER BY created_at DESC"
            ).fetchall()
        return [self._view(r, now) for r in rows if club_id is None or r[1] == club_id]

    def accept(self, token: str, verified_email: str | None, now: datetime) -> dict[str, Any]:
        """The invitation behind this link, if ``verified_email`` is the invited address and it can still be used.
        Changes nothing: completing it is ``claim`` (the caller then hands the role over)."""
        found = self.by_token(token, now)
        if found["status"] == "expired":
            raise InviteError(410, "This invitation expired. Ask for a new one.")
        if found["status"] == "cancelled":
            raise InviteError(410, "This invitation was cancelled.")
        if verified_email is None or verified_email.strip().lower() != found["email"]:
            raise InviteError(403, f"Sign in with the Google account {found['email']} to accept.")
        return found

    def open_for(self, email: str, now: datetime) -> dict[str, Any] | None:
        """The newest invitation to this address that signing in completes (pending and unexpired, or accepted
        before D-405), or None."""
        with self._lock:
            rows = self._db.execute(
                "SELECT invite_id, club_id, interview_id, role, role_name, outgoing_id, invited_by, name, "
                "email, status, created_at, expires_at, accepted_at FROM handover_invites "
                "WHERE email = ? AND status IN ('pending', 'accepted') ORDER BY created_at DESC",
                (email.strip().lower(),),
            ).fetchall()
        found = [self._view(r, now) for r in rows]
        return next((i for i in found if i["status"] in ("pending", "accepted")), None)

    def claim(self, invite_id: str, now: datetime) -> str:
        """Mark the invitation done before the role changes hands, so two sign-ins at once swap only once. Returns
        the status it had, for ``set_status`` to put back if the handover then fails."""
        with self._lock, self._db:
            row = self._db.execute(
                "SELECT status, expires_at FROM handover_invites WHERE invite_id = ?", (invite_id,)
            ).fetchone()
            usable = row is not None and (row[0] == "accepted" or (row[0] == "pending" and row[1] > now.isoformat()))
            if not usable:
                raise InviteError(409, "This invitation changed. Ask for a new one.")
            self._db.execute(
                "UPDATE handover_invites SET status = 'done', accepted_at = COALESCE(accepted_at, ?) "
                "WHERE invite_id = ?",
                (now.isoformat(), invite_id),
            )
        return str(row[0])

    def set_status(self, invite_id: str, status: str, *, only_from: tuple[str, ...]) -> None:
        with self._lock, self._db:
            first, second = (only_from + only_from)[:2]
            changed = self._db.execute(
                "UPDATE handover_invites SET status = ? WHERE invite_id = ? AND status IN (?, ?)",
                (status, invite_id, first, second),
            ).rowcount
        if not changed:
            raise InviteError(409, "This invitation changed. Refresh and try again.")


def invite_mail(role_name: str, club_name: str, inviter: str, link: str) -> tuple[str, str]:
    subject = f"You're invited to become {role_name} of {club_name}"
    body = (
        f"{inviter} invited you to become {role_name} of {club_name} on ClubOps.\n\n"
        f"To accept, open this link and sign in with this Google account:\n{link}\n\n"
        f"When you sign in, you take over the role and {inviter}'s access to it ends. "
        f"The link works for {INVITE_DAYS} days. "
        "If you were not expecting this, ignore this e-mail."
    )
    return subject, body
