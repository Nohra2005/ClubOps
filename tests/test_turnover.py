"""C-39 (J-35, D-213): live cabinet turnover by term.

Synthetic people and clubs only (example.org addresses). No Google call, e-mail or model call is made: sign-in uses
the local dev route and the calendar has no key, so reader changes only queue."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import sqlite3
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from clubops.api.app import ApiConfig, create_app
from clubops.api.roles import ClubRoles
from clubops.api.security import SESSION_COOKIE, SESSION_SECONDS, MemberStore, read_session_issued, sign_session
from clubops.api.turnover import ActivateBody, TurnoverError, TurnoverStore
from clubops.calendar.connect import AUTH_FILE
from clubops.calendar.service import CalendarSettings
from clubops.contracts.common import Role
from tests.test_api import HEADERS, Scripts

CLUB, OTHER_CLUB = "running-club", "asme"
NOW = datetime(2026, 10, 5, 9, 0, tzinfo=UTC)
TODAY = "2026-10-05"
PRESIDENT, VP, TREASURER, ADVISER = (
    "pres@example.org",
    "vp@example.org",
    "treas@example.org",
    "adviser@example.org",
)
OTHER = "other-pres@example.org"
SECRET = "test-secret"  # noqa: S105 (test only)


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    people = MemberStore(tmp_path)
    people.add(CLUB, "Synthetic President", PRESIDENT, Role.PRESIDENT, "president")
    people.add(CLUB, "Synthetic Vice", VP, Role.VICE_PRESIDENT, "vice_president")
    people.add(CLUB, "Synthetic Treasurer", TREASURER, Role.TREASURER, "treasurer")
    people.add(CLUB, "Synthetic Adviser", ADVISER, Role.ADVISER)
    people.add(OTHER_CLUB, "Synthetic Other President", OTHER, Role.PRESIDENT)
    people.close()
    return tmp_path


@pytest.fixture
def clock() -> Clock:
    return Clock()


def make(data_dir: Path, clock: Clock) -> TestClient:
    config = ApiConfig(
        data_dir=data_dir,
        session_secret=SECRET,
        dev_login=True,
        cookie_secure=False,
        calendar=CalendarSettings({CLUB: "calendar-running"}),  # a calendar but no key: reader changes only queue
    )
    return TestClient(create_app(config, Scripts().factory(), clock=clock))


@pytest.fixture
def app(data_dir: Path, clock: Clock) -> Iterator[TestClient]:
    with make(data_dir, clock) as c:
        yield c


def browser(app: TestClient, email: str) -> TestClient:
    """A separate cookie jar on the same app: one person's browser."""
    c = TestClient(app.app)
    r = c.post("/api/auth/dev", json={"email": email}, headers=HEADERS)
    assert r.status_code == 200, r.text
    return c


def draft(**over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "revision": 0,
        "label": "Spring 2027",
        "start_date": TODAY,
        "end_date": "2027-06-30",
        "officers": [
            {"name": "Synthetic Incoming President", "email": "next-pres@example.org", "role_key": "president"},
            {"name": "Synthetic Treasurer", "email": TREASURER, "role_key": "treasurer"},
            {"name": "Synthetic Vice Again", "email": VP, "role_key": "secretary"},
        ],
    }
    return body | over


def save(c: TestClient, **over: Any) -> dict[str, Any]:
    r = c.put("/api/turnover/draft", json=draft(**over), headers=HEADERS)
    assert r.status_code == 200, r.text
    return dict(r.json())


def ready(c: TestClient, **over: Any) -> dict[str, Any]:
    state = save(c, **over)
    r = c.post(
        "/api/turnover/draft/review",
        json={"draft_id": state["draft"]["id"], "revision": state["revision"]},
        headers=HEADERS,
    )
    assert r.status_code == 200, r.text
    return dict(r.json())


def activate(c: TestClient, state: dict[str, Any], request_id: str | None = None) -> Any:
    return c.post(
        "/api/turnover/activate",
        json={
            "draft_id": state["draft"]["id"],
            "revision": state["revision"],
            "request_id": request_id or uuid.uuid4().hex,
        },
        headers=HEADERS,
    )


