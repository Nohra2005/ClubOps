"""Handover overview: open work per role and thin knowledge, read-only and club-isolated (F-670)."""

from datetime import UTC, date, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from clubops.api.app import ApiConfig, create_app
from clubops.api.handover_overview import overview
from clubops.api.security import MemberStore
from clubops.contracts.common import Role
from clubops.contracts.knowhow import ItemStatus, VerifyDecision, VerifyRequest
from clubops.knowhow.backends import open_club_store_backend
from clubops.knowhow.store import KnowHowStore
from tests.factories import CLUB, NOW, actor, item, proposal

TODAY = date(2026, 12, 3)
VERIFIED = {"status": ItemStatus.VERIFIED, "verified_by": "m-synthetic", "verified_at": NOW}
HEADERS = {"X-Requested-With": "ClubOps"}


def event(event_id: str, status: str = "approved", start: str = "2026-12-10T10:00") -> dict[str, str]:
    return {"event_id": event_id, "title": f"Event {event_id}", "start": start, "status": status}


def task(event_id: str, n: int, owner: str, state: str = "todo", **extra: str) -> dict[str, str]:
    return {
        "task_id": f"{event_id}/t{n}",
        "event_id": event_id,
        "title": f"Task {n}",
        "due": "2026-12-05",
        "owner_role": owner,
        "state": state,
        **extra,
    }


def test_open_work_moves_with_the_role_and_done_or_cancelled_work_does_not() -> None:
    events = [event("a"), event("gone", "cancelled"), event("old", "closed")]
    tasks = [
        task("a", 1, "events"),
        task("a", 2, "events", requirement_id="osa-form"),
        task("a", 3, "events", "done"),
        task("a", 4, "treasurer", "overdue"),
        task("gone", 1, "events"),
        task("old", 1, "events"),
    ]
    out = overview([(Role.EVENTS, "Events"), (Role.TREASURER, "Treasurer")], events, tasks, [], TODAY)
    events_row, treasurer = out["roles"]
    assert [t["task_id"] for t in events_row["tasks"]] == ["a/t1"]
    assert [t["task_id"] for t in events_row["approvals"]] == ["a/t2"]
    assert [e["event_id"] for e in events_row["events"]] == ["a"]
    assert [t["state"] for t in treasurer["tasks"]] == ["overdue"]


def test_a_role_with_no_role_specific_knowledge_needs_an_interview() -> None:
    known = [item(f"kh-fact-{n}", title=f"Events fact {n}", tags=["events"], **VERIFIED) for n in range(3)]
    expiring = item("kh-soon", title="Venue contact", tags=["treasurer"], valid_to=date(2026, 12, 20), **VERIFIED)
    out = overview(
        [(Role.EVENTS, "Events"), (Role.TREASURER, "Treasurer"), (Role.SECRETARY, "Secretary")],
        [],
        [],
        [*known, expiring],
        TODAY,
    )
    by_role = {r["role"]: r for r in out["roles"]}
    assert overview([(Role.EVENTS, "Events")], [], [], known, TODAY)["roles"][0]["needs_interview"] is False
    assert by_role["secretary"]["knowledge"]["count"] == 0 and by_role["secretary"]["needs_interview"] is True
    assert by_role["treasurer"]["knowledge"]["expiring"][0]["days_left"] == 17


def test_the_endpoint_needs_sign_in_and_never_shows_another_clubs_work(tmp_path: Path) -> None:
    people = MemberStore(tmp_path)
    people.add(CLUB, "Synthetic President", "president@example.com", Role.PRESIDENT)
    people.add("asme", "Other President", "other@example.com", Role.PRESIDENT)
    people.close()
    store = KnowHowStore(open_club_store_backend(tmp_path, CLUB))
    proposed = proposal(item(title="Synthetic president fact", statement="PRIVATE FACT", tags=["president"]))
    store.submit(proposed)
    store.verify(VerifyRequest(proposal=proposed, decision=VerifyDecision.ACCEPT), actor(), NOW)
    store.close()
    config = ApiConfig(tmp_path, "synthetic-secret", dev_login=True, cookie_secure=False)
    with TestClient(create_app(config, clock=lambda: datetime(2026, 12, 3, tzinfo=UTC))) as client:
        assert client.get("/api/handover-overview").status_code == 401
        client.post("/api/auth/dev", json={"email": "president@example.com"}, headers=HEADERS)
        mine = client.get("/api/handover-overview").json()
        assert [r["role"] for r in mine["roles"]] == ["president"]
        assert mine["roles"][0]["knowledge"]["count"] == 1
        client.post("/api/auth/dev", json={"email": "other@example.com"}, headers=HEADERS)
        other = client.get("/api/handover-overview")
        assert other.json()["roles"][0]["knowledge"]["count"] == 0
        assert "PRIVATE FACT" not in other.text
