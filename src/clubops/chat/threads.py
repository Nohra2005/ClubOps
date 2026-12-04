"""Saved chat conversations (C-67).

One thread belongs to one member of one club and, optionally, one event ("General" has no event). Every read and
write names the club and member, so a thread id from somebody else is simply not found. The server keeps the
history; a client never sends it back (so it cannot rewrite what was said earlier).
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MAX_LISTED = 100
TITLE_LENGTH = 80


@dataclass(frozen=True)
class Thread:
    id: str
    title: str
    event_id: str | None
    updated_at: str
    messages: int


@dataclass(frozen=True)
class Message:
    id: str
    role: str  # "user" | "assistant"
    text: str
    reply: dict[str, Any] | None = None


def title_of(text: str) -> str:
    """The first thing the member said, on one line, at most 80 characters."""
    return " ".join(text.split())[:TITLE_LENGTH] or "New chat"


def _stamp(now: datetime) -> str:
    return now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class ChatThreads:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS threads (id TEXT PRIMARY KEY, club_id TEXT NOT NULL, "
                "member_id TEXT NOT NULL, event_id TEXT, title TEXT NOT NULL, updated_at TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS messages (seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL, "
                "thread_id TEXT NOT NULL, role TEXT NOT NULL, text TEXT NOT NULL, reply TEXT)"
            )
            db.execute("CREATE INDEX IF NOT EXISTS messages_by_thread ON messages (thread_id, seq)")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def create(self, club_id: str, member_id: str, event_id: str | None, first_text: str, now: datetime) -> str:
        thread_id = uuid.uuid4().hex
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT INTO threads (id, club_id, member_id, event_id, title, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (thread_id, club_id, member_id, event_id, title_of(first_text), _stamp(now)),
            )
        return thread_id

    def get(self, thread_id: str, club_id: str, member_id: str) -> Thread | None:
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT id, title, event_id, updated_at, (SELECT COUNT(*) FROM messages WHERE thread_id = threads.id) "
                "FROM threads WHERE id = ? AND club_id = ? AND member_id = ?",
                (thread_id, club_id, member_id),
            ).fetchone()
        return Thread(*row) if row else None

    def listing(self, club_id: str, member_id: str, event_id: str | None) -> list[Thread]:
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT id, title, event_id, updated_at, (SELECT COUNT(*) FROM messages WHERE thread_id = threads.id) "
                "FROM threads WHERE club_id = ? AND member_id = ? AND event_id IS ? "
                "ORDER BY updated_at DESC, rowid DESC LIMIT ?",
                (club_id, member_id, event_id, MAX_LISTED),
            ).fetchall()
        return [Thread(*row) for row in rows]

    def delete(self, thread_id: str, club_id: str, member_id: str) -> bool:
        with closing(self._connect()) as db, db:
            found = db.execute(
                "DELETE FROM threads WHERE id = ? AND club_id = ? AND member_id = ?", (thread_id, club_id, member_id)
            ).rowcount
            if found:
                db.execute("DELETE FROM messages WHERE thread_id = ?", (thread_id,))
        return bool(found)

    def move(self, thread_id: str, club_id: str, member_id: str, event_id: str | None) -> bool:
        """File the member's own conversation under an event (or back under General). False if it is not theirs."""
        with closing(self._connect()) as db, db:
            moved = db.execute(
                "UPDATE threads SET event_id = ? WHERE id = ? AND club_id = ? AND member_id = ?",
                (event_id, thread_id, club_id, member_id),
            ).rowcount
        return moved > 0

    def append(self, thread_id: str, turns: list[tuple[str, str, dict[str, Any] | None]], now: datetime) -> None:
        """Add (role, text, reply) turns in order. The caller has already checked the thread is the member's."""
        with closing(self._connect()) as db, db:
            for role, text, reply in turns:
                db.execute(
                    "INSERT INTO messages (id, thread_id, role, text, reply) VALUES (?, ?, ?, ?, ?)",
                    (uuid.uuid4().hex, thread_id, role, text, json.dumps(reply) if reply is not None else None),
                )
            db.execute("UPDATE threads SET updated_at = ? WHERE id = ?", (_stamp(now), thread_id))

    def messages(self, thread_id: str, limit: int | None = None) -> list[Message]:
        """The thread in order; with ``limit``, only the last that many."""
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT id, role, text, reply FROM messages WHERE thread_id = ? ORDER BY seq", (thread_id,)
            ).fetchall()
        found = [Message(i, r, t, json.loads(p) if p else None) for i, r, t, p in rows]
        return found[-limit:] if limit else found
