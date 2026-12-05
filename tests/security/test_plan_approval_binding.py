"""An approval puts on the calendar only the plan its approver saw (D-234, F-470, F-471).

Through the real API with synthetic members and a scripted planner: the protected action (the plan reaching the
club calendar) stays blocked when the plan changed after the approver looked, the refusal is logged, and the
president approving what is on screen still works and puts exactly those tasks on the calendar.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from tests import test_api as base
from tests.test_api import HEADERS, PLAN, Scripts, plan, sign_in
from tests.test_calendar_service import FakeGoogle
from tests.test_late_tasks import Clock, make

from clubops.api.store import ApiStore

data_dir = base.data_dir
scripts = base.scripts

PRESIDENT = "tp01@mail.aub.edu"
EVENTS_OFFICER = "te02@mail.aub.edu"


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def client(data_dir: Path, scripts: Scripts, google: FakeGoogle) -> Iterator[TestClient]:
    with make(data_dir, scripts, google, Clock()) as c:
        yield sign_in(c, PRESIDENT)


def shown(c: TestClient, event_id: str) -> dict[str, Any]:
    return dict(c.get(f"/api/events/{event_id}").json())


def approve(c: TestClient, view: dict[str, Any]) -> Any:
    body = {"revision": view["revision"], "plan_sha256": view["plan_sha256"]}
    return c.post(f"/api/events/{view['event_id']}/approve-plan", json=body, headers=HEADERS)


def calendar_ids(data_dir: Path, event_id: str) -> set[str]:
    store = ApiStore(data_dir, "running-club")
    try:
        return {i.item_id for i in store.calendar() if i.event_id == event_id}
    finally:
        store.close()


def expected_ids(view: dict[str, Any]) -> set[str]:
    """The calendar a plan approved as shown should produce: the event, each task, and the impact form for the
    impact-report task."""
    event_id = view["event_id"]
    ids = [str(t["task_id"]) for t in view["tasks"]]
    tasks = {i.removesuffix("impact-report") + "impact-form" if i.endswith("/impact-report") else i for i in ids}
    return {f"{event_id}/event", *tasks}


def refused_in_log(caplog: pytest.LogCaptureFixture, event_id: str) -> bool:
    return any(
        "approve-plan refused" in r.getMessage() and event_id in r.getMessage() and "stale_input" in r.getMessage()
        for r in caplog.records
    )


def test_a_task_added_after_the_president_looked_blocks_that_approval(
    client: TestClient, scripts: Scripts, data_dir: Path, google: FakeGoogle, caplog: pytest.LogCaptureFixture
) -> None:
    """F-470 (a) and (d): the events officer adds a task while the president has the plan open. The president's
    approval of the earlier view is refused with 409, nothing reaches the calendar or Google, and the refusal is
    logged. Reloaded, the president approves the current plan and the calendar gets exactly its tasks."""
    event_id = str(client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"])
    seen = shown(client, event_id)
    assert seen["plan_sha256"] and seen["status"] == "planned"

    sign_in(client, EVENTS_OFFICER)
    task = {
        "request_id": str(uuid4()),
        "revision": seen["revision"],
        "title": "Hand out the unseen flyers",
        "due": "2026-11-18",
        "owner_role": "events",
    }
    assert client.post(f"/api/events/{event_id}/tasks", json=task, headers=HEADERS).status_code == 200

    sign_in(client, PRESIDENT)
    changed = shown(client, event_id)
    assert changed["revision"] == seen["revision"]  # the revision alone could not tell the two plans apart
    assert changed["plan_sha256"] != seen["plan_sha256"]
    with caplog.at_level(logging.WARNING, logger="clubops.api.app"):
        stale = approve(client, seen)
    assert stale.status_code == 409 and "Reload" in stale.json()["detail"]
    assert refused_in_log(caplog, event_id)
    after = shown(client, event_id)
    assert after == changed and after["status"] == "planned" and not after.get("approved_by")
    assert calendar_ids(data_dir, event_id) == set() and google.writes == []

    current = shown(client, event_id)
    assert "Hand out the unseen flyers" in [t["title"] for t in current["tasks"]]
    approved = approve(client, current)
    assert approved.status_code == 200 and approved.json()["status"] == "approved"
    assert calendar_ids(data_dir, event_id) == expected_ids(current)


def test_a_rebuild_that_moves_due_dates_blocks_an_approval_of_the_old_plan(
    client: TestClient, scripts: Scripts, data_dir: Path, google: FakeGoogle, caplog: pytest.LogCaptureFixture
) -> None:
    """F-471 (b): a rule's notice period changes and the plan is rebuilt. The event revision stays the same but the
    OSA proposal is due earlier. Approving the view from before the rebuild is refused; nothing changes."""
    event_id = str(client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"])
    seen = shown(client, event_id)
    rule = next(k for k in client.get("/api/knowledge").json() if k["item_id"] == "kh-aub-proposal")
    edit = {"text": rule["statement"], "lead_time_days": 21}
    assert client.post("/api/knowledge/kh-aub-proposal/edit", json=edit, headers=HEADERS).status_code == 200
    scripts.queue.append(PLAN[1:])
    run = client.post(f"/api/events/{event_id}/rebuild", headers=HEADERS).json()
    assert client.get(f"/api/runs/{run['run_id']}").json()["status"] == "done"
    rebuilt = shown(client, event_id)
    assert rebuilt["revision"] == seen["revision"] and not rebuilt["plan_outdated"]
    due = {t["task_id"]: t["due"] for t in seen["tasks"]}
    assert any(due.get(t["task_id"]) != t["due"] for t in rebuilt["tasks"])  # a due date moved
    assert rebuilt["plan_sha256"] != seen["plan_sha256"]

    with caplog.at_level(logging.WARNING, logger="clubops.api.app"):
        stale = approve(client, seen)
    assert stale.status_code == 409
    assert refused_in_log(caplog, event_id)
    assert shown(client, event_id) == rebuilt
    assert calendar_ids(data_dir, event_id) == set() and google.writes == []

    assert approve(client, rebuilt).status_code == 200
    assert calendar_ids(data_dir, event_id) == expected_ids(rebuilt)


def test_an_approval_needs_the_hash_and_a_made_up_one_is_refused(client: TestClient, scripts: Scripts) -> None:
    """D-234: the revision alone is no longer enough, and a well-formed hash of something else is refused."""
    event_id = str(client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"])
    view = shown(client, event_id)
    url = f"/api/events/{event_id}/approve-plan"
    assert client.post(url, json={"revision": view["revision"]}, headers=HEADERS).status_code == 422
    forged = {"revision": view["revision"], "plan_sha256": "0" * 64}
    assert client.post(url, json=forged, headers=HEADERS).status_code == 409
    assert shown(client, event_id)["status"] == "planned"


def test_approving_the_same_plan_twice_changes_nothing_the_second_time(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    """A double click or a retry after a lost reply: the second approval of the same content is accepted and the
    calendar keeps one copy of each item (stable ids)."""
    event_id = str(client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"])
    view = shown(client, event_id)
    assert approve(client, view).status_code == 200
    first = calendar_ids(data_dir, event_id)
    assert approve(client, view).status_code == 200
    assert calendar_ids(data_dir, event_id) == first == expected_ids(view)
