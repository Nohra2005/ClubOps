"""The platform admin (J-38, D-214): one person above every club's president who manages the app itself.

- The admin is anyone on the host's ``CLUBOPS_OPERATOR_EMAILS`` list. Signing in with that address starts an
  **admin session**: the cookie holds ``admin:<email>`` and no club, so every club route refuses it and every
  ``/api/admin`` route refuses everyone else (F-438, F-439).
- The admin approves new clubs (and so new presidents), renames and archives clubs, may remove a cabinet account but
  never the president, and never edits anything inside a club. Each action writes one metadata-only audit row.
- A club's name and active/archived status live in the ``clubs`` table of ``general.db``; the slug never changes.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from clubops.api.branding import LogoStore
from clubops.api.roles import CLUBS_TABLE, ClubRequests, ClubRoles, RoleError
from clubops.api.security import SESSION_COOKIE, Member, MemberStore, read_session_issued
from clubops.contracts.common import Role
from clubops.gmail_connect import GmailConnectError, GmailService

ADMIN_PREFIX = "admin:"
ARCHIVED_TEXT = "This club is archived. Ask the ClubOps admin if it should come back."
ADMIN_ONLY = "Only the ClubOps admin can do this."


@dataclass(frozen=True)
class Admin:
    email: str

    @property
    def member_id(self) -> str:
        return f"{ADMIN_PREFIX}{self.email}"


def admin_of(session_secret: str, cookie: str | None, is_admin: Callable[[str], bool]) -> Admin | None:
    """The admin behind this cookie, or None. The address must still be on the host's list (removing it ends it)."""
    found = read_session_issued(session_secret, cookie)
    if found is None or not found[0].startswith(ADMIN_PREFIX) or found[1]:
        return None
    email = found[0][len(ADMIN_PREFIX) :]
    return Admin(email) if is_admin(email) else None


def admin_dependency(session_secret: str, is_admin: Callable[[str], bool]) -> Callable[[Request], Admin]:
    def admin(request: Request) -> Admin:
        cookie = request.cookies.get(SESSION_COOKIE)
        session = read_session_issued(session_secret, cookie)
        found = admin_of(session_secret, cookie, is_admin)
        if session is None or (found is None and session[0].startswith(ADMIN_PREFIX)):
            # no session, or an admin whose address left the host's list: sign in again (F-448)
            raise HTTPException(401, "Please sign in to continue.")
        if found is None:
            raise HTTPException(403, ADMIN_ONLY)
        return found

    admin.__name__ = "admin"  # the route-coverage test reads this
    return admin


# ------------------------------------------------------------------ registry


def slug_name(club_id: str) -> str:
    return club_id.replace("-", " ").title()


@dataclass(frozen=True)
class ClubRecord:
    club_id: str
    name: str
    status: str  # active, archived
    created_at: str | None
    created_by: str | None
    archived_at: str | None
    archived_by: str | None
    archive_reason: str | None

    def view(self) -> dict[str, Any]:
        return {
            "id": self.club_id,
            "name": self.name,
            "status": self.status,
            "created_at": self.created_at,
            "archived_at": self.archived_at,
            "archive_reason": self.archive_reason,
        }


