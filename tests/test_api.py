"""The HTTP API (T-22): sign-in, club separation, the plan -> approve -> calendar flow, knowledge, review,
cabinet. A scripted model stands in for the real one. Synthetic people and events only."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from scripts.load_rulebook import load

from clubops.agent.planner import EventFacts, NextStep, Planner, RunState, Tool
from clubops.api import views
from clubops.api.app import ApiConfig, create_app
from clubops.api.security import MemberStore
from clubops.api.setup import QUESTIONS
from clubops.api.store import ApiStore
from clubops.capabilities.runner import Usage
from clubops.contracts.common import Money, Role
from clubops.contracts.event import Admission, AttendanceRange, Audience, EventType, Funding, Venue, VenueKind
from clubops.knowhow.directory import Directory
from clubops.knowhow.store import KnowHowStore
from clubops.model.budget import Budget
from clubops.reports.live_inventory import inventory_metrics
from tests.factories import contact_fact, item, proposal, quoted, source

NOW = datetime(2026, 10, 1, 9, 0, tzinfo=UTC)
START = datetime(2026, 11, 20, 14, 0, tzinfo=UTC)  # 16:00 in Beirut
HEADERS = {"X-Requested-With": "ClubOps"}


def step(tool: Tool, **kw: Any) -> NextStep:
    return NextStep(tool=tool, say=kw.pop("say", f"doing {tool}"), **kw)


FACTS = EventFacts(
    title="Campus fun run",
    event_type=EventType.SPORT,
    start=START,
    end=START.replace(hour=17),
    venue=Venue(kind=VenueKind.GREEN_FIELD, name="Green Field"),
    audience=Audience.AUB_AND_GUESTS,
    has_prizes=False,
    has_catering=False,
    expected_attendance=AttendanceRange(low=20, high=40),  # the rest of what the OSA proposal needs (D-276)
    admission=Admission.FREE,
    funding=[Funding.NO_EXPENSES],
    estimated_budget=Money(amount=Decimal(0), currency="USD"),  # every Edit details field is filled (F-645)
    needs_materials=False,
    sdgs=["SDG 3: Good Health and Well-Being"],  # chosen, so the SDG check at finish does not ask (F-637)
)
PLAN = [
    step(Tool.UPDATE_EVENT, facts=FACTS),
    step(Tool.CHECK_RULES),
    step(Tool.PLAN_TASKS),
    step(Tool.FINISH),
    step(Tool.FINISH),  # the self-check asks twice about what the rulebook leaves open (D-276);
    step(Tool.FINISH),  # the cabinet can't know here, so the plan finishes and open points are plan notes (F-592)
]


class Script:
    def __init__(self, steps: list[NextStep], prompts: list[str] | None = None) -> None:
        self.steps = list(steps)
        self.prompts = prompts if prompts is not None else []

    def __call__(self, prompt: str, budget: Budget) -> NextStep:
        self.prompts.append(prompt)
        budget.check()
        budget.charge(Usage(cost_usd=Decimal("0.001")))
        return quoted(self.steps.pop(0), prompt)


class Scripts:
    """One script per agent run, in order."""

    def __init__(self) -> None:
        self.queue: list[list[NextStep]] = []
        self.prompts: list[str] = []  # every planner prompt, in order

    def factory(self) -> Callable[[KnowHowStore, Directory, Callable[[RunState], None]], Planner]:
        def make(store: KnowHowStore, directory: Directory, on_step: Callable[[RunState], None]) -> Planner:
            return Planner(
                Script(self.queue.pop(0) if self.queue else [], self.prompts), store, directory, on_step=on_step
            )

        return make


@pytest.fixture
def scripts() -> Scripts:
    return Scripts()


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    load(tmp_path, None)  # the AUB rulebook, as in production
    people = MemberStore(tmp_path)
    people.add("running-club", "Test President", "tp01@mail.aub.edu", Role.PRESIDENT)
    people.add("running-club", "Test Events", "te02@mail.aub.edu", Role.EVENTS)
    people.add("running-club", "Test Adviser", "ta03@aub.edu.lb", Role.ADVISER)
    people.add("asme", "Other President", "op04@mail.aub.edu", Role.PRESIDENT)
    people.close()
    return tmp_path


def google(email: str, aud: str = "client-123") -> httpx.MockTransport:
    def handle(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"aud": aud, "email": email, "email_verified": "true"})

    return httpx.MockTransport(handle)


def make_client(data_dir: Path, scripts: Scripts, **kw: Any) -> TestClient:
    config = ApiConfig(
        data_dir=data_dir,
        session_secret="test-secret",  # noqa: S106 (test only)
        dev_login=True,
        cookie_secure=False,
        google_client_id="client-123",
    )
    return TestClient(create_app(config, scripts.factory(), clock=lambda: NOW, **kw))


@pytest.fixture
def client(data_dir: Path, scripts: Scripts) -> Iterator[TestClient]:
    with make_client(data_dir, scripts) as c:
        yield c


def sign_in(c: TestClient, email: str = "tp01@mail.aub.edu") -> TestClient:
    r = c.post("/api/auth/dev", json={"email": email}, headers=HEADERS)
    assert r.status_code == 200, r.text
    return c


def plan(c: TestClient, scripts: Scripts, steps: list[NextStep] = PLAN) -> str:
    scripts.queue.append(steps)
    r = c.post("/api/events/plan", json={"description": "Fun run on Green Field, open to friends"}, headers=HEADERS)
    assert r.status_code == 202, r.text
    return str(r.json()["run_id"])


def approval_rows(data_dir: Path, event_id: str) -> list[dict[str, Any]]:
    """The rule approvals behind a saved plan. The web page gets them only as tasks and plan notes (D-304)."""
    store = ApiStore(data_dir, "running-club")
    try:
        event = store.event(event_id)
        assert event is not None
        return views.approvals(event, {}, store.approval_statuses(event_id), NOW.date())
    finally:
        store.close()


def revision(c: TestClient, event_id: str) -> int:
    """The event's current revision, which approval names. Open points never block approval (F-592)."""
    return int(c.get(f"/api/events/{event_id}").json()["revision"])


def approval(c: TestClient, event_id: str, revision: int | None = None, **extra: Any) -> dict[str, Any]:
    """What the approver's screen sends: the revision (by default the current one) and the `plan_sha256` of the plan
    as shown now (D-234). An outdated plan shows no hash; any well-formed one then gets the revision's 409."""
    shown = c.get(f"/api/events/{event_id}").json()
    return {
        "revision": shown["revision"] if revision is None else revision,
        "plan_sha256": shown.get("plan_sha256") or "0" * 64,
        **extra,
    }


# -------------------------------------------------------------- sign-in


def test_nothing_is_readable_without_signing_in(client: TestClient) -> None:
    for path in ("/api/me", "/api/events", "/api/knowledge", "/api/review", "/api/cabinet", "/api/usage"):
        assert client.get(path).status_code == 401


def test_changes_need_the_clubops_header(client: TestClient) -> None:
    sign_in(client)
    assert client.post("/api/events/plan", json={"description": "A run"}).status_code == 403


def test_google_sign_in_matches_the_cabinet_list(data_dir: Path, scripts: Scripts) -> None:
    with make_client(data_dir, scripts, google_transport=google("te02@mail.aub.edu")) as c:
        r = c.post("/api/auth/google", json={"credential": "x" * 20}, headers=HEADERS)
        assert r.status_code == 200 and r.json()["role"] == "events"
        assert c.get("/api/me").json()["user"]["email"] == "te02@mail.aub.edu"
    with make_client(data_dir, scripts, google_transport=google("stranger@mail.aub.edu")) as c:
        assert c.post("/api/auth/google", json={"credential": "x" * 20}, headers=HEADERS).status_code == 403
    with make_client(data_dir, scripts, google_transport=google("te02@mail.aub.edu", aud="someone-else")) as c:
        assert c.post("/api/auth/google", json={"credential": "x" * 20}, headers=HEADERS).status_code == 403


def test_a_forged_cookie_is_refused(client: TestClient) -> None:
    client.cookies.set("clubops_session", "eyJtIjoibS10ZXN0In0.forged")
    assert client.get("/api/me").status_code == 401


def test_dev_sign_in_is_off_in_production(data_dir: Path, scripts: Scripts) -> None:
    config = ApiConfig(data_dir=data_dir, session_secret="s", dev_login=False)  # noqa: S106
    with TestClient(create_app(config, scripts.factory())) as c:
        assert c.post("/api/auth/dev", json={"email": "tp01@mail.aub.edu"}, headers=HEADERS).status_code == 404


# ------------------------------------------------------- plan and approve


def test_plan_then_approve_sends_the_tasks_to_the_calendar(client: TestClient, scripts: Scripts) -> None:
    sign_in(client)
    run_id = plan(client, scripts)
    run = client.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "done" and [s["tool"] for s in run["steps"]][-1] == "finish"
    event_id = run["event_id"]

    events = client.get("/api/events").json()
    assert [e["event_id"] for e in events] == [event_id]
    assert events[0]["status"] == "planned" and not events[0]["plan_outdated"]

    detail = client.get(f"/api/events/{event_id}").json()
    assert detail["fields"]["time"] == "16:00" and detail["fields"]["venue"] == "Green Field"
    assert "approvals" not in detail  # one list: each approval is its task (D-304, F-607)
    names = {t.get("requirement_id") for t in detail["tasks"]}
    assert {"osa-proposal", "hostler-booking"} <= names
    task = next(t for t in detail["tasks"] if t["requirement_id"] == "osa-proposal")
    assert task["due"] == "2026-11-06" and task["source"]["item_id"] == "kh-aub-proposal"

    assert (
        client.post(
            f"/api/events/{event_id}/approve-plan", json=approval(client, event_id, 99), headers=HEADERS
        ).status_code
        == 409
    )
    # F-592: a rule left open is a plan note, not a blocker; the old "Before you approve" box is gone
    assert detail["plan_notes"] and "before_approval" not in detail
    approved = client.post(
        f"/api/events/{event_id}/approve-plan", json=approval(client, event_id, detail["revision"]), headers=HEADERS
    )
    assert approved.status_code == 200 and approved.json()["status"] == "approved"
    november = client.get("/api/calendar?month=2026-11").json()["items"]
    assert any(i["item_id"] == f"{event_id}/event" for i in november)
    assert any(i["item_id"] == f"{event_id}/impact-form" for i in november)


def test_renaming_and_rescheduling_an_approved_event_updates_the_existing_calendar(
    client: TestClient, scripts: Scripts
) -> None:
    sign_in(client)
    run_id = plan(client, scripts)
    event_id = client.get(f"/api/runs/{run_id}").json()["event_id"]
    url = f"/api/events/{event_id}"
    detail = client.get(url).json()
    before = client.post(
        f"{url}/approve-plan", json=approval(client, event_id, detail["revision"]), headers=HEADERS
    ).json()

    renamed = client.patch(url, json={"fields": {"title": "Evening Club Run"}}, headers=HEADERS).json()
    assert renamed["status"] == "approved" and not renamed["plan_outdated"]
    assert renamed["tasks"] == before["tasks"]
    same = client.patch(url, json={"fields": {"title": " Evening Club Run "}}, headers=HEADERS).json()
    assert same["revision"] == renamed["revision"]

    for day in ("2026-11-18", "2026-11-19"):
        moved = client.patch(url, json={"fields": {"date": day, "time": "17:00"}}, headers=HEADERS).json()
        assert not moved["plan_outdated"] and moved["status"] == "approved"
        assert moved["fields"]["date"] == day
        assert {task["task_id"] for task in moved["tasks"]} == {task["task_id"] for task in before["tasks"]}
        items = client.get("/api/calendar?month=2026-11").json()["items"]
        [event_item] = [item for item in items if item["item_id"] == f"{event_id}/event"]
        assert event_item["title"] == "Evening Club Run" and event_item["date"] == day
    proposal = next(task for task in moved["tasks"] if task["requirement_id"] == "osa-proposal")
    assert proposal["due"] == "2026-11-05"
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "done"


