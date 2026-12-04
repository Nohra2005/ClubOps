"""D-400: old ClubOps reminder entries and orphans leave the club calendar; a person's own entries never do."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import httpx

from clubops.calendar.service import CalendarService, CalendarSettings
from clubops.calendar.sync import google_id
from clubops.contracts.calendar import CalendarItem, ItemKind

KEY = {"client_id": "id", "client_secret": "secret", "refresh_token": "refresh"}


class Google:
    def __init__(self, events: list[dict[str, object]]) -> None:
        self.events = events
        self.deleted: list[str] = []
        self.queries: list[str] = []

    def transport(self) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            if request.url.host == "oauth2.googleapis.com":
                return httpx.Response(200, json={"access_token": "t"})
            if request.method == "DELETE":
                self.deleted.append(request.url.path.rsplit("/", 1)[-1])
                return httpx.Response(204)
            self.queries.append(request.url.query.decode())
            token = request.url.params.get("pageToken")
            if token is None:
                return httpx.Response(200, json={"items": self.events[:2], "nextPageToken": "p2"})
            return httpx.Response(200, json={"items": self.events[2:]})

        return httpx.MockTransport(handle)


def tagged(event_id: str, summary: str, club: str = "running-club") -> dict[str, object]:
    return {"id": event_id, "summary": summary, "extendedProperties": {"private": {"clubops_club_id": club}}}


def test_stale_reminders_and_orphans_go_and_nothing_else(tmp_path: Path) -> None:
    keep = google_id("running-club", "ev-e1/task-1")
    google = Google(
        [
            tagged(keep, "Run: book the track"),
            tagged("old-reminder", "Reminder: Run: book the track"),
            tagged("orphan", "Run: an event nobody has any more"),
            {"id": "mine", "summary": "Dentist"},  # a person's own entry: no ClubOps tag
            tagged("other-club", "Reminder: x", club="other-club"),
        ]
    )
    service = CalendarService(tmp_path, CalendarSettings({"running-club": "cal"}, **KEY), transport=google.transport())
    service.queue.enqueue(
        CalendarItem(
            item_id="ev-e1/task-1",
            club_id="running-club",
            event_id="ev-e1",
            kind=ItemKind.TASK,
            title="Book the track",
            date=date(2026, 12, 20),
            owner_role="president",
        ),
        approved=True,
    )
    assert service.remove_stale_entries("running-club") == {"reminders": 1, "orphans": 1, "kept": 1}
    assert sorted(google.deleted) == ["old-reminder", "orphan"]
    assert all("privateExtendedProperty=clubops_club_id%3Drunning-club" in q for q in google.queries)
    assert json.dumps(google.deleted).find("mine") == -1


def test_a_club_without_a_calendar_is_left_alone(tmp_path: Path) -> None:
    service = CalendarService(tmp_path, CalendarSettings({}, **KEY))
    assert service.remove_stale_entries("running-club") == {"reminders": 0, "orphans": 0, "kept": 0}
