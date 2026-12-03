"""C-55: the handover interview. Questions need no model; answers reach Review once, from the assigned officer only."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from clubops.api.app import ApiConfig, create_app
from clubops.api.security import MemberStore
from clubops.contracts.common import Role
from tests.factories import CLUB
from tests.test_learning import BLK, LESSON, NOW, Provider

HEADERS = {"X-Requested-With": "ClubOps"}


@pytest.fixture
def app_client(tmp_path: Path) -> Iterator[tuple[TestClient, Provider, str]]:
    people = MemberStore(tmp_path)
    people.add(CLUB, "Test President", "tp01@mail.aub.edu", Role.PRESIDENT)
    officer = people.add(CLUB, "Test Events", "te02@mail.aub.edu", Role.EVENTS)
    people.close()
    provider = Provider()
    config = ApiConfig(data_dir=tmp_path, session_secret="t", dev_login=True, cookie_secure=False)  # noqa: S106
    with TestClient(create_app(config, clock=lambda: NOW, model_client=lambda: provider.client(tmp_path))) as c:
        yield c, provider, officer.member_id


def sign_in(c: TestClient, email: str) -> None:
    assert c.post("/api/auth/dev", json={"email": email}, headers=HEADERS).status_code == 200


def start(c: TestClient, officer: str) -> dict[str, object]:
    sign_in(c, "tp01@mail.aub.edu")
    r = c.post("/api/handover-interviews/start", json={"role": "events", "member_id": officer}, headers=HEADERS)
    assert r.status_code == 200, r.text
    return dict(r.json())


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
