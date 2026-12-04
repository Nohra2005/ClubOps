from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path

import httpx
import pytest

from clubops.calendar.items import (
    cabinet_elections_item,
    cancel_items,
    event_items,
    event_task_title,
    impact_form_item,
    osa_rule_checks,
)
from clubops.calendar.queue import SyncQueue
from clubops.calendar.sync import CalendarSync, GoogleCalendarGateway, SyncError, google_id, google_reason
from clubops.contracts.calendar import CalendarItem, ItemKind, ItemStatus, Reminder
from clubops.contracts.common import Role
from clubops.contracts.event import EventSpec
from clubops.contracts.planning import Plan, PlanTask, TaskState


@pytest.fixture(autouse=True)
def _reminder_entries_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests prove the reminder-entry mechanism itself; the app keeps it off (D-394)."""
    monkeypatch.setattr("clubops.calendar.sync.REMINDER_ENTRIES", True)


class FakeGateway:
    def __init__(self) -> None:
        self.events: dict[str, dict[str, object]] = {}
        self.fail = False
        self.silent: set[str] = set()  # written with sendUpdates=none

    def put(self, calendar_id: str, event_id: str, body: dict[str, object], *, notify: bool = True) -> None:
        if self.fail:
            raise OSError("offline")
        self.events[f"{calendar_id}/{event_id}"] = body
        if not notify:
            self.silent.add(f"{calendar_id}/{event_id}")

    def delete(self, calendar_id: str, event_id: str, *, notify: bool = True) -> None:
        if self.fail:
            raise OSError("offline")
        self.events.pop(f"{calendar_id}/{event_id}", None)


def task() -> CalendarItem:
    return CalendarItem(
        item_id="ev-example/book-room",
        club_id="math-club",
        event_id="ev-example",
        kind=ItemKind.TASK,
        title="Book a room",
        date=date(2026, 11, 3),
        owner_role=Role.EVENTS,
        reminders=[Reminder(before_days=2), Reminder(on_day_at="08:00")],
    )


def test_approval_upsert_move_done_cancel_and_role_fallback() -> None:
    gateway = FakeGateway()
    sync = CalendarSync(
        gateway,
        {"math-club": "math-calendar@example.test"},
        {"math-club": {Role.PRESIDENT: "president-calendar", Role.EVENTS: "events-calendar"}},
    )
    item = task()
    with pytest.raises(ValueError, match="approved"):
        sync.sync(item, approved=False, role_emails={})
    assert gateway.events == {}
    result = sync.sync(item, approved=True, role_emails={Role.PRESIDENT: "president@example.test"})
    assert result.missing_roles == (Role.EVENTS,)
    assert len(gateway.events) == 3
    primary = "math-calendar@example.test/" + google_id(item.club_id, item.item_id)
    assert "president-calendar/" + google_id(item.club_id, item.item_id, "reminder-0") in gateway.events
    sync.sync(item, approved=True, role_emails={Role.EVENTS: "events@example.test"})
    assert len(gateway.events) == 3
    assert "events-calendar/" + google_id(item.club_id, item.item_id, "reminder-0") in gateway.events
    moved = item.model_copy(update={"date": date(2026, 11, 5)})
    sync.sync(moved, approved=True, role_emails={Role.EVENTS: "events@example.test"})
    assert gateway.events[primary]["start"] == {"date": "2026-11-05"}
    sync.sync(moved.model_copy(update={"status": ItemStatus.DONE}), approved=True, role_emails={})
    assert len(gateway.events) == 1
    sync.sync(moved.model_copy(update={"status": ItemStatus.CANCELLED}), approved=True, role_emails={})
    assert gateway.events == {}


def test_google_failure_is_retriable_and_club_ids_are_isolated() -> None:
    gateway = FakeGateway()
    gateway.fail = True
    sync = CalendarSync(gateway, {"math-club": "calendar"}, {"math-club": {Role.PRESIDENT: "president"}})
    with pytest.raises(SyncError, match="retry later"):
        sync.sync(task(), approved=True, role_emails={})
    assert google_id("math-club", "ev-example/book-room") != google_id("other-club", "ev-example/book-room")


def test_failed_sync_stays_queued_across_restart_then_clears(tmp_path: Path) -> None:
    gateway = FakeGateway()
    gateway.fail = True
    sync = CalendarSync(
        gateway,
        {"math-club": "shared"},
        {"math-club": {Role.PRESIDENT: "president-private"}},
    )
    queue = SyncQueue(tmp_path / "calendar.sqlite")
    with pytest.raises(ValueError, match="approved"):
        queue.enqueue(task(), approved=False)
    queue.enqueue(task(), approved=True)
    queue.enqueue(task().model_copy(update={"date": date(2026, 11, 5)}), approved=True)
    assert queue.pending()[0].date == date(2026, 11, 5)
    assert queue.drain(sync, lambda _: {Role.PRESIDENT: "president@example.test"}) == []
    assert len(SyncQueue(tmp_path / "calendar.sqlite").pending()) == 1
    gateway.fail = False
    result = SyncQueue(tmp_path / "calendar.sqlite").drain(sync, lambda _: {Role.PRESIDENT: "president@example.test"})
    assert len(result) == 1
    assert queue.pending() == []


@pytest.mark.parametrize("lost_write", [1, 2, 3])
def test_committed_write_with_lost_ack_recovers_once_after_restart(tmp_path: Path, lost_write: int) -> None:
    class LostAckGateway(FakeGateway):
        writes = 0

        def put(self, calendar_id: str, event_id: str, body: dict[str, object], *, notify: bool = True) -> None:
            super().put(calendar_id, event_id, body, notify=notify)
            self.writes += 1
            if self.writes == lost_write:
                raise httpx.ReadTimeout("synthetic lost acknowledgement")

    gateway = LostAckGateway()
    calendars = {"math-club": "shared"}
    reminders = {"math-club": {Role.EVENTS: "events-private", Role.PRESIDENT: "president-private"}}
    roles = {Role.EVENTS: "events@example.test"}
    item = task()
    queue = SyncQueue(tmp_path / "calendar.sqlite")
    queue.enqueue(item, approved=True)
    assert queue.drain(CalendarSync(gateway, calendars, reminders), lambda _: roles) == []
    committed = dict(gateway.events)
    assert len(committed) == lost_write

    restarted = SyncQueue(tmp_path / "calendar.sqlite")
    assert restarted.pending() == [item]
    recovered = restarted.drain(CalendarSync(gateway, calendars, reminders), lambda _: roles)
    assert len(recovered) == 1 and recovered[0][1].synced
    assert restarted.pending() == []
    expected = FakeGateway()
    CalendarSync(expected, calendars, reminders).sync(item, approved=True, role_emails=roles)
    assert gateway.events == expected.events
    assert all(gateway.events[key] == body for key, body in committed.items())

    restarted.enqueue(item, approved=True)
    restarted.drain(CalendarSync(gateway, calendars, reminders), lambda _: roles)
    assert gateway.events == expected.events
    assert restarted.pending() == []


def test_all_cabinet_reminders_use_private_role_calendars() -> None:
    gateway = FakeGateway()
    sync = CalendarSync(
        gateway,
        {"math-club": "shared"},
        {"math-club": {Role.PRESIDENT: "president-private", Role.EVENTS: "events-private"}},
    )
    item = task().model_copy(update={"owner_role": "all_cabinet"})
    sync.sync(item, approved=True, role_emails={})
    reminder_id = google_id(item.club_id, item.item_id, "reminder-0")
    assert "president-private/" + reminder_id in gateway.events
    assert "events-private/" + reminder_id in gateway.events
    assert "shared/" + reminder_id not in gateway.events


def test_google_http_put_then_insert_and_delete_missing() -> None:
    seen: list[tuple[str, str]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, str(request.url)))
        if request.method == "PUT" and len(seen) == 1:
            return httpx.Response(404)
        if request.method == "DELETE":
            return httpx.Response(404)
        return httpx.Response(200 if request.method == "PUT" else 201, json={})

    gateway = GoogleCalendarGateway("synthetic-token", transport=httpx.MockTransport(handle))
    gateway.put("club@example.test", "abc123", {"summary": "Synthetic task"})
    gateway.delete("club@example.test", "abc123")
    assert [method for method, _ in seen] == ["PUT", "POST", "DELETE"]
    assert "club%40example.test" in seen[0][1]


def test_club_wide_and_after_event_reminders_are_multi_club() -> None:
    assert len(osa_rule_checks("math-club", 2026, rules_received=False)) == 4
    assert osa_rule_checks("math-club", 2026, rules_received=True) == []
    assert cabinet_elections_item("math-club", 2027).date == date(2027, 4, 1)
    impact = impact_form_item("math-club", "ev-example", datetime.fromisoformat("2026-11-03T12:00:00+02:00"))
    assert impact.date == date(2026, 11, 5)
    assert impact.reminders[0].on_day_at is not None
    assert impact.reminders[1].after_days == 3


def test_approved_plan_becomes_role_tasks_and_stale_plan_is_rejected() -> None:
    spec = EventSpec(
        event_id="ev-example",
        club_id="math-club",
        revision=2,
        title="Puzzle night",
        start=datetime.fromisoformat("2026-11-03T18:00:00+02:00"),
        end=datetime.fromisoformat("2026-11-03T20:00:00+02:00"),
    )
    plan = Plan(
        event_id="ev-example",
        spec_revision=2,
        feasible=True,
        tasks=[
            PlanTask(
                task_id="book-room",
                title="Book a room",
                due=date(2026, 10, 30),
                owner_role=Role.EVENTS,
                state=TaskState.TODO,
            )
        ],
    )
    with pytest.raises(ValueError, match="approved"):
        event_items(spec, plan, approved=False, today=date(2026, 10, 1))
    items = event_items(spec, plan, approved=True, today=date(2026, 10, 1))
    assert [(i.kind, i.owner_role) for i in items] == [(ItemKind.EVENT, "all_cabinet"), (ItemKind.TASK, Role.EVENTS)]
    cabinet_task = plan.tasks[0].model_copy(update={"calendar_all_cabinet": True})
    cabinet_plan = plan.model_copy(update={"tasks": [cabinet_task]})
    assert event_items(spec, cabinet_plan, approved=True, today=date(2026, 10, 1))[1].owner_role == "all_cabinet"
    assert all(i.status is ItemStatus.CANCELLED for i in cancel_items(items))
    with pytest.raises(ValueError, match="stale"):
        event_items(spec.model_copy(update={"revision": 3}), plan, approved=True, today=date(2026, 10, 1))


def test_a_task_whose_date_passed_goes_to_the_calendar_today() -> None:
    """F-617: an approval task already late at approval landed in Google Calendar on its past date (A04, A05)."""
    start = datetime.fromisoformat("2026-11-03T18:00:00+02:00")
    spec = EventSpec(
        event_id="ev-soon", club_id="math-club", revision=1, title="Training", start=start, end=start.replace(hour=20)
    )
    tasks = [
        PlanTask(
            task_id="osa-proposal",
            title="OSA event proposal",
            due=date(2026, 10, 20),
            requirement_id="osa-proposal",
            state=TaskState.OVERDUE,
        ),
        PlanTask(
            task_id="announcement", title="Post the event announcement", due=date(2026, 10, 27), state=TaskState.OVERDUE
        ),
        PlanTask(task_id="day-before-reminder", title="Send the reminder", due=date(2026, 11, 2), state=TaskState.TODO),
    ]
    plan = Plan(event_id="ev-soon", spec_revision=1, feasible=False, tasks=tasks)
    proposal, announce, reminder = event_items(spec, plan, approved=True, today=date(2026, 10, 30))[1:]
    assert (proposal.date, proposal.title) == (
        date(2026, 10, 30),
        "Training: Too late: OSA event proposal (was due 2026-10-20). Ask OSA for an exception.",
    )
    assert (announce.date, announce.title) == (date(2026, 10, 30), "Training: Post the event announcement")
    assert reminder.date == date(2026, 11, 2)


def _google_error(status: int, body: object) -> httpx.HTTPStatusError:
    request = httpx.Request("PUT", "https://www.googleapis.com/calendar/v3/calendars/x/events/y")
    return httpx.HTTPStatusError("failed", request=request, response=httpx.Response(status, json=body, request=request))


@pytest.mark.parametrize(
    ("status", "reason", "says"),
    [
        (403, "rateLimitExceeded", "retry later"),
        (403, "forbidden", "cannot write to the club calendar"),
        (404, "notFound", "cannot write to the club calendar"),
        (401, "authError", "connect Google Calendar again"),
        (400, "invalid", "refused this item"),
        (503, "backendError", "retry later"),
    ],
)
def test_google_status_and_reason_are_kept_without_its_free_text(status: int, reason: str, says: str) -> None:
    """F-526: every Google error became "retry later" and the real reason was thrown away."""
    body = {"error": {"code": status, "message": "Invalid attendee tp01@example.test", "errors": [{"reason": reason}]}}
    text = google_reason(_google_error(status, body))
    assert text.startswith(f"Google answered {status} ({reason})") and says in text
    assert "example.test" not in text  # Google's free text can quote an address; only the code is kept


def test_an_odd_google_reason_or_body_is_dropped_but_the_status_is_kept() -> None:
    assert google_reason(_google_error(400, {"error": {"errors": [{"reason": "<script>"}]}})).startswith(
        "Google answered 400:"
    )
    assert google_reason(_google_error(502, ["not", "a", "dict"])) == "Google answered 502; retry later"


def test_one_bad_item_does_not_stop_the_queue_and_keeps_its_own_reason(tmp_path: Path) -> None:
    """F-526: a ValueError on one item stopped the club's whole queue with a generic message."""
    gateway = FakeGateway()
    sync = CalendarSync(gateway, {"math-club": "shared"})
    queue = SyncQueue(tmp_path / "calendar.sqlite")
    bad = task().model_copy(update={"item_id": "ev-example/a-member-task", "owner_role": Role.MEMBER})
    queue.enqueue(bad, approved=True)
    queue.enqueue(task(), approved=True)
    synced = queue.drain(sync, lambda _: {Role.PRESIDENT: "president@example.com", Role.EVENTS: "events@example.com"})
    assert [item.item_id for item, _ in synced] == ["ev-example/book-room"]
    assert [item.item_id for item in queue.pending()] == ["ev-example/a-member-task"]
    with sqlite3.connect(queue.path) as db:
        assert db.execute("SELECT last_error FROM pending_calendar").fetchall() == [
            ("calendar tasks go to cabinet roles only",)
        ]