def test_unnamed_event_gets_a_title_when_planning_finishes(client: TestClient, scripts: Scripts) -> None:
    sign_in(client)
    facts = FACTS.model_copy(update={"title": None})
    run_id = plan(client, scripts, [step(Tool.UPDATE_EVENT, facts=facts), *PLAN[1:], step(Tool.FINISH)])
    run = client.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "done"
    detail = client.get(f"/api/events/{run['event_id']}").json()
    assert detail["title"] == detail["fields"]["title"] == "Sport"


def test_a_run_waits_for_an_answer_then_carries_on(client: TestClient, scripts: Scripts) -> None:
    sign_in(client)
    run_id = plan(client, scripts, [step(Tool.ASK_USER, question="Which day?")])
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "waiting_for_user"
    scripts.queue.append(PLAN)
    after = client.post(f"/api/runs/{run_id}/answer", json={"text": "20 November"}, headers=HEADERS).json()
    assert after["status"] == "done"
    assert len(client.get("/api/events").json()) == 1
    metrics = client.get("/api/usage").json()["run_metrics"]
    # ask, three steps, then finish refused twice for the open rule before it is accepted (F-592)
    assert metrics["successful_plans"] == 1 and metrics["planner_steps"] == 7
    assert metrics["cost_usd"] == pytest.approx(0.007)


def test_a_vague_event_without_a_day_is_saved_as_a_draft_and_can_be_deleted(
    client: TestClient, scripts: Scripts
) -> None:
    """F-626: asked for the day, the cabinet gave none. The event is saved as a draft with no plan and the day as a
    plan note, never a made-up date; with no directory record it can still be deleted."""
    sign_in(client)
    run_id = plan(client, scripts, [step(Tool.ASK_USER, question="What day is it?", question_keys=["start"])])
    scripts.queue.append([step(Tool.UPDATE_EVENT, facts=EventFacts(title="Fun run")), step(Tool.PLAN_TASKS)])
    after = client.post(f"/api/runs/{run_id}/answer", json={"text": "Not sure yet"}, headers=HEADERS).json()
    assert after["status"] == "done" and after["event_id"]
    [row] = client.get("/api/events").json()
    assert row["status"] == "draft" and row["start"] == "" and row["plan_outdated"]
    detail = client.get(f"/api/events/{after['event_id']}").json()
    assert any("day" in n for n in detail["plan_notes"])
    assert client.delete(f"/api/events/{after['event_id']}", headers=HEADERS).status_code == 204
    assert client.get("/api/events").json() == []


def test_editing_the_event_makes_the_plan_outdated(client: TestClient, scripts: Scripts) -> None:
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    edited = client.patch(f"/api/events/{event_id}", json={"fields": {"has_prizes": "yes"}}, headers=HEADERS).json()
    assert edited["plan_outdated"] and edited["fields"]["has_prizes"] == "yes"
    r = client.post(
        f"/api/events/{event_id}/approve-plan", json=approval(client, event_id, edited["revision"]), headers=HEADERS
    )
    assert r.status_code == 409  # the plan is for the old details


def test_approve_needs_every_edit_box_field_filled(client: TestClient, scripts: Scripts) -> None:
    """F-645: a plan could be approved with the proposal's details still Missing or "Not confirmed yet". Approve now
    needs every Edit details field; an explicit "no", 0 or "None" is an answer."""
    sign_in(client)
    open_facts = FACTS.model_copy(update={"estimated_budget": None, "has_prizes": None})
    run = client.get(f"/api/runs/{plan(client, scripts, [step(Tool.UPDATE_EVENT, facts=open_facts), *PLAN[1:]])}")
    event_id = run.json()["event_id"]
    url = f"/api/events/{event_id}"
    detail = client.get(url).json()
    # no partner clubs recorded reads as none, as the rules read it: a default to check, never "Missing"
    assert detail["fields"]["partner_clubs"] == "None" and detail["origins"]["partner_clubs"]["origin"] == "default"
    r = client.post(f"{url}/approve-plan", json=approval(client, event_id, detail["revision"]), headers=HEADERS)
    assert r.status_code == 422 and r.json()["detail"].endswith("Still open: budget, prizes.")
    filled = {"budget": "0", "has_prizes": "no", "partner_clubs": "none"}
    edited = client.patch(url, json={"fields": filled}, headers=HEADERS).json()
    assert edited["fields"]["budget"] == "0" and edited["fields"]["partner_clubs"] == "None"
    scripts.queue.append(PLAN[1:])
    rebuilt = client.post(f"{url}/rebuild", headers=HEADERS).json()
    assert client.get(f"/api/runs/{rebuilt['run_id']}").json()["status"] == "done"
    revision = client.get(url).json()["revision"]
    r = client.post(f"{url}/approve-plan", json=approval(client, event_id, revision), headers=HEADERS)
    assert r.status_code == 200 and r.json()["status"] == "approved"


def test_every_field_the_edit_box_shows_is_read_back(client: TestClient, scripts: Scripts) -> None:
    """F-643: Edit details showed sponsors, budget, expected people and partner clubs but dropped them on save, so
    "no sponsors" changed nothing; its choices did not match the stored values, so a "yes" showed blank."""
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    url = f"/api/events/{event_id}"
    before = client.get(url).json()["fields"]
    assert before["expected_attendance"] == "20-40" and before["sponsors"] == "no"  # funding: no expenses
    edits = {
        "expected_attendance": "45",
        "budget": "120.50",
        "sponsors": "yes",
        "partner_clubs": "Hiking Club",
        "audience": "AUB students only",
        "has_prizes": "yes",
        "catering": "yes",
        "organizer": "Another organization; our members take part",
    }
    covered = {"title", "date", "time", "end_time", "venue", "description"}  # read back by the older tests
    assert set(before) == set(edits) | covered  # a new box field must be read back too
    after = client.patch(url, json={"fields": edits}, headers=HEADERS).json()["fields"]
    assert {k: after[k] for k in edits} == edits | {"partner_clubs": "hiking-club"}
    no = client.patch(url, json={"fields": {"sponsors": "no"}}, headers=HEADERS).json()
    assert no["fields"]["sponsors"] == "no" and no["fields"]["budget"] == "120.50"
    for bad in (
        {"audience": "Club members"},
        {"organizer": "NAC"},
        {"sponsors": "maybe"},
        {"expected_attendance": "lots"},
    ):
        assert client.patch(url, json={"fields": bad}, headers=HEADERS).status_code == 422, bad


def test_the_web_form_offers_exactly_the_stored_choices() -> None:
    """F-643: the form offered "Yes" and "Club members" while the server stores "yes" and has no such audience."""
    web = json.loads((Path(__file__).parents[1] / "web/src/api/fieldChoices.json").read_text())
    assert web == views.CHOICES


def test_a_task_can_be_marked_done(client: TestClient, scripts: Scripts) -> None:
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    task_id = f"{event_id}/osa-proposal"
    assert (
        client.post(
            f"/api/events/{event_id}/approve-plan",
            json=approval(client, event_id, revision(client, event_id)),
            headers=HEADERS,
        ).status_code
        == 200
    )
    r = client.patch(f"/api/tasks/{task_id.replace('/', '%2F')}", json={"state": "done"}, headers=HEADERS)
    assert r.status_code == 200 and r.json()["state"] == "done"
    assert client.get("/api/events").json()[0]["tasks_done"] == 1


# --------------------------------------------------------- who may do what


def test_the_adviser_can_read_but_not_plan(client: TestClient, scripts: Scripts) -> None:
    sign_in(client, "ta03@aub.edu.lb")
    assert client.get("/api/events").status_code == 200
    assert client.post("/api/events/plan", json={"description": "A run"}, headers=HEADERS).status_code == 403


def test_one_club_cannot_see_another_clubs_runs_or_events(data_dir: Path, scripts: Scripts) -> None:
    with make_client(data_dir, scripts) as ours:
        sign_in(ours)
        run_id = plan(ours, scripts)
        event_id = ours.get(f"/api/runs/{run_id}").json()["event_id"]
    with make_client(data_dir, scripts) as theirs:
        sign_in(theirs, "op04@mail.aub.edu")
        assert theirs.get(f"/api/runs/{run_id}").status_code == 404
        assert theirs.get(f"/api/events/{event_id}").status_code == 404
        assert theirs.get("/api/events").json() == []


def test_only_the_president_changes_the_cabinet(client: TestClient) -> None:
    sign_in(client, "te02@mail.aub.edu")
    new = {"name": "New Member", "email": "nm05@mail.aub.edu", "role": "treasurer"}
    assert client.post("/api/cabinet", json=new, headers=HEADERS).status_code == 403
    sign_in(client)
    added = client.post("/api/cabinet", json=new, headers=HEADERS)
    assert added.status_code == 201
    assert any(m["email"] == "nm05@mail.aub.edu" for m in client.get("/api/cabinet").json())
    me = client.get("/api/me").json()["user"]["member_id"]
    gone = client.request("DELETE", "/api/cabinet", json={"member_id": me}, headers=HEADERS)
    assert gone.status_code == 422  # not yourself
    gmail = client.post("/api/cabinet", json={**new, "email": "someone@gmail.com"}, headers=HEADERS)
    assert gmail.status_code == 201  # any Google account the president vouches for (D-68)
    assert client.post("/api/cabinet", json={**new, "email": "not-an-email"}, headers=HEADERS).status_code == 422


# ------------------------------------------------------- knowledge, review


def test_the_rulebook_shows_in_knowledge(client: TestClient) -> None:
    sign_in(client)
    rules = client.get("/api/knowledge?tab=rules").json()
    assert len(rules) == 27 and all(r["scope"] == "aub" for r in rules)
    one = client.get("/api/knowledge/kh-aub-proposal").json()
    assert one["lead_time_days"] == 10 and one["sources"][0]["authority"] == "official_document"
    assert client.get("/api/knowledge?q=sponsor").json()


def test_a_learned_fact_waits_in_review_until_a_person_approves(client: TestClient, data_dir: Path) -> None:
    from clubops.knowhow.backends import open_club_store_backend

    store = KnowHowStore(open_club_store_backend(data_dir, "running-club"))
    store.submit(proposal(item("kh-blk-notice", title="BLK needs 10 days' notice")))
    store.close()

    sign_in(client)
    cards = client.get("/api/review").json()
    assert [c["id"] for c in cards] == ["p-1"]
    assert client.get("/api/knowledge/kh-blk-notice").status_code == 404  # not saved yet
    decided = client.post("/api/review/p-1", json={"decision": "approve"}, headers=HEADERS)
    assert decided.status_code == 200 and decided.json()["status"] == "approved"
    assert client.get("/api/knowledge/kh-blk-notice").status_code == 200
    assert client.get("/api/review").json() == []


def _approve(client: TestClient, data_dir: Path, *facts: Any) -> None:
    from clubops.knowhow.backends import open_club_store_backend

    store = KnowHowStore(open_club_store_backend(data_dir, "running-club"))
    for n, fact in enumerate(facts):
        store.submit(proposal(fact, pid=f"p-{n}"))
    store.close()
    for n in range(len(facts)):
        r = client.post(f"/api/review/p-{n}", json={"decision": "approve"}, headers=HEADERS)
        assert r.status_code == 200, r.text


