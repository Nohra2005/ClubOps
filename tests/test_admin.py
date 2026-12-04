"""J-38: the platform admin. Admin sessions, new-club decisions with their e-mail, the club registry (rename,
archive, restore), removing a cabinet account, and the activity log. Synthetic people, clubs and mail only; a fake
Google (an httpx mock) stands in for the real one."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from clubops.api.admin import ClubRegistry, decision_mail
from tests import test_api as base
from tests.test_api import HEADERS, Scripts, sign_in
from tests.test_gmail_connect import ADMIN, PRESIDENT, SETTINGS, Clock, FakeGoogle, callback, make, state_of

data_dir = base.data_dir
scripts = base.scripts
EVENTS = "te02@mail.aub.edu"
FOUNDER = "founder@example.org"


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def client(data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock) -> Iterator[TestClient]:
    with make(data_dir, scripts, google, clock, SETTINGS) as c:
        yield c


def ask(c: TestClient, email: str = FOUNDER, club: str = "Chess Society") -> str:
    c.post("/api/auth/logout", headers=HEADERS)
    r = c.post(
        "/api/clubs/requests", json={"name": "Synthetic Founder", "club_name": club, "email": email}, headers=HEADERS
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


def connect_with_sending(c: TestClient, code: str = "good") -> None:
    sign_in(c, ADMIN)
    assert callback(c, state_of(c), code).endswith("gmail=connected")


def approve(c: TestClient, request_id: str, confirmed: bool = True) -> dict[str, object]:
    r = c.post(f"/api/admin/requests/{request_id}/approve", json={"test_user_confirmed": confirmed}, headers=HEADERS)
    return {**r.json(), "http": r.status_code}


# ----------------------------------------------------------------- sessions


def test_the_admin_gets_an_admin_session_and_no_club_route(client: TestClient) -> None:
    """F-438, F-439: admin routes refuse members; club routes refuse the admin."""
    assert client.get("/api/admin/overview").status_code == 401
    sign_in(client, PRESIDENT)
    assert client.get("/api/admin/overview").status_code == 403
    assert client.get("/api/me").json()["kind"] == "member"
    sign_in(client, ADMIN)
    assert client.get("/api/me").json() == {"kind": "admin", "user": {"email": ADMIN}}
    for path in ("/api/events", "/api/cabinet", "/api/club/logo", "/api/inbox/gmail"):
        assert client.get(path).status_code == 403, path
    assert client.get("/api/admin/overview").status_code == 200


def test_an_address_that_is_admin_and_cabinet_is_asked_which_side_to_test(
    data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock
) -> None:
    """F-720 (J-40): no pick means no cookie and a question; the pick opens only that side; the sides stay apart;
    switching is signing out and in again; a pick cannot give admin to anyone off the list."""
    both = type(SETTINGS)(**{**SETTINGS.__dict__, "operators": frozenset({PRESIDENT})})
    with make(data_dir, scripts, google, clock, both) as c:
        asked = c.post("/api/auth/dev", json={"email": PRESIDENT}, headers=HEADERS)
        assert asked.json() == {"kind": "choose", "choices": ["president", "admin"]}
        assert c.get("/api/me").status_code == 401  # nothing was signed in
        r = c.post("/api/auth/dev", json={"email": PRESIDENT, "as": "president"}, headers=HEADERS)
        assert r.json()["kind"] == "member"
        assert c.get("/api/events").status_code == 200
        assert c.get("/api/admin/overview").status_code == 403
        c.post("/api/auth/logout", headers=HEADERS)
        r = c.post("/api/auth/dev", json={"email": PRESIDENT, "as": "admin"}, headers=HEADERS)
        assert r.json()["kind"] == "admin"
        assert c.get("/api/events").status_code == 403
        assert c.get("/api/admin/overview").status_code == 200
        c.post("/api/auth/logout", headers=HEADERS)
        # a person who is only on a cabinet list cannot pick admin
        r = c.post("/api/auth/dev", json={"email": EVENTS, "as": "admin"}, headers=HEADERS)
        assert r.json()["kind"] == "member"
        assert c.get("/api/admin/overview").status_code == 403
        assert c.post("/api/auth/dev", json={"email": PRESIDENT, "as": "root"}, headers=HEADERS).status_code == 422


def test_an_address_taken_off_the_admin_list_loses_the_session(
    data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock
) -> None:
    with make(data_dir, scripts, google, clock, SETTINGS) as c:
        sign_in(c, ADMIN)
        cookie = c.cookies.get("clubops_session")
    nobody = type(SETTINGS)(**{**SETTINGS.__dict__, "operators": frozenset()})
    with make(data_dir, scripts, google, clock, nobody) as c:
        c.cookies.clear()
        c.cookies.set("clubops_session", str(cookie))
        # F-448: signed out (401), so the page sends them to Login instead of a dead end
        assert c.get("/api/admin/overview").status_code == 401
        assert c.get("/api/me").status_code == 401
        assert c.get("/api/events").status_code == 401


# ------------------------------------------------------------------ requests


def test_approving_needs_the_test_user_confirmation_and_e_mails_the_requester(
    client: TestClient, google: FakeGoogle
) -> None:
    request_id = ask(client)
    connect_with_sending(client)
    refused = approve(client, request_id, confirmed=False)
    assert refused["http"] == 422 and "test user" in str(refused["detail"])  # F-443
    done = approve(client, request_id)
    assert done["http"] == 200 and done["status"] == "approved"
    assert done["email_status"] == "sent" and done["club_id"] == "chess-society"
    (mail,) = google.sent
    assert f"To: {FOUNDER}" in mail.decode() and "/login" in mail.decode() and "approved" in mail.decode()
    sign_in(client, FOUNDER)
    assert client.get("/api/me").json()["club"]["name"] == "Chess Society"


def test_rejecting_needs_a_reason_and_the_requester_reads_it(client: TestClient, google: FakeGoogle) -> None:
    request_id = ask(client)
    connect_with_sending(client)
    path = f"/api/admin/requests/{request_id}/reject"
    assert client.post(path, json={"reason": " "}, headers=HEADERS).status_code == 422  # F-442
    assert client.post(path, json={}, headers=HEADERS).status_code == 422
    done = client.post(path, json={"reason": "Please use the AUB club name."}, headers=HEADERS).json()
    assert done["status"] == "rejected" and done["email_status"] == "sent"
    assert "Reason: Please use the AUB club name." in google.sent[0].decode()
    client.post("/api/auth/logout", headers=HEADERS)
    mine = client.post("/api/clubs/requests/mine", json={"email": FOUNDER}, headers=HEADERS).json()
    assert mine == {"status": "rejected", "club_name": "Chess Society", "reason": "Please use the AUB club name."}
    assert (
        client.post("/api/clubs/requests/mine", json={"email": "nobody@example.org"}, headers=HEADERS).status_code
        == 404
    )
    decided = sign_in(client, ADMIN).get("/api/admin/requests?status=decided").json()
    assert [r["id"] for r in decided] == [request_id]


def test_a_failed_e_mail_keeps_the_decision_and_resend_works(client: TestClient, google: FakeGoogle) -> None:
    """F-444, F-445: no send permission, or Gmail failing, never undoes the decision."""
    request_id = ask(client)
    connect_with_sending(client, code="read-only")  # the person unticked sending
    assert client.get("/api/admin/gmail").json()["can_send"] is False
    done = approve(client, request_id)
    assert done["email_status"] == "failed" and "allow sending" in str(done["email_problem"])
    assert google.sent == []
    sign_in(client, FOUNDER)
    assert client.get("/api/me").status_code == 200  # the club exists all the same

    connect_with_sending(client)
    google.send_status = 500
    again = client.post(f"/api/admin/requests/{request_id}/resend", headers=HEADERS).json()
    assert again["email_status"] == "failed" and "could not send" in str(again["email_problem"])
    google.send_status = 200
    again = client.post(f"/api/admin/requests/{request_id}/resend", headers=HEADERS).json()
    assert again["email_status"] == "sent" and len(google.sent) == 1
    twice = client.post(f"/api/admin/requests/{request_id}/resend", headers=HEADERS)  # a second tab
    assert twice.status_code == 409 and len(google.sent) == 1
    actions = [a["action"] for a in client.get("/api/admin/activity").json()]
    assert actions[:4] == ["email_sent", "email_failed", "gmail_connected", "gmail_connect_started"]
    assert "approve_club" in actions


def test_a_pending_request_cannot_be_resent(client: TestClient) -> None:
    request_id = ask(client)
    sign_in(client, ADMIN)
    assert client.post(f"/api/admin/requests/{request_id}/resend", headers=HEADERS).status_code == 409
    assert client.post("/api/admin/requests/req-missing/resend", headers=HEADERS).status_code == 404


def test_decision_mail_holds_only_the_outcome_and_a_link() -> None:
    subject, text = decision_mail("approved", "Chess Society", "https://clubops.test/login", None)
    assert "approved" in subject and "https://clubops.test/login" in text and "Reason" not in text
    _, text = decision_mail("rejected", "Chess Society", "https://clubops.test/login", "Duplicate club.")
    assert "Reason: Duplicate club." in text


# --------------------------------------------------------------------- clubs


def test_existing_clubs_are_backfilled_active_and_listed(client: TestClient) -> None:
    sign_in(client, ADMIN)
    clubs = {c["id"]: c for c in client.get("/api/admin/clubs").json()}
    assert set(clubs) == {"running-club", "asme"}
    assert clubs["running-club"]["name"] == "Running Club" and clubs["running-club"]["created_at"] is None
    assert clubs["running-club"]["president"]["email"] == PRESIDENT
    detail = client.get("/api/admin/clubs/running-club").json()
    assert {m["email"] for m in detail["cabinet"]} >= {PRESIDENT, EVENTS}
    assert {r["key"] for r in detail["roles"]} >= {"president"}
    assert client.get("/api/admin/clubs/missing").status_code == 404
    overview = client.get("/api/admin/overview").json()["counts"]
    assert overview["active_clubs"] == 2 and overview["archived_clubs"] == 0 and overview["pending_requests"] == 0


def test_renaming_shows_everywhere_and_keeps_the_slug(client: TestClient) -> None:
    sign_in(client, ADMIN)
    bad = client.patch("/api/admin/clubs/running-club", json={"name": "!"}, headers=HEADERS)
    assert bad.status_code == 422
    done = client.patch("/api/admin/clubs/running-club", json={"name": "AUB Runners"}, headers=HEADERS).json()
    assert done["id"] == "running-club" and done["name"] == "AUB Runners"
    sign_in(client, PRESIDENT)
    club = client.get("/api/me").json()["club"]
    assert club == {**club, "id": "running-club", "name": "AUB Runners", "initials": "AR"}
    assert client.patch("/api/admin/clubs/running-club", json={"name": "X Club"}, headers=HEADERS).status_code == 403


def test_archiving_ends_sessions_blocks_sign_in_and_restore_brings_it_back(client: TestClient, clock: Clock) -> None:
    """F-440, F-441: an old 7-day cookie stops working at once, and nobody of the club can sign in again."""
    sign_in(client, PRESIDENT)
    old_cookie = client.cookies.get("clubops_session")
    sign_in(client, ADMIN)
    assert client.post("/api/admin/clubs/running-club/archive", json={"reason": ""}, headers=HEADERS).status_code == 422
    done = client.post("/api/admin/clubs/running-club/archive", json={"reason": "Club dissolved."}, headers=HEADERS)
    assert done.status_code == 200 and done.json()["status"] == "archived"
    assert (
        client.post("/api/admin/clubs/running-club/archive", json={"reason": "Again."}, headers=HEADERS).status_code
        == 409
    )
    assert [c["id"] for c in client.get("/api/admin/clubs?status=archived").json()] == ["running-club"]
    assert client.get("/api/admin/overview").json()["counts"]["archived_clubs"] == 1

    client.cookies.clear()
    client.cookies.set("clubops_session", str(old_cookie))
    assert client.get("/api/me").status_code in {401, 403}
    client.cookies.clear()
    refused = client.post("/api/auth/dev", json={"email": EVENTS}, headers=HEADERS)
    assert refused.status_code == 403 and "archived" in refused.json()["detail"]

    sign_in(client, ADMIN)
    assert client.post("/api/admin/clubs/running-club/restore", headers=HEADERS).status_code == 200
    assert client.post("/api/admin/clubs/running-club/restore", headers=HEADERS).status_code == 409
    clock.now += timedelta(seconds=1)
    assert sign_in(client, EVENTS).get("/api/me").status_code == 200


def test_the_admin_removes_a_cabinet_account_but_never_the_president(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F-446; the removed account's calendar reader access is taken back like a president's removal does."""
    shares: list[tuple[str, str, bool]] = []
    calendar = client.app.state.calendar_service
    monkeypatch.setattr(calendar, "share_with", lambda club, email, *, grant: shares.append((club, email, grant)))
    sign_in(client, ADMIN)
    cabinet = {m["email"]: m["member_id"] for m in client.get("/api/admin/clubs/running-club").json()["cabinet"]}
    president = f"/api/admin/clubs/running-club/members/{cabinet[PRESIDENT]}"
    events = f"/api/admin/clubs/running-club/members/{cabinet[EVENTS]}"
    assert client.request("DELETE", president, json={"reason": "Test."}, headers=HEADERS).status_code == 409
    assert client.request("DELETE", events, json={"reason": ""}, headers=HEADERS).status_code == 422
    assert (
        client.request(
            "DELETE", "/api/admin/clubs/asme/members/x", json={"reason": "Abuse."}, headers=HEADERS
        ).status_code
        == 404
    )
    assert shares == []
    assert client.request("DELETE", events, json={"reason": "Abuse report."}, headers=HEADERS).status_code == 204
    assert shares == [("running-club", EVENTS, False)]
    assert client.post("/api/auth/dev", json={"email": EVENTS}, headers=HEADERS).status_code == 403
    sign_in(client, ADMIN)
    (row,) = [a for a in client.get("/api/admin/activity").json() if a["action"] == "remove_member"]
    assert row["reason"] == "Abuse report." and row["admin"] == ADMIN