def roster(data_dir: Path, club: str = CLUB) -> list[tuple[str, str, str]]:
    with closing(sqlite3.connect(data_dir / "general.db")) as db:
        rows = db.execute(
            "SELECT email, role, role_key FROM members WHERE club_id = ? ORDER BY email", (club,)
        ).fetchall()
    return [(str(a), str(b), str(c)) for a, b, c in rows]


# ------------------------------------------------------------- lifecycle


def test_preparing_a_term_changes_nothing_until_explicit_activation(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    before = roster(data_dir)
    empty = president.get("/api/turnover").json()
    assert empty["revision"] == 0 and empty["draft"] is None and empty["active"] is None
    assert empty["can_manage"] is True and empty["today"] == TODAY
    assert [a["email"] for a in empty["advisers"]] == [ADVISER]

    state = save(president)
    assert state["revision"] == 1
    assert state["draft"]["phase"] == "draft" and state["draft"]["activation_open"] is True
    officers = {o["email"]: o for o in state["draft"]["officers"]}
    assert officers["next-pres@example.org"]["member_id"] is None  # new person
    assert officers[TREASURER]["role_name"] == "Treasurer" and officers[TREASURER]["member_id"]
    assert officers[VP]["role"] == "secretary"
    assert roster(data_dir) == before  # a draft never touches the cabinet

    state = ready(president, revision=1, draft_id=state["draft"]["id"])
    assert state["draft"]["phase"] == "ready" and state["revision"] == 3
    assert roster(data_dir) == before
    assert president.get("/api/me").json()["term"] is None

    r = activate(president, state)
    assert r.status_code == 200, r.text
    done = r.json()
    assert done["activated_term_id"] == state["draft"]["id"] and done["session_ended"] is True
    assert done["draft"] is None and done["active"]["label"] == "Spring 2027"
    assert {m["email"] for m in done["active"]["previous_members"]} == {PRESIDENT, VP, TREASURER, ADVISER}
    assert {m["email"] for m in done["active"]["members"]} == {"next-pres@example.org", TREASURER, VP, ADVISER}
    assert roster(data_dir) == [
        (ADVISER, "adviser", "adviser"),
        ("next-pres@example.org", "president", "president"),
        (TREASURER, "treasurer", "treasurer"),
        (VP, "secretary", "secretary"),
    ]
    assert roster(data_dir, OTHER_CLUB) == [(OTHER, "president", "president")]  # another club is untouched


def test_the_new_cabinet_signs_in_and_each_officer_acknowledges_once(app: TestClient) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president)
    term_id = state["draft"]["id"]
    assert activate(president, state).status_code == 200

    incoming = browser(app, "next-pres@example.org")
    me = incoming.get("/api/me").json()
    assert me["role_key"] == "president"
    assert me["term"] == {
        "id": term_id,
        "label": "Spring 2027",
        "start_date": TODAY,
        "end_date": "2027-06-30",
        "officer": True,
        "acknowledged": False,
    }
    treasurer = browser(app, TREASURER)  # stayed in the same role: the old session also still works
    assert treasurer.get("/api/me").json()["term"]["acknowledged"] is False

    r = incoming.post("/api/turnover/acknowledge", json={"term_id": term_id}, headers=HEADERS)
    assert r.status_code == 200 and r.json()["acknowledged"] is True
    again = incoming.post("/api/turnover/acknowledge", json={"term_id": term_id}, headers=HEADERS)
    assert again.status_code == 200  # idempotent
    assert treasurer.get("/api/me").json()["term"]["acknowledged"] is False  # one officer never answers for another

    stale = treasurer.post("/api/turnover/acknowledge", json={"term_id": "term-old"}, headers=HEADERS)
    assert stale.status_code == 409
    adviser = browser(app, ADVISER)
    assert adviser.get("/api/me").json()["term"]["officer"] is False
    assert adviser.post("/api/turnover/acknowledge", json={"term_id": term_id}, headers=HEADERS).status_code == 403

    seen = incoming.get("/api/turnover").json()
    assert seen["active"]["acknowledged"] == [me["user"]["member_id"]]
    assert treasurer.get("/api/turnover").json()["active"]["acknowledged"] == []  # only the president sees who