class ClubRegistry:
    """Every club's stored name and status. One locked connection, like the other ``general.db`` stores (#45)."""

    _COLUMNS = "club_id, name, status, created_at, created_by, archived_at, archived_by, archive_reason"

    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(data_dir / "general.db"), check_same_thread=False, timeout=10)
        with self._lock, self._db:
            self._db.execute(CLUBS_TABLE)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def backfill(self, club_ids: Iterable[str], names: Mapping[str, str]) -> None:
        """Additive and idempotent: a club that existed before J-38 gets a row, named from its approved request or
        else from its slug. Its creation date stays empty ("before the admin dashboard")."""
        with self._lock, self._db:
            self._db.executemany(
                "INSERT OR IGNORE INTO clubs (club_id, name, status) VALUES (?, ?, 'active')",
                [(c, names.get(c) or slug_name(c)) for c in sorted(set(club_ids)) if c],
            )

    def _many(self, where: str, params: tuple[str, ...]) -> list[ClubRecord]:
        with self._lock:
            rows = self._db.execute(
                f"SELECT {self._COLUMNS} FROM clubs WHERE {where} ORDER BY name COLLATE NOCASE",  # noqa: S608 (fixed text)  # nosec B608
                params,
            ).fetchall()
        return [ClubRecord(*row) for row in rows]

    def get(self, club_id: str) -> ClubRecord | None:
        found = self._many("club_id = ?", (club_id,))
        return found[0] if found else None

    def name(self, club_id: str) -> str:
        found = self.get(club_id)
        return found.name if found else slug_name(club_id)

    def is_active(self, club_id: str) -> bool:
        found = self.get(club_id)
        return found is None or found.status == "active"

    def archived(self) -> set[str]:
        return {r.club_id for r in self._many("status = 'archived'", ())}

    def of_status(self, status: str) -> list[ClubRecord]:
        return self._many("status = ?", (status,))

    def _need(self, club_id: str) -> ClubRecord:
        found = self.get(club_id)
        if found is None:
            raise RoleError(404, "No such club.")
        return found

    def rename(self, club_id: str, name: str) -> tuple[ClubRecord, ClubRecord]:
        name = " ".join(name.split())
        if not 2 <= len(name) <= 80 or not any(ch.isalnum() for ch in name):
            raise RoleError(422, "A club name has 2 to 80 characters, with letters or digits.")
        with self._lock:
            before = self._need(club_id)
            with self._db:
                self._db.execute("UPDATE clubs SET name = ? WHERE club_id = ?", (name, club_id))
        return before, self._need(club_id)

    def archive(self, club_id: str, reason: str, by: str, now: datetime) -> ClubRecord:
        reason = " ".join(reason.split())
        if not 3 <= len(reason) <= 500:
            raise RoleError(422, "Write a reason of 3 to 500 characters for archiving this club.")
        with self._lock:
            if self._need(club_id).status == "archived":
                raise RoleError(409, "This club is already archived.")
            with self._db:
                self._db.execute(
                    "UPDATE clubs SET status = 'archived', archived_at = ?, archived_by = ?, archive_reason = ? "
                    "WHERE club_id = ?",
                    (now.isoformat(), by, reason, club_id),
                )
        return self._need(club_id)

    def restore(self, club_id: str) -> ClubRecord:
        with self._lock:
            if self._need(club_id).status == "active":
                raise RoleError(409, "This club is already active.")
            with self._db:
                self._db.execute(
                    "UPDATE clubs SET status = 'active', archived_at = NULL, archived_by = NULL, "
                    "archive_reason = NULL WHERE club_id = ?",
                    (club_id,),
                )
        return self._need(club_id)


# --------------------------------------------------------------------- audit


