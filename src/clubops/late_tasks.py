"""Late cabinet tasks (D-282): the home-page list, and one calendar note per late task (F-545).

No model call. A task is late when its due date has passed and nobody marked it done. From ``HOUR`` (Beirut) on,
the morning after a task of an approved plan becomes late, its owner and the president get one calendar note
through the normal calendar queue (same addresses, no double invites, silent reminders, F-527). The note's id
comes from the task and its due date, so it is sent once: never again the next day, and again only if the task
is given a new date and that date passes too.
"""

from __future__ import annotations

import hashlib
import logging
import threading
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from clubops.calendar.items import event_task_title
from clubops.contracts.calendar import CalendarItem, ItemKind, Reminder
from clubops.contracts.common import Role

LOG = logging.getLogger(__name__)
BEIRUT = ZoneInfo("Asia/Beirut")
HOUR = 7  # the morning after: notes go out from 07:00 Beirut, before the cabinet's day starts
CHECK_EVERY_S = 600


def late_rows(
    tasks: Iterable[Mapping[str, Any]], events: Iterable[Mapping[str, Any]], today: date
) -> list[dict[str, Any]]:
    """Every late task, most late first: owner, task, event and days late."""
    titles = {e["event_id"]: e["title"] for e in events}
    rows = [
        {
            "task_id": t["task_id"],
            "event_id": t["event_id"],
            "event": titles.get(t["event_id"], ""),
            "title": t["title"],
            "owner_role": t["owner_role"],
            "due": (due := t.get("missed_deadline") or t["due"]),  # a too-late task's missed deadline (F-617)
            "days_late": (today - date.fromisoformat(due)).days,
            "too_late": bool(t.get("too_late")),
        }
        for t in tasks
        if t["state"] == "overdue"
    ]
    return sorted(rows, key=lambda r: (-r["days_late"], r["event"], r["title"]))


def note_ids(row: Mapping[str, Any]) -> tuple[str, str]:
    """(owner's note, president's note). The due date is part of the id: a new date that passes is a new note."""
    stamp = hashlib.sha256(f"{row['task_id']}|{row['due']}".encode()).hexdigest()[:10]
    base = f"{row['event_id']}/late-{stamp}"
    return base, f"{base}-president"


def late_notes(
    club_id: str, rows: Iterable[Mapping[str, Any]], approved: set[str], sent: set[str], today: date
) -> list[CalendarItem]:
    """The notes not sent yet, for late tasks of approved events only (only an approved plan reaches Google)."""
    notes: list[CalendarItem] = []
    for row in rows:
        if row["event_id"] not in approved:
            continue
        owner = Role(row["owner_role"])
        owner_id, president_id = note_ids(row)
        days = row["days_late"]
        title = event_task_title(  # the same event label as the task's own item (F-425)
            row["event_id"],
            f"Too late: {row['title']}. Ask OSA for an exception."  # F-599
            if row.get("too_late")
            else f"Late {days} day{'s' if days != 1 else ''}: {row['title']}",
            row["event"],
        )
        wanted = [(owner_id, owner)]
        if owner is not Role.PRESIDENT:
            wanted.append((president_id, Role.PRESIDENT))
        notes += [
            CalendarItem(
                item_id=item_id,
                club_id=club_id,
                event_id=row["event_id"],
                kind=ItemKind.TASK,
                title=title if role is owner else f"{title}, owner: {owner.value.replace('_', ' ')}"[:200],
                date=today,
                owner_role=role,
                reminders=[Reminder(on_day_at=time(9))],
            )
            for item_id, role in wanted
            if item_id not in sent
        ]
    return notes


def loop(tick: Callable[[datetime], int], clock: Callable[[], datetime], stop: threading.Event) -> None:
    """The background thread: from ``HOUR`` Beirut, check every ``CHECK_EVERY_S``. Never dies on an error."""
    LOG.info("late tasks: on, notes from %02d:00 Beirut", HOUR)
    while not stop.is_set():
        try:
            now = clock()
            if now.astimezone(BEIRUT).hour >= HOUR:
                tick(now)
        except Exception:
            LOG.exception("late tasks: unexpected error; trying again in %d s", CHECK_EVERY_S)
        stop.wait(CHECK_EVERY_S)
