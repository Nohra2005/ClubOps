"""Weekly repeats of an approved event (a weekly run): same plan, one week later each (F-660).

Plain date arithmetic, no model: the copy keeps the approved event's plan and rules, so every habit step the
planner kept (a taught reminder for each run) lands one week later. A member's own tasks stay with the first run."""

from __future__ import annotations

from datetime import date, timedelta

from clubops.api.store import PlannedEvent
from clubops.contracts.event import EventRecord, EventStatus
from clubops.contracts.planning import TaskState

MAX_REPEATS = 15  # one term of weekly runs


def _state(due: date, today: date) -> TaskState:
    return TaskState.OVERDUE if due < today else TaskState.DUE_TODAY if due == today else TaskState.TODO


def repeat_id(event_id: str, week: int) -> str:
    return f"{event_id[:60]}-w{week}"


def week_later(event: PlannedEvent, week: int, today: date) -> tuple[PlannedEvent, EventRecord]:
    """The approved ``event`` as it runs ``week`` weeks later, approved too, with its directory record."""
    spec, plan = event.spec, event.plan
    assert plan is not None and spec.start and spec.end  # noqa: S101 (the caller checked the approved event)
    shift, new_id = timedelta(weeks=week), repeat_id(spec.event_id, week)
    copy = spec.model_copy(
        update={"event_id": new_id, "revision": 1, "start": spec.start + shift, "end": spec.end + shift}
    )
    tasks = [t.model_copy(update={"due": (due := t.due + shift), "state": _state(due, today)}) for t in plan.tasks]
    later = PlannedEvent(
        spec=copy,
        plan=plan.model_copy(
            update={"event_id": new_id, "spec_revision": 1, "tasks": tasks, "earliest_feasible_date": None}
        ),
        rules=event.rules,
        run_id=None,
        approved_by=event.approved_by,
        approved_at=event.approved_at,
        approved_revision=1,
    )
    record = EventRecord(
        event_id=new_id,
        club_id=spec.club_id,
        title=copy.title or "Event",
        event_type=copy.event_type,
        on=copy.start.date() if copy.start else spec.start.date(),
        status=EventStatus.APPROVED,
        spec_revision=1,
    )
    return later, record