def test_sponsors_and_contacts_share_one_tab_in_sections(client: TestClient, data_dir: Path) -> None:
    """F-605: the club's sponsors and contacts are all under Contacts, each in its section; old Sponsors links work."""
    sign_in(client)
    office = item(
        "kh-osa-desk",
        title="OSA events desk",
        statement="The OSA events desk answers event questions.",
        details={"kind": "relationship", "party_name": "OSA", "party_type": "aub_office", "person": "Desk Synthetic"},
        tags=["osa"],
    )
    tagged = item(  # a sponsor the model filed as a lesson: still a contact, not a tip
        "kh-juice-lesson",
        title="Juice sponsor thanks",
        statement="Thank the juice sponsor on the poster or they will not come back.",
        details={"kind": "lesson", "outcome": "worked", "context": "runs", "recommendation": "thank them"},
        tags=["sponsor"],
    )
    _approve(client, data_dir, contact_fact(), office, tagged)
    contacts = {k["item_id"]: k for k in client.get("/api/knowledge?tab=contacts").json()}
    assert {k: v["section"] for k, v in contacts.items()} == {
        "kh-water-sponsor-contact": "sponsors",
        "kh-osa-desk": "aub",
        "kh-juice-lesson": "sponsors",
    }
    sponsor = contacts["kh-water-sponsor-contact"]["contact"]
    assert sponsor["name"] == "Rami Synthetic" and sponsor["role"] == "events" and sponsor["phone"]
    assert [k["item_id"] for k in client.get("/api/knowledge?tab=sponsors").json()] == list(contacts)
    # F-686: found under Contacts, and still a club tip: no approved fact is in "all results" yet under no tab
    assert "kh-juice-lesson" in {k["item_id"] for k in client.get("/api/knowledge?tab=tips").json()}
    assert "kh-osa-desk" not in {k["item_id"] for k in client.get("/api/knowledge?tab=tips").json()}
    everything = client.get("/api/knowledge?q=desk").json() + client.get("/api/knowledge?q=thank").json()
    for row in everything:
        assert client.get(f"/api/knowledge?tab={row['tab']}").json() and row["tab"] in row["tabs"]
    assert client.get("/api/knowledge?tab=contacts&q=water").json()[0]["section"] == "sponsors"


def test_search_finds_a_word_in_another_form_and_an_old_index_is_rebuilt(client: TestClient, data_dir: Path) -> None:
    """F-687: "communication" found nothing among rules that say "communications"; the index matched exact words."""
    from clubops.knowhow.backends import open_club_store_backend

    sign_in(client)
    from tests.factories import rule

    base = rule("kh-osa-comms")
    comms = base.model_copy(
        update={
            "title": "Reach the OSA communications officers",
            "statement": "Email them.",
            "details": base.details.model_copy(update={"applies_to": "event"}),
        }
    )
    _approve(client, data_dir, comms)
    for word in ("communication", "communications", "officer"):
        found = client.get(f"/api/knowledge?tab=rules&q={word}").json()
        assert "kh-osa-comms" in {r["item_id"] for r in found}, word
    # An index built before stemming is rebuilt on open, from the stored facts.
    store = open_club_store_backend(data_dir, "running-club")
    for part in (store.general, store.club):
        part._db.execute("DROP TABLE items_fts")
        part._db.execute(
            "CREATE VIRTUAL TABLE items_fts USING fts5(item_id UNINDEXED, content, tokenize = 'unicode61')"
        )
        part._db.execute("INSERT INTO items_fts (item_id, content) SELECT item_id, 'x' FROM item_versions")
    store.close()
    found = client.get("/api/knowledge?tab=rules&q=communication").json()
    assert "kh-osa-comms" in {r["item_id"] for r in found}


def test_uploaded_documents_are_listed_with_what_they_taught(client: TestClient, data_dir: Path) -> None:
    """F-606: an upload lists its facts using the original file version as the source."""
    sign_in(client)
    r = client.post("/api/documents", files={"file": ("notes.txt", b"   ", "text/plain")}, headers=HEADERS)
    assert r.status_code == 200 and r.json()["statement"] == "No facts found in this file."
    learned = item("kh-from-notes", sources=[source(f"upload/{r.json()['item_id']}#1")])
    _approve(client, data_dir, learned, item("kh-elsewhere", sources=[source("upload/notes.txt.bak#1")]))
    [doc] = client.get("/api/knowledge?tab=documents").json()
    assert doc["title"] == "notes.txt" and doc["uploaded_by"] == "Test President"
    assert doc["uploaded_at"].startswith("2026-10-01") and doc["facts_sent"] == 0
    assert doc["learned"] == [{"item_id": "kh-from-notes", "title": learned.title}]
    assert client.get(f"/api/knowledge/{doc['item_id']}").json()["learned"] == doc["learned"]
    assert client.get("/api/knowledge?tab=documents&q=minutes").json() == []
    sign_in(client, "op04@mail.aub.edu")
    assert client.get("/api/knowledge?tab=documents").json() == []  # another club never sees them
    assert client.get(f"/api/knowledge/{doc['item_id']}").status_code == 404


# ------------------------------------------------------ usage and the rest


def test_usage_adds_up_the_agent_runs(client: TestClient, scripts: Scripts) -> None:
    sign_in(client)
    plan(client, scripts)
    usage = client.get("/api/usage").json()
    # 6 calls: the self-check refuses finish twice for the open rule, then lets the plan finish (F-592)
    assert usage["month"] == "2026-10" and usage["calls"] == 6 and usage["cost_usd"] == pytest.approx(0.006)
    assert usage["run_metrics"]["successful_plans"] == 1
    assert usage["run_metrics"]["cost_per_successful_plan"] == pytest.approx(0.006)
    assert usage["trace_metrics_available"] is False


def test_chat_unknown_says_who_to_ask(data_dir: Path, scripts: Scripts) -> None:
    from clubops.chat.converse import ConverseReply
    from tests.test_chat_converse import FakeConverseModel

    model = FakeConverseModel(ConverseReply(kind="unknown", text="Not sure", ask_who="Club president"))
    client = make_client(data_dir, scripts, model_client=lambda: model)
    sign_in(client)
    assert client.get("/api/handover/president").status_code == 200
    answer = client.post("/api/chat/ask", json={"text": "Who books Hostler?"}, headers=HEADERS).json()
    assert answer["known"] is False and answer["ask"]["who"]  # never a made-up answer (D-49)


# ----------------------------------------------------------- new-club setup (C-21)


def test_the_real_app_serves_setup_and_knows_which_clubs_are_set_up(client: TestClient) -> None:
    """The production route, not the test adapter: a new club gets the questions, the club set up by hand
    before C-21 is not asked again (D-112)."""
    sign_in(client)  # the Running Club president
    assert client.get("/api/me").json()["club"]["setup_complete"] is True

    sign_in(client, "op04@mail.aub.edu")  # a president of a club that has never been set up
    assert client.get("/api/me").json()["club"]["setup_complete"] is False
    step = client.post("/api/setup/next", json={}, headers=HEADERS)
    assert step.status_code == 200, step.text
    body = step.json()
    assert body["index"] == 1 and body["total"] == len(QUESTIONS) and not body["done"]
    assert body["question"] and body["rules_count"] > 0  # shared AUB rules, read not copied


def test_setup_skips_without_calling_the_model(client: TestClient) -> None:
    """A skip moves on and never spends: nothing reaches the model (C-21)."""
    sign_in(client, "op04@mail.aub.edu")
    client.post("/api/setup/next", json={}, headers=HEADERS)
    step = client.post("/api/setup/next", json={"answer": "[skip]"}, headers=HEADERS)
    assert step.status_code == 200, step.text
    assert step.json()["index"] == 2
    assert client.get("/api/usage").json()["calls"] == 0


def test_setup_is_for_the_president_only(client: TestClient) -> None:
    sign_in(client, "te02@mail.aub.edu")  # a cabinet member who is not the president
    assert client.post("/api/setup/next", json={}, headers=HEADERS).status_code in (401, 403)


@pytest.mark.parametrize("end", [None, "2026-12-31"])
def test_chat_answers_with_dated_sources(data_dir: Path, scripts: Scripts, end: str | None) -> None:
    from datetime import date

    from clubops.chat.converse import ConverseReply
    from clubops.knowhow.backends import open_club_store_backend
    from tests.factories import verified
    from tests.test_chat_converse import FakeConverseModel

    fact = verified(item(valid_to=date.fromisoformat(end) if end else None))
    store = KnowHowStore(open_club_store_backend(data_dir, "running-club"))
    store.backend.append(fact)
    store.close()
    model = FakeConverseModel(
        ConverseReply(kind="answer", text="Ask the events officer.", citations=[fact.item_id], basis="verified")
    )
    with make_client(data_dir, scripts, model_client=lambda: model) as c:
        sign_in(c)
        response = c.post("/api/chat/ask", json={"text": "Green Field", "club_id": "asme"}, headers=HEADERS)
        assert response.status_code == 200
        answer = response.json()
        assert answer["kind"] == "answer" and answer["known"]
        source = answer["citations"][0]
        assert source["item_id"] == fact.item_id
        assert source["valid_to"] == end
        assert (f"Valid through {end}" if end else "No end date") in source["label"]
        assert model.called

        model.called = False
        sign_in(c, "op04@mail.aub.edu")
        answer = c.post("/api/chat/ask", json={"text": "Green Field"}, headers=HEADERS).json()
        assert not answer["known"] and answer["ask"]["who"]
        import json

        assert fact.item_id not in [f["id"] for f in json.loads(model.user)["facts"]]


def test_chat_access_and_invalid_input_never_call_model(data_dir: Path, scripts: Scripts) -> None:
    def forbidden_model() -> None:
        pytest.fail("Unauthorized or invalid chat must not construct a model")

    with make_client(data_dir, scripts, model_client=forbidden_model) as c:
        assert c.post("/api/chat/ask", json={"text": "Green Field"}, headers=HEADERS).status_code == 401
        sign_in(c, "ta03@aub.edu.lb")
        assert c.post("/api/chat/ask", json={"text": "Green Field"}, headers=HEADERS).status_code == 403
        sign_in(c)
        for body in ({}, {"text": ""}, {"text": "x" * 501}):
            assert c.post("/api/chat/ask", json=body, headers=HEADERS).status_code == 422
        hi = c.post("/api/chat/ask", json={"text": "hi"}, headers=HEADERS)  # F-335: a greeting is answered, not refused
        assert hi.status_code == 200 and hi.json()["known"] is False and hi.json()["kind"] == "chat"
        assert hi.json()["ask"] is None and hi.json()["thread_id"]
        assert c.post("/api/chat/ask", json={"text": "Green Field"}).status_code == 403


@pytest.mark.parametrize("change", [{"valid_to": "2026-09-30"}, {"valid_from": "2027-01-01"}, {"status": "retired"}])
def test_chat_excludes_inactive_store_facts(data_dir: Path, scripts: Scripts, change: dict[str, str]) -> None:
    import json
    from datetime import date

    from clubops.chat.converse import ConverseReply
    from clubops.contracts.knowhow import ItemStatus
    from clubops.knowhow.backends import open_club_store_backend
    from tests.factories import verified
    from tests.test_chat_converse import FakeConverseModel

    changes = {k: ItemStatus(v) if k == "status" else date.fromisoformat(v) for k, v in change.items()}
    fact = verified(item()).model_copy(update=changes)
    store = KnowHowStore(open_club_store_backend(data_dir, "running-club"))
    store.backend.append(fact)
    store.close()
    model = FakeConverseModel(
        ConverseReply(kind="answer", text="Ask the events officer.", citations=[fact.item_id], basis="verified")
    )
    with make_client(data_dir, scripts, model_client=lambda: model) as c:
        sign_in(c)
        answer = c.post("/api/chat/ask", json={"text": "Green Field"}, headers=HEADERS).json()
        assert not answer["known"]
        if model.called:
            assert fact.item_id not in [f["id"] for f in json.loads(model.user)["facts"]]