# ------------------------------------------------------- archive pauses work


def test_an_archived_club_gets_no_mail(client: TestClient, google: FakeGoogle, data_dir: Path) -> None:
    """F-447: forwarded mail for an archived club is never queued for a read, and is not marked as seen either, so
    it is read like new mail once the club is restored."""
    from tests.test_inbox_routes import _mail

    google.mails = {"m1": _mail("running-club", "Sponsor note")}
    connect_with_sending(client)
    client.post("/api/admin/clubs/running-club/archive", json={"reason": "Paused."}, headers=HEADERS)
    daily = client.app.state.daily_inbox
    counts = daily.fetch(base.NOW)  # the daily read's own fetch, no session needed
    assert counts["queued"] == 0 and counts["skipped"] == 1
    with closing(sqlite3.connect(data_dir / "inbox-notes.db")) as db:
        assert db.execute("SELECT COUNT(*) FROM skipped").fetchone()[0] == 0
    client.post("/api/admin/clubs/running-club/restore", headers=HEADERS)
    assert daily.fetch(base.NOW + timedelta(minutes=5))["queued"] == 1
    assert daily.waiting() == [("running-club", "m1")]


def test_the_registry_backfill_is_idempotent(tmp_path: Path) -> None:
    for _ in range(2):
        registry = ClubRegistry(tmp_path)
        registry.backfill({"old-club", "chess"}, {"chess": "Chess Society"})
        registry.close()
    registry = ClubRegistry(tmp_path)
    assert [(r.club_id, r.name, r.status) for r in registry.of_status("active")] == [
        ("chess", "Chess Society", "active"),
        ("old-club", "Old Club", "active"),
    ]
    registry.close()