def test_a_second_term_archives_the_first_with_its_roster(app: TestClient) -> None:
    president = browser(app, PRESIDENT)
    first = ready(president, officers=[{"name": "Synthetic President", "email": PRESIDENT, "role_key": "president"}])
    assert activate(president, first).status_code == 200
    state = president.get("/api/turnover").json()
    too_early = president.put("/api/turnover/draft", json=draft(revision=state["revision"]), headers=HEADERS)
    assert too_early.status_code == 422  # must start after the active term ends
    assert "after the active term ends" in too_early.json()["detail"]

    second = ready(
        president,
        revision=state["revision"],
        label="Autumn 2027",
        start_date="2027-07-01",
        end_date="2027-12-31",
        officers=[{"name": "Synthetic President", "email": PRESIDENT, "role_key": "president"}],
    )
    assert second["draft"]["activation_open"] is False
    blocked = activate(president, second)
    assert blocked.status_code == 422  # dates never activate anything, and outside them nothing can
    assert president.get("/api/turnover").json()["active"]["label"] == "Spring 2027"


# ------------------------------------------------------ review and stale


def test_editing_a_reviewed_draft_or_changing_the_cabinet_requires_a_new_review(app: TestClient) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president)
    edited = save(president, revision=state["revision"], label="Spring 2027 (edited)")
    assert edited["draft"]["phase"] == "draft" and edited["draft"]["review_outdated"] is False
    r = activate(president, edited)
    assert r.status_code == 409 and "Review" in r.json()["detail"]

    state = ready(president, revision=edited["revision"])
    added = president.post(
        "/api/cabinet",
        json={"name": "Synthetic Late Joiner", "email": "late@example.org", "role_key": "treasurer"},
        headers=HEADERS,
    )
    assert added.status_code == 201  # the cabinet changed after the review (F-432)
    fresh = president.get("/api/turnover").json()
    assert fresh["draft"]["phase"] == "draft" and fresh["draft"]["review_outdated"] is True
    r = activate(president, fresh)
    assert r.status_code == 409 and "changed" in r.json()["detail"]
    assert president.get("/api/turnover").json()["active"] is None


def test_a_stale_revision_is_refused_for_every_president_action(app: TestClient) -> None:
    president = browser(app, PRESIDENT)
    state = save(president)
    old = state["revision"] - 1
    assert president.put("/api/turnover/draft", json=draft(revision=old), headers=HEADERS).status_code == 409
    for path in ("review", "cancel"):
        r = president.post(
            f"/api/turnover/draft/{path}", json={"draft_id": state["draft"]["id"], "revision": old}, headers=HEADERS
        )
        assert r.status_code == 409, path
    wrong = president.post(
        "/api/turnover/draft/review", json={"draft_id": "term-other", "revision": state["revision"]}, headers=HEADERS
    )
    assert wrong.status_code == 409


def test_cancel_removes_only_the_draft(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    before = roster(data_dir)
    state = ready(president)
    r = president.post(
        "/api/turnover/draft/cancel",
        json={"draft_id": state["draft"]["id"], "revision": state["revision"]},
        headers=HEADERS,
    )
    assert r.status_code == 200 and r.json()["draft"] is None and r.json()["active"] is None
    assert roster(data_dir) == before
    assert activate(president, state).status_code == 409


# --------------------------------------------- activation: double, stale, idempotent


def test_repeating_an_activation_returns_its_original_result(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president, officers=[{"name": "Synthetic President", "email": PRESIDENT, "role_key": "president"}])
    token = uuid.uuid4().hex
    first = activate(president, state, token)
    assert first.status_code == 200 and first.json()["session_ended"] is False
    after = roster(data_dir)
    again = activate(president, state, token)
    assert again.status_code == 200 and again.json() == first.json()
    assert roster(data_dir) == after
    with closing(sqlite3.connect(data_dir / "general.db")) as db:
        assert db.execute("SELECT COUNT(*) FROM cabinet_terms WHERE club_id = ?", (CLUB,)).fetchone()[0] == 1

    other_token = activate(president, state)  # a different request for the same, now stale, draft
    assert other_token.status_code == 409
    reused = president.post(
        "/api/turnover/activate",
        json={"draft_id": "term-different", "revision": 99, "request_id": token},
        headers=HEADERS,
    )
    assert reused.status_code == 409  # one token, one request


def test_two_activations_of_the_same_revision_apply_once(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president, officers=[{"name": "Synthetic President", "email": PRESIDENT, "role_key": "president"}])
    statuses = sorted(activate(president, state).status_code for _ in range(2))
    assert statuses == [200, 409]
    with closing(sqlite3.connect(data_dir / "general.db")) as db:
        assert db.execute("SELECT COUNT(*) FROM cabinet_terms").fetchone()[0] == 1


def test_bad_request_ids_are_refused(app: TestClient) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president)
    assert activate(president, state, "short").status_code == 422
    assert activate(president, state, "has spaces in it").status_code == 422