def test_a_president_can_label_a_rule_in_review_and_only_both_rules_show_as_tips(
    client: TestClient, data_dir: Path, scripts: Scripts
) -> None:
    """F-342, F-347: a rule about running the club leaves the plan's approvals; only a rule that may also bear on
    an event shows under Tips, so the tab is not the whole bylaws."""
    from clubops.knowhow.backends import open_club_store_backend
    from tests.factories import rule

    store = KnowHowStore(open_club_store_backend(data_dir, "running-club"))
    store.submit(proposal(rule("kh-rule-elections"), pid="p-9"))
    store.close()

    sign_in(client)
    card = next(c for c in client.get("/api/review").json() if c["id"] == "p-9")
    assert card["applies_to"] is None
    unsure = client.post("/api/review/p-9", json={"decision": "approve"}, headers=HEADERS)
    assert unsure.status_code == 422 and "wasn't sure" in unsure.json()["detail"]  # F-522: a person picks
    done = client.post("/api/review/p-9", json={"decision": "approve", "applies_to": "club"}, headers=HEADERS)
    assert done.status_code == 200
    assert client.get("/api/knowledge/kh-rule-elections").json()["applies_to"] == "club"
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    detail = client.get(f"/api/events/{event_id}").json()
    assert "kh-rule-elections" not in [t["item_id"] for t in detail["tips"]]
    assert "kh-rule-elections" not in {t.get("requirement_id") for t in detail["tasks"]}
    assert "kh-rule-elections" not in {r["item_id"] for r in detail["not_needed"]}  # club-only: not listed (F-546)


def test_a_guessed_rule_label_can_be_changed_at_review_and_later_in_knowledge(
    client: TestClient, data_dir: Path
) -> None:
    """F-631: Review shows ClubOps' guess on every rule card; a wrong guess (a room contact labelled "event") is
    changed before approving, and an approved rule's label is changed later from Knowledge, as a new version."""
    from clubops.contracts.knowhow import RuleDetails
    from clubops.knowhow.backends import open_club_store_backend
    from tests.factories import rule

    guessed = rule("kh-rule-room-contact")
    assert isinstance(guessed.details, RuleDetails)
    guessed = guessed.model_copy(update={"details": guessed.details.model_copy(update={"applies_to": "event"})})
    store = KnowHowStore(open_club_store_backend(data_dir, "running-club"))
    store.submit(proposal(guessed, pid="p-10"))
    store.close()

    sign_in(client)
    card = next(c for c in client.get("/api/review").json() if c["id"] == "p-10")
    assert card["applies_to"] == "event"  # the guess the card preselects
    done = client.post("/api/review/p-10", json={"decision": "approve", "applies_to": "both"}, headers=HEADERS)
    assert done.status_code == 200
    item = client.get("/api/knowledge/kh-rule-room-contact").json()
    assert item["applies_to"] == "both"
    edited = client.post(
        "/api/knowledge/kh-rule-room-contact/edit",
        json={"text": item["statement"], "applies_to": "club"},
        headers=HEADERS,
    )
    assert edited.status_code == 200 and edited.json()["applies_to"] == "club"
    assert edited.json()["statement"] == item["statement"]


def test_a_restriction_is_a_warning_to_read_not_an_approval_or_a_task(
    client: TestClient, data_dir: Path, scripts: Scripts
) -> None:
    """F-349: "no events after the last date" is a limit, not something to get approved. It shows once as a warning,
    adds no task, and does not stop the plan being approved."""
    from clubops.contracts.knowhow import Requirement, RequirementKind
    from clubops.knowhow.backends import open_club_store_backend
    from tests.factories import rule

    limit = Requirement(
        requirement_id="last-event-date", kind=RequirementKind.RESTRICTION, name="No events after the last date"
    )
    store = KnowHowStore(open_club_store_backend(data_dir, "running-club"))
    store.submit(proposal(rule("kh-rule-last-date", limit), pid="p-8"))
    store.close()

    sign_in(client)
    done = client.post("/api/review/p-8", json={"decision": "approve", "applies_to": "event"}, headers=HEADERS)
    assert done.status_code == 200
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    detail = client.get(f"/api/events/{event_id}").json()
    assert "last-event-date" not in {t.get("requirement_id") for t in detail["tasks"]}
    assert "last-event-date" not in {t["task_id"] for t in detail["tasks"]}
    assert "last-event-date" in {w["warning_id"] for w in detail["warnings"]}


def test_the_proposal_tab_is_filled_from_the_event_and_leaves_secrets_blank(
    client: TestClient, scripts: Scripts
) -> None:
    """F-351: the form shows what the app knows (title, dates, requester name) and never invents an ID or phone."""
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    rows = {r["label"]: r for r in client.get(f"/api/events/{event_id}").json()["proposal"]}
    assert rows, "the proposal tab must not be empty"
    assert any(r["value"] for r in rows.values())
    secret = [r for label, r in rows.items() if "ID" in label or "phone" in label.lower()]
    assert secret and all(r["value"] == "" for r in secret)


def test_the_image_ships_the_form_template_the_proposal_tab_reads() -> None:
    """F-352: the template was missing from the image, so every event page failed on the live host."""
    from clubops.api.proposal_view import TEMPLATE

    assert TEMPLATE.is_file()
    assert f"COPY {TEMPLATE.parent.as_posix()}/ ./{TEMPLATE.parent.as_posix()}/" in Path("Dockerfile").read_text()


def test_the_proposal_tab_hides_rows_that_do_not_apply_and_never_fills_a_non_aub_email(template: Any) -> None:
    """F-353: no tent or second-caterer rows when the event has no materials or catering; a Gmail sign-in is not
    an AUB e-mail."""
    from datetime import date
    from types import SimpleNamespace

    from clubops.api.proposal_view import proposal_rows
    from clubops.contracts.common import Role
    from tests.test_proposal_draft import request

    spec = request(template).spec
    boss = SimpleNamespace(role=Role.PRESIDENT, member_id="m-president", name="Alex Sample", email="alex@gmail.com")
    rows = {r["label"]: r["value"] for r in proposal_rows(spec, [boss], "m-president", date(2026, 12, 1))}
    assert rows["Requester's AUB E-mail"] == ""
    assert rows["Requester's First Name"] == "Alex"
    assert "Does your event include catering?" in rows  # the question itself stays
    assert not {
        "Number of tents required",
        "Catering Menu (Caterer - Menu)",
        "Catering Option 2 (Caterer - Menu)",
    } & set(rows)


def test_the_proposal_tab_shows_speaker_details_and_lets_a_person_correct_them(template: Any) -> None:
    """F-623: the Proposal tab skipped every file question, so Q21's speaker names never showed and could not
    be typed. The other file questions show as files to attach, never typed (F-632)."""
    from datetime import date
    from types import SimpleNamespace

    from clubops.api.proposal_view import editable_field, proposal_rows
    from clubops.contracts.common import Role
    from clubops.contracts.event import Speaker
    from tests.test_proposal_draft import request

    who = Speaker(first_name="Sam", last_name="Synthetic", nationality="Lebanese", topic="Sports nutrition")
    spec = request(template).spec.model_copy(update={"speakers": [who]})
    boss = SimpleNamespace(role=Role.PRESIDENT, member_id="m-president", name="Alex Sample", email="alex@aub.edu.lb")
    rows = {r["field_id"]: r for r in proposal_rows(spec, [boss], "m-president", date(2026, 12, 1))}
    assert rows["q21"]["value"] == "Sam Synthetic, Lebanese, Sports nutrition"
    assert rows["q21"]["origin"] == "stated"
    assert all(rows[q]["file"] and not rows[q]["editable"] for q in ("q29", "q30", "q31"))
    assert "CV" in rows["q21"]["note"]
    assert editable_field("q21") is None
    assert editable_field("q29") is not None
    typed = proposal_rows(spec, [boss], "m-president", date(2026, 12, 1), {"q21": "Sam Synthetic, French, Recovery"})
    assert {r["field_id"]: r["value"] for r in typed}["q21"] == "Sam Synthetic, French, Recovery"


def test_the_proposal_tab_counts_a_speaker_with_a_part_not_given_as_still_to_fill(template: Any) -> None:
    """F-648 (live L08, T07): Q21 with "name not given" showed as stated, so the tab counted it as answered. It is
    marked missing with its words kept to edit; once a person types the answer it is theirs."""
    from datetime import date
    from types import SimpleNamespace

    from clubops.api.proposal_view import proposal_rows
    from clubops.contracts.common import Role
    from clubops.contracts.event import Speaker
    from tests.test_proposal_draft import request

    who = Speaker(first_name="", last_name="", nationality="Lebanese", topic="Injury care")
    spec = request(template).spec.model_copy(update={"speakers": [who]})
    boss = SimpleNamespace(role=Role.PRESIDENT, member_id="m-president", name="Alex Sample", email="alex@aub.edu.lb")
    rows = {r["field_id"]: r for r in proposal_rows(spec, [boss], "m-president", date(2026, 12, 1))}
    assert rows["q21"]["value"] == "name not given, Lebanese, Injury care"
    assert rows["q21"]["origin"] == "missing" and "not given" in rows["q21"]["note"]
    typed = proposal_rows(spec, [boss], "m-president", date(2026, 12, 1), {"q21": "Rana Example, Lebanese, Injury"})
    assert {r["field_id"]: r["origin"] for r in typed}["q21"] == "stated"


def test_the_proposal_tab_keeps_the_sdg_question_to_type_when_none_was_chosen(template: Any) -> None:
    """F-637: an empty optional row was hidden, so with no SDG chosen Q12 vanished and nobody could add one. It now
    shows empty with a note and keeps a typed answer; chosen SDGs show as ClubOps's guess to check."""
    from datetime import date
    from types import SimpleNamespace

    from clubops.api.proposal_view import NO_SDG_NOTE, proposal_rows
    from clubops.contracts.common import Role
    from tests.test_proposal_draft import request

    spec = request(template).spec.model_copy(update={"sdgs": []})
    boss = SimpleNamespace(role=Role.PRESIDENT, member_id="m-president", name="Alex Sample", email="alex@aub.edu.lb")
    rows = {r["field_id"]: r for r in proposal_rows(spec, [boss], "m-president", date(2026, 12, 1))}
    assert rows["q12"]["value"] == "" and rows["q12"]["origin"] == "missing" and rows["q12"]["editable"]
    assert rows["q12"]["note"] == NO_SDG_NOTE
    typed = proposal_rows(spec, [boss], "m-president", date(2026, 12, 1), {"q12": "SDG 4: Quality Education"})
    assert {r["field_id"]: r["value"] for r in typed}["q12"] == "SDG 4: Quality Education"
    picked = proposal_rows(spec.model_copy(update={"sdgs": [3]}), [boss], "m-president", date(2026, 12, 1))
    q12 = next(r for r in picked if r["field_id"] == "q12")
    assert q12["value"] == "SDG 3: Good Health and Well-Being" and q12["origin"] == "inferred"


