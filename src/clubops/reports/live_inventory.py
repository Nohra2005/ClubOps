"""Read-only operational aggregates. Never expose identities or event text.

The reporting adapter reads existing SQLite metadata, not backend implementation.
Schema drift, missing stores and corrupt records make inventory unavailable.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from pydantic import TypeAdapter

from clubops.contracts.common import ClubId
from clubops.contracts.event import EventStatus
from clubops.reports.runs import BEIRUT

MAX_CLUBS = 100
MAX_QUERY_TICKS = 1000


def _connect(path: Path) -> sqlite3.Connection:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Inventory store unavailable")
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.25)
    connection.execute("PRAGMA query_only = ON")
    ticks = 0

    def bounded() -> int:
        nonlocal ticks
        ticks += 1
        return int(ticks > MAX_QUERY_TICKS)

    connection.set_progress_handler(bounded, 1000)
    return connection


def inventory_metrics(data_dir: Path, now: datetime) -> str:
    """Current clubs have a registered cabinet member; event counts span their stores.

    Event lifecycle is not a measure of real-world success. Approved events whose
    date passed are due a debrief, matching the EventStatus contract.
    """
    try:
        if data_dir.is_symlink() or (data_dir / "clubs").is_symlink():
            raise ValueError("Unsafe inventory root")
        with closing(_connect(data_dir / "general.db")) as connection:
            clubs = connection.execute("SELECT DISTINCT club_id FROM members LIMIT ?", (MAX_CLUBS + 1,)).fetchall()
            members = connection.execute("SELECT COUNT(*) FROM members").fetchone()[0]
        if len(clubs) > MAX_CLUBS:
            raise ValueError("Inventory limit exceeded")
        counts: Counter[str] = Counter()
        planning: Counter[str] = Counter()
        upcoming = active_clubs = 0
        today = now.astimezone(BEIRUT).date()
        week = today + timedelta(days=7)
        for (club,) in clubs:
            TypeAdapter(ClubId).validate_python(club)
            with closing(_connect(data_dir / "clubs" / f"{club}.db")) as connection:
                # Only fixed status/date metadata leaves SQLite. Bodies and titles do not.
                rows = connection.execute(
                    "SELECT CASE WHEN json_extract(body, '$.status') = 'approved' AND on_date < ? "
                    "THEN 'done' ELSE json_extract(body, '$.status') END, COUNT(*) "
                    "FROM events WHERE club_id = ? GROUP BY 1",
                    (today.isoformat(), club),
                ).fetchall()
                upcoming += connection.execute(
                    "SELECT COUNT(*) FROM events WHERE club_id = ? AND on_date >= ? AND on_date <= ? "
                    "AND json_extract(body, '$.status') IN ('draft', 'planned', 'approved')",
                    (club, today.isoformat(), week.isoformat()),
                ).fetchone()[0]
                plan_rows = connection.execute(
                    "SELECT COALESCE(json_extract(r.body, '$.run.status'), 'unrecorded'), COUNT(*) "
                    "FROM events e LEFT JOIN api_events a ON a.event_id = e.id "
                    "LEFT JOIN agent_runs r ON r.run_id = a.run_id WHERE e.club_id = ? GROUP BY 1",
                    (club,),
                ).fetchall()
                for outcome, count in plan_rows:
                    if outcome not in {"running", "waiting_for_user", "done", "at_limit", "failed", "unrecorded"}:
                        raise ValueError("Unknown planning outcome")
                    planning[outcome] += count
            club_counts = {EventStatus(status).value: count for status, count in rows}
            counts.update(club_counts)
            active_clubs += int(any(club_counts.get(status, 0) for status in ("draft", "planned", "approved")))
        lines = [
            "clubops_inventory_read_ok 1",
            f"clubops_registered_clubs {len(clubs)}",
            f"clubops_registered_members {members}",
            f"clubops_clubs_with_open_events {active_clubs}",
            f"clubops_events_total {sum(counts.values())}",
            f"clubops_events_next_7_days {upcoming}",
        ]
        lines.extend(f'clubops_events{{status="{status.value}"}} {counts[status.value]}' for status in EventStatus)
        lines.extend(
            f'clubops_event_planning{{outcome="{outcome}"}} {planning[outcome]}'
            for outcome in ("running", "waiting_for_user", "done", "at_limit", "failed", "unrecorded")
        )
        return "\n".join(lines) + "\n"
    except (OSError, ValueError, sqlite3.Error, TypeError):
        return "clubops_inventory_read_ok 0\n"
