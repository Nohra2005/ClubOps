"""D-282 / F-545: a late task shows on the home page, and its owner and the president get one calendar note.
Synthetic cabinet and events only; a fake Google stands in for the real one."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from clubops.api.app import ApiConfig, create_app
from clubops.calendar.service import CalendarSettings
from clubops.late_tasks import late_notes, late_rows
from tests import test_api as base
from tests.test_api import HEADERS, NOW, Scripts, plan, sign_in
from tests.test_calendar_service import CALENDARS, KEY, FakeGoogle

data_dir = base.data_dir
scripts = base.scripts


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


def make(data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock) -> TestClient:
    config = ApiConfig(
        data_dir=data_dir,
        session_secret="test-secret",  # noqa: S106 (test only)
        dev_login=True,
        cookie_secure=False,
        calendar=CalendarSettings(CALENDARS, **KEY),
    )
    return TestClient(create_app(config, scripts.factory(), clock=clock, calendar_transport=google.transport()))


def planned(c: TestClient, scripts: Scripts, *, approve: bool) -> str:
    sign_in(c)
    event_id = str(c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"])
    if approve:
        revision = base.revision(c, event_id)
        reply = c.post(
            f"/api/events/{event_id}/approve-plan", json=base.approval(c, event_id, revision), headers=HEADERS
        )
        assert reply.status_code == 200, reply.text
    return event_id


def note_puts(google: FakeGoogle) -> list[dict[str, object]]:
    return [b for b in google.bodies if re.search(r": (Late|Too late:) ", str(b.get("summary", "")))]


def test_a_late_task_gets_one_note_for_owner_and_president_and_shows_on_home(
    data_dir: Path, scripts: Scripts, google: FakeGoogle
) -> None:
    clock = Clock()
    with make(data_dir, scripts, google, clock) as c:
        event_id = planned(c, scripts, approve=True)
        tasks = c.get(f"/api/events/{event_id}").json()["tasks"]
        first = min(tasks, key=lambda t: t["due"])
        assert c.get("/api/tasks/late").json() == []
        assert c.app.state.send_late_notes(clock.now) == 0  # nothing late yet

        clock.now = datetime.combine(date.fromisoformat(first["due"]) + timedelta(days=1), NOW.timetz())
        late = c.get("/api/tasks/late").json()
        row = next(r for r in late if r["task_id"] == first["task_id"])
        assert row["days_late"] == 1 and row["owner_role"] == first["owner_role"] and row["event"]

        made = c.app.state.send_late_notes(clock.now)
        assert made >= 1 and note_puts(google)
        assert c.get("/api/calendar/sync").json()["waiting"] == 0
        before = list(google.writes)
        clock.now += timedelta(days=1)  # the next morning: still late, but no second note
        assert c.app.state.send_late_notes(clock.now) == 0
        assert google.writes == before

        c.patch(f"/api/tasks/{first['task_id']}", json={"state": "done"}, headers=HEADERS)
        assert all(r["task_id"] != first["task_id"] for r in c.get("/api/tasks/late").json())


def test_a_draft_plan_s_late_task_is_listed_but_never_sent(
    data_dir: Path, scripts: Scripts, google: FakeGoogle
) -> None:
    clock = Clock()
    with make(data_dir, scripts, google, clock) as c:
        event_id = planned(c, scripts, approve=False)
        due = min(t["due"] for t in c.get(f"/api/events/{event_id}").json()["tasks"])
        clock.now = datetime.combine(date.fromisoformat(due) + timedelta(days=3), NOW.timetz())
        assert c.get("/api/tasks/late").json()[0]["days_late"] >= 3
        assert c.app.state.send_late_notes(clock.now) == 0 and google.writes == []


def test_late_notes_go_to_owner_and_president_once_per_due_date() -> None:
    row = {
        "task_id": "ev-run-1/book-room",
        "event_id": "ev-run-1",
        "event": "Campus fun run",
        "title": "Book the room",
        "owner_role": "secretary",
        "due": "2026-11-02",
        "state": "overdue",
    }
    rows = late_rows([row], [{"event_id": "ev-run-1", "title": "Campus fun run"}], date(2026, 11, 4))
    notes = late_notes("running-club", rows, {"ev-run-1"}, set(), date(2026, 11, 4))
    assert [n.owner_role for n in notes] == ["secretary", "president"]
    assert notes[0].title == "Campus fun run: Late 2 days: Book the room"
    assert late_notes("running-club", rows, {"ev-run-1"}, {n.item_id for n in notes}, date(2026, 11, 5)) == []
    moved = late_rows([{**row, "due": "2026-11-03"}], [], date(2026, 11, 4))
    assert late_notes("running-club", moved, {"ev-run-1"}, {n.item_id for n in notes}, date(2026, 11, 4))
    assert late_notes("running-club", rows, set(), set(), date(2026, 11, 4)) == []  # not approved: never sent


def test_a_late_approval_task_says_too_late_and_ask_osa() -> None:
    """F-599: a late task that is an OSA approval cannot just be done late; the note says to ask OSA."""
    row = {
        "task_id": "ev-run-1/osa-proposal",
        "event_id": "ev-run-1",
        "title": "OSA event proposal",
        "owner_role": "president",
        "due": "2026-11-02",
        "state": "overdue",
        "too_late": True,
    }
    rows = late_rows([row], [{"event_id": "ev-run-1", "title": "Campus fun run"}], date(2026, 11, 4))
    assert rows[0]["too_late"] is True
    notes = late_notes("running-club", rows, {"ev-run-1"}, set(), date(2026, 11, 4))
    assert notes[0].title == "Campus fun run: Too late: OSA event proposal. Ask OSA for an exception."


def test_a_too_late_task_due_today_counts_and_notes_from_its_missed_deadline() -> None:
    """F-617: a too-late task is shown due today; its note must not be re-sent each day the 'today' moves."""
    row = {
        "task_id": "ev-run-1/osa-proposal",
        "event_id": "ev-run-1",
        "title": "OSA event proposal",
        "owner_role": "president",
        "due": "2026-11-04",
        "missed_deadline": "2026-11-02",
        "state": "overdue",
        "too_late": True,
    }
    rows = late_rows([row], [], date(2026, 11, 4))
    assert rows[0]["days_late"] == 2
    sent = {n.item_id for n in late_notes("running-club", rows, {"ev-run-1"}, set(), date(2026, 11, 4))}
    next_day = late_rows([{**row, "due": "2026-11-05"}], [], date(2026, 11, 5))
    assert late_notes("running-club", next_day, {"ev-run-1"}, sent, date(2026, 11, 5)) == []


def test_an_archived_club_gets_no_late_notes_until_restored(
    data_dir: Path, scripts: Scripts, google: FakeGoogle
) -> None:
    """J-38 (F-447): archiving pauses the late-task notes; restoring brings them back."""
    from clubops.api.admin import ClubRegistry

    clock = Clock()
    with make(data_dir, scripts, google, clock) as c:
        event_id = planned(c, scripts, approve=True)
        club_id = str(c.get("/api/me").json()["club"]["id"])
        first = min(c.get(f"/api/events/{event_id}").json()["tasks"], key=lambda t: t["due"])
        clock.now = datetime.combine(date.fromisoformat(first["due"]) + timedelta(days=1), NOW.timetz())
        registry = ClubRegistry(data_dir)  # the admin's archive, written to the same general.db
        try:
            registry.archive(club_id, "Synthetic pause.", "admin@example.org", clock.now)
            assert c.app.state.send_late_notes(clock.now) == 0 and not note_puts(google)
            registry.restore(club_id)
        finally:
            registry.close()
        assert c.app.state.send_late_notes(clock.now) >= 1 and note_puts(google)