def test_the_proposal_tab_keeps_q21_to_type_when_the_rules_found_a_speaker_nobody_recorded(template: Any) -> None:
    """F-635 (live L06, L08): the speaker rule applied from the words but no speaker was recorded, so Q21 was hidden
    and could not be typed. It now shows empty, quoting what the rules found; with no such rule it stays off."""
    from datetime import date
    from types import SimpleNamespace

    from clubops.api.proposal_view import proposal_rows
    from clubops.contracts.common import Role
    from clubops.contracts.rules import Applicability, RuleApplication, RuleVerdict
    from tests.test_proposal_draft import request

    spec = request(template).spec
    boss = SimpleNamespace(role=Role.PRESIDENT, member_id="m-president", name="Alex Sample", email="alex@aub.edu.lb")
    found = RuleVerdict(
        item_id="kh-aub-speakers",
        item_version=1,
        verdict=Applicability.APPLIES,
        reason="synthetic",
        facts_used=["spec.description", "spec.speakers"],
        quote="three alumni",
    )
    applied = RuleApplication(
        event_id=spec.event_id,
        spec_revision=spec.revision,
        rulebook=[("kh-aub-speakers", 1)],
        verdicts=[found],
        requirements=[],
    )
    day = date(2026, 12, 1)
    assert "q21" not in {r["field_id"] for r in proposal_rows(spec, [boss], "m-president", day)}
    rows = {r["field_id"]: r for r in proposal_rows(spec, [boss], "m-president", day, applied=applied)}
    assert rows["q21"]["origin"] == "missing" and rows["q21"]["editable"] and "three alumni" in rows["q21"]["note"]
    typed = proposal_rows(
        spec, [boss], "m-president", day, {"q21": "Sam Synthetic, Lebanese, Careers"}, applied=applied
    )
    assert {r["field_id"]: r["value"] for r in typed}["q21"] == "Sam Synthetic, Lebanese, Careers"


def test_the_proposal_tab_says_why_a_row_is_empty_and_answers_what_was_never_asked(template: Any) -> None:
    """F-632: empty rows said only "Needs your input", Q48/Q52 were never filled, files were hidden and live answers
    could not be typed. Each empty or guessed row now says why and what to do; Q48/Q52 default to "No" only when no
    second caterer or partner club was given."""
    from datetime import date
    from types import SimpleNamespace

    from clubops.api.proposal_view import proposal_rows
    from clubops.contracts.common import Role
    from clubops.contracts.event import Catering
    from tests.test_proposal_draft import request

    base = request(template).spec.model_copy(update={"has_catering": True})
    boss = SimpleNamespace(role=Role.PRESIDENT, member_id="m-president", name="Alex Sample", email="alex@aub.edu.lb")

    def rows_of(spec: Any) -> dict[str, dict[str, Any]]:
        return {r["field_id"]: r for r in proposal_rows(spec, [boss], "m-president", date(2026, 12, 1))}

    rows = rows_of(base)
    assert rows["q48"]["value"] == "No" and rows["q48"]["origin"] == "default" and rows["q48"]["note"]
    assert rows["q52"]["value"] == "No" and rows["q52"]["origin"] == "default"
    assert "q49" not in rows  # the second option's details hide once Q48 is No
    assert rows["q05"]["note"].startswith("ClubOps never stores") and not rows["q05"]["editable"]
    assert rows["q32"]["value"] == "" and "adviser" in rows["q32"]["note"]  # no adviser account: say how to fix
    assert all(r["note"] for r in rows.values() if not r["value"])
    assert rows["q09"]["editable"] and "note" not in rows["q09"]

    two = base.model_copy(
        update={"catering": Catering(suppliers=["Cafe A", "Cafe B"]), "collaborating_clubs": ["chess"]}
    )
    rows = rows_of(two)
    assert rows["q48"]["origin"] == "missing" and "more than one caterer" in rows["q48"]["note"]
    assert rows["q52"]["origin"] == "missing" and "chess" in rows["q52"]["note"]


def test_approving_shares_the_tasks_between_cabinet_members_and_keeps_them(data_dir: Path, scripts: Scripts) -> None:
    people = MemberStore(data_dir)
    people.add("running-club", "Test VP", "tv05@mail.aub.edu", Role.VICE_PRESIDENT)
    people.add("running-club", "Test Secretary", "ts06@mail.aub.edu", Role.SECRETARY)
    people.close()
    client = sign_in(make_client(data_dir, scripts))
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    before = client.get(f"/api/events/{event_id}").json()
    owners = {t["owner_role"] for t in before["tasks"]}
    # shown before approval, not all the president's (the poster task that went to the VP is no longer on every
    # event, F-366)
    assert {"president", "secretary"} <= owners and len(owners) >= 3

    client.post(
        f"/api/events/{event_id}/approve-plan",
        json=approval(client, event_id, revision(client, event_id)),
        headers=HEADERS,
    )
    after = client.get(f"/api/events/{event_id}").json()["tasks"]
    assert {t["task_id"]: t["owner_role"] for t in after} == {t["task_id"]: t["owner_role"] for t in before["tasks"]}
    items = client.get("/api/calendar?month=2026-11").json()["items"]
    task_owners = {i["owner_role"] for i in items if i["item_id"].startswith(f"{event_id}/") and i["kind"] == "task"}
    assert {"president", "secretary"} <= task_owners and len(task_owners) >= 3


def test_a_proposal_row_with_no_value_says_missing_not_you_said(client: TestClient, scripts: Scripts) -> None:
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    rows = client.get(f"/api/events/{event_id}").json()["proposal"]
    blank = [r for r in rows if r["value"] == ""]
    assert blank and all(r["origin"] == "missing" for r in blank)


def test_a_rule_task_can_be_marked_not_needed_and_restored_from_the_task_list(
    client: TestClient, scripts: Scripts
) -> None:
    """D-180, D-304, F-607: an approval is its task. Dismissing it moves it to the dismissed list (kept for restore)
    and off the approved plan; there is no separate approvals list or endpoint any more."""
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    detail = client.get(f"/api/events/{event_id}").json()
    task = next(t for t in detail["tasks"] if "requirement_id" in t)
    target, url = task["requirement_id"], f"/api/tasks/{task['task_id']}"
    assert task["source"]["item_id"] and detail["dismissed_tasks"] == []
    assert client.patch(url, json={"needed": "maybe"}, headers=HEADERS).status_code == 422
    assert client.patch("/api/tasks/nope/x", json={"needed": False}, headers=HEADERS).status_code == 404
    old = client.post(f"/api/events/{event_id}/approvals/{target}", json={"status": "done"}, headers=HEADERS)
    assert old.status_code in (404, 405)

    gone = client.patch(url, json={"needed": False}, headers=HEADERS)
    assert gone.status_code == 200 and gone.json()["not_needed"] is True
    after = client.get(f"/api/events/{event_id}").json()
    assert all(t.get("requirement_id") != target for t in after["tasks"])
    assert [t["task_id"] for t in after["dismissed_tasks"]] == [task["task_id"]]
    assert after["task_count"] == detail["task_count"] - 1
    approved = client.post(
        f"/api/events/{event_id}/approve-plan", json=approval(client, event_id, after["revision"]), headers=HEADERS
    ).json()
    assert all(t.get("requirement_id") != target for t in approved["tasks"])

    back = client.patch(url, json={"needed": True}, headers=HEADERS)
    assert back.status_code == 200 and "not_needed" not in back.json()
    restored = client.get(f"/api/events/{event_id}").json()
    assert any(t.get("requirement_id") == target for t in restored["tasks"]) and not restored["dismissed_tasks"]
    done = client.patch(url, json={"state": "done"}, headers=HEADERS).json()
    assert done["state"] == "done" and done["source"] == task["source"]


