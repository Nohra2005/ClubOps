"""Handover overview: what is still in flight per cabinet role, and which roles have thin knowledge.

Read-only and deterministic: no model call and no new write. It only regroups rows the Events page and the knowledge
base already hold, so the outgoing and the incoming officer see the same open work and the same gaps.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from typing import Any

from clubops.contracts.common import Role
from clubops.contracts.knowhow import KnowHowItem
from clubops.knowhow.gaps import LEADERSHIP, relevant_to

OPEN_STATES = frozenset({"todo", "due_today", "overdue"})
EXPIRING_DAYS = 30
NEEDS_INTERVIEW_BELOW = 3  # fewer role-specific approved facts than this: the president should interview the officer


def _role_specific(item: KnowHowItem, role: Role) -> bool:
    """Counts toward a role's own knowledge. Rules and club identity apply to everyone, so they never count."""
    if item.stated_by_role is role or role.value in item.tags:
        return True
    if role in LEADERSHIP or item.kind.value in {"identity", "rule"}:
        return False
    return relevant_to(item, role)


def overview(
    roles: Sequence[tuple[Role, str]],
    events: Iterable[Mapping[str, Any]],
    tasks: Iterable[Mapping[str, Any]],
    items: Iterable[KnowHowItem],
    today: date,
) -> dict[str, Any]:
    """One row per cabinet role held in the club. ``roles`` is (role, display name); ``tasks`` are event_rows' rows."""
    live = {e["event_id"]: e for e in events if e["status"] != "cancelled" and e["status"] != "closed"}
    open_tasks = [t for t in tasks if t["state"] in OPEN_STATES and t["event_id"] in live]
    current = [i for i in items if i.is_current(today)]
    rows = []
    for role, name in roles:
        mine = [t for t in open_tasks if t["owner_role"] == role.value]
        approvals = [_task(t, live) for t in mine if t.get("requirement_id")]
        work = [_task(t, live) for t in mine if not t.get("requirement_id")]
        event_ids = sorted({t["event_id"] for t in mine}, key=lambda i: (live[i]["start"] or "9999", i))
        known = [i for i in current if _role_specific(i, role)]
        expiring = sorted(
            (
                {"item_id": i.item_id, "title": i.title, "valid_to": i.valid_to.isoformat(), "days_left": days}
                for i in known
                if i.valid_to is not None and 0 <= (days := (i.valid_to - today).days) <= EXPIRING_DAYS
            ),
            key=lambda x: (x["days_left"], x["item_id"]),
        )
        rows.append(
            {
                "role": role.value,
                "name": name,
                "events": [{k: live[i][k] for k in ("event_id", "title", "start", "status")} for i in event_ids],
                "tasks": work,
                "approvals": approvals,
                "knowledge": {"count": len(known), "expiring": expiring},
                "needs_interview": len(known) < NEEDS_INTERVIEW_BELOW or bool(expiring),
            }
        )
    return {"as_of": today.isoformat(), "roles": rows}


def _task(t: Mapping[str, Any], live: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    return {
        "task_id": t["task_id"],
        "event_id": t["event_id"],
        "event": live[t["event_id"]]["title"],
        "title": t["title"],
        "due": t.get("missed_deadline") or t["due"],
        "state": t["state"],
    }