def test_an_archived_club_waits_out_the_daily_read_and_the_calendar(
    client: TestClient, google: FakeGoogle, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F-447: mail queued before archiving is not read by the daily read; calendar work is not sent."""
    from clubops.calendar.service import CalendarService, CalendarSettings
    from tests.test_inbox_routes import _mail

    google.mails = {"m1": _mail("running-club", "Sponsor note")}
    connect_with_sending(client)
    daily = client.app.state.daily_inbox
    assert daily.fetch(base.NOW)["queued"] == 1 and daily.waiting() == [("running-club", "m1")]
    client.post("/api/admin/clubs/running-club/archive", json={"reason": "Paused."}, headers=HEADERS)
    assert daily.waiting() == []
    client.post("/api/admin/clubs/running-club/restore", headers=HEADERS)
    assert daily.waiting() == [("running-club", "m1")]

    calendar = client.app.state.calendar_service  # the app wires the pause to the registry
    client.post("/api/admin/clubs/running-club/archive", json={"reason": "Paused."}, headers=HEADERS)
    assert calendar.paused("running-club") and not calendar.paused("asme")
    client.post("/api/admin/clubs/running-club/restore", headers=HEADERS)
    assert not calendar.paused("running-club")

    service = CalendarService(tmp_path / "cal", CalendarSettings({}))
    drained: list[str] = []
    monkeypatch.setattr(service, "_drain_club", drained.append)
    monkeypatch.setattr(service, "_share", lambda club: None)
    service.paused = lambda club: club == "running-club"
    service.drain("running-club")
    service.drain("asme")
    assert drained == ["asme"]


def test_a_demo_alias_signs_in_as_the_same_seat_not_a_new_president(
    data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock
) -> None:
    """F-721 (J-41): a guest address listed in CLUBOPS_DEMO_ALIASES opens the existing member's seat (same member
    id and data); an address not listed still gets nothing; the guest on the admin list is still asked the side."""
    from clubops.api.app import ApiConfig, create_app, demo_aliases

    guest = "guest.demo@example.org"
    assert demo_aliases({"CLUBOPS_DEMO_ALIASES": f" {guest.upper()} = {PRESIDENT} ,bad,=x"}) == {guest: PRESIDENT}
    config = ApiConfig(
        data_dir=data_dir,
        session_secret="test-secret",  # noqa: S106 (test only)
        dev_login=True,
        cookie_secure=False,
        gmail=type(SETTINGS)(**{**SETTINGS.__dict__, "operators": frozenset({guest})}),
        demo_aliases={guest: PRESIDENT},
    )
    with TestClient(create_app(config, scripts.factory(), clock=clock, calendar_transport=google.transport())) as c:
        sign_in(c, PRESIDENT)
        seat = c.get("/api/me").json()["user"]
        c.post("/api/auth/logout", headers=HEADERS)
        assert c.post("/api/auth/dev", json={"email": guest}, headers=HEADERS).json()["kind"] == "choose"
        r = c.post("/api/auth/dev", json={"email": guest, "as": "president"}, headers=HEADERS)
        assert r.json()["kind"] == "member"
        assert c.get("/api/me").json()["user"] == seat
        c.post("/api/auth/logout", headers=HEADERS)
        assert c.post("/api/auth/dev", json={"email": "other.guest@example.org"}, headers=HEADERS).status_code == 403
        r = c.post("/api/auth/dev", json={"email": guest, "as": "admin"}, headers=HEADERS)
        assert r.json() == {"kind": "admin", "user": {"email": guest}}
