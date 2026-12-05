"""T-46: an approved plan reaches the club's shared Google calendar through Joey's queue; nothing else does.
A fake Google (an httpx mock) stands in for the real one. Synthetic people and events only."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from clubops.api.app import ApiConfig, create_app
from clubops.calendar.service import CalendarSettings, cabinet_addresses, settings_from_env
from clubops.calendar.sync import google_id
from clubops.contracts.common import Role
from tests import test_api as base
from tests.test_api import HEADERS, NOW, Scripts, plan, sign_in

data_dir = base.data_dir  # the fixtures of the API tests: a rulebook and a small cabinet
scripts = base.scripts
CALENDARS = {"running-club": "calendar-running-club"}
KEY = {"client_id": "id-1", "client_secret": "secret-1", "refresh_token": "refresh-1"}


class FakeGoogle:
    """Records writes; ``down`` makes the calendar API fail; ``revoked`` makes the key fail."""

    def __init__(self) -> None:
        self.down = False
        self.revoked = False
        self.refuse: dict[str, object] | None = None  # a Google error body sent with 403
        self.writes: list[tuple[str, str]] = []
        self.bodies: list[dict[str, object]] = []
        self.readers: list[str] = []  # who the calendar's sharing rules list (F-527)

    def transport(self) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            if request.url.host == "oauth2.googleapis.com":
                if self.revoked:
                    return httpx.Response(400, json={"error": "invalid_grant"})
                return httpx.Response(200, json={"access_token": "short-lived"})
            if self.down:
                return httpx.Response(503, json={})
            if self.refuse is not None:
                return httpx.Response(403, json=self.refuse)
            if request.method == "GET" and request.url.path.endswith("/acl"):
                rules = [{"role": "reader", "scope": {"type": "user", "value": a}} for a in self.readers]
                return httpx.Response(200, json={"items": rules})
            self.writes.append((request.method, request.url.path))
            if request.method == "PUT":
                self.bodies.append(json.loads(request.content))
            return httpx.Response(200, json={})

        return httpx.MockTransport(handle)

    def event_ids(self) -> set[str]:
        return {path.rsplit("/", 1)[-1] for method, path in self.writes if method == "PUT"}


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


def make(data_dir: Path, scripts: Scripts, google: FakeGoogle, settings: CalendarSettings) -> TestClient:
    config = ApiConfig(
        data_dir=data_dir,
        session_secret="test-secret",  # noqa: S106 (test only)
        dev_login=True,
        cookie_secure=False,
        calendar=settings,
    )
    return TestClient(create_app(config, scripts.factory(), clock=lambda: NOW, calendar_transport=google.transport()))


@pytest.fixture
def client(data_dir: Path, scripts: Scripts, google: FakeGoogle) -> Iterator[TestClient]:
    with make(data_dir, scripts, google, CalendarSettings(CALENDARS, **KEY)) as c:
        yield c


def approve(c: TestClient, scripts: Scripts) -> str:
    sign_in(c)
    event_id = str(c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"])
    revision = base.revision(c, event_id)
    reply = c.post(f"/api/events/{event_id}/approve-plan", json=base.approval(c, event_id, revision), headers=HEADERS)
    assert reply.status_code == 200, reply.text
    return event_id


def test_an_approved_plan_reaches_the_club_calendar(client: TestClient, scripts: Scripts, google: FakeGoogle) -> None:
    approve(client, scripts)
    assert len(google.event_ids()) >= 2  # the event and the impact-form task, plus reminders
    assert client.get("/api/calendar/sync").json() == {"connected": True, "waiting": 0, "problem": None}


def test_lost_insert_ack_survives_restart_and_status_confirms_recovery(data_dir: Path, scripts: Scripts) -> None:
    class LostAckGoogle(FakeGoogle):
        def __init__(self) -> None:
            super().__init__()
            self.events: dict[str, dict[str, object]] = {}
            self.inserts: list[str] = []
            self.lost_ack = False

        def transport(self) -> httpx.MockTransport:
            def handle(request: httpx.Request) -> httpx.Response:
                path = request.url.path
                if request.url.host == "oauth2.googleapis.com":
                    return httpx.Response(200, json={"access_token": "synthetic-token"})
                if path.endswith("/acl"):
                    return httpx.Response(200, json={"items": []})
                if request.method == "POST":
                    body = json.loads(request.content)
                    key = f"{path}/{body['id']}"
                    if key in self.events:
                        return httpx.Response(409)
                    self.events[key] = body
                    self.inserts.append(key)
                    if not self.lost_ack:
                        self.lost_ack = True
                        raise httpx.ReadTimeout("synthetic lost insert acknowledgement", request=request)
                    return httpx.Response(201, json=body)
                if request.method == "PUT":
                    if path not in self.events:
                        return httpx.Response(404)
                    self.events[path] = {"id": self.events[path]["id"], **json.loads(request.content)}
                    return httpx.Response(200, json=self.events[path])
                if request.method == "DELETE":
                    self.events.pop(path, None)
                    return httpx.Response(204)
                raise AssertionError(f"Unexpected provider request {request.method} {path}")

            return httpx.MockTransport(handle)

    google = LostAckGoogle()
    settings = CalendarSettings(CALENDARS, **KEY)
    with make(data_dir, scripts, google, settings) as client:
        event_id = approve(client, scripts)
        status = client.get("/api/calendar/sync").json()
        assert status["waiting"] >= 1 and status["problem"]
        assert google.lost_ack and google.events
        committed = dict(google.events)

    with make(data_dir, scripts, google, settings) as restarted:
        sign_in(restarted)
        assert restarted.get("/api/calendar/sync").json()["waiting"] >= 1
        recovered = restarted.post("/api/calendar/sync", headers=HEADERS)
        assert recovered.status_code == 200
        assert recovered.json() == {"connected": True, "waiting": 0, "problem": None}
        assert restarted.get(f"/api/events/{event_id}").status_code == 200
        assert all(google.events[key] == body for key, body in committed.items())
        assert len(google.inserts) == len(set(google.inserts)) == len(google.events)
        final = dict(google.events)
        assert restarted.post("/api/calendar/sync", headers=HEADERS).json() == recovered.json()
        assert google.events == final


def test_an_unapproved_or_stale_plan_never_reaches_google(
    client: TestClient, scripts: Scripts, google: FakeGoogle
) -> None:
    sign_in(client)
    event_id = str(client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"])
    stale = client.post(
        f"/api/events/{event_id}/approve-plan", json=base.approval(client, event_id, 99), headers=HEADERS
    )
    assert stale.status_code == 409
    assert client.post("/api/calendar/sync", headers=HEADERS).json()["waiting"] == 0
    assert google.writes == []  # a plan that was only drafted, or whose revision is old, is never sent


def test_a_google_outage_keeps_the_items_and_a_retry_sends_each_once(
    client: TestClient, scripts: Scripts, google: FakeGoogle
) -> None:
    google.down = True
    approve(client, scripts)
    waiting = client.get("/api/calendar/sync").json()
    assert waiting["waiting"] >= 2 and "retry later" in waiting["problem"] and google.writes == []
    assert "calendar-running-club" not in str(waiting)  # the private calendar id never reaches the browser
    google.down = False
    retried = client.post("/api/calendar/sync", headers=HEADERS).json()
    assert retried == {"connected": True, "waiting": 0, "problem": None}
    first = list(google.writes)
    assert client.post("/api/calendar/sync", headers=HEADERS).json()["waiting"] == 0
    assert google.writes == first  # nothing is sent twice; the stable ids keep one copy in Google
    assert len(google.event_ids()) == len({p for _, p in first if _ == "PUT"})


def test_google_s_own_reason_reaches_the_calendar_status_and_retry_clears_it(
    client: TestClient, scripts: Scripts, google: FakeGoogle
) -> None:
    """F-526: a permanent Google refusal showed only "retry later"; the status now says what Google answered."""
    google.refuse = {"error": {"code": 403, "message": "te02@mail.aub.edu", "errors": [{"reason": "forbidden"}]}}
    approve(client, scripts)
    status = client.get("/api/calendar/sync").json()
    assert status["waiting"] >= 2 and status["problem"].startswith("Google answered 403 (forbidden)")
    assert "mail.aub.edu" not in str(status)  # Google's free text never reaches the browser
    google.refuse = None
    assert client.post("/api/calendar/sync", headers=HEADERS).json() == {
        "connected": True,
        "waiting": 0,
        "problem": None,
    }


def test_a_revoked_key_is_reported_and_the_work_stays_queued(
    client: TestClient, scripts: Scripts, google: FakeGoogle
) -> None:
    google.revoked = True
    approve(client, scripts)
    status = client.get("/api/calendar/sync").json()
    assert status["waiting"] >= 2 and "expired or was revoked" in status["problem"]
    google.revoked = False
    assert client.post("/api/calendar/sync", headers=HEADERS).json() == {
        "connected": True,
        "waiting": 0,
        "problem": None,
    }


def test_without_a_key_approval_still_works_and_the_status_says_not_connected(
    data_dir: Path, scripts: Scripts, google: FakeGoogle
) -> None:
    with make(data_dir, scripts, google, CalendarSettings(CALENDARS)) as c:
        approve(c, scripts)
        status = c.get("/api/calendar/sync").json()
        assert status["connected"] is False and status["waiting"] >= 2 and "not set" in status["problem"]
        assert google.writes == []


def test_a_club_without_a_calendar_queues_nothing(data_dir: Path, scripts: Scripts, google: FakeGoogle) -> None:
    with make(data_dir, scripts, google, CalendarSettings({"asme": "calendar-asme"}, **KEY)) as c:
        approve(c, scripts)
        assert c.get("/api/calendar/sync").json() == {"connected": False, "waiting": 0, "problem": None}
        assert google.writes == []


def test_the_sync_routes_need_a_signed_in_cabinet_member(data_dir: Path, scripts: Scripts, google: FakeGoogle) -> None:
    with make(data_dir, scripts, google, CalendarSettings(CALENDARS, **KEY)) as c:
        assert c.get("/api/calendar/sync").status_code == 401
        assert c.post("/api/calendar/sync", headers=HEADERS).status_code == 401
        sign_in(c, "ta03@aub.edu.lb")  # an adviser is not a cabinet member
        assert c.get("/api/calendar/sync").status_code == 403
        assert c.post("/api/calendar/sync", headers=HEADERS).status_code == 403


def test_a_second_club_does_not_see_the_first_clubs_queue(data_dir: Path, scripts: Scripts, google: FakeGoogle) -> None:
    with make(data_dir, scripts, google, CalendarSettings(CALENDARS, **KEY)) as c:
        google.down = True
        approve(c, scripts)
        assert c.get("/api/calendar/sync").json()["waiting"] >= 2
        c.post("/api/auth/logout", headers=HEADERS)
        sign_in(c, "op04@mail.aub.edu")
        assert c.get("/api/calendar/sync").json() == {"connected": False, "waiting": 0, "problem": None}


def test_attendees_come_only_from_the_private_cabinet_directory(data_dir: Path) -> None:
    found = cabinet_addresses(data_dir, "running-club")
    assert found == {Role.PRESIDENT: "tp01@mail.aub.edu", Role.EVENTS: "te02@mail.aub.edu"}  # no adviser
    assert cabinet_addresses(data_dir, "no-such-club") == {}


def test_settings_are_read_from_private_env_values() -> None:
    values = {
        "CLUBOPS_GOOGLE_CALENDAR_IDS_JSON": '{"running-club": "id-x"}',
        "CLUBOPS_CALENDAR_CLIENT_ID": "a",
        "CLUBOPS_CALENDAR_CLIENT_SECRET": "b",
    }
    settings = settings_from_env(values)
    assert settings.calendar_ids == {"running-club": "id-x"} and not settings.has_key  # the refresh token is missing
    assert settings_from_env({**values, "CLUBOPS_CALENDAR_REFRESH_TOKEN": "c"}).has_key


def test_cancelling_an_approved_event_removes_it_from_google_and_stops_its_tasks(
    client: TestClient, scripts: Scripts, google: FakeGoogle
) -> None:
    """F-341: an approved event could never be called off, so test events stayed on the real calendar."""
    event_id = approve(client, scripts)
    assert client.delete(f"/api/events/{event_id}", headers=HEADERS).status_code == 409  # cancel first
    cancelled = client.post(f"/api/events/{event_id}/cancel", headers=HEADERS)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert any(method == "DELETE" for method, _ in google.writes)
    assert client.get("/api/calendar/sync").json()["waiting"] == 0
    stale = client.post(
        f"/api/events/{event_id}/approve-plan", json=base.approval(client, event_id, 1), headers=HEADERS
    )
    assert stale.status_code == 409
    assert client.delete(f"/api/events/{event_id}", headers=HEADERS).status_code == 204
    assert client.get("/api/events").json() == []
    assert client.get(f"/api/events/{event_id}").status_code == 404


def test_a_planned_event_that_was_never_approved_can_be_deleted_and_never_reaches_google(
    client: TestClient, scripts: Scripts, google: FakeGoogle
) -> None:
    sign_in(client)
    event_id = str(client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"])
    assert client.delete(f"/api/events/{event_id}", headers=HEADERS).status_code == 204
    assert client.get("/api/events").json() == [] and google.writes == []
    assert client.delete(f"/api/events/{event_id}", headers=HEADERS).status_code == 404


def test_a_cabinet_member_who_reads_the_club_calendar_is_not_invited_too(
    client: TestClient, scripts: Scripts, google: FakeGoogle
) -> None:
    """F-527: the president already sees the shared calendar, so an invite was a second copy of every item."""
    google.readers = ["TP01@mail.aub.edu"]
    approve(client, scripts)
    invited = {a["email"] for b in google.bodies for a in b.get("attendees", [])}  # type: ignore[union-attr]
    assert google.bodies and "tp01@mail.aub.edu" not in invited


def test_re_approving_removes_what_the_new_plan_dropped_and_resends_nothing_unchanged(
    client: TestClient, scripts: Scripts, google: FakeGoogle
) -> None:
    """F-528: a re-approval queued the new items but left the dropped ones on Google for good.
    F-652: a task of the approved plan marked not needed leaves Google at once, and a re-approval writes nothing."""
    event_id = approve(client, scripts)
    detail = client.get(f"/api/events/{event_id}").json()
    task = detail["tasks"][0]
    dropped = google_id("running-club", f"{event_id}/{task['task_id'].split('/')[-1]}")
    assert dropped in google.event_ids()
    google.writes.clear()
    assert client.patch(f"/api/tasks/{task['task_id']}", json={"needed": False}, headers=HEADERS).status_code == 200
    assert ("DELETE", dropped) in {(m, p.rsplit("/", 1)[-1]) for m, p in google.writes}
    assert all(m == "DELETE" for m, _ in google.writes)  # unchanged items are not written (or e-mailed) again
    after = client.get(f"/api/events/{event_id}").json()
    google.writes.clear()
    again = client.post(
        f"/api/events/{event_id}/approve-plan", json=base.approval(client, event_id, after["revision"]), headers=HEADERS
    )
    assert again.status_code == 200, again.text
    assert google.writes == []


def test_the_president_can_clean_up_old_clubops_entries(client: TestClient) -> None:
    sign_in(client)
    reply = client.post("/api/calendar/clean-up", headers=HEADERS)
    assert reply.status_code == 200
    assert reply.json() == {"reminders": 0, "orphans": 0, "kept": 0}