def test_readers_of_the_shared_calendar_are_not_invited_and_reminders_send_no_mail(tmp_path: Path) -> None:
    """F-527: each holder got the item twice (shared calendar + invite) and an e-mail for every reminder event."""
    gateway = FakeGateway()
    roles = {Role.PRESIDENT: "President@example.com", Role.EVENTS: "events@example.com"}
    sync = CalendarSync(
        gateway,
        {"math-club": "shared"},
        readers=frozenset({"president@example.com"}),
        cabinet_emails=frozenset({"events-second@example.com"}),
    )
    item = task().model_copy(update={"owner_role": "all_cabinet"})
    sync.sync(item, approved=True, role_emails=roles)
    for body in gateway.events.values():
        # Both Events role holders see the item, and the president reads the shared calendar already.
        assert body["attendees"] == [{"email": "events-second@example.com"}, {"email": "events@example.com"}]
    reminders = {k for k in gateway.events if not k.endswith(google_id("math-club", item.item_id))}
    assert reminders and gateway.silent == reminders  # only the item itself e-mails its guests

    queue = SyncQueue(tmp_path / "calendar.db")
    assert queue.enqueue(task(), approved=True)
    queue.drain(sync, lambda _: roles)
    assert not queue.enqueue(task(), approved=True)  # unchanged and already in Google: no second write or e-mail
    assert queue.pending() == []
    assert queue.enqueue(task().model_copy(update={"title": "Book a bigger room"}), approved=True)


