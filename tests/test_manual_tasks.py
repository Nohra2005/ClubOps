"""J-32: members' own tasks, club-only task roles and restoring dismissed tasks. Synthetic cabinet and events only;
the planner is scripted and a fake Google stands in for the real one."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from clubops.agent.planner import EventFacts, Tool
from clubops.api.roles import ClubRoles
from clubops.api.security import MemberStore
from clubops.api.store import ApiStore
from clubops.contracts.calendar import CalendarItem
from clubops.contracts.common import Role
from tests import test_api as base
from tests.test_api import HEADERS, PLAN, Scripts, plan, sign_in, step
from tests.test_calendar_service import FakeGoogle
from tests.test_late_tasks import Clock, make

data_dir = base.data_dir
scripts = base.scripts


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def client(data_dir: Path, scripts: Scripts, google: FakeGoogle) -> Iterator[TestClient]:
    with make(data_dir, scripts, google, Clock()) as c:
        yield sign_in(c)


def new_event(c: TestClient, scripts: Scripts) -> str:
    return str(c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"])


def detail(c: TestClient, event_id: str) -> dict[str, Any]:
    return dict(c.get(f"/api/events/{event_id}").json())


def body(c: TestClient, event_id: str, **changed: Any) -> dict[str, Any]:
    return {
        "request_id": str(uuid4()),
        "revision": base.revision(c, event_id),
        "title": "Collect the banner",
        "due": "2026-11-18",
        "owner_role": "secretary",
        **changed,
    }


def add(c: TestClient, event_id: str, payload: dict[str, Any]) -> Any:
    return c.post(f"/api/events/{event_id}/tasks", json=payload, headers=HEADERS)


def approve(c: TestClient, event_id: str) -> None:
    reply = c.post(
        f"/api/events/{event_id}/approve-plan", json={"revision": base.revision(c, event_id)}, headers=HEADERS
    )
    assert reply.status_code == 200, reply.text


def items(data_dir: Path) -> dict[str, CalendarItem]:
    store = ApiStore(data_dir, "running-club")
    try:
        return {i.item_id: i for i in store.calendar()}
    finally:
        store.close()


def manual(c: TestClient, event_id: str) -> list[dict[str, Any]]:
    return [t for t in detail(c, event_id)["tasks"] if t.get("manual")]


def test_repeating_a_request_adds_one_task_and_a_changed_one_is_refused(client: TestClient, scripts: Scripts) -> None:
    """F-424: a double click or a retry after a lost reply must not add the task twice."""
    event_id = new_event(client, scripts)
    before = detail(client, event_id)["task_count"]
    payload = body(client, event_id, title="  Collect   the banner ")
    first, again = add(client, event_id, payload), add(client, event_id, payload)
    assert first.status_code == again.status_code == 200 and first.json() == again.json()
    assert first.json()["title"] == "Collect the banner" and first.json()["owner_role"] == "secretary"
    assert first.json()["manual"] is True and first.json()["state"] == "todo"
    assert detail(client, event_id)["task_count"] == before + 1
    clash = add(client, event_id, {**payload, "title": "Something else"})
    assert clash.status_code == 409 and "already saved" in clash.json()["detail"]
    assert [t["title"] for t in manual(client, event_id)] == ["Collect the banner"]


def test_a_stale_revision_is_refused_but_a_saved_task_can_still_be_retried(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    event_id = new_event(client, scripts)
    saved = body(client, event_id)
    assert add(client, event_id, saved).status_code == 200
    stale = body(client, event_id, title="Written on the old page")
    client.patch(f"/api/events/{event_id}", json={"fields": {"has_prizes": "yes"}}, headers=HEADERS)
    refused = add(client, event_id, stale)
    assert refused.status_code == 409 and "Reload" in refused.json()["detail"]
    assert add(client, event_id, saved).status_code == 200  # the same request: it was already saved
    assert [t["title"] for t in manual(client, event_id)] == ["Collect the banner"]
    assert add(client, event_id, body(client, event_id, title="Written on the new page")).status_code == 200
    assert items(data_dir) == {}  # the plan is outdated: nothing goes to the calendar


def test_nothing_reaches_the_calendar_until_the_plan_is_approved(
    client: TestClient, scripts: Scripts, data_dir: Path, google: FakeGoogle
) -> None:
    event_id = new_event(client, scripts)
    task = add(client, event_id, body(client, event_id)).json()
    assert items(data_dir) == {} and google.writes == []
    approve(client, event_id)
    item = items(data_dir)[task["task_id"]]
    assert item.title == f"Campus fun run [{event_id[-6:]}]: Collect the banner"
    assert item.owner_role == Role.SECRETARY and str(item.status) == "open"
    assert any(b.get("summary") == item.title for b in google.bodies)


def test_a_task_added_after_approval_is_synced_alone(
    client: TestClient, scripts: Scripts, data_dir: Path, google: FakeGoogle
) -> None:
    """Only the new item is written: a full re-sync would move past tasks and cancel late-task notes (F-426)."""
    event_id = new_event(client, scripts)
    approve(client, event_id)
    before = items(data_dir)
    google.bodies.clear()
    payload = body(client, event_id)
    task = add(client, event_id, payload).json()
    after = items(data_dir)
    assert set(after) - set(before) == {task["task_id"]}
    assert {k: after[k] for k in before} == before
    title = f"Campus fun run [{event_id[-6:]}]: Collect the banner"
    assert after[task["task_id"]].title == title
    assert any(b.get("summary") == title for b in google.bodies)
    assert all("Collect the banner" in str(b.get("summary")) for b in google.bodies)
    assert add(client, event_id, payload).status_code == 200 and items(data_dir) == after


def test_manual_tasks_survive_a_rebuild_and_wait_for_the_new_approval(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    """F-425: the planner replaces its own plan; a member's task keeps its state and owner."""
    event_id = new_event(client, scripts)
    kept = add(client, event_id, body(client, event_id)).json()
    approve(client, event_id)
    client.patch(f"/api/tasks/{kept['task_id']}", json={"state": "done"}, headers=HEADERS)
    client.patch(f"/api/tasks/{kept['task_id']}", json={"owner_role": "treasurer"}, headers=HEADERS)
    approve(client, event_id)

    scripts.queue.append(PLAN)
    run = client.post(f"/api/events/{event_id}/rebuild", headers=HEADERS)
    assert run.status_code == 202
    assert client.get(f"/api/runs/{run.json()['run_id']}").json()["status"] == "done"
    assert detail(client, event_id)["status"] == "planned"  # the rebuilt plan is not approved yet
    (survivor,) = manual(client, event_id)
    assert (survivor["task_id"], survivor["state"], survivor["owner_role"]) == (kept["task_id"], "done", "treasurer")

    before = items(data_dir)
    late = add(client, event_id, body(client, event_id, title="Added before re-approval")).json()
    assert items(data_dir) == before  # no calendar write for an unapproved plan
    approve(client, event_id)
    after = items(data_dir)
    assert str(after[kept["task_id"]].status) == "done"
    assert str(after[late["task_id"]].status) == "open"
    assert len(manual(client, event_id)) == 2  # approving did not copy them into the plan


