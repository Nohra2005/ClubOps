"""Cabinet turnover by term (C-39, J-35, D-213): a president prepares the next cabinet and switches to it at once.

Preparing a term changes nothing. The president saves a draft (term name, dates, incoming officers and which
current advisers stay), marks one revision reviewed, then explicitly activates it. One club-wide ``revision``
guards every president action: a request carrying an older number answers 409. Editing the draft clears its
review, and so does any change to the cabinet or the roles the draft uses (the review records a fingerprint of
both). Outstanding work and knowledge do not invalidate a review: activation never changes them.

Activation is one SQLite transaction on one connection to ``general.db`` (the members table lives there): the
previous term is archived with its roster, members who leave are removed, members who stay keep their id, new
officers are added, the sessions of everyone whose place changed are ended (``session_floors``), and the draft
becomes the active term. Any failure rolls all of it back, so the previous cabinet keeps working. Each activation
carries a client ``request_id``: the same request again returns the original result; a different request with
the same id, or a stale revision, answers 409.

Role-owned work is unaffected because tasks are owned by role labels, not people. Knowledge and its validity
dates live in the club's own store, which activation does not touch. History keeps member ids, and every archived
roster keeps the names and e-mails of the people who held each id, so earlier actors stay identifiable.

Authority always comes from the session: the acting president, the member acknowledging and the club are never
read from a request body. No invitation or e-mail is sent; incoming officers sign in with Google as usual.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from clubops.api.roles import ADVISER_KEY, CALENDAR_ACCESS, LEGACY_CUSTOM, PRESIDENT_KEY, ClubRoles, RoleError
from clubops.api.security import EMAIL_PATTERN, Member, MemberStore, legacy_key
from clubops.contracts.common import Role

MAX_OFFICERS = 20
_REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{8,80}$")


class TurnoverError(Exception):
    """An expected refusal with the HTTP status the route answers and a plain sentence."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass(frozen=True)
class AccessChange:
    """Calendar reader changes the caller queues after a committed activation (same queue as /api/cabinet)."""

    grant: tuple[str, ...]
    revoke: tuple[str, ...]


# ------------------------------------------------------------------ bodies


class OfficerBody(BaseModel):
    name: str = Field(max_length=200)
    email: str = Field(max_length=254)
    # The club role the officer will hold; ``role`` (the old enum label) is still accepted, as on /api/cabinet.
    role_key: str | None = Field(default=None, max_length=64)
    role: Role | None = None


class DraftBody(BaseModel):
    revision: int = Field(ge=0)
    draft_id: str | None = Field(default=None, max_length=80)
    label: str = Field(max_length=200)
    start_date: str = Field(default="", max_length=10)  # blank: today (there is no date system, D-383)
    end_date: str = Field(default="", max_length=10)  # blank: a year later
    officers: list[OfficerBody] = Field(max_length=50)
    keep_advisers: list[str] | None = Field(default=None, max_length=50)


class DraftAction(BaseModel):
    draft_id: str = Field(max_length=80)
    revision: int = Field(ge=0)


class ActivateBody(DraftAction):
    request_id: str = Field(max_length=80)


class AcknowledgeBody(BaseModel):
    term_id: str = Field(max_length=80)


# ------------------------------------------------------------------ checks


def _text(value: str, what: str, most: int) -> str:
    cleaned = " ".join(value.split())
    if not cleaned or len(cleaned) > most:
        raise TurnoverError(422, f"Enter {what} (up to {most} characters).")
    return cleaned


def _day(value: str) -> str:
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise TurnoverError(422, "Enter valid term dates (YYYY-MM-DD).") from None
    if parsed.isoformat() != value:
        raise TurnoverError(422, "Enter valid term dates (YYYY-MM-DD).")
    return value


def _key(officer: OfficerBody) -> str:
    return officer.role_key or (legacy_key(officer.role) if officer.role is not None else "")


LEGACY_KEYS = frozenset(label.value for label in LEGACY_CUSTOM)


def _member(row: tuple[Any, ...]) -> Member:
    return Member(row[0], row[1], row[2], row[3], Role(row[4]), row[5] or "")


def _person(member: Member, role_name: str) -> dict[str, Any]:
    return {**member.view(), "role_name": role_name}


# ------------------------------------------------------------------- store