# --------------------------------------------------------- authorization


def test_only_the_president_manages_turnover_and_the_body_never_grants_authority(app: TestClient) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president)
    for email in (VP, TREASURER, ADVISER):
        other = browser(app, email)
        seen = other.get("/api/turnover").json()
        assert seen["can_manage"] is False and seen["draft"] is None and seen["advisers"] == []
        forged = draft(revision=state["revision"]) | {"actor": PRESIDENT, "role": "president", "club_id": CLUB}
        assert other.put("/api/turnover/draft", json=forged, headers=HEADERS).status_code in {403, 422}
        assert activate(other, state).status_code == 403
    signed_out = TestClient(app.app)
    assert signed_out.get("/api/turnover").status_code == 401
    assert activate(signed_out, state).status_code == 401
    no_header = president.post("/api/turnover/activate", json={})
    assert no_header.status_code == 403


def test_draft_validation(app: TestClient) -> None:
    president = browser(app, PRESIDENT)

    def refused(**over: Any) -> str:
        r = president.put("/api/turnover/draft", json=draft(**over), headers=HEADERS)
        assert r.status_code == 422, r.text
        return str(r.json()["detail"])

    one = {"name": "Synthetic Person", "email": "person@example.org", "role_key": "treasurer"}
    assert "president" in refused(officers=[one])
    assert "different e-mail" in refused(officers=[{**one, "role_key": "president"}, {**one, "name": "Synthetic Twin"}])
    assert "adviser" in refused(officers=[{**one, "email": ADVISER, "role_key": "president"}])
    assert "another club" in refused(officers=[{**one, "email": OTHER, "role_key": "president"}])
    assert "club's roles" in refused(officers=[{**one, "role_key": "no_such_role"}])
    assert "cabinet role" in refused(officers=[{**one, "role_key": "adviser"}])
    assert "end on or after" in refused(start_date="2027-01-02", end_date="2027-01-01")
    assert "valid term dates" in refused(start_date="2027-02-30")
    assert "term name" in refused(label="   ")
    assert "1 to 20" in refused(officers=[])
    assert "advisers" in refused(keep_advisers=["m-synthetic-president"])


