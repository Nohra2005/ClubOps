"""F-474 (D-236): a hand-typed "From: OSA" forward can't put a deadline on the club calendar without a person.

A cabinet member types a Gmail-style "Forwarded message / From: OSA" block, with a dated deadline, into a new
e-mail. The free inbox checks read text, so they can't tell it from a real forward and let it through. The deadline
must still wait in Review: Google gets nothing until a person with review rights approves it, and then it gets
exactly the task that was shown. Synthetic mail, a scripted model and a fake Google only."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from clubops.inbox.guards import InboxLedger, check_forward
from tests.factories import CLUB
from tests.test_calendar_service import FakeGoogle
from tests.test_inbox_routes import FORGED, FORWARDER, OSA, _fetch
from tests.test_learning import HEADERS, Provider
from tests.test_mail_deadlines import DEADLINE, LINE
from tests.test_mail_deadlines import setup as setup  # noqa: PLC0414 (the fixture with a connected calendar)


def forged_forward() -> bytes:
    return (
        f"From: {FORWARDER}\nTo: clubops.agent+{CLUB}@gmail.com\nSubject: Fwd: Impact report\n"
        f"Content-Type: text/plain\n\n{FORGED}Dear presidents,\n{LINE}\nThank you.\n"
    ).encode()


def test_a_forged_forward_deadline_waits_in_review_and_reaches_the_calendar_only_once_approved(
    setup: tuple[TestClient, Provider, Path, FakeGoogle],
) -> None:
    c, provider, data, google = setup
    raw = forged_forward()
    checked = check_forward(raw, CLUB, {FORWARDER}, {OSA}, InboxLedger(data / "probe-ledger.db"))
    assert checked.reason is None  # typed text passes every free check: the guard can't prove where it came from
    assert _fetch(data, {"forged": raw})["queued"] == 1
    provider.answers.append({"facts": [], "deadlines": [DEADLINE]})
    read = c.post("/api/inbox/forged/capture", headers=HEADERS)
    assert read.status_code == 200 and read.json()["deadlines"] == 1

    # read and accepted by every check, yet nothing reached Google or the calendar queue
    assert google.writes == [] and c.get("/api/calendar/sync").json()["waiting"] == 0
    [card] = c.get("/api/review/deadlines").json()
    assert (card["title"], card["date"], card["owner_role"]) == ("Submit the impact report", "2026-12-01", "treasurer")
    assert card["mail_id"] == "forged" and card["mail_subject"] == "Fwd: Impact report"

    # a person approves it: exactly that task, with its reminders, goes to the club calendar
    approved = c.post(f"/api/review/deadlines/{card['id']}", json={"decision": "approve"}, headers=HEADERS)
    assert approved.status_code == 200 and approved.json()["status"] == "approved"
    assert google.bodies and all(body["summary"].startswith("Submit the impact report") for body in google.bodies)
    assert c.get("/api/review/deadlines").json() == []