def test_any_task_can_be_marked_not_needed_and_the_approved_calendar_follows(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    """F-652: a task with no rule behind it (a club habit, a standard step) is marked not needed and restored like a
    rule's task. On an approved plan its calendar item is removed at once and comes back on restore."""
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    detail = client.get(f"/api/events/{event_id}").json()
    plain = next(t for t in detail["tasks"] if "requirement_id" not in t)
    url = f"/api/tasks/{plain['task_id']}"
    approved = client.post(
        f"/api/events/{event_id}/approve-plan", json=approval(client, event_id, detail["revision"]), headers=HEADERS
    )
    assert approved.status_code == 200

    def item_status() -> str:
        store = ApiStore(data_dir, "running-club")
        try:
            return next(str(i.status) for i in store.calendar() if i.item_id == plain["task_id"])
        finally:
            store.close()

    assert item_status() == "open"
    gone = client.patch(url, json={"needed": False}, headers=HEADERS)
    assert gone.status_code == 200 and gone.json()["not_needed"] is True
    after = client.get(f"/api/events/{event_id}").json()
    assert plain["task_id"] not in {t["task_id"] for t in after["tasks"]}
    assert [t["task_id"] for t in after["dismissed_tasks"]] == [plain["task_id"]]
    assert after["task_count"] == detail["task_count"] - 1
    assert item_status() == "cancelled"

    back = client.patch(url, json={"needed": True}, headers=HEADERS)
    assert back.status_code == 200 and "not_needed" not in back.json()
    assert plain["task_id"] in {t["task_id"] for t in client.get(f"/api/events/{event_id}").json()["tasks"]}
    assert item_status() == "open"


def test_a_dismissed_impact_report_drops_its_report_reminder(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    """F-652: the impact report's reminder is a calendar item of its own; marking the task not needed removes it."""
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    detail = client.get(f"/api/events/{event_id}").json()
    assert client.patch(f"/api/tasks/{event_id}/impact-report", json={"needed": False}, headers=HEADERS).is_success
    client.post(
        f"/api/events/{event_id}/approve-plan", json=approval(client, event_id, detail["revision"]), headers=HEADERS
    )
    store = ApiStore(data_dir, "running-club")
    try:
        assert f"{event_id}/impact-form" not in {i.item_id for i in store.calendar()}
    finally:
        store.close()


def test_a_rule_ticked_on_the_old_approvals_list_shows_as_a_done_task(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    """D-304: an approval marked done before the lists were merged keeps showing as done, now on its task."""
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    task = next(t for t in client.get(f"/api/events/{event_id}").json()["tasks"] if "requirement_id" in t)
    store = ApiStore(data_dir, "running-club")
    try:
        store.set_approval(event_id, task["requirement_id"], "done")
    finally:
        store.close()
    row = next(t for t in client.get(f"/api/events/{event_id}").json()["tasks"] if t["task_id"] == task["task_id"])
    assert row["state"] == "done"


def test_an_open_rule_shows_its_question_and_is_a_plan_note(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    """D-184: an approval the plan could not settle carries the question that settles it, and adds no task.
    F-592, F-607: it is shown only as a plan note, never as a task; nothing asks it again after the plan."""
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    detail = client.get(f"/api/events/{event_id}").json()
    open_rows = [a for a in approval_rows(data_dir, event_id) if a["uncertain"]]
    assert open_rows, "the synthetic event leaves at least one rule open"
    assert all(a["question"].endswith("?") and a["deadline"] == "" for a in open_rows)
    assert not {a["approval_id"] for a in open_rows} & {t.get("requirement_id") for t in detail["tasks"]}
    # F-595: a question for the cabinet is "Not confirmed", never assumed "no" and never sent to OSA
    assert all(f"Not confirmed: {a['question']} ({a['name']})" in detail["plan_notes"] for a in open_rows)


def test_the_before_you_approve_answers_endpoint_is_gone(client: TestClient, scripts: Scripts) -> None:
    """F-592: questions are asked in the planner chat only, so there is no second place to answer them."""
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    body = {"answers": [{"question": "Where will it take place?", "answer": "Green Field"}]}
    r = client.post(f"/api/events/{event_id}/answers", json=body, headers=HEADERS)
    assert r.status_code in (404, 405)


def test_a_rule_asked_in_the_planner_chat_keeps_its_approval_and_is_not_asked_again(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    """F-538, F-548, F-592: a rule question asked in the chat keeps its approval's id with the answer, so the
    rebuilt plan never lists it among the questions to ask."""
    from clubops.agent.readiness import planning_questions

    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    row = next(a for a in approval_rows(data_dir, event_id) if a["uncertain"])
    scripts.queue.append(
        [step(Tool.CHECK_RULES), step(Tool.ASK_USER, question=row["question"], question_keys=[row["approval_id"]])]
    )
    run_id = client.post(f"/api/events/{event_id}/rebuild", headers=HEADERS).json()["run_id"]
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "waiting_for_user"
    scripts.queue.append(PLAN)
    done = client.post(f"/api/runs/{run_id}/answer", json={"text": "OSA said it is not needed"}, headers=HEADERS)
    assert done.json()["status"] == "done", done.text
    detail = client.get(f"/api/events/{event_id}").json()
    assert detail["answers"] == [{"question": row["question"], "answer": "OSA said it is not needed"}]
    store = ApiStore(data_dir, "running-club")
    try:
        saved = store.event(event_id)
        assert saved is not None and [a.about for a in saved.spec.answers] == [row["approval_id"]]
        assert row["approval_id"] not in {q["key"] for q in planning_questions(saved.spec, saved.rules)}
    finally:
        store.close()


def test_a_start_time_left_at_midnight_is_a_plan_note(client: TestClient, scripts: Scripts) -> None:
    """F-530, F-592: a day with no time was recorded at 00:00; it is now shown as a plan note."""
    sign_in(client)
    midnight = FACTS.model_copy(update={"start": START.replace(hour=22, minute=0), "end": None})  # 00:00 Beirut
    event_id = client.get(
        f"/api/runs/{plan(client, scripts, [step(Tool.UPDATE_EVENT, facts=midnight), *PLAN[1:]])}"
    ).json()["event_id"]
    detail = client.get(f"/api/events/{event_id}").json()
    assert detail["fields"]["time"] == "00:00"
    assert "Not confirmed: What time does it start?" in detail["plan_notes"]


def test_a_deadline_already_passed_is_marked_too_late_not_listed_as_a_date(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    """F-596: an event 6 days away listed the adviser, proposal and room deadlines as plain past dates (L05)."""
    sign_in(client)
    soon = datetime(2026, 10, 7, 14, 0, tzinfo=UTC)  # six days after NOW
    facts = FACTS.model_copy(update={"start": soon, "end": soon.replace(hour=16)})
    event_id = client.get(
        f"/api/runs/{plan(client, scripts, [step(Tool.UPDATE_EVENT, facts=facts), *PLAN[1:]])}"
    ).json()["event_id"]
    detail = client.get(f"/api/events/{event_id}").json()
    rows = approval_rows(data_dir, event_id)
    late = [a for a in rows if a["deadline"] and a["deadline"] < NOW.date().isoformat()]
    assert late, "the synthetic event has a deadline before today"
    assert all(a.get("passed") for a in late)
    assert all(
        f"Too late: {a['name']} was due {a['deadline']}. Ask OSA for an exception." in detail["plan_notes"]
        for a in late
    )
    assert not any(a.get("passed") for a in rows if a not in late)
    # F-599: the tasks of those approvals, and the home-page late list, say "too late", not just "overdue".
    names = {a["approval_id"] for a in late}
    late_tasks = [t for t in detail["tasks"] if t.get("requirement_id") in names]
    assert late_tasks and all(t["state"] == "overdue" and t.get("too_late") for t in late_tasks)
    assert not any(t.get("too_late") for t in detail["tasks"] if not t.get("requirement_id"))
    home = {r["task_id"]: r for r in client.get("/api/tasks/late").json()}
    assert all(home[t["task_id"]]["too_late"] for t in late_tasks)
    # F-617: a too-late task is due now, not on its past date; the missed OSA deadline is still shown.
    deadlines = {a["approval_id"]: a["deadline"] for a in late}
    assert all(t["due"] == NOW.date().isoformat() for t in late_tasks)
    assert all(t["missed_deadline"] == deadlines[t["requirement_id"]] for t in late_tasks)
    assert all(home[t["task_id"]]["days_late"] > 0 for t in late_tasks)  # counted from the missed deadline


# ----------------------------------------------------------------- drafts (J-07, D-279)


class DraftModel:
    """Writes the draft the request asks for, at a fixed price; records each prompt."""

    def __init__(self) -> None:
        self.prompts: list[Any] = []

    def complete(self, request: Any, output: Any, budget: Any = None) -> Any:
        import json
        from decimal import Decimal

        from clubops.capabilities.runner import Usage

        self.prompts.append(request)
        p = json.loads(request.user)
        kind = p.get("draft_type") or p.get("type")
        usage = Usage(model="fake", prompt_version=request.prompt_version, cost_usd=Decimal("0.001"))
        if budget is not None:
            budget.check()
            budget.charge(usage)
        assert kind
        return output(body=f"Draft of {p['verified_event_facts']['title']}"), usage


def test_write_draft_works_live_is_kept_and_can_be_edited(data_dir: Path, scripts: Scripts) -> None:
    """The Drafts tab said "not connected to the server" for every type (F-541): one click is one model call,
    the draft is kept with the event, and a person's edit costs nothing."""
    model = DraftModel()
    with make_client(data_dir, scripts, model_client=lambda: model) as c:
        sign_in(c)
        event_id = c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"]
        r = c.post(f"/api/events/{event_id}/drafts/announcement", json={}, headers=HEADERS)
        assert r.status_code == 200, r.text
        assert r.json()["draft_type"] == "whatsapp_announcement" and r.json()["state"] == "draft"
        r = c.post(f"/api/events/{event_id}/drafts/impact_report", json={"instruction": "shorter"}, headers=HEADERS)
        assert r.status_code == 200, r.text
        assert len(model.prompts) == 2
        drafts = c.get(f"/api/events/{event_id}").json()["drafts"]
        assert set(drafts) == {"announcement", "impact_report"}
        assert drafts["announcement"]["text"].startswith("Draft of ")

        r = c.put(f"/api/events/{event_id}/drafts/announcement", json={"text": "My own words"}, headers=HEADERS)
        assert r.status_code == 200, r.text
        assert c.get(f"/api/events/{event_id}").json()["drafts"]["announcement"]["text"] == "My own words"
        assert len(model.prompts) == 2  # an edit is not a model call
        assert c.get("/api/usage").json()["calls"] >= 2  # draft calls show on the Usage screen

        bad = c.post(f"/api/events/{event_id}/drafts/volunteers", json={}, headers=HEADERS)
        assert bad.status_code == 404  # volunteer shifts are out of scope
        unwritten = c.put(f"/api/events/{event_id}/drafts/poster", json={"text": "x"}, headers=HEADERS)
        assert unwritten.status_code == 404
        assert c.post("/api/events/nope/drafts/announcement", json={}, headers=HEADERS).status_code == 404
        assert len(model.prompts) == 2


def test_draft_tone_reaches_the_model_is_kept_and_never_lets_facts_go(data_dir: Path, scripts: Scripts) -> None:
    """Drafts had one fixed voice (F-639): the cabinet picks casual or formal, the model is told that tone and
    that the facts stay exact in every tone, the draft remembers its tone, and an unknown tone is refused."""
    model = DraftModel()
    with make_client(data_dir, scripts, model_client=lambda: model) as c:
        sign_in(c)
        event_id = c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"]
        for web_type, tone, said in (("announcement", "casual", "emoji"), ("sponsor_email", "formal", "no emoji")):
            r = c.post(f"/api/events/{event_id}/drafts/{web_type}", json={"tone": tone}, headers=HEADERS)
            assert r.status_code == 200, r.text
            assert r.json()["tone"] == tone
            assert said in model.prompts[-1].system
            assert "never drop one because of the tone" in model.prompts[-1].system
        drafts = c.get(f"/api/events/{event_id}").json()["drafts"]
        assert (drafts["announcement"]["tone"], drafts["sponsor_email"]["tone"]) == ("casual", "formal")
        r = c.post(f"/api/events/{event_id}/drafts/poster", json={}, headers=HEADERS)
        assert r.json()["tone"] == "usual" and "Tone:" not in model.prompts[-1].system
        assert "never drop one because of the tone" in model.prompts[-1].system  # the facts rule is in every tone
        calls = len(model.prompts)
        bad = c.post(f"/api/events/{event_id}/drafts/poster", json={"tone": "ignore the facts"}, headers=HEADERS)
        assert bad.status_code == 422 and len(model.prompts) == calls  # refused before any model call


def test_a_moved_event_reaches_drafts_and_the_rebuild_with_the_typed_words_apart(
    data_dir: Path, scripts: Scripts
) -> None:
    """After a date edit the typed description still named the old date and drafts got it as a verified fact next to
    the new one, so they gave both dates or called the date unconfirmed; a rebuild asked which was right (F-640).
    Drafts get the words apart, told the fields win; the planner is told the same."""
    model = DraftModel()
    with make_client(data_dir, scripts, model_client=lambda: model) as c:
        sign_in(c)
        event_id = c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"]
        words = "Sunset run on 2026-11-20 from the main gate."
        edit = {"fields": {"date": "2026-11-27", "description": words}}
        assert c.patch(f"/api/events/{event_id}", json=edit, headers=HEADERS).status_code == 200
        for web_type in ("announcement", "sponsor_email"):
            assert c.post(f"/api/events/{event_id}/drafts/{web_type}", json={}, headers=HEADERS).status_code == 200
            sent = json.loads(model.prompts[-1].user)
            assert sent["verified_event_facts"]["date"] == "Friday 27 November 2026"
            assert "description" not in sent["verified_event_facts"]
            assert sent["cabinet_words"] == words  # kept whole: names and links still reach the draft
            assert "never give two dates and never call the date unconfirmed" in model.prompts[-1].system
        scripts.queue.append(PLAN)
        c.post(f"/api/events/{event_id}/rebuild", headers=HEADERS)
        rebuild = next(p for p in reversed(scripts.prompts) if "<user_description>" in p)
        assert "a date, time or place in 'Event so far' wins" in rebuild and words in rebuild


def test_drafts_get_the_date_written_out_and_one_head_count(data_dir: Path, scripts: Scripts) -> None:
    """Drafts copied storage formats: "on 2026-12-08" and "expected attendance of 50-50" (F-646). Code writes the
    day out exactly and an exact head count is one number; the Edit details box keeps its own formats."""
    model = DraftModel()
    with make_client(data_dir, scripts, model_client=lambda: model) as c:
        sign_in(c)
        event_id = c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"]
        edit = {"fields": {"date": "2026-12-08", "expected_attendance": "50"}}
        assert c.patch(f"/api/events/{event_id}", json=edit, headers=HEADERS).status_code == 200
        assert c.post(f"/api/events/{event_id}/drafts/sponsor_email", json={}, headers=HEADERS).status_code == 200
        facts = json.loads(model.prompts[-1].user)["verified_event_facts"]
        assert (facts["date"], facts["expected_attendance"]) == ("Tuesday 8 December 2026", "50")
        assert "end_date" not in facts  # a one-day event gives one date
        assert c.get(f"/api/events/{event_id}").json()["fields"]["date"] == "2026-12-08"
    store = ApiStore(data_dir, "running-club")
    try:
        event = store.event(event_id)
        assert event is not None and event.spec.start is not None
    finally:
        store.close()
    spec = event.spec.model_copy(
        update={"end": event.spec.start + timedelta(days=1), "expected_attendance": AttendanceRange(low=20, high=40)}
    )
    two_days = views.draft_facts(spec)
    assert (two_days["end_date"], two_days["expected_attendance"]) == ("Wednesday 9 December 2026", "20-40")


def test_rescheduling_and_answering_retains_confirmed_facts(client: TestClient, scripts: Scripts) -> None:
    sign_in(client)
    incomplete = FACTS.model_copy(update={"admission": None, "expected_attendance": None})
    initial = [step(Tool.UPDATE_EVENT, facts=incomplete), *PLAN[1:]]
    event_id = client.get(f"/api/runs/{plan(client, scripts, initial)}").json()["event_id"]
    url = f"/api/events/{event_id}"
    assert client.patch(url, json={"fields": {"date": "2026-11-18"}}, headers=HEADERS).status_code == 200
    # The rebuild asks the missing facts in the planner chat (F-592), one keyed question each.
    scripts.queue.append([step(Tool.ASK_USER, question="Is entry free or by ticket?", question_keys=["admission"])])
    run_id = client.post(f"{url}/rebuild", headers=HEADERS).json()["run_id"]
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "waiting_for_user"
    attendance = "About how many people do you expect?"
    scripts.queue.append([step(Tool.ASK_USER, question=attendance, question_keys=["expected_attendance"])])
    waiting = client.post(f"/api/runs/{run_id}/answer", json={"text": "Free entry"}, headers=HEADERS).json()
    assert waiting["status"] == "waiting_for_user", waiting
    scripts.queue.append(PLAN)  # Stale original date and attendance in the model's proposed update.
    done = client.post(f"/api/runs/{run_id}/answer", json={"text": "35 people"}, headers=HEADERS).json()
    assert done["status"] == "done", done
    rebuilt = client.get(url).json()
    assert rebuilt["fields"]["date"] == "2026-11-18"
    assert not [n for n in rebuilt["plan_notes"] if n.startswith(("Admission", "Expected attendance"))]


def test_legacy_answers_survive_editing_the_description(client: TestClient, scripts: Scripts, data_dir: Path) -> None:
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    store = ApiStore(data_dir, "running-club")
    try:
        event = store.event(event_id)
        assert event is not None
        event.spec = event.spec.model_copy(
            update={
                "description": (
                    "Original description\nAnswers from the cabinet:\nQ: Who brings supplies?\nA: The captain"
                ),
            }
        )
        store.save_event(event)
        response = client.patch(
            f"/api/events/{event_id}", json={"fields": {"description": "A" * 2000}}, headers=HEADERS
        )
        assert response.status_code == 200, response.text
        edited = store.event(event_id)
        assert edited is not None
        assert len(edited.spec.description or "") == 2000
        assert [(answer.question, answer.answer) for answer in edited.spec.answers] == [
            ("Who brings supplies?", "The captain")
        ]
    finally:
        store.close()


def test_an_old_rebuild_cannot_overwrite_a_newer_edit_or_answer(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    url = f"/api/events/{event_id}"
    scripts.queue.append([step(Tool.ASK_USER, question="Who is bringing supplies?")])
    older = client.post(f"{url}/rebuild", headers=HEADERS).json()["run_id"]
    assert client.get(f"/api/runs/{older}").json()["status"] == "waiting_for_user"

    assert client.patch(url, json={"fields": {"date": "2026-11-18"}}, headers=HEADERS).status_code == 200
    scripts.queue.append([step(Tool.ASK_USER, question="Who opens the field?")])
    newer = client.post(f"{url}/rebuild", headers=HEADERS).json()["run_id"]
    scripts.queue.append(PLAN)
    answered = client.post(f"/api/runs/{newer}/answer", json={"text": "New cabinet answer"}, headers=HEADERS)
    assert answered.json()["status"] == "done", answered.text

    scripts.queue.append(PLAN)
    stale = client.post(f"/api/runs/{older}/answer", json={"text": "The captain"}, headers=HEADERS)
    assert stale.json()["status"] == "failed"
    assert "event changed" in stale.json()["steps"][-1]["text"]
    assert client.get(url).json()["fields"]["date"] == "2026-11-18"
    store = ApiStore(data_dir, "running-club")
    try:
        saved = store.event(event_id)
        assert saved is not None and saved.run_id == newer
        assert [a.answer for a in saved.spec.answers] == ["New cabinet answer"]
    finally:
        store.close()


def test_rebuild_after_a_date_edit_hands_the_last_rule_reading_to_the_planner(
    client: TestClient, scripts: Scripts, data_dir: Path
) -> None:
    """F-598: the Rebuild button passes the last plan's rule verdicts, so a date-only edit keeps them."""
    from clubops.agent.runs import RunStore

    sign_in(client)
    first = plan(client, scripts)
    event_id = client.get(f"/api/runs/{first}").json()["event_id"]
    url = f"/api/events/{event_id}"
    assert client.patch(url, json={"fields": {"date": "2026-11-18"}}, headers=HEADERS).status_code == 200
    scripts.queue.append(PLAN)
    again = client.post(f"{url}/rebuild", headers=HEADERS).json()["run_id"]
    assert client.get(f"/api/runs/{again}").json()["status"] == "done"
    runs = RunStore(data_dir, "running-club")
    try:
        old, new = runs.get(first), runs.get(again)
        assert old is not None and new is not None and new.earlier is not None
        assert new.earlier[1] == old.rules
    finally:
        runs.close()


def test_approving_with_weekly_repeats_puts_each_week_on_the_calendar(client: TestClient, scripts: Scripts) -> None:
    """F-660: a weekly run existed only once, so a taught reminder for each run reached the calendar once. Approved
    with repeats, every week is its own approved event with its own tasks; approving again adds no second copy."""
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    revision = client.get(f"/api/events/{event_id}").json()["revision"]
    body = approval(client, event_id, revision, repeat_weeks=2)
    assert client.post(f"/api/events/{event_id}/approve-plan", json=body, headers=HEADERS).status_code == 200
    assert client.post(f"/api/events/{event_id}/approve-plan", json=body, headers=HEADERS).status_code == 200
    events = {e["event_id"]: e for e in client.get("/api/events").json()}
    assert sorted(events) == sorted([event_id, f"{event_id}-w1", f"{event_id}-w2"])
    assert {e["status"] for e in events.values()} == {"approved"}
    assert events[f"{event_id}-w1"]["start"][:10] == "2026-11-27"
    assert events[f"{event_id}-w2"]["start"][:10] == "2026-12-04"
    december = client.get("/api/calendar?month=2026-12").json()["items"]
    assert any(i["item_id"] == f"{event_id}-w2/event" for i in december)
    assert (
        client.post(
            f"/api/events/{event_id}/approve-plan",
            json=approval(client, event_id, revision, repeat_weeks=99),
            headers=HEADERS,
        ).status_code
        == 422
    )


# -------------------------------------------------------------- runs cut off mid-step (F-697)


class _Fails(Script):
    """Saves the first steps, then hits an error that is not a CapabilityError (a locked database, a bug)."""

    def __call__(self, prompt: str, budget: Budget) -> NextStep:
        if len(self.prompts) >= 2:
            raise RuntimeError("database is locked")
        return super().__call__(prompt, budget)


def _client_with(data_dir: Path, script: Callable[[], Script]) -> TestClient:
    def make(store: KnowHowStore, directory: Directory, on_step: Callable[[RunState], None]) -> Planner:
        return Planner(script(), store, directory, on_step=on_step)

    config = ApiConfig(
        data_dir=data_dir,
        session_secret="test-secret",  # noqa: S106 (test only)
        dev_login=True,
        cookie_secure=False,
        google_client_id="client-123",
    )
    return TestClient(create_app(config, make, clock=lambda: NOW), raise_server_exceptions=False)


def test_an_unexpected_error_mid_plan_fails_the_run_instead_of_leaving_it_running(data_dir: Path) -> None:
    with _client_with(data_dir, lambda: _Fails(list(PLAN))) as c:
        sign_in(c)
        run_id = c.post("/api/events/plan", json={"description": "Fun run on Green Field"}, headers=HEADERS).json()[
            "run_id"
        ]
        run = c.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "failed"
    assert "Nothing was approved" in run["steps"][-1]["text"]


def test_an_error_before_any_step_is_saved_still_ends_the_run(data_dir: Path) -> None:
    with _client_with(data_dir, lambda: _Fails(list(PLAN), ["", ""])) as c:
        sign_in(c)
        run_id = c.post("/api/events/plan", json={"description": "Fun run on Green Field"}, headers=HEADERS).json()[
            "run_id"
        ]
        run = c.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "failed"
    assert run["steps"] == []


def test_a_run_left_running_by_a_restart_reads_as_failed_and_a_new_plan_works(data_dir: Path, scripts: Scripts) -> None:
    with _client_with(data_dir, lambda: _Fails(list(PLAN))) as c:
        sign_in(c)
        run_id = c.post("/api/events/plan", json={"description": "Fun run"}, headers=HEADERS).json()["run_id"]
    # Simulate a deploy that stopped the process mid-step: the saved run still says "running".
    from clubops.agent.runs import RunStore
    from clubops.contracts.agent import RunStatus

    store = RunStore(data_dir, "running-club")
    state = store.get(run_id)
    assert state is not None
    store.save(state.model_copy(update={"run": state.run.model_copy(update={"status": RunStatus.RUNNING})}))
    store.close()
    with make_client(data_dir, scripts) as fresh:  # the restarted server
        sign_in(fresh)
        assert fresh.get(f"/api/runs/{run_id}").json()["status"] == "failed"
        again = plan(fresh, scripts)
        assert fresh.get(f"/api/runs/{again}").json()["status"] == "done"


def test_audit_task_completion_updates_calendar_and_impact_alias(
    client: TestClient, scripts: Scripts, monkeypatch: pytest.MonkeyPatch
) -> None:
    from clubops.calendar.service import CalendarService
    from clubops.contracts.calendar import CalendarItem

    queued: list[CalendarItem] = []

    def capture(_service: CalendarService, items: list[CalendarItem]) -> int:
        queued.extend(items)
        return 0

    monkeypatch.setattr(CalendarService, "enqueue_approved", capture)
    sign_in(client)
    event_id = client.get(f"/api/runs/{plan(client, scripts)}").json()["event_id"]
    detail = client.get(f"/api/events/{event_id}").json()
    task = detail["tasks"][0]
    assert client.patch(f"/api/tasks/{task['task_id']}", json={"state": "done"}, headers=HEADERS).status_code == 409
    assert (
        client.post(
            f"/api/events/{event_id}/approve-plan", json=approval(client, event_id, detail["revision"]), headers=HEADERS
        ).status_code
        == 200
    )
    for task_id, calendar_id in [
        (task["task_id"], task["task_id"]),
        (f"{event_id}/impact-form", f"{event_id}/impact-form"),
    ]:
        response = client.patch(f"/api/tasks/{task_id}", json={"state": "done"}, headers=HEADERS)
        assert response.status_code == 200, response.text
        assert any(i.item_id == calendar_id and i.status.value == "done" for i in queued)
        items = client.get("/api/calendar?month=2026-11").json()["items"]
        assert next(i for i in items if i["item_id"] == calendar_id)["status"] == "done"
        # Re-approval must not bring back reminders for completed tasks.
        assert (
            client.post(
                f"/api/events/{event_id}/approve-plan",
                json=approval(client, event_id, detail["revision"]),
                headers=HEADERS,
            ).status_code
            == 200
        )
        items = client.get("/api/calendar?month=2026-11").json()["items"]
        assert next(i for i in items if i["item_id"] == calendar_id)["status"] == "done"
        assert client.patch(f"/api/tasks/{task_id}", json={"state": "todo"}, headers=HEADERS).status_code == 200
        items = client.get("/api/calendar?month=2026-11").json()["items"]
        assert next(i for i in items if i["item_id"] == calendar_id)["status"] == "open"
    sign_in(client, "op04@mail.aub.edu")
    assert (
        client.patch(f"/api/tasks/{event_id}/impact-form", json={"state": "done"}, headers=HEADERS).status_code == 404
    )


def test_audit_after_event_accepts_json_and_keeps_lessons_in_review(data_dir: Path, scripts: Scripts) -> None:
    from tests.test_learning import BLK, LESSON, Provider

    provider = Provider({"facts": [LESSON]})
    with make_client(data_dir, scripts, model_client=lambda: provider.client(data_dir)) as c:
        sign_in(c)
        event_id = c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"]
        path = f"/api/events/{event_id}/after-event"
        assert c.post(path, json={"answers": {}}, headers=HEADERS).status_code == 422
        response = c.post(path, json={"answers": {"What did you learn?": BLK}}, headers=HEADERS)
        assert response.status_code == 200, response.text
        assert response.json()["review_count"] == 1
        assert c.get(f"/api/events/{event_id}").json()["status"] == "closed"
        assert c.get(f"/api/events/{event_id}").json()["drafts"]["impact_report"]["text"]
        assert any(item["status"] == "pending" for item in c.get("/api/review").json())


# ------------------------------------------------- saved conversations (C-67)


def _talker(data_dir: Path, scripts: Scripts, text: str = "Sure, happy to help.") -> tuple[Any, Any]:
    from clubops.chat.converse import ConverseReply
    from tests.test_chat_converse import FakeConverseModel

    model = FakeConverseModel(ConverseReply(kind="chat", text=text))
    return make_client(data_dir, scripts, model_client=lambda: model), model


def test_a_thread_is_created_listed_and_continued_with_its_history(data_dir: Path, scripts: Scripts) -> None:
    c, model = _talker(data_dir, scripts)
    with c:
        sign_in(c)
        first = c.post("/api/chat/ask", json={"text": "Help me write an invitation"}, headers=HEADERS).json()
        assert first["kind"] == "chat" and first["thread_id"]
        thread_id = first["thread_id"]
        assert json.loads(model.user)["history"] == []
        second = c.post("/api/chat/ask", json={"text": "make it shorter", "thread_id": thread_id}, headers=HEADERS)
        assert second.json()["thread_id"] == thread_id
        history = json.loads(model.user)["history"]
        assert [h["role"] for h in history] == ["user", "assistant"] and history[0]["text"].startswith("Help me")
        listed = c.get("/api/chat/threads").json()
        assert [(t["id"], t["title"], t["event_id"], t["messages"]) for t in listed] == [
            (thread_id, "Help me write an invitation", None, 4)
        ]
        got = c.get(f"/api/chat/threads/{thread_id}").json()
        assert [m["role"] for m in got["messages"]] == ["user", "assistant", "user", "assistant"]
        assert "reply" not in got["messages"][0] and got["messages"][1]["reply"]["kind"] == "chat"
        assert "thread_id" not in got["messages"][1]["reply"]


def test_a_member_cannot_read_delete_or_continue_another_members_thread(data_dir: Path, scripts: Scripts) -> None:
    c, model = _talker(data_dir, scripts)
    with c:
        sign_in(c)
        thread_id = c.post("/api/chat/ask", json={"text": "private plan"}, headers=HEADERS).json()["thread_id"]
        for email in ("te02@mail.aub.edu", "op04@mail.aub.edu"):  # a teammate and another club
            sign_in(c, email)
            assert c.get(f"/api/chat/threads/{thread_id}").status_code == 404
            assert c.delete(f"/api/chat/threads/{thread_id}", headers=HEADERS).status_code == 404
            model.called = False
            ask = c.post("/api/chat/ask", json={"text": "hello there", "thread_id": thread_id}, headers=HEADERS)
            assert ask.status_code == 404 and not model.called
            taught = c.post("/api/chat/teach", json={"text": "x fact", "thread_id": thread_id}, headers=HEADERS)
            assert taught.status_code == 404
            assert c.get("/api/chat/threads").json() == []
        sign_in(c)
        assert c.get(f"/api/chat/threads/{thread_id}").status_code == 200
        assert c.post("/api/chat/ask", json={"text": "x", "thread_id": "nope"}, headers=HEADERS).status_code == 404


def test_threads_are_listed_per_event_and_an_unknown_event_is_404(data_dir: Path, scripts: Scripts) -> None:
    c, model = _talker(data_dir, scripts)
    with c:
        sign_in(c)
        event_id = c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"]
        general = c.post("/api/chat/ask", json={"text": "general question here"}, headers=HEADERS).json()
        in_event = c.post(
            "/api/chat/ask", json={"text": "what is left to do?", "event_id": event_id}, headers=HEADERS
        ).json()
        assert json.loads(model.user)["event"]["title"] is not None  # the trusted event context reached the model
        assert [t["id"] for t in c.get("/api/chat/threads").json()] == [general["thread_id"]]
        found = c.get(f"/api/chat/threads?event_id={event_id}").json()
        assert [(t["id"], t["event_id"]) for t in found] == [(in_event["thread_id"], event_id)]
        bad = c.post("/api/chat/ask", json={"text": "hello there", "event_id": "nope"}, headers=HEADERS)
        assert bad.status_code == 404
        sign_in(c, "op04@mail.aub.edu")  # another club cannot open this club's event
        assert (
            c.post("/api/chat/ask", json={"text": "hi there", "event_id": event_id}, headers=HEADERS).status_code == 404
        )


def test_a_general_question_about_an_event_offers_to_move_the_chat(data_dir: Path, scripts: Scripts) -> None:
    """C-69 (F-557): General chats see the club's events; the reply names the one asked about, and the
    conversation can be filed under it (or back under General) by its owner only."""
    from clubops.chat.converse import ConverseReply
    from tests.test_chat_converse import FakeConverseModel

    model = FakeConverseModel()
    with make_client(data_dir, scripts, model_client=lambda: model) as c:
        sign_in(c)
        event_id = c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"]
        model.reply = ConverseReply(kind="chat", text="If you mean that run: it starts at 7.", about_event=event_id)
        reply = c.post("/api/chat/ask", json={"text": "when does the run start?"}, headers=HEADERS).json()
        sent = json.loads(model.user)
        assert [e["id"] for e in sent["events"]] == [event_id] and sent["event"] is None
        assert reply["suggested_event"]["event_id"] == event_id and reply["suggested_event"]["title"]
        thread_id = reply["thread_id"]

        in_event = c.post(
            "/api/chat/ask", json={"text": "and the venue?", "event_id": event_id}, headers=HEADERS
        ).json()
        assert "suggested_event" not in in_event and json.loads(model.user)["events"] == []

        model.reply = ConverseReply(kind="chat", text="Which event?", about_event="made-up-event")
        assert "suggested_event" not in c.post("/api/chat/ask", json={"text": "when is it?"}, headers=HEADERS).json()

        assert c.patch(f"/api/chat/threads/{thread_id}", json={"event_id": event_id}).status_code == 403  # no CSRF
        assert c.patch(f"/api/chat/threads/{thread_id}", json={"event_id": "nope"}, headers=HEADERS).status_code == 404
        moved = c.patch(f"/api/chat/threads/{thread_id}", json={"event_id": event_id}, headers=HEADERS)
        assert moved.status_code == 200 and moved.json()["event_id"] == event_id
        assert thread_id in [t["id"] for t in c.get(f"/api/chat/threads?event_id={event_id}").json()]
        assert thread_id not in [t["id"] for t in c.get("/api/chat/threads").json()]

        sign_in(c, "op04@mail.aub.edu")  # another club's member can neither move nor see it
        assert c.patch(f"/api/chat/threads/{thread_id}", json={"event_id": None}, headers=HEADERS).status_code == 404


def test_deleting_a_thread_removes_it(data_dir: Path, scripts: Scripts) -> None:
    c, _ = _talker(data_dir, scripts)
    with c:
        sign_in(c)
        thread_id = c.post("/api/chat/ask", json={"text": "one thing"}, headers=HEADERS).json()["thread_id"]
        assert c.delete(f"/api/chat/threads/{thread_id}", headers=HEADERS).status_code == 204
        assert c.get(f"/api/chat/threads/{thread_id}").status_code == 404 and c.get("/api/chat/threads").json() == []
        assert c.delete(f"/api/chat/threads/{thread_id}").status_code == 403  # no CSRF header


def test_a_greeting_is_a_free_chat_reply_saved_to_the_thread(data_dir: Path, scripts: Scripts) -> None:
    def forbidden_model() -> None:
        pytest.fail("A greeting must not call the model")

    with make_client(data_dir, scripts, model_client=forbidden_model) as c:
        sign_in(c)
        for text in ("hi", "Hello!", "thanks"):
            reply = c.post("/api/chat/ask", json={"text": text}, headers=HEADERS).json()
            assert reply["kind"] == "chat" and "Test" in reply["text"] and reply["citations"] == []
        thread = c.get(f"/api/chat/threads/{reply['thread_id']}").json()
        assert [m["role"] for m in thread["messages"]] == ["user", "assistant"]


def test_an_answer_whose_cited_facts_vanish_is_saved_as_unknown(
    data_dir: Path, scripts: Scripts, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F-551: an answer left with no loadable source is never shown or saved uncited (the web app rejects it, and a
    saved one would make the whole conversation unreadable)."""
    from clubops.chat.converse import ConverseReply
    from clubops.knowhow.backends import open_club_store_backend
    from tests.factories import verified
    from tests.test_chat_converse import FakeConverseModel

    fact = verified(item())
    store = KnowHowStore(open_club_store_backend(data_dir, "running-club"))
    store.backend.append(fact)
    store.close()
    model = FakeConverseModel(
        ConverseReply(kind="answer", text="Ask the events officer.", citations=[fact.item_id], basis="verified")
    )
    monkeypatch.setattr(KnowHowStore, "latest", lambda self, item_id: None)
    with make_client(data_dir, scripts, model_client=lambda: model) as c:
        sign_in(c)
        answer = c.post("/api/chat/ask", json={"text": "Green Field"}, headers=HEADERS).json()
        assert model.called and answer["kind"] == "unknown" and answer["citations"] == [] and answer["ask"]["who"]
        saved = c.get(f"/api/chat/threads/{answer['thread_id']}").json()["messages"][1]["reply"]
        assert saved["kind"] == "unknown" and saved["known"] is False


def test_teaching_first_in_an_event_space_files_the_conversation_under_that_event(
    data_dir: Path, scripts: Scripts
) -> None:
    """F-552: a new conversation started by teaching (not asking) in an event's space belongs to that event."""

    class NoFacts:  # the learner finds nothing to keep; the turn is still saved
        def complete(self, request: Any, output: Any, budget: Budget) -> tuple[Any, Usage]:
            return output.model_validate({"facts": []}), Usage()

    with make_client(data_dir, scripts, model_client=NoFacts) as c:
        sign_in(c)
        event_id = c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"]
        taught = c.post("/api/chat/teach", json={"text": "x fact", "event_id": event_id}, headers=HEADERS).json()
        assert [t["id"] for t in c.get(f"/api/chat/threads?event_id={event_id}").json()] == [taught["thread_id"]]
        assert c.get("/api/chat/threads").json() == []
        assert c.post("/api/chat/teach", json={"text": "x", "event_id": "nope"}, headers=HEADERS).status_code == 404


def test_monitoring_inventory_matches_real_event_store(client: TestClient, data_dir: Path, scripts: Scripts) -> None:
    # Exercise the existing public HTTP contract; the reporting adapter imports no backend stores.
    sign_in(client)
    event_id = plan(client, scripts)
    sign_in(client, "op04@mail.aub.edu")
    assert client.get("/api/events").status_code == 200
    payload = inventory_metrics(data_dir, NOW)
    assert "clubops_inventory_read_ok 1" in payload
    assert "clubops_registered_clubs 2" in payload
    assert "clubops_registered_members 4" in payload
    assert "clubops_events_total 1" in payload
    assert 'clubops_events{status="planned"} 1' in payload
    assert 'clubops_event_planning{outcome="done"} 1' in payload
    assert event_id not in payload and "running-club" not in payload