def test_old_enum_roles_and_dropped_advisers(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    state = ready(
        president,
        officers=[
            {"name": "Synthetic President", "email": PRESIDENT, "role": "president"},
            {"name": "Synthetic Events Lead", "email": "events@example.org", "role": "events"},
            {"name": "Synthetic Socials", "email": "social@example.org", "role": "communications"},
        ],
        keep_advisers=[],
    )
    assert {o["role_key"] for o in state["draft"]["officers"]} == {"president", "events", "social_media"}
    assert activate(president, state).status_code == 200
    emails = {e for e, _, _ in roster(data_dir)}
    assert ADVISER not in emails and "events@example.org" in emails  # the adviser was not kept


# ------------------------------------------------------------ sessions


def test_outgoing_and_reassigned_officers_lose_their_sessions(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    vp = browser(app, VP)  # will become secretary: a changed place in the cabinet
    treasurer = browser(app, TREASURER)  # stays treasurer
    adviser = browser(app, ADVISER)  # kept
    state = ready(president)
    assert activate(president, state).status_code == 200
    assert president.get("/api/me").status_code == 401  # left the cabinet
    gone = vp.get("/api/me")
    assert gone.status_code == 401 and "cabinet changed" in gone.json()["detail"]
    assert treasurer.get("/api/me").status_code == 200
    assert adviser.get("/api/me").status_code == 200
    assert browser(app, VP).get("/api/me").json()["role_key"] == "secretary"  # signing in again works
    refused = TestClient(app.app).post("/api/auth/dev", json={"email": PRESIDENT}, headers=HEADERS)
    assert refused.status_code == 403  # no longer on any cabinet list


def test_an_old_cookie_for_a_reused_name_never_opens_the_new_persons_account(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    state = ready(
        president,
        officers=[
            {"name": "Synthetic President", "email": PRESIDENT, "role_key": "president"},
            {"name": "Synthetic Vice", "email": "new-vice@example.org", "role_key": "vice_president"},
        ],
    )
    old_vice = MemberStore(data_dir).by_email(VP)
    assert old_vice is not None
    old_cookie = sign_session(SECRET, old_vice.member_id, CLUB, now=time.time() - 60)
    assert activate(president, state).status_code == 200
    new_vice = MemberStore(data_dir).by_email("new-vice@example.org")
    assert new_vice is not None and new_vice.member_id != old_vice.member_id  # same name, never the same id
    stranger = TestClient(app.app)
    stranger.cookies.set(SESSION_COOKIE, old_cookie)
    assert stranger.get("/api/me").status_code == 401


def test_cookies_without_an_issue_time_are_still_read() -> None:
    token = sign_session(SECRET, "m-x", CLUB, now=1000.0)
    member_id, club_id, issued = read_session_issued(SECRET, token, now=1001.0) or ("", "", 0)
    assert (member_id, club_id, issued) == ("m-x", CLUB, 1_000_000)
    payload = base64.urlsafe_b64encode(json.dumps({"m": "m-x", "c": CLUB, "e": 1000 + SESSION_SECONDS}).encode())
    body = payload.decode().rstrip("=")
    mac = base64.urlsafe_b64encode(hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest()).decode()
    legacy = f"{body}.{mac.rstrip('=')}"
    assert read_session_issued(SECRET, legacy, now=1001.0) == ("m-x", CLUB, 1_000_000)


# ---------------------------------------------- failure leaves the old cabinet


def test_a_failed_activation_leaves_the_previous_cabinet_usable(
    app: TestClient, data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    president = browser(app, PRESIDENT)
    vp = browser(app, VP)
    state = ready(president)
    before = roster(data_dir)

    def broken(*_: Any, **__: Any) -> None:
        raise sqlite3.OperationalError("synthetic disk failure after the members were rewritten")

    monkeypatch.setattr(TurnoverStore, "_insert_term", staticmethod(broken))
    r = activate(president, state)
    assert r.status_code == 503 and "unchanged" in r.json()["detail"]
    assert roster(data_dir) == before
    assert president.get("/api/me").status_code == 200 and vp.get("/api/me").status_code == 200
    kept = president.get("/api/turnover").json()
    assert kept["active"] is None and kept["draft"]["phase"] == "ready" and kept["revision"] == state["revision"]

    monkeypatch.undo()
    retry = activate(president, kept)
    assert retry.status_code == 200  # the same reviewed draft activates once the fault is gone


# --------------------------------------------- work, knowledge and history survive


def files(data_dir: Path) -> dict[str, str]:
    return {
        str(p.relative_to(data_dir)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in data_dir.rglob("*")
        if p.is_file() and p.name not in {"general.db", AUTH_FILE}  # the calendar reader queue: tested below
    }


def test_activation_keeps_role_owned_work_knowledge_and_former_names(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president)
    old = {m.member_id: m.email for m in MemberStore(data_dir).of_club(CLUB)}
    before = files(data_dir)
    assert before  # the club's own stores exist (opened by /api/me at sign-in)
    assert activate(president, state).status_code == 200
    # Activation writes only general.db: the club's knowledge, events, tasks and calendar are byte-for-byte unchanged.
    assert files(data_dir) == before
    incoming = browser(app, "next-pres@example.org")
    term = incoming.get("/api/turnover").json()["active"]
    archived = {m["member_id"]: m["email"] for m in term["previous_members"]}
    assert archived == old  # every former actor id still maps to the person who held it


def test_calendar_readers_follow_the_new_cabinet(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president)
    assert activate(president, state).status_code == 200
    with closing(sqlite3.connect(data_dir / AUTH_FILE)) as db:
        wanted = {str(e): str(a) for e, a in db.execute("SELECT email, action FROM sharing_pending")}
    assert wanted.get("next-pres@example.org") == "grant"
    assert wanted.get(PRESIDENT) == "revoke"
    assert TREASURER not in wanted and VP not in wanted  # still a reader under the new role


def test_turnover_is_isolated_between_clubs(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president)
    other = browser(app, OTHER)
    seen = other.get("/api/turnover").json()
    assert seen["draft"] is None and seen["revision"] == 0
    assert activate(other, state).status_code == 409  # another club's draft id is not pending here
    assert (
        other.put(
            "/api/turnover/draft",
            json=draft(officers=[{"name": "Synthetic X", "email": TREASURER, "role_key": "president"}]),
            headers=HEADERS,
        ).status_code
        == 422
    )  # another club's member can't be drafted
    assert activate(president, state).status_code == 200
    assert other.get("/api/me").json()["term"] is None
    assert roster(data_dir, OTHER_CLUB) == [(OTHER, "president", "president")]


def test_session_floor_is_written_in_the_activation_transaction(app: TestClient, data_dir: Path, clock: Clock) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president)
    clock.now = NOW + timedelta(minutes=5)  # the business clock moves; session floors use the signing clock
    started = int(time.time() * 1000)
    assert activate(president, state).status_code == 200
    store = MemberStore(data_dir)
    vp = store.by_email(VP)
    assert vp is not None and started <= store.session_floor(vp.member_id) <= int(time.time() * 1000)
    treasurer = store.by_email(TREASURER)
    assert treasurer is not None and store.session_floor(treasurer.member_id) == 0


def test_concurrent_activations_with_different_tokens_switch_the_cabinet_once(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president, officers=[{"name": "Synthetic President", "email": PRESIDENT, "role_key": "president"}])
    store = TurnoverStore(data_dir, MemberStore(data_dir), ClubRoles(data_dir, MemberStore(data_dir)))
    actor = MemberStore(data_dir).by_email(PRESIDENT)
    assert actor is not None
    outcomes: list[int] = []

    def go() -> None:
        body = ActivateBody(draft_id=state["draft"]["id"], revision=state["revision"], request_id=uuid.uuid4().hex)
        try:
            store.activate(actor, body, NOW, NOW.date())
            outcomes.append(200)
        except TurnoverError as err:
            outcomes.append(err.status)

    threads = [threading.Thread(target=go) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(outcomes) == [200, 409, 409, 409]
    with closing(sqlite3.connect(data_dir / "general.db")) as db:
        assert db.execute("SELECT COUNT(*) FROM cabinet_terms").fetchone()[0] == 1


def test_a_failed_commit_releases_the_database_and_keeps_the_old_cabinet(app: TestClient, data_dir: Path) -> None:
    president = browser(app, PRESIDENT)
    state = ready(president)
    before = roster(data_dir)
    members = MemberStore(data_dir)
    store = TurnoverStore(data_dir, members, ClubRoles(data_dir, members))
    store._db.execute("PRAGMA busy_timeout = 50")
    actor = members.by_email(PRESIDENT)
    assert actor is not None
    body = ActivateBody(draft_id=state["draft"]["id"], revision=state["revision"], request_id=uuid.uuid4().hex)
    with closing(sqlite3.connect(data_dir / "general.db", isolation_level=None)) as reader:
        reader.execute("BEGIN")
        reader.execute("SELECT * FROM members").fetchall()  # an open read: every write runs, the COMMIT cannot
        with pytest.raises(TurnoverError) as refused:
            store.activate(actor, body, NOW, NOW.date())
        assert refused.value.status == 503
        reader.execute("COMMIT")
    assert roster(data_dir) == before  # nothing saved and nothing left locked
    assert president.get("/api/me").status_code == 200
    store.activate(actor, body, NOW, NOW.date())  # the same connection works again
    assert roster(data_dir) != before


@pytest.mark.parametrize("how", ["turnover", "cabinet"])
def test_a_removed_members_id_is_never_given_to_someone_else(app: TestClient, data_dir: Path, how: str) -> None:
    president = browser(app, PRESIDENT)
    vice = browser(app, VP)
    old = MemberStore(data_dir).by_email(VP)
    assert old is not None
    if how == "turnover":
        only = {"name": "Synthetic President", "email": PRESIDENT, "role_key": "president"}
        state = ready(president, officers=[only])
        assert activate(president, state).status_code == 200
    else:
        gone = president.request("DELETE", "/api/cabinet", json={"member_id": old.member_id}, headers=HEADERS)
        assert gone.status_code == 204
    added = president.post(
        "/api/cabinet",
        json={"name": old.name, "email": "namesake@example.org", "role_key": "treasurer"},
        headers=HEADERS,
    )
    assert added.status_code == 201, added.text
    assert added.json()["member_id"] != old.member_id
    assert vice.get("/api/me").status_code == 401