def test_a_run_that_stops_for_a_question_keeps_the_manual_tasks(client: TestClient, scripts: Scripts) -> None:
    event_id = new_event(client, scripts)
    add(client, event_id, body(client, event_id))
    scripts.queue.append([step(Tool.ASK_USER, question="Which venue?")])
    run_id = client.post(f"/api/events/{event_id}/rebuild", headers=HEADERS).json()["run_id"]
    assert len(manual(client, event_id)) == 1
    scripts.queue.append(PLAN)
    after = client.post(f"/api/runs/{run_id}/answer", json={"text": "Green Field"}, headers=HEADERS).json()
    assert after["status"] == "done" and len(manual(client, event_id)) == 1


def test_a_draft_event_without_a_plan_takes_manual_tasks(client: TestClient, scripts: Scripts, data_dir: Path) -> None:
    run_id = plan(client, scripts, [step(Tool.ASK_USER, question="What day is it?", question_keys=["start"])])
    scripts.queue.append([step(Tool.UPDATE_EVENT, facts=EventFacts(title="Fun run")), step(Tool.PLAN_TASKS)])
    done = client.post(f"/api/runs/{run_id}/answer", json={"text": "Not sure"}, headers=HEADERS).json()
    event_id = done["event_id"]
    task = add(client, event_id, body(client, event_id)).json()
    assert detail(client, event_id)["task_count"] == 1 and items(data_dir) == {}
    url = f"/api/tasks/{task['task_id']}"
    assert client.patch(url, json={"needed": False}, headers=HEADERS).json()["not_needed"] is True
    assert "not_needed" not in client.patch(url, json={"needed": True}, headers=HEADERS).json()
    assert client.delete(f"/api/events/{event_id}", headers=HEADERS).status_code == 204
    store = ApiStore(data_dir, "running-club")
    try:
        rows = store._db.execute("SELECT * FROM api_manual_tasks").fetchall()
    finally:
        store.close()
    assert rows == []