class TurnoverStore:
    """Terms, the pending draft and acknowledgments, in ``general.db`` next to the members table. Writes use their
    own connection in explicit ``BEGIN IMMEDIATE`` transactions, holding the role and member locks, so activation
    switches members, sessions and terms all at once or not at all."""

    def __init__(self, data_dir: Path, members: MemberStore, roles: ClubRoles) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.members = members
        self.roles = roles
        self._lock = threading.RLock()
        self._db = sqlite3.connect(
            str(data_dir / "general.db"), check_same_thread=False, timeout=10, isolation_level=None
        )
        with self._lock, self._tx() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS turnover_state (club_id TEXT PRIMARY KEY, revision INTEGER NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS turnover_drafts (club_id TEXT PRIMARY KEY, draft_id TEXT NOT NULL, "
                "label TEXT NOT NULL, start_date TEXT NOT NULL, end_date TEXT NOT NULL, officers TEXT NOT NULL, "
                "keep_advisers TEXT, reviewed INTEGER NOT NULL, reviewed_context TEXT, reviewed_by TEXT, "
                "updated_by TEXT NOT NULL, updated_at TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS cabinet_terms (term_id TEXT PRIMARY KEY, club_id TEXT NOT NULL, "
                "label TEXT NOT NULL, start_date TEXT NOT NULL, end_date TEXT NOT NULL, status TEXT NOT NULL, "
                "activated_at TEXT NOT NULL, activated_by TEXT NOT NULL, ended_at TEXT, members TEXT NOT NULL, "
                "previous_members TEXT NOT NULL)"
            )
            db.execute("CREATE INDEX IF NOT EXISTS cabinet_terms_club ON cabinet_terms (club_id, activated_at)")
            db.execute(
                "CREATE TABLE IF NOT EXISTS turnover_acks (term_id TEXT NOT NULL, member_id TEXT NOT NULL, "
                "club_id TEXT NOT NULL, at TEXT NOT NULL, PRIMARY KEY (term_id, member_id))"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS turnover_activations (club_id TEXT NOT NULL, request_id TEXT NOT NULL, "
                "fingerprint TEXT NOT NULL, response TEXT NOT NULL, at TEXT NOT NULL, "
                "PRIMARY KEY (club_id, request_id))"
            )

    def close(self) -> None:
        with self._lock:
            self._db.close()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        self._db.execute("BEGIN IMMEDIATE")
        try:
            yield self._db
            self._db.execute("COMMIT")
        except BaseException:
            # A COMMIT that fails (a busy or full database) leaves the transaction open: without this rollback the
            # file stays locked and this connection keeps showing the unsaved cabinet (F-436).
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    @contextmanager
    def _writing(self) -> Iterator[sqlite3.Connection]:
        """Every write: role and member locks first (the order /api/cabinet and club approval use), then one
        immediate transaction."""
        with self._lock, self.roles.lock, self.members.lock, self._tx() as db:
            yield db

    # ----------------------------------------------------------- reading

    def _club_members(self, db: sqlite3.Connection, club_id: str) -> list[Member]:
        rows = db.execute(f"{MemberStore._COLUMNS} WHERE club_id = ? ORDER BY name", (club_id,)).fetchall()
        found = []
        for row in rows:
            try:
                found.append(_member(row))
            except ValueError:  # a label outside the Role enum: skip it, as MemberStore.of_club does (F-408)
                continue
        return found

    def _club_roles(self, db: sqlite3.Connection, club_id: str) -> dict[str, tuple[str, Role, frozenset[str]]]:
        rows = db.execute(
            "SELECT role_key, name, task_label, features FROM club_roles WHERE club_id = ?", (club_id,)
        ).fetchall()
        return {str(r[0]): (str(r[1]), Role(r[2]), frozenset(json.loads(r[3]))) for r in rows}

    def _revision(self, db: sqlite3.Connection, club_id: str) -> int:
        row = db.execute("SELECT revision FROM turnover_state WHERE club_id = ?", (club_id,)).fetchone()
        return int(row[0]) if row else 0

    def _bump(self, db: sqlite3.Connection, club_id: str) -> int:
        revision = self._revision(db, club_id) + 1
        db.execute("INSERT OR REPLACE INTO turnover_state VALUES (?, ?)", (club_id, revision))
        return revision

    def _draft(self, db: sqlite3.Connection, club_id: str) -> dict[str, Any] | None:
        row = db.execute(
            "SELECT draft_id, label, start_date, end_date, officers, keep_advisers, reviewed, reviewed_context, "
            "updated_by, updated_at FROM turnover_drafts WHERE club_id = ?",
            (club_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "id": row[0],
            "label": row[1],
            "start_date": row[2],
            "end_date": row[3],
            "officers": json.loads(row[4]),
            "keep_advisers": None if row[5] is None else json.loads(row[5]),
            "reviewed": bool(row[6]),
            "reviewed_context": row[7],
            "updated_by": row[8],
            "updated_at": row[9],
        }

    def _terms(self, db: sqlite3.Connection, club_id: str) -> list[dict[str, Any]]:
        rows = db.execute(
            "SELECT term_id, label, start_date, end_date, status, activated_at, activated_by, ended_at, members, "
            "previous_members FROM cabinet_terms WHERE club_id = ? ORDER BY activated_at, rowid",
            (club_id,),
        ).fetchall()
        terms = []
        for r in rows:
            acks = db.execute(
                "SELECT member_id FROM turnover_acks WHERE term_id = ? AND club_id = ? ORDER BY at", (r[0], club_id)
            ).fetchall()
            terms.append(
                {
                    "id": r[0],
                    "label": r[1],
                    "start_date": r[2],
                    "end_date": r[3],
                    "status": r[4],
                    "activated_at": r[5],
                    "activated_by": r[6],
                    "ended_at": r[7],
                    "members": json.loads(r[8]),
                    "previous_members": json.loads(r[9]),
                    "acknowledged": [str(a[0]) for a in acks],
                }
            )
        return terms

    def _context(self, db: sqlite3.Connection, club_id: str, officers: list[dict[str, Any]]) -> str:
        """What the review covered besides the draft itself: the current cabinet and the roles the draft uses.
        A change to either clears the review (F-432)."""
        cabinet = sorted((m.member_id, m.email, m.role.value, m.role_key) for m in self._club_members(db, club_id))
        known = self._club_roles(db, club_id)
        used = sorted({o["role_key"] for o in officers})
        roles = [(k, known[k][1].value if k in known else None) for k in used]
        return hashlib.sha256(json.dumps([cabinet, roles]).encode()).hexdigest()

    def _role_name(self, known: dict[str, tuple[str, Role, frozenset[str]]], member: Member) -> str:
        if member.role is Role.ADVISER:
            return "Adviser"
        found = known.get(member.role_key)
        return found[0] if found else member.role_key.replace("_", " ").title()

    def _view(self, db: sqlite3.Connection, club_id: str, viewer: Member, today: date) -> dict[str, Any]:
        manage = viewer.role is Role.PRESIDENT
        terms = self._terms(db, club_id)
        active = next((t for t in terms if t["status"] == "active"), None)
        history = [t for t in terms if t["status"] != "active"]
        draft = self._draft(db, club_id) if manage else None
        members = self._club_members(db, club_id)
        draft_view = None
        if draft is not None:
            ready = draft["reviewed"] and draft["reviewed_context"] == self._context(db, club_id, draft["officers"])
            draft_view = {
                "id": draft["id"],
                "label": draft["label"],
                "start_date": draft["start_date"],
                "end_date": draft["end_date"],
                "officers": draft["officers"],
                "keep_advisers": draft["keep_advisers"],
                "phase": "ready" if ready else "draft",
                "review_outdated": bool(draft["reviewed"]) and not ready,
                "activation_open": True,  # no date window: the president hands over whenever they choose
                "updated_at": draft["updated_at"],
            }
        if not manage:  # who acknowledged is the president's to see; everyone else sees only their own
            for term in terms:
                term["acknowledged"] = [m for m in term["acknowledged"] if m == viewer.member_id]
        return {
            "revision": self._revision(db, club_id),
            "today": today.isoformat(),
            "can_manage": manage,
            "draft": draft_view,
            "active": active,
            "history": history,
            "advisers": [
                {"member_id": m.member_id, "name": m.name, "email": m.email} for m in members if m.role is Role.ADVISER
            ]
            if manage
            else [],
        }

    def state(self, viewer: Member, today: date) -> dict[str, Any]:
        with self._lock:
            return self._view(self._db, viewer.club_id, viewer, today)

    def term_of(self, member: Member) -> dict[str, Any] | None:
        """The active term for ``/api/me``: whether this person is one of its officers and has acknowledged it."""
        with self._lock:
            row = self._db.execute(
                "SELECT term_id, label, start_date, end_date, members FROM cabinet_terms "
                "WHERE club_id = ? AND status = 'active'",
                (member.club_id,),
            ).fetchone()
            if row is None:
                return None
            ack = self._db.execute(
                "SELECT 1 FROM turnover_acks WHERE term_id = ? AND member_id = ?", (row[0], member.member_id)
            ).fetchone()
        officer = member.role is not Role.ADVISER and any(
            m.get("member_id") == member.member_id for m in json.loads(row[4])
        )
        return {
            "id": row[0],
            "label": row[1],
            "start_date": row[2],
            "end_date": row[3],
            "officer": officer,
            "acknowledged": ack is not None,
        }

    # ----------------------------------------------------------- writing

    @staticmethod
    def _president(actor: Member) -> None:
        if actor.role is not Role.PRESIDENT:
            raise TurnoverError(403, "Only the president manages cabinet turnover.")

    def _current(self, db: sqlite3.Connection, club_id: str, revision: int, draft_id: str | None) -> dict[str, Any]:
        if revision != self._revision(db, club_id):
            raise TurnoverError(409, "Turnover changed. Refresh before trying again.")
        draft = self._draft(db, club_id)
        if draft is None or (draft_id is not None and draft["id"] != draft_id):
            raise TurnoverError(409, "This turnover is no longer pending. Refresh the page.")
        return draft

    def _officers(self, db: sqlite3.Connection, club_id: str, body: DraftBody) -> list[dict[str, Any]]:
        if not body.officers or len(body.officers) > MAX_OFFICERS:
            raise TurnoverError(422, f"Add the incoming officers (1 to {MAX_OFFICERS}).")
        known = self._club_roles(db, club_id)
        members = {m.email: m for m in self._club_members(db, club_id)}
        officers: list[dict[str, Any]] = []
        for given in body.officers:
            name = _text(given.name, "each officer's name", 120)
            email = given.email.strip().lower()
            if not EMAIL_PATTERN.match(email):
                raise TurnoverError(422, "Enter a valid e-mail for each incoming officer.")
            key = _key(given)
            if key in {ADVISER_KEY, Role.MEMBER.value, ""}:
                raise TurnoverError(422, "Choose a cabinet role for each incoming officer.")
            if key not in known:
                raise TurnoverError(422, "Choose one of your club's roles for each incoming officer.")
            role_name, label, _ = known[key]
            current = members.get(email)
            if current is not None and current.role is Role.ADVISER:
                raise TurnoverError(422, "Change the adviser's assignment in Cabinet before including them here.")
            if current is None:
                elsewhere = db.execute("SELECT club_id FROM members WHERE email = ?", (email,)).fetchone()
                if elsewhere is not None:
                    raise TurnoverError(422, "One of these e-mails is on another club's cabinet list.")
            officers.append(
                {
                    "name": name,
                    "email": email,
                    "role": label.value,
                    "role_key": key,
                    "role_name": role_name,
                    "member_id": current.member_id if current else None,
                }
            )
        if len({o["email"] for o in officers}) != len(officers):
            raise TurnoverError(422, "Use a different e-mail for each incoming officer.")
        if not any(o["role_key"] == PRESIDENT_KEY for o in officers):
            raise TurnoverError(422, "The incoming cabinet needs a president.")
        return officers

    def save(self, actor: Member, body: DraftBody, now: datetime, today: date) -> dict[str, Any]:
        """Create the club's one draft or replace it. Saving always clears an earlier review."""
        self._president(actor)
        club_id = actor.club_id
        label = _text(body.label, "a term name", 80)
        start = _day(body.start_date) if body.start_date else today.isoformat()
        end = _day(body.end_date) if body.end_date else (today + timedelta(days=365)).isoformat()
        if end < start:
            raise TurnoverError(422, "The term must end on or after it starts.")
        for key in {_key(o) for o in body.officers} & LEGACY_KEYS:
            # An old label the club has no role for yet (``events``) becomes its custom role first, as adding a
            # member with it does; on the roles' own connection, before this store's transaction starts.
            with suppress(RoleError):
                self.roles.resolve(club_id, key)
        with self._writing() as db:
            if body.revision != self._revision(db, club_id):
                raise TurnoverError(409, "Turnover changed. Refresh before trying again.")
            existing = self._draft(db, club_id)
            if body.draft_id is not None and (existing is None or existing["id"] != body.draft_id):
                raise TurnoverError(409, "This turnover is no longer pending. Refresh the page.")
            officers = self._officers(db, club_id, body)
            keep = None
            if body.keep_advisers is not None:
                advisers = {m.member_id for m in self._club_members(db, club_id) if m.role is Role.ADVISER}
                keep = sorted(set(body.keep_advisers))
                if not set(keep) <= advisers:
                    raise TurnoverError(422, "Choose advisers from your current cabinet.")
            draft_id = existing["id"] if existing else f"term-{uuid.uuid4().hex[:12]}"
            db.execute(
                "INSERT OR REPLACE INTO turnover_drafts VALUES (?, ?, ?, ?, ?, ?, ?, 0, NULL, NULL, ?, ?)",
                (
                    club_id,
                    draft_id,
                    label,
                    start,
                    end,
                    json.dumps(officers),
                    None if keep is None else json.dumps(keep),
                    actor.member_id,
                    now.isoformat(),
                ),
            )
            self._bump(db, club_id)
            return self._view(db, club_id, actor, today)

    def review(self, actor: Member, body: DraftAction, today: date) -> dict[str, Any]:
        self._president(actor)
        with self._writing() as db:
            draft = self._current(db, actor.club_id, body.revision, body.draft_id)
            db.execute(
                "UPDATE turnover_drafts SET reviewed = 1, reviewed_context = ?, reviewed_by = ? WHERE club_id = ?",
                (self._context(db, actor.club_id, draft["officers"]), actor.member_id, actor.club_id),
            )
            self._bump(db, actor.club_id)
            return self._view(db, actor.club_id, actor, today)

    def cancel(self, actor: Member, body: DraftAction, today: date) -> dict[str, Any]:
        """Remove the pending draft. The active cabinet is unchanged."""
        self._president(actor)
        with self._writing() as db:
            self._current(db, actor.club_id, body.revision, body.draft_id)
            db.execute("DELETE FROM turnover_drafts WHERE club_id = ?", (actor.club_id,))
            self._bump(db, actor.club_id)
            return self._view(db, actor.club_id, actor, today)

    def acknowledge(self, member: Member, body: AcknowledgeBody, now: datetime) -> dict[str, Any]:
        """The signed-in officer has read their introduction to the active term. Idempotent; never a proof of
        training. Does not change the president's revision."""
        with self._writing() as db:
            row = db.execute(
                "SELECT term_id, members FROM cabinet_terms WHERE club_id = ? AND status = 'active'",
                (member.club_id,),
            ).fetchone()
            if row is None or row[0] != body.term_id:
                raise TurnoverError(409, "The active term changed. Refresh your workspace.")
            if member.role is Role.ADVISER or not any(
                m.get("member_id") == member.member_id for m in json.loads(row[1])
            ):
                raise TurnoverError(403, "This introduction belongs to the incoming cabinet.")
            db.execute(
                "INSERT OR IGNORE INTO turnover_acks VALUES (?, ?, ?, ?)",
                (row[0], member.member_id, member.club_id, now.isoformat()),
            )
        found = self.term_of(member)
        assert found is not None  # noqa: S101 (read just above)
        return found

    # ------------------------------------------- one role changes hands

    def hand_over(self, actor: Member, outgoing_id: str, name: str, email: str, now: datetime) -> AccessChange:
        """Swap one officer for their successor at once, same role, every other officer untouched (D-385).
        The president, or the outgoing officer for their own role, may do it. The old session ends. A successor who
        is already an officer of this club is upgraded: their row takes the seat, their old seat is left vacant."""
        name = _text(name, "the successor's name", 120)
        email = email.strip().lower()
        if not EMAIL_PATTERN.match(email):
            raise TurnoverError(422, "Enter a valid e-mail for the successor.")
        with self._writing() as db:
            club_id = actor.club_id
            old = next((m for m in self._club_members(db, club_id) if m.member_id == outgoing_id), None)
            if old is None or old.role is Role.ADVISER:
                raise TurnoverError(404, "No such officer to hand over from.")
            if actor.role is not Role.PRESIDENT and actor.member_id != old.member_id:
                raise TurnoverError(403, "Only the president or the outgoing officer can hand over this role.")
            existing = self._successor(db, club_id, old, email)
            known = self._club_roles(db, club_id)
            now_ms = int(time.time() * 1000)
            db.execute("DELETE FROM members WHERE member_id = ? AND club_id = ?", (old.member_id, club_id))
            db.execute("INSERT OR REPLACE INTO session_floors VALUES (?, ?)", (old.member_id, now_ms))
            had = frozenset[str]()
            if existing is None:  # a new person takes the seat
                new_id = self._new_id(db, name, set())
                db.execute(MemberStore.INSERT, (new_id, club_id, name, email, old.role.value, old.role_key))
            else:  # an upgrade: the officer's own row takes the seat and their old seat is vacated (no second row)
                db.execute(
                    "UPDATE members SET role = ?, role_key = ? WHERE member_id = ? AND club_id = ?",
                    (old.role.value, old.role_key, existing.member_id, club_id),
                )
                db.execute("INSERT OR REPLACE INTO session_floors VALUES (?, ?)", (existing.member_id, now_ms))
                before = known.get(existing.role_key)
                had = before[2] if before is not None else frozenset()
            self._bump(db, club_id)
            found = known.get(old.role_key)
            reads = found is not None and CALENDAR_ACCESS in found[2]
            was = existing is not None and CALENDAR_ACCESS in had
            grant = (email,) if reads and not was else ()
            revoke = [old.email] if reads and old.email != email else []
            if was and not reads and existing is not None:
                revoke.append(existing.email)
            return AccessChange(grant, tuple(revoke))

    @staticmethod
    def _successor(db: sqlite3.Connection, club_id: str, old: Member, email: str) -> Member | None:
        """The person already on this club's cabinet who may be upgraded into ``old``'s seat, or None for a new
        person. Refused: the same person, an adviser (change that in Cabinet), another club's member."""
        row = db.execute(f"{MemberStore._COLUMNS} WHERE email = ?", (email,)).fetchone()
        if row is None:
            return None
        found = _member(row)
        if found.club_id != club_id:
            raise TurnoverError(422, "That e-mail is on another club's cabinet list.")
        if found.member_id == old.member_id:
            raise TurnoverError(422, "That is the officer who is leaving. Name their successor.")
        if found.role is Role.ADVISER:
            raise TurnoverError(422, "That e-mail is the adviser's. Change the adviser in Cabinet first.")
        if found.role_key == PRESIDENT_KEY:
            raise TurnoverError(422, "That e-mail is the president, who cannot be moved into another seat here.")
        return found

    def check_successor(self, club_id: str, outgoing_id: str, email: str) -> None:
        """Refuse an unusable successor e-mail before an invitation is saved (same rules as ``hand_over``)."""
        with self._lock:
            old = next((m for m in self._club_members(self._db, club_id) if m.member_id == outgoing_id), None)
            if old is None:
                raise TurnoverError(404, "No such officer to hand over from.")
            self._successor(self._db, club_id, old, email.strip().lower())

    def set_president(self, club_id: str, name: str, email: str) -> dict[str, Any]:
        """Operator recovery: the club's president row now names this person (a mistaken handover), and the
        replaced person's session ends. Same role, same member id, so history stays attached."""
        name = _text(name, "the president's name", 120)
        email = email.strip().lower()
        if not EMAIL_PATTERN.match(email):
            raise TurnoverError(422, "Enter a valid e-mail for the president.")
        with self._writing() as db:
            rows = [m for m in self._club_members(db, club_id) if m.role_key == PRESIDENT_KEY]
            if len(rows) != 1:
                raise TurnoverError(404, "This club has no single president row to replace.")
            row = rows[0]
            if row.email != email and db.execute("SELECT 1 FROM members WHERE email = ?", (email,)).fetchone():
                raise TurnoverError(422, "That e-mail is already on a cabinet list.")
            db.execute("UPDATE members SET name = ?, email = ? WHERE member_id = ?", (name, email, row.member_id))
            db.execute("INSERT OR REPLACE INTO session_floors VALUES (?, ?)", (row.member_id, int(time.time() * 1000)))
            self._bump(db, club_id)
            return {"member_id": row.member_id, "name": name, "email": email, "replaced_email": row.email}

    # -------------------------------------------------------- activation

    def activate(
        self, actor: Member, body: ActivateBody, now: datetime, today: date
    ) -> tuple[dict[str, Any], AccessChange]:
        """Switch the club to the reviewed draft in one transaction. See the module docstring."""
        self._president(actor)
        if not _REQUEST_ID.match(body.request_id):
            raise TurnoverError(422, "The activation request id is not valid. Refresh and try again.")
        club_id = actor.club_id
        fingerprint = hashlib.sha256(json.dumps([body.draft_id, body.revision]).encode()).hexdigest()
        try:
            with self._writing() as db:
                seen = db.execute(
                    "SELECT fingerprint, response FROM turnover_activations WHERE club_id = ? AND request_id = ?",
                    (club_id, body.request_id),
                ).fetchone()
                if seen is not None:
                    if seen[0] != fingerprint:
                        raise TurnoverError(409, "This activation request was already used for another change.")
                    return json.loads(seen[1]), AccessChange((), ())
                draft = self._current(db, club_id, body.revision, body.draft_id)
                if not draft["reviewed"]:
                    raise TurnoverError(409, "Review this draft before activating.")
                if draft["reviewed_context"] != self._context(db, club_id, draft["officers"]):
                    raise TurnoverError(409, "The cabinet or its roles changed. Edit and review the draft again.")
                response, change = self._switch(db, actor, draft, now, today)
                db.execute(
                    "INSERT INTO turnover_activations VALUES (?, ?, ?, ?, ?)",
                    (club_id, body.request_id, fingerprint, json.dumps(response), now.isoformat()),
                )
                return response, change
        except sqlite3.Error:
            raise TurnoverError(
                503, "Activation could not be saved. The current cabinet is unchanged; try again."
            ) from None

    def _incoming(
        self,
        db: sqlite3.Connection,
        club_id: str,
        draft: dict[str, Any],
        known: dict[str, tuple[str, Role, frozenset[str]]],
        before: list[Member],
    ) -> tuple[list[Member], list[Member]]:
        """(officers, advisers who stay) of the new cabinet, checked again against the cabinet as it is now."""
        by_email = {m.email: m for m in before}
        advisers = [m for m in before if m.role is Role.ADVISER]
        keep = draft["keep_advisers"]
        kept = [m for m in advisers if keep is None or m.member_id in keep]
        incoming: list[Member] = []
        taken: set[str] = set()
        for officer in draft["officers"]:
            if officer["role_key"] not in known:
                raise TurnoverError(409, "A role in this draft no longer exists. Edit and review the draft again.")
            _, label, _ = known[officer["role_key"]]
            current = by_email.get(officer["email"])
            if current is not None and current.role is Role.ADVISER:
                raise TurnoverError(409, "The cabinet changed. Edit and review the draft again.")
            if current is None:
                if db.execute("SELECT 1 FROM members WHERE email = ?", (officer["email"],)).fetchone():
                    raise TurnoverError(409, "One of these e-mails is now on another club's cabinet list.")
                member_id = self._new_id(db, officer["name"], taken)
            else:
                member_id = current.member_id
            taken.add(member_id)
            incoming.append(Member(member_id, club_id, officer["name"], officer["email"], label, officer["role_key"]))
        return incoming, kept

    def _switch(
        self, db: sqlite3.Connection, actor: Member, draft: dict[str, Any], now: datetime, today: date
    ) -> tuple[dict[str, Any], AccessChange]:
        club_id = actor.club_id
        known = self._club_roles(db, club_id)
        before = self._club_members(db, club_id)
        incoming, kept = self._incoming(db, club_id, draft, known, before)
        staying = {m.member_id for m in incoming} | {m.member_id for m in kept}
        leaving = [m for m in before if m.member_id not in staying]
        old = {m.member_id: m for m in before}
        changed = [m for m in incoming if m.member_id not in old or old[m.member_id].role_key != m.role_key]
        ended = {m.member_id for m in leaving} | {m.member_id for m in changed}

        for gone in leaving:
            db.execute("DELETE FROM members WHERE member_id = ? AND club_id = ?", (gone.member_id, club_id))
        for person in incoming:
            if person.member_id in old:
                db.execute(
                    "UPDATE members SET name = ?, role = ?, role_key = ? WHERE member_id = ? AND club_id = ?",
                    (person.name, person.role.value, person.role_key, person.member_id, club_id),
                )
            else:
                db.execute(
                    MemberStore.INSERT,
                    (person.member_id, club_id, person.name, person.email, person.role.value, person.role_key),
                )
        # Wall-clock time, the same clock sessions are signed with (``sign_session``), not the app's business clock.
        floor = int(time.time() * 1000)
        for member_id in sorted(ended):
            db.execute("INSERT OR REPLACE INTO session_floors VALUES (?, ?)", (member_id, floor))
        db.execute(
            "UPDATE cabinet_terms SET status = 'archived', ended_at = ? WHERE club_id = ? AND status = 'active'",
            (now.isoformat(), club_id),
        )
        roster = [_person(m, self._role_name(known, m)) for m in [*incoming, *kept]]
        previous = [_person(m, self._role_name(known, m)) for m in before]
        self._insert_term(db, draft, actor, now, roster=roster, previous=previous)
        db.execute("DELETE FROM turnover_drafts WHERE club_id = ?", (club_id,))
        self._bump(db, club_id)

        def reads(member: Member) -> bool:
            found = known.get(member.role_key)
            return member.role is not Role.ADVISER and found is not None and CALENDAR_ACCESS in found[2]

        had = {m.email for m in before if reads(m)}
        has = {m.email for m in [*incoming, *kept] if reads(m)}
        viewer = next((m for m in [*incoming, *kept] if m.member_id == actor.member_id), None)
        if viewer is None or actor.member_id in ended:
            viewer = Member(actor.member_id, club_id, actor.name, actor.email, Role.MEMBER, "member")
        response = self._view(db, club_id, viewer, today)
        response["activated_term_id"] = draft["id"]
        response["session_ended"] = actor.member_id in ended
        return response, AccessChange(tuple(sorted(has - had)), tuple(sorted(had - has)))

    @staticmethod
    def _insert_term(
        db: sqlite3.Connection,
        draft: dict[str, Any],
        actor: Member,
        now: datetime,
        *,
        roster: list[dict[str, Any]],
        previous: list[dict[str, Any]],
    ) -> None:
        db.execute(
            "INSERT INTO cabinet_terms VALUES (?, ?, ?, ?, ?, 'active', ?, ?, NULL, ?, ?)",
            (
                draft["id"],
                actor.club_id,
                draft["label"],
                draft["start_date"],
                draft["end_date"],
                now.isoformat(),
                actor.member_id,
                json.dumps(roster),
                json.dumps(previous),
            ),
        )

    @staticmethod
    def _new_id(db: sqlite3.Connection, name: str, taken: set[str]) -> str:
        """A member id never used before: a removed member's id is never handed to someone new, so history and old
        sessions can't be mistaken for the new person."""
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "member"
        while True:
            candidate = f"m-{slug}-{uuid.uuid4().hex[:6]}"
            used = db.execute(
                "SELECT 1 FROM members WHERE member_id = ? UNION SELECT 1 FROM session_floors WHERE member_id = ?",
                (candidate, candidate),
            ).fetchone()
            if candidate not in taken and not used:
                return candidate


# ------------------------------------------------------------------ routes


def turnover_router(
    store: TurnoverStore,
    *,
    signed_in: Callable[..., Member],
    cabinet: Callable[..., Member],
    president: Callable[..., Member],
    clock: Callable[[], datetime],
    today: Callable[[], date],
    on_access: Callable[[str, AccessChange, BackgroundTasks], None],
) -> APIRouter:
    """``/api/turnover``. Reads need a session; acknowledging needs a cabinet member (the read-only adviser never
    has an introduction); every other change is president only."""
    router = APIRouter(prefix="/api/turnover", tags=["Cabinet turnover"])

    def refused(err: TurnoverError) -> HTTPException:
        return HTTPException(err.status, err.message)

    @router.get("")
    def read(member: Member = Depends(signed_in)) -> dict[str, Any]:  # noqa: B008
        return store.state(member, today())

    @router.put("/draft")
    def save(body: DraftBody, member: Member = Depends(president)) -> dict[str, Any]:  # noqa: B008
        try:
            return store.save(member, body, clock(), today())
        except TurnoverError as err:
            raise refused(err) from None

    @router.post("/draft/review")
    def review(body: DraftAction, member: Member = Depends(president)) -> dict[str, Any]:  # noqa: B008
        try:
            return store.review(member, body, today())
        except TurnoverError as err:
            raise refused(err) from None

    @router.post("/draft/cancel")
    def cancel(body: DraftAction, member: Member = Depends(president)) -> dict[str, Any]:  # noqa: B008
        try:
            return store.cancel(member, body, today())
        except TurnoverError as err:
            raise refused(err) from None

    @router.post("/activate")
    def activate(
        body: ActivateBody,
        background: BackgroundTasks,
        member: Member = Depends(president),  # noqa: B008
    ) -> dict[str, Any]:
        try:
            result, change = store.activate(member, body, clock(), today())
        except TurnoverError as err:
            raise refused(err) from None
        if change.grant or change.revoke:
            on_access(member.club_id, change, background)
        return result

    @router.post("/acknowledge")
    def acknowledge(body: AcknowledgeBody, member: Member = Depends(cabinet)) -> dict[str, Any]:  # noqa: B008
        try:
            return store.acknowledge(member, body, clock())
        except TurnoverError as err:
            raise refused(err) from None

    return router