class AdminAudit:
    """What the admin did: when, who, the action, the target and the reason. Metadata only, never club content."""

    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(data_dir / "general.db"), check_same_thread=False, timeout=10)
        with self._lock, self._db:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS admin_audit (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, "
                "admin_email TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, reason TEXT)"
            )

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def record(self, admin: Admin, action: str, target: str, now: datetime, reason: str | None = None) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO admin_audit (at, admin_email, action, target, reason) VALUES (?, ?, ?, ?, ?)",
                (now.isoformat(), admin.email, action, target, reason),
            )

    def recent(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT id, at, admin_email, action, target, reason FROM admin_audit ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [{"id": r[0], "at": r[1], "admin": r[2], "action": r[3], "target": r[4], "reason": r[5]} for r in rows]


# -------------------------------------------------------------------- routes


class ApproveBody(BaseModel):
    test_user_confirmed: bool = False


class ReasonBody(BaseModel):
    reason: str = Field(default="", max_length=500)


class RenameBody(BaseModel):
    name: str = Field(max_length=120)


def decision_mail(status: str, club_name: str, login_url: str, reason: str | None) -> tuple[str, str]:
    """The only text a requester receives: the outcome, and a link to Login or the reason. No other data.

    ``club_name`` is the requester's own text going back only to the requester; ``send_notice`` folds it into one
    header line and refuses control characters, so it can't add a recipient or a header."""
    if status == "approved":
        return (
            f"Your club {club_name} is approved on ClubOps",
            f"Hello,\n\nYour request to start {club_name} on ClubOps was approved. You are its president.\n\n"
            f"Sign in with the same Google account here: {login_url}\n\nClubOps",
        )
    return (
        f"Your ClubOps request for {club_name}",
        f"Hello,\n\nYour request to start {club_name} on ClubOps was not approved.\n\nReason: {reason}\n\n"
        f"You can send a new request from {login_url}\n\nClubOps",
    )


@dataclass(frozen=True)
class AdminParts:
    members: MemberStore
    roles: ClubRoles
    requests: ClubRequests
    registry: ClubRegistry
    audit: AdminAudit
    logos: LogoStore
    gmail: GmailService
    clock: Callable[[], datetime]
    public_url: str | None
    # Take back the calendar reader access ClubOps gave a removed member, through the /api/cabinet queue.
    revoke_reader: Callable[[Member, BackgroundTasks], None]


def _error(err: RoleError) -> HTTPException:
    return HTTPException(err.status, err.message)


def admin_router(parts: AdminParts, admin: Callable[..., Admin]) -> APIRouter:  # noqa: PLR0915 (one function per route)
    router = APIRouter(prefix="/api/admin", tags=["Admin"])
    p = parts

    def login_url(request: Request) -> str:
        base = (p.public_url or str(request.base_url)).rstrip("/")
        return f"{base}/login"

    def send_decision(request_id: str, request: Request, who: Admin) -> dict[str, Any]:
        """After the decision is saved: try the e-mail once and record the outcome. A failure never undoes it."""
        found = p.requests.get(request_id)
        assert found is not None  # noqa: S101 (decided just before)
        subject, text = decision_mail(found.status, found.club_name, login_url(request), found.reason)
        now = p.clock()
        problem: str | None = None
        try:
            p.gmail.send_notice(found.email, subject, text)
        except GmailConnectError as err:
            problem = str(err)
        after = p.requests.mark_email(request_id, "failed" if problem else "sent", now)
        p.audit.record(who, "email_failed" if problem else "email_sent", f"request:{request_id}", now)
        return {**after.view(), "email_problem": problem}

    @router.get("/me")
    def whoami(who: Admin = Depends(admin)) -> dict[str, Any]:  # noqa: B008
        return {"kind": "admin", "user": {"email": who.email}}

    @router.get("/overview")
    def overview(who: Admin = Depends(admin)) -> dict[str, Any]:  # noqa: B008
        archived = p.registry.archived()
        accounts = [m for m in p.members.everyone() if m.club_id not in archived]
        return {
            "counts": {
                "active_clubs": len(p.registry.of_status("active")),
                "archived_clubs": len(archived),
                "pending_requests": len(p.requests.pending()),
                "cabinet_accounts": len(accounts),
            },
            "recent": p.audit.recent(10),
        }

    @router.get("/requests")
    def request_list(
        status: Literal["pending", "decided"] = "pending",
        who: Admin = Depends(admin),  # noqa: B008
    ) -> list[dict[str, Any]]:
        found = p.requests.pending() if status == "pending" else p.requests.decided()
        return [r.view() for r in found]

    @router.post("/requests/{request_id}/approve")
    def approve(
        request_id: str,
        body: ApproveBody,
        request: Request,
        who: Admin = Depends(admin),  # noqa: B008
    ) -> dict[str, Any]:
        """Create the club with its base roles and the requester as president, then e-mail the requester."""
        if not body.test_user_confirmed:
            # Google's Testing mode lets only listed test users sign in (D-122); the app cannot add them (F-443)
            raise HTTPException(422, "Confirm you added this e-mail as a Google test user, or they cannot sign in.")
        now = p.clock()
        try:
            decided, president = p.requests.approve(request_id, who.email, now)
        except RoleError as err:
            raise _error(err) from None
        p.audit.record(who, "approve_club", f"club:{decided.club_id}", now)
        return {**send_decision(request_id, request, who), "president": president.view()}

    @router.post("/requests/{request_id}/reject")
    def reject(
        request_id: str,
        body: ReasonBody,
        request: Request,
        who: Admin = Depends(admin),  # noqa: B008
    ) -> dict[str, Any]:
        now = p.clock()
        try:
            decided = p.requests.reject(request_id, who.email, now, body.reason)
        except RoleError as err:
            raise _error(err) from None
        p.audit.record(who, "reject_club", f"request:{request_id}", now, decided.reason)
        return send_decision(request_id, request, who)

    @router.post("/requests/{request_id}/resend")
    def resend(request_id: str, request: Request, who: Admin = Depends(admin)) -> dict[str, Any]:  # noqa: B008
        found = p.requests.get(request_id)
        if found is None:
            raise HTTPException(404, "No such club request.")
        if found.status == "pending":
            raise HTTPException(409, "Decide this request first.")
        if found.email_status == "sent":  # two tabs, one e-mail
            raise HTTPException(409, "The decision e-mail was already sent.")
        return send_decision(request_id, request, who)

    def club_view(record: Any) -> dict[str, Any]:
        people = p.members.of_club(record.club_id)
        president = next((m for m in people if m.role is Role.PRESIDENT), None)
        return {
            **record.view(),
            "president": president.view() if president else None,
            "cabinet_size": len(people),
            "logo": p.logos.view(record.club_id) is not None,
        }

    @router.get("/clubs")
    def clubs(
        status: Literal["active", "archived"] = "active",
        who: Admin = Depends(admin),  # noqa: B008
    ) -> list[dict[str, Any]]:
        return [club_view(r) for r in p.registry.of_status(status)]

    def need(club_id: str) -> Any:
        found = p.registry.get(club_id)
        if found is None:
            raise HTTPException(404, "No such club.")
        return found

    @router.get("/clubs/{club_id}")
    def club_detail(club_id: str, who: Admin = Depends(admin)) -> dict[str, Any]:  # noqa: B008
        record = need(club_id)
        people = p.members.of_club(club_id)
        names = {r.key: r.name for r in p.roles.of_club(club_id)}
        return {
            **club_view(record),
            "cabinet": [{**m.view(), "role_name": names.get(m.role_key, m.role_key)} for m in people],
            "roles": [r.view(len(p.members.holding(club_id, r.key))) for r in p.roles.of_club(club_id)],
        }

    @router.patch("/clubs/{club_id}")
    def rename(club_id: str, body: RenameBody, who: Admin = Depends(admin)) -> dict[str, Any]:  # noqa: B008
        try:
            before, after = p.registry.rename(club_id, body.name)
        except RoleError as err:
            raise _error(err) from None
        p.audit.record(who, "rename_club", f"club:{club_id}", p.clock(), f"{before.name} -> {after.name}")
        return club_view(after)

    @router.post("/clubs/{club_id}/archive")
    def archive(club_id: str, body: ReasonBody, who: Admin = Depends(admin)) -> dict[str, Any]:  # noqa: B008
        now = p.clock()
        try:
            after = p.registry.archive(club_id, body.reason, who.email, now)
        except RoleError as err:
            raise _error(err) from None
        p.members.end_sessions(club_id)  # every open session of the club ends now, not only at the next check
        p.audit.record(who, "archive_club", f"club:{club_id}", now, after.archive_reason)
        return club_view(after)

    @router.post("/clubs/{club_id}/restore")
    def restore(club_id: str, who: Admin = Depends(admin)) -> dict[str, Any]:  # noqa: B008
        try:
            after = p.registry.restore(club_id)
        except RoleError as err:
            raise _error(err) from None
        p.audit.record(who, "restore_club", f"club:{club_id}", p.clock())
        return club_view(after)

    @router.delete("/clubs/{club_id}/members/{member_id}", status_code=204)
    def remove_member(
        club_id: str,
        member_id: str,
        body: ReasonBody,
        background: BackgroundTasks,
        who: Admin = Depends(admin),  # noqa: B008
    ) -> None:
        """Remove one cabinet account (for abuse). Never the president: that change stays inside the club (F-446)."""
        need(club_id)
        found = p.members.get(member_id)
        if found is None or found.club_id != club_id:
            raise HTTPException(404, "No such cabinet member in this club.")
        if found.role is Role.PRESIDENT:
            raise HTTPException(409, "The president can't be removed by the admin. The club changes its president.")
        reason = " ".join(body.reason.split())
        if len(reason) < 3:
            raise HTTPException(422, "Write a reason of 3 to 500 characters for removing this account.")
        if not p.members.remove(club_id, member_id, keep_president=True):  # checked again inside the delete
            raise HTTPException(409, "The president can't be removed by the admin. The club changes its president.")
        p.revoke_reader(found, background)
        p.audit.record(who, "remove_member", f"club:{club_id}/{member_id}", p.clock(), reason)

    @router.get("/clubs/{club_id}/logo")
    def logo(club_id: str, who: Admin = Depends(admin)) -> Response:  # noqa: B008
        row = p.logos.get(club_id)
        if row is None:
            raise HTTPException(404, "This club has no logo.")
        return Response(
            row[1],
            media_type="image/png",
            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )

    @router.get("/activity")
    def activity(who: Admin = Depends(admin)) -> list[dict[str, Any]]:  # noqa: B008
        return p.audit.recent(200)

    @router.get("/gmail")
    def gmail(who: Admin = Depends(admin)) -> dict[str, object]:  # noqa: B008
        return {**p.gmail.state(), "can_manage": True}

    return router