@pytest.mark.parametrize("own", [True, False], ids=["manual", "planned"])
def test_a_dismissed_task_comes_back_with_its_state_and_owner(
    client: TestClient, scripts: Scripts, data_dir: Path, own: bool
) -> None:
    event_id = new_event(client, scripts)
    approve(client, event_id)
    if own:
        task = add(client, event_id, body(client, event_id)).json()
    else:
        task = next(t for t in detail(client, event_id)["tasks"] if t["task_id"].endswith("/announcement"))
    url = f"/api/tasks/{task['task_id']}"
    client.patch(url, json={"state": "done", "owner_role": "treasurer"}, headers=HEADERS)
    gone = client.patch(url, json={"needed": False}, headers=HEADERS).json()
    assert gone["not_needed"] is True and (gone["state"], gone["owner_role"]) == ("done", "treasurer")
    assert str(items(data_dir)[task["task_id"]].status) == "cancelled"
    back = client.patch(url, json={"needed": True}, headers=HEADERS).json()
    assert "not_needed" not in back and (back["state"], back["owner_role"]) == ("done", "treasurer")
    assert str(items(data_dir)[task["task_id"]].status) == "done"


def test_retrying_the_add_of_a_dismissed_task_does_not_bring_it_back(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    event_id = new_event(client, scripts)
    approve(client, event_id)
    payload = body(client, event_id)
    task = add(client, event_id, payload).json()
    client.patch(f"/api/tasks/{task['task_id']}", json={"needed": False}, headers=HEADERS)
    assert add(client, event_id, payload).json()["not_needed"] is True
    assert str(items(data_dir)[task["task_id"]].status) == "cancelled"


def other_club_role(data_dir: Path) -> None:
    """Another club defines a sponsorship role; that must not open it to this one."""
    people = MemberStore(data_dir)
    roles = ClubRoles(data_dir, people)
    roles.seed("asme")
    roles.create("asme", "Partnerships", ["tasks"], Role.SPONSORSHIP)
    roles.close()
    people.close()


@pytest.mark.parametrize("role", ["sponsorship", "adviser", "member"])
def test_a_role_the_club_does_not_define_is_refused(
    client: TestClient, scripts: Scripts, data_dir: Path, role: str
) -> None:
    """F-423: every cabinet role was offered and accepted, whichever roles the club had."""
    other_club_role(data_dir)
    event_id = new_event(client, scripts)
    refused = add(client, event_id, body(client, event_id, owner_role=role))
    assert refused.status_code == 422 and "this club" in refused.json()["detail"]
    assert manual(client, event_id) == []
    task = detail(client, event_id)["tasks"][0]
    changed = client.patch(f"/api/tasks/{task['task_id']}", json={"owner_role": role}, headers=HEADERS)
    assert changed.status_code == 422
    assert detail(client, event_id)["tasks"][0]["owner_role"] == task["owner_role"]


def test_a_club_defined_custom_role_is_accepted_and_another_club_cannot_reach_the_event(
    client: TestClient, scripts: Scripts
) -> None:
    event_id = new_event(client, scripts)
    made = client.post(
        "/api/roles", json={"name": "Partnerships", "features": [], "task_label": "sponsorship"}, headers=HEADERS
    )
    assert made.status_code == 201, made.text
    payload = body(client, event_id, owner_role="sponsorship")
    task = add(client, event_id, payload).json()
    assert task["owner_role"] == "sponsorship"
    sign_in(client, "op04@mail.aub.edu")  # the other club's president
    assert add(client, event_id, {**payload, "request_id": str(uuid4())}).status_code == 404
    assert client.patch(f"/api/tasks/{task['task_id']}", json={"needed": False}, headers=HEADERS).status_code == 404


def test_who_cannot_add_and_what_is_refused(client: TestClient, scripts: Scripts, data_dir: Path) -> None:
    event_id = new_event(client, scripts)
    assert add(client, event_id, body(client, event_id, title="   ")).status_code == 422
    assert add(client, event_id, body(client, event_id, title="x" * 201)).status_code == 422
    for due in ("9999-12-31", "2000-01-01"):  # a far date would break the calendar's all-day end (F-428)
        assert add(client, event_id, body(client, event_id, due=due)).status_code == 422
    assert add(client, event_id, body(client, event_id, request_id="not-a-uuid")).status_code == 422
    assert add(client, "ev-missing", body(client, event_id)).status_code == 404
    payload = body(client, event_id)
    sign_in(client, "ta03@aub.edu.lb")
    assert client.post(f"/api/events/{event_id}/tasks", json=payload, headers=HEADERS).status_code == 403
    sign_in(client)
    approve(client, event_id)
    client.post(f"/api/events/{event_id}/cancel", headers=HEADERS)
    refused = add(client, event_id, payload)
    assert refused.status_code == 409 and "cancelled" in refused.json()["detail"]
    assert manual(client, event_id) == []
