"""C-55: the handover interview. Questions need no model; answers reach Review once, from the assigned officer only."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from scripts.load_rulebook import load

from clubops.api.app import ApiConfig, create_app
from clubops.api.security import MemberStore
from clubops.contracts.common import Role
from tests.factories import CLUB
from tests.test_learning import BLK, LESSON, NOW, Provider

HEADERS = {"X-Requested-With": "ClubOps"}
GOOGLE = {"email": ""}  # the e-mail the fake Google vouches for in the next accept call


def _google(_: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"aud": "client-123", "email": GOOGLE["email"], "email_verified": "true"})


@pytest.fixture
def app_client(tmp_path: Path) -> Iterator[tuple[TestClient, Provider, str]]:
    people = MemberStore(tmp_path)
    people.add(CLUB, "Test President", "tp01@mail.aub.edu", Role.PRESIDENT)
    officer = people.add(CLUB, "Test Events", "te02@mail.aub.edu", Role.EVENTS)
    people.close()
    provider = Provider()
    config = ApiConfig(
        data_dir=tmp_path,
        session_secret="t",  # noqa: S106
        dev_login=True,
        cookie_secure=False,
        google_client_id="client-123",
    )
    app = create_app(
        config,
        clock=lambda: NOW,
        model_client=lambda: provider.client(tmp_path),
        google_transport=httpx.MockTransport(_google),
    )
    with TestClient(app) as c:
        yield c, provider, officer.member_id


def sign_in(c: TestClient, email: str) -> None:
    assert c.post("/api/auth/dev", json={"email": email}, headers=HEADERS).status_code == 200


def start(c: TestClient, officer: str) -> dict[str, object]:
    sign_in(c, "tp01@mail.aub.edu")
    r = c.post("/api/handover-interviews/start", json={"role": "events", "member_id": officer}, headers=HEADERS)
    assert r.status_code == 200, r.text
    return dict(r.json())


def invite_successor(c: TestClient, body: dict[str, object]) -> tuple[dict[str, str], str]:
    """Press Hand over: the test app has no mail server, so the link comes back to the sender."""
    r = c.post("/api/handover-interviews/events/hand-over", json=body, headers=HEADERS)
    assert r.status_code == 200, r.text
    assert r.json()["invited"] is True and r.json()["email_sent"] is False
    return r.json()["invite"], r.json()["link"].split("token=")[1]


def accept(c: TestClient, token: str, google_email: str) -> httpx.Response:
    GOOGLE["email"] = google_email
    return c.post("/api/handover-invites/accept", json={"token": token, "credential": "x"}, headers=HEADERS)


def submission(interview: dict[str, object], sid: str, text: str, revision: int | None = None) -> dict[str, object]:
    questions = interview["questions"]
    assert isinstance(questions, list)
    return {
        "id": sid,
        "interview_id": interview["id"],
        "round": 1,
        "revision": revision or interview["revision"],
        "answers": [{"question_id": q["id"], "text": text if n == 0 else ""} for n, q in enumerate(questions)],
    }


def test_starting_asks_standard_questions_with_no_model_call_and_a_repeat_returns_the_same_one(
    app_client: tuple[TestClient, Provider, str],
) -> None:
    c, provider, officer = app_client
    first = start(c, officer)
    assert first["status"] == "questions" and first["outgoing"]["member_id"] == officer  # type: ignore[index]
    assert [q["id"] for q in first["questions"][:3]] == ["std-contacts", "std-went-wrong", "std-in-flight"]  # type: ignore[index]
    assert start(c, officer)["id"] == first["id"]
    assert provider.prompts == []
    sign_in(c, "te02@mail.aub.edu")  # an officer cannot start one
    assert (
        c.post(
            "/api/handover-interviews/start", json={"role": "events", "member_id": officer}, headers=HEADERS
        ).status_code
        == 403
    )


def test_only_the_assigned_officer_answers_and_facts_wait_in_review_once(
    app_client: tuple[TestClient, Provider, str],
) -> None:
    c, provider, officer = app_client
    interview = start(c, officer)
    provider.answers.append({"facts": [LESSON]})
    body = submission(interview, "sub-1", BLK)
    url = "/api/handover-interviews/events/answers"
    assert c.post(url, json=body, headers=HEADERS).status_code == 403  # the president is not the outgoing officer
    sign_in(c, "te02@mail.aub.edu")
    done = c.post(url, json=body, headers=HEADERS).json()
    assert done["status"] == "done" and done["answered_count"] == 1 and done["received_submissions"] == ["sub-1"]
    assert len(done["open_questions"]) == len(interview["questions"]) - 1  # type: ignore[arg-type]
    assert [card["id"] for card in c.get("/api/review").json()] and c.get("/api/knowledge?tab=tips").json() == []
    again = c.post(url, json=body, headers=HEADERS)  # a lost reply, sent again: no second paid call, no new card
    assert again.status_code == 200 and again.json() == done
    assert len(provider.prompts) == 1 and len(c.get("/api/review").json()) == 1


def test_skipped_questions_stay_open_and_can_be_answered_after_the_first_send(
    app_client: tuple[TestClient, Provider, str],
) -> None:
    """Bug: after Send answers the blank questions vanished and could never be answered (F-575)."""
    c, provider, officer = app_client
    interview = start(c, officer)
    total = len(interview["questions"])  # type: ignore[arg-type]
    provider.answers.append({"facts": [LESSON]})
    sign_in(c, "te02@mail.aub.edu")
    url = "/api/handover-interviews/events/answers"
    done = c.post(url, json=submission(interview, "sub-1", BLK), headers=HEADERS).json()
    assert done["status"] == "done" and len(done["questions"]) == total - 1  # type: ignore[arg-type]
    assert len(done["open_questions"]) == total - 1
    again = c.get("/api/handover-interviews/events").json()  # reopened later: the skipped ones are still there
    assert [q["id"] for q in again["questions"]] == [q["id"] for q in done["questions"]]
    provider.answers.append({"facts": []})
    second = c.post(url, json=submission(again, "sub-2", BLK), headers=HEADERS).json()
    assert second["answered_count"] == 2 and len(second["questions"]) == total - 2  # type: ignore[arg-type]
    assert [s["answer"] for s in second["sent_answers"]] == [BLK, BLK]  # the first answer is kept
    last = submission(again, "sub-3", BLK)
    assert c.post(url, json=last, headers=HEADERS).status_code == 409  # a send built from the old page is refused


def test_a_stale_revision_is_refused_and_blank_answers_cost_nothing(
    app_client: tuple[TestClient, Provider, str],
) -> None:
    c, provider, officer = app_client
    interview = start(c, officer)
    sign_in(c, "te02@mail.aub.edu")
    url = "/api/handover-interviews/events/answers"
    assert c.post(url, json=submission(interview, "sub-x", BLK, revision=9), headers=HEADERS).status_code == 409
    blank = c.post(url, json=submission(interview, "sub-y", ""), headers=HEADERS).json()
    assert (
        blank["status"] == "done"
        and blank["answered_count"] == 0
        and blank["skipped_count"] == len(interview["questions"])
    )  # type: ignore[arg-type]
    assert provider.prompts == [] and c.get("/api/review").json() == []
    assert c.get("/api/handover-interviews/events").json()["id"] == interview["id"]
    sign_in(c, "tp01@mail.aub.edu")
    assert [i["id"] for i in c.get("/api/handover-interviews").json()] == [interview["id"]]


def test_two_officers_who_share_a_task_role_each_get_their_own_interview(
    app_client: tuple[TestClient, Provider, str], tmp_path: Path
) -> None:
    c, _, officer = app_client
    people = MemberStore(tmp_path)
    second = people.add(CLUB, "Test Logistics", "tl03@mail.aub.edu", Role.EVENTS).member_id
    people.close()
    first = start(c, officer)
    other = start(c, second)
    assert other["id"] != first["id"] and other["outgoing"]["member_id"] == second  # type: ignore[index]
    assert start(c, officer)["id"] == first["id"]
    url = "/api/handover-interviews/events"
    assert c.get(f"{url}?member_id={officer}").json()["id"] == first["id"]
    sign_in(c, "tl03@mail.aub.edu")
    assert c.get(url).json()["id"] == other["id"]
    assert c.get(f"{url}?member_id={officer}").json()["id"] == other["id"]  # an officer only ever reads their own
    sign_in(c, "te02@mail.aub.edu")
    assert c.get(url).json()["id"] == first["id"]


def test_a_second_send_while_the_first_is_being_read_is_refused_and_not_paid_for(
    app_client: tuple[TestClient, Provider, str],
) -> None:
    c, provider, officer = app_client
    interview = start(c, officer)
    sign_in(c, "te02@mail.aub.edu")
    url = "/api/handover-interviews/events/answers"
    body = submission(interview, "sub-slow", BLK)
    reading, release = threading.Event(), threading.Event()

    class Held(list[object]):
        def append(self, item: object) -> None:  # the transport records the prompt: hold the first call there
            super().append(item)
            if len(self) == 1:
                reading.set()
                release.wait(20)

    provider.prompts = Held()  # type: ignore[assignment]
    results: list[int] = []
    first = threading.Thread(target=lambda: results.append(c.post(url, json=body, headers=HEADERS).status_code))
    first.start()
    try:
        assert reading.wait(20)
        again = c.post(url, json=body, headers=HEADERS)
        assert again.status_code == 409 and "still being read" in again.json()["detail"]
    finally:
        release.set()
        first.join(30)
    assert results == [200] and len(provider.prompts) == 1
    assert c.post(url, json=body, headers=HEADERS).json()["status"] == "done"
    assert len(provider.prompts) == 1


def test_university_rules_are_never_asked_of_the_officer_even_when_old(tmp_path: Path) -> None:
    load(tmp_path, None)
    people = MemberStore(tmp_path)
    people.add(CLUB, "Test President", "tp01@mail.aub.edu", Role.PRESIDENT)
    officer = people.add(CLUB, "Test Events", "te02@mail.aub.edu", Role.EVENTS).member_id
    people.close()
    later = NOW + timedelta(days=500)
    config = ApiConfig(data_dir=tmp_path, session_secret="t", dev_login=True, cookie_secure=False)  # noqa: S106
    with TestClient(create_app(config, clock=lambda: later)) as c:
        ids = [q["id"] for q in start(c, officer)["questions"]]  # type: ignore[attr-defined]
    assert ids == ["std-contacts", "std-went-wrong", "std-in-flight"]


def test_the_fixed_questions_are_not_reported_as_a_failed_preparation(
    app_client: tuple[TestClient, Provider, str],
) -> None:
    c, _, officer = app_client
    assert start(c, officer)["preparation"] == "full"


def test_starting_puts_one_note_on_the_officers_calendar_on_the_due_date(tmp_path: Path) -> None:
    """F-385: nobody is told about a handover, so the start makes one all-day calendar note on the due date."""
    from clubops.calendar.service import CalendarSettings
    from tests.test_calendar_service import CALENDARS, KEY, FakeGoogle

    people = MemberStore(tmp_path)
    people.add(CLUB, "Test President", "tp01@mail.aub.edu", Role.PRESIDENT)
    officer = people.add(CLUB, "Test Events", "te02@mail.aub.edu", Role.EVENTS)
    people.close()
    google = FakeGoogle()
    provider = Provider()
    config = ApiConfig(
        data_dir=tmp_path,
        session_secret="t",  # noqa: S106
        dev_login=True,
        cookie_secure=False,
        calendar=CalendarSettings(CALENDARS, **KEY),
    )
    app = create_app(
        config,
        clock=lambda: NOW,
        model_client=lambda: provider.client(tmp_path),
        calendar_transport=google.transport(),
    )
    with TestClient(app) as c:
        sign_in(c, "tp01@mail.aub.edu")
        url = "/api/handover-interviews/start"
        too_far = (NOW + timedelta(days=400)).date().isoformat()
        body = {"role": "events", "member_id": officer.member_id}
        assert c.post(url, json={**body, "due": too_far}, headers=HEADERS).status_code == 422
        due = (NOW + timedelta(days=10)).date().isoformat()
        assert c.post(url, json={**body, "due": due}, headers=HEADERS).status_code == 200

        def notes() -> list[dict[str, object]]:
            return [b for b in google.bodies if "handover" in str(b.get("summary", "")).lower()]

        made = notes()
        assert made and all(due in str(n) for n in made)  # the all-day task and its 9:00 reminder, on the due date
        assert c.post(url, json={**body, "due": due}, headers=HEADERS).status_code == 200  # a repeat: no new note
        assert len(notes()) == len(made)
        interview_id = c.get("/api/handover-interviews/events").json()["id"]
        cancel = c.post("/api/handover-interviews/events/cancel", json={"interview_id": interview_id}, headers=HEADERS)
        assert cancel.status_code == 204  # F-387: the note is taken off the officer's calendar too
        assert any(method == "DELETE" for method, _ in google.writes)


def test_a_finished_interview_shows_what_was_sent_to_the_officer_and_president(
    app_client: tuple[TestClient, Provider, str],
) -> None:
    """F-386: after sending, the page could not show the answers again."""
    c, provider, officer = app_client
    interview = start(c, officer)
    assert interview["sent_answers"] == []
    provider.answers.append({"facts": [LESSON]})
    sign_in(c, "te02@mail.aub.edu")
    sent = c.post("/api/handover-interviews/events/answers", json=submission(interview, "s1", BLK), headers=HEADERS)
    assert sent.status_code == 200, sent.text
    shown = sent.json()["sent_answers"]
    assert len(shown) == 1 and shown[0]["answer"] == BLK and shown[0]["question"]
    assert c.get("/api/handover-interviews/events").json()["sent_answers"] == shown


def test_the_president_can_start_a_handover_over_until_the_role_is_handed_over(
    app_client: tuple[TestClient, Provider, str],
) -> None:
    """F-387: a handover opened by mistake had no way out."""
    c, provider, officer = app_client
    interview = start(c, officer)
    url = "/api/handover-interviews/events/cancel"
    sign_in(c, "te02@mail.aub.edu")
    assert c.post(url, json={"interview_id": interview["id"]}, headers=HEADERS).status_code == 403
    sign_in(c, "tp01@mail.aub.edu")
    assert c.post(url, json={"interview_id": "hi-events-nope"}, headers=HEADERS).status_code == 404
    assert c.post(url, json={"interview_id": interview["id"]}, headers=HEADERS).status_code == 204
    assert c.get("/api/handover-interviews/events").json() is None
    fresh = start(c, officer)  # it can be started again
    assert fresh["id"] != interview["id"]
    provider.answers.append({"facts": [LESSON]})
    sign_in(c, "te02@mail.aub.edu")
    c.post("/api/handover-interviews/events/answers", json=submission(fresh, "s1", BLK), headers=HEADERS)
    sign_in(c, "tp01@mail.aub.edu")
    assert c.post(url, json={"interview_id": fresh["id"]}, headers=HEADERS).status_code == 204  # start over
    assert c.get("/api/handover-interviews/events").json() is None
    again = start(c, officer)
    hand = {"interview_id": again["id"], "name": "New Events", "email": "ne09@mail.aub.edu"}
    invited = c.post("/api/handover-interviews/events/hand-over", json=hand, headers=HEADERS)
    assert invited.status_code == 200
    assert c.post(url, json={"interview_id": again["id"]}, headers=HEADERS).status_code == 204  # still only invited
    again = start(c, officer)
    hand = {"interview_id": again["id"], "name": "New Events", "email": "ne09@mail.aub.edu"}
    invite, token = invite_successor(c, hand)
    accept(c, token, "ne09@mail.aub.edu")
    assert c.post(f"/api/handover-invites/{invite['invite_id']}/leave", headers=HEADERS).status_code == 200
    assert c.post(url, json={"interview_id": again["id"]}, headers=HEADERS).status_code == 409  # handed over


def test_audit_handover_note_is_available_without_google(app_client: tuple[TestClient, Provider, str]) -> None:
    c, _, officer = app_client
    interview = start(c, officer)
    month = (NOW.date() + timedelta(days=7)).strftime("%Y-%m")
    notes = c.get(f"/api/calendar?month={month}").json()["items"]
    note = next(i for i in notes if i.get("link", "").startswith("/handover/interview/"))
    assert note["status"] == "open"
    assert (
        c.post(
            "/api/handover-interviews/events/cancel", json={"interview_id": interview["id"]}, headers=HEADERS
        ).status_code
        == 204
    )
    notes = c.get(f"/api/calendar?month={month}").json()["items"]
    assert next(i for i in notes if i["item_id"] == note["item_id"])["status"] == "cancelled"


def test_audit_answering_handover_completes_its_calendar_note(app_client: tuple[TestClient, Provider, str]) -> None:
    c, _, officer = app_client
    interview = start(c, officer)
    sign_in(c, "te02@mail.aub.edu")
    response = c.post(
        "/api/handover-interviews/events/answers", json=submission(interview, "audit-send", ""), headers=HEADERS
    )
    assert response.status_code == 200, response.text
    month = (NOW.date() + timedelta(days=7)).strftime("%Y-%m")
    notes = c.get(f"/api/calendar?month={month}").json()["items"]
    assert next(i for i in notes if i.get("link", "").startswith("/handover/interview/"))["status"] == "done"