def test_google_writes_ask_for_mail_only_when_told() -> None:
    seen: list[str | None] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.params.get("sendUpdates"))
        return httpx.Response(200, json={})

    gateway = GoogleCalendarGateway("synthetic-token", transport=httpx.MockTransport(handle))
    gateway.put("shared", "abc123", {"summary": "Synthetic task"})
    gateway.put("shared", "abc124", {"summary": "Reminder"}, notify=False)
    gateway.delete("shared", "abc124", notify=False)
    assert seen == ["all", "none", "none"]


@pytest.mark.parametrize(
    ("status", "reason", "recover", "attempts"),
    [
        (403, "rateLimitExceeded", True, 2),
        (403, "userRateLimitExceeded", True, 2),
        (429, "rateLimitExceeded", False, 4),
        (403, "forbidden", False, 1),
    ],
)
def test_google_calendar_retries_only_rate_limits(
    monkeypatch: pytest.MonkeyPatch, status: int, reason: str, recover: bool, attempts: int
) -> None:
    requests: list[httpx.Request] = []
    delays: list[float] = []
    monkeypatch.setattr("clubops.calendar.sync.sleep", delays.append)
    monkeypatch.setattr("clubops.calendar.sync.random", lambda: 0.5)

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.method == "PUT":
            return httpx.Response(404)
        if recover and len(requests) == 3:
            return httpx.Response(200, json={})
        return httpx.Response(status, json={"error": {"errors": [{"reason": reason}]}})

    gateway = GoogleCalendarGateway("synthetic-token", transport=httpx.MockTransport(handle))
    if recover:
        gateway.put("shared", "abc123", {"summary": "Synthetic task"})
    else:
        with pytest.raises(httpx.HTTPStatusError) as error:
            gateway.put("shared", "abc123", {"summary": "Synthetic task"})
        assert error.value.response.status_code == status

    assert [request.method for request in requests] == ["PUT"] + ["POST"] * attempts
    assert len({request.content for request in requests[1:]}) == 1
    assert delays == [1.5, 2.5, 4.5][: attempts - 1]


def test_calendar_titles_tell_simultaneous_events_apart() -> None:
    """F-427: two events running at once had identical task titles, the impact report included."""
    start = datetime.fromisoformat("2026-11-03T18:00:00+02:00")
    task = PlanTask(task_id="book-room", title="Book the room", due=date(2026, 11, 1), state=TaskState.TODO)
    titles = []
    for event_id in ("ev-aaaaaa111111", "ev-bbbbbb222222"):
        spec = EventSpec(
            event_id=event_id,
            club_id="math-club",
            revision=1,
            title="Study night",
            start=start,
            end=start.replace(hour=20),
        )
        plan = Plan(event_id=event_id, spec_revision=1, feasible=True, tasks=[task])
        event, item = event_items(spec, plan, approved=True, today=date(2026, 10, 1))
        assert event.title == "Study night"  # the event's own entry keeps its name
        report = impact_form_item("math-club", event_id, spec.end, event_title=spec.title)
        titles += [item.title, report.title]
    assert titles == ["Study night: Book the room", "Study night: Fill the OSA impact report"] * 2
    assert not any("[" in t for t in titles)  # F-700: no event code in any title
    long = event_task_title("ev-aaaaaa111111", "x" * 200, "y" * 100)
    assert len(long) == 200 and long.startswith("y" * 45 + ": ")
    assert event_task_title("ev-run-1", "Book") == "Book"


def test_no_reminder_entries_are_written_and_an_old_one_is_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    """F-714: "Reminder: ..." entries crowded the calendars. The item stays; reminders are not written any more."""
    gateway = FakeGateway()
    roles = {Role.PRESIDENT: "president@example.com", Role.EVENTS: "events@example.com"}
    sync = CalendarSync(gateway, {"math-club": "shared"})
    item = task()
    assert item.reminders  # the item still carries its default reminders
    monkeypatch.setattr("clubops.calendar.sync.REMINDER_ENTRIES", True)
    sync.sync(item, approved=True, role_emails=roles)
    assert len(gateway.events) > 1  # before: the item plus its reminder entries
    monkeypatch.setattr("clubops.calendar.sync.REMINDER_ENTRIES", False)
    sync.sync(item, approved=True, role_emails=roles)
    assert gateway.events and all(k.endswith(google_id("math-club", item.item_id)) for k in gateway.events)
