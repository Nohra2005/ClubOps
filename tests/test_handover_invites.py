"""Handover by invitation (F-392): a mistyped e-mail once took the president role at once. Now the role changes hands
only when the invited Google account signs in, and then at once, with no second confirmation (F-722, D-405)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from clubops.api.app import ApiConfig, create_app
from clubops.api.invites import InviteStore, beta_test_users
from tests.test_handover_interview import (  # noqa: F401 (app_client is a fixture)
    BLK,
    GOOGLE,
    HEADERS,
    LESSON,
    NOW,
    _google,
    accept,
    app_client,
    invite_successor,
    sign_in,
    start,
    submission,
)

NEW = {"name": "New Events", "email": "ne09@mail.aub.edu"}
Client = tuple[TestClient, object, str]


def invited(c: TestClient, officer: str, as_email: str = "te02@mail.aub.edu") -> tuple[dict[str, str], str]:
    interview = start(c, officer)
    sign_in(c, as_email)
    return invite_successor(c, {"interview_id": interview["id"], **NEW})


def test_hand_over_only_invites_and_the_outgoing_officer_keeps_access(app_client: Client) -> None:  # noqa: F811
    c, _, officer = app_client
    invite, _ = invited(c, officer)
    assert invite["status"] == "pending" and invite["email"] == NEW["email"]
    assert c.get("/api/me").json()["role"] == "events"  # still in place
    assert c.get("/api/handover-interviews/events", params={"member_id": officer}).json()["successor"] is None


def test_a_mistyped_e_mail_cannot_accept_and_nothing_changes(app_client: Client) -> None:  # noqa: F811
    c, _, officer = app_client
    invite, token = invited(c, officer)
    wrong = accept(c, token, "news.shabab@gmail.com")
    assert wrong.status_code == 403 and NEW["email"] in wrong.json()["detail"]
    assert c.post(f"/api/handover-invites/{invite['invite_id']}/leave", headers=HEADERS).status_code == 409
    assert c.get("/api/me").json()["role"] == "events"
    assert (
        c.post("/api/handover-invites/accept", json={"token": "x" * 20, "credential": "c"}, headers=HEADERS).status_code
        == 404
    )


def test_accepting_the_link_hands_the_role_over_at_once_and_signs_the_successor_in(app_client: Client) -> None:  # noqa: F811
    c, provider, officer = app_client
    interview = start(c, officer)
    provider.answers.append({"facts": [LESSON]})  # type: ignore[attr-defined]
    sign_in(c, "te02@mail.aub.edu")
    c.post("/api/handover-interviews/events/answers", json=submission(interview, "s1", BLK), headers=HEADERS)
    outgoing = c.cookies.get("clubops_session")
    _, token = invite_successor(c, {"interview_id": interview["id"], **NEW})
    assert [i["status"] for i in c.get("/api/handover-invites").json()] == ["pending"]
    preview = c.get("/api/handover-invites/preview", params={"token": token}).json()
    assert preview["role_name"] and preview["status"] == "pending"
    c.cookies.clear()  # the invitee's own browser
    done = accept(c, token, NEW["email"])
    assert done.status_code == 200 and done.json()["status"] == "done"
    me = c.get("/api/me").json()  # signed in to the new role by the same call
    assert me["role"] == "events" and me["user"]["name"] == "New Events"
    assert accept(c, token, NEW["email"]).status_code == 200  # a second click only signs in again
    assert c.get("/api/me").json()["user"]["name"] == "New Events"
    c.cookies.clear()
    c.cookies.set("clubops_session", str(outgoing))
    assert c.get("/api/me").status_code == 401  # the outgoing officer was signed out, with no Leave
    assert c.post("/api/auth/dev", json={"email": "te02@mail.aub.edu"}, headers=HEADERS).status_code == 403
    sign_in(c, "tp01@mail.aub.edu")
    assert [i["status"] for i in c.get("/api/handover-invites").json()] == ["done"]
    assert c.get("/api/me").json()["handover_accepted"] == []  # nothing left to confirm
    record = c.get("/api/handover-interviews/events", params={"member_id": officer}).json()
    assert record["successor"]["name"] == "New Events" and record["answered_count"] == 1


def test_signing_in_with_the_invited_account_completes_the_handover(app_client: Client) -> None:  # noqa: F811
    """F-722: the successor used the ordinary sign-in page, not the link, and was refused."""
    c, _, officer = app_client
    invite, _ = invited(c, officer)
    c.cookies.clear()
    GOOGLE["email"] = "news.shabab@gmail.com"  # a different Google account is still refused
    assert c.post("/api/auth/google", json={"credential": "x" * 20}, headers=HEADERS).status_code == 403
    GOOGLE["email"] = NEW["email"].upper()  # Google's casing does not matter
    signed = c.post("/api/auth/google", json={"credential": "x" * 20}, headers=HEADERS)
    assert signed.status_code == 200, signed.text
    assert signed.json()["role"] == "events" and signed.json()["user"]["name"] == "New Events"
    assert c.get("/api/me").json()["user"]["email"] == NEW["email"]
    sign_in(c, "tp01@mail.aub.edu")
    seen = c.get("/api/handover-invites").json()
    assert [(i["invite_id"], i["status"]) for i in seen] == [(invite["invite_id"], "done")]
    assert "te02@mail.aub.edu" not in [m["email"] for m in c.get("/api/cabinet").json()]


def test_the_dev_sign_in_completes_an_open_invitation_too(app_client: Client) -> None:  # noqa: F811
    c, _, officer = app_client
    invited(c, officer)
    sign_in(c, NEW["email"])
    assert c.get("/api/me").json()["role"] == "events"


def test_a_cancelled_invitation_is_not_completed_by_signing_in(tmp_path: Path) -> None:
    with make_app(tmp_path) as c:
        interview = start_events(c)
        url = "/api/handover-interviews/events/hand-over"
        sent = c.post(url, json={"interview_id": interview["id"], **NEW}, headers=HEADERS).json()
        assert c.post(f"/api/handover-invites/{sent['invite']['invite_id']}/cancel", headers=HEADERS).status_code == 204
        assert c.post("/api/auth/dev", json={"email": NEW["email"]}, headers=HEADERS).status_code == 403


def test_an_invitation_is_claimed_once_and_not_after_it_expires(tmp_path: Path) -> None:
    store = InviteStore(tmp_path)
    invite, _ = store.create(
        club_id="c",
        interview_id="i",
        role="events",
        role_name="Events",
        outgoing_id="m",
        invited_by="m",
        name="N",
        email="n@x.com",
        now=NOW,
    )
    found = store.open_for("N@x.com", NOW)
    assert found is not None and found["invite_id"] == invite["invite_id"]
    assert store.open_for("n@x.com", NOW + timedelta(days=8)) is None
    with pytest.raises(Exception, match="changed"):
        store.claim(invite["invite_id"], NOW + timedelta(days=8))
    assert store.claim(invite["invite_id"], NOW) == "pending"
    with pytest.raises(Exception, match="changed"):
        store.claim(invite["invite_id"], NOW)  # two sign-ins at once swap only once
    assert store.open_for("n@x.com", NOW) is None


def test_an_invitation_accepted_before_d405_still_completes_with_leave(
    app_client: Client,  # noqa: F811
    tmp_path: Path,
) -> None:
    c, _, officer = app_client
    invite, _ = invited(c, officer)
    InviteStore(tmp_path).set_status(invite["invite_id"], "accepted", only_from=("pending",))  # as stored before
    assert len(c.get("/api/me").json()["handover_accepted"]) == 1
    left = c.post(f"/api/handover-invites/{invite['invite_id']}/leave", headers=HEADERS)
    assert left.json() == {"left": True, "session_ended": True}
    sign_in(c, NEW["email"])
    assert c.get("/api/me").json()["user"]["name"] == "New Events"


def test_only_the_president_or_the_outgoing_officer_can_invite_cancel_or_leave(app_client: Client) -> None:  # noqa: F811
    c, _, officer = app_client
    invite, token = invited(c, officer)
    sign_in(c, "tp01@mail.aub.edu")
    assert len(c.get("/api/handover-invites").json()) == 1  # the president sees it too
    assert c.post(f"/api/handover-invites/{invite['invite_id']}/cancel", headers=HEADERS).status_code == 204
    assert c.post(f"/api/handover-invites/{invite['invite_id']}/leave", headers=HEADERS).status_code == 409
    expired = c.post("/api/handover-invites/accept", json={"token": token, "credential": "x"}, headers=HEADERS)
    assert expired.status_code == 410  # a cancelled link never works


def test_a_new_invitation_replaces_the_old_one(app_client: Client) -> None:  # noqa: F811
    c, _, officer = app_client
    interview = start(c, officer)
    sign_in(c, "te02@mail.aub.edu")
    _, first = invite_successor(c, {"interview_id": interview["id"], **NEW})
    invite_successor(c, {"interview_id": interview["id"], "name": "Other", "email": "ot10@mail.aub.edu"})
    assert accept(c, first, NEW["email"]).status_code == 410
    assert [i["status"] for i in c.get("/api/handover-invites").json()].count("pending") == 1


def test_the_beta_test_user_check_is_a_setting_and_off_when_empty(tmp_path: Path) -> None:
    assert beta_test_users({}) == frozenset()
    assert beta_test_users({"CLUBOPS_BETA_TEST_USERS": " A@x.com, b@x.com ,"}) == {"a@x.com", "b@x.com"}


def make_app(tmp_path: Path, **config: object) -> TestClient:
    from clubops.api.security import MemberStore
    from clubops.contracts.common import Role
    from tests.factories import CLUB
    from tests.test_learning import Provider

    people = MemberStore(tmp_path)
    people.add(CLUB, "Test President", "tp01@mail.aub.edu", Role.PRESIDENT)
    people.add(CLUB, "Test Events", "te02@mail.aub.edu", Role.EVENTS)
    people.close()
    cfg = ApiConfig(
        data_dir=tmp_path,
        session_secret="t",  # noqa: S106
        dev_login=True,
        cookie_secure=False,
        google_client_id="client-123",
        **config,  # type: ignore[arg-type]
    )
    provider = Provider()
    return TestClient(
        create_app(
            cfg,
            clock=lambda: NOW,
            model_client=lambda: provider.client(tmp_path),
            google_transport=httpx.MockTransport(_google),
        )
    )


def start_events(c: TestClient) -> dict[str, str]:
    sign_in(c, "tp01@mail.aub.edu")
    found = next(m for m in c.get("/api/cabinet").json() if m["email"] == "te02@mail.aub.edu")
    return dict(
        c.post(
            "/api/handover-interviews/start", json={"role": "events", "member_id": found["member_id"]}, headers=HEADERS
        ).json()
    )


def test_beta_invitees_must_be_google_test_users(tmp_path: Path) -> None:
    with make_app(tmp_path, beta_test_users=frozenset({NEW["email"]})) as c:
        interview = start_events(c)
        url = "/api/handover-interviews/events/hand-over"
        typo = c.post(
            url, json={"interview_id": interview["id"], "name": "X", "email": "news.shabab@gmail.com"}, headers=HEADERS
        )
        assert typo.status_code == 422 and "test user" in typo.json()["detail"]
        assert c.post(url, json={"interview_id": interview["id"], **NEW}, headers=HEADERS).status_code == 200


def test_an_expired_invitation_cannot_be_accepted(tmp_path: Path) -> None:
    store = InviteStore(tmp_path)
    invite, token = store.create(
        club_id="c",
        interview_id="i",
        role="events",
        role_name="Events",
        outgoing_id="m",
        invited_by="m",
        name="N",
        email="n@x.com",
        now=NOW,
    )
    later = NOW + timedelta(days=8)
    assert store.get(invite["invite_id"], later)["status"] == "expired"
    with pytest.raises(Exception, match="expired"):
        store.accept(token, "n@x.com", later)


def test_operator_can_list_cancel_and_restore_a_president(tmp_path: Path) -> None:
    """What the developer dashboard needs: no database edits to undo a mistaken handover."""
    from clubops.gmail_connect import GmailSettings

    admin = "admin@example.org"  # J-38: the operator is the ClubOps admin, with an admin session and no club
    with make_app(tmp_path, gmail=GmailSettings(operators=frozenset({admin}))) as c:
        interview = start_events(c)
        sent = c.post(
            "/api/handover-interviews/events/hand-over", json={"interview_id": interview["id"], **NEW}, headers=HEADERS
        ).json()
        president = c.cookies.get("clubops_session")
        sign_in(c, admin)
        listed = c.get("/api/operator/handover-invites").json()
        assert [i["invite_id"] for i in listed] == [sent["invite"]["invite_id"]] and listed[0]["outgoing_name"]
        cancel = f"/api/operator/handover-invites/{sent['invite']['invite_id']}/cancel"
        assert c.post(cancel, headers=HEADERS).status_code == 204
        assert c.post(cancel, headers=HEADERS).status_code == 409
        url = "/api/operator/clubs/running-club/president"
        body = {"name": "Real President", "email": "rp03@mail.aub.edu"}
        assert c.post(url, json={**body, "email": "te02@mail.aub.edu"}, headers=HEADERS).status_code == 422
        done = c.post(url, json=body, headers=HEADERS)
        assert done.status_code == 200 and done.json()["replaced_email"] == "tp01@mail.aub.edu"
        actions = [a["action"] for a in c.get("/api/admin/activity").json()]
        assert actions[:2] == ["set_president", "cancel_invite"]
        c.cookies.clear()
        c.cookies.set("clubops_session", str(president))
        assert c.get("/api/me").status_code == 401  # the replaced president's session ended
        sign_in(c, "rp03@mail.aub.edu")
        assert c.get("/api/me").json()["role"] == "president"
        assert c.get("/api/operator/handover-invites").status_code == 403  # a president is not the admin
        sign_in(c, admin)
        assert c.post("/api/operator/clubs/nowhere/president", json=body, headers=HEADERS).status_code in {403, 404}


def test_an_ordinary_president_cannot_use_the_operator_routes(app_client: Client) -> None:  # noqa: F811
    c, _, officer = app_client
    start(c, officer)
    assert c.get("/api/operator/handover-invites").status_code == 403
    body = {"name": "Real President", "email": "rp03@mail.aub.edu"}
    assert c.post("/api/operator/clubs/running-club/president", json=body, headers=HEADERS).status_code == 403


def test_the_invitation_is_e_mailed_from_the_clubops_account_when_it_can_send(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from clubops.gmail_connect import GmailConnectError, GmailService

    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(GmailService, "send_notice", lambda self, to, subject, text: sent.append((to, subject, text)))
    with make_app(tmp_path) as c:
        interview = start_events(c)
        url = "/api/handover-interviews/events/hand-over"
        done = c.post(url, json={"interview_id": interview["id"], **NEW}, headers=HEADERS).json()
        assert done["email_sent"] is True and done["link"] is None  # the link is only shown when mail failed
        to, subject, text = sent[0]
        assert to == NEW["email"] and subject.startswith("You're invited to become ") and "accept-invite?token=" in text

        def refuse(self: object, to: str, subject: str, text: str) -> None:
            raise GmailConnectError("not connected")

        monkeypatch.setattr(GmailService, "send_notice", refuse)
        failed = c.post(url, json={"interview_id": interview["id"], **NEW}, headers=HEADERS).json()
        assert failed["email_sent"] is False and failed["email_problem"] == "not connected" and failed["link"]


def test_inviting_the_president_into_another_seat_or_the_leaving_officer_is_refused(app_client: Client) -> None:  # noqa: F811
    c, _, officer = app_client
    interview = start(c, officer)
    url = "/api/handover-interviews/events/hand-over"
    for email, why in (("tp01@mail.aub.edu", "president"), ("te02@mail.aub.edu", "leaving")):
        body = {"interview_id": interview["id"], "name": "X", "email": email}
        refused = c.post(url, json=body, headers=HEADERS)
        assert refused.status_code == 422 and why in refused.json()["detail"]


def president_invites_events_officer(c: TestClient) -> tuple[str, str, str]:
    """(token, president's session, events officer's member id): the president invites the events officer to be
    the next president."""
    sign_in(c, "tp01@mail.aub.edu")
    cabinet = c.get("/api/cabinet").json()
    president = next(m for m in cabinet if m["email"] == "tp01@mail.aub.edu")
    events = next(m for m in cabinet if m["email"] == "te02@mail.aub.edu")
    interview = c.post(
        "/api/handover-interviews/start",
        json={"role": "president", "member_id": president["member_id"]},
        headers=HEADERS,
    ).json()
    url = "/api/handover-interviews/president/hand-over"
    body = {"interview_id": interview["id"], "name": "Test Events", "email": "te02@mail.aub.edu"}
    sent = c.post(url, json=body, headers=HEADERS)
    assert sent.status_code == 200, sent.text
    return sent.json()["link"].split("token=")[1], str(c.cookies.get("clubops_session")), events["member_id"]


def assert_events_officer_is_president(c: TestClient, events_id: str, president_session: str) -> None:
    me = c.get("/api/me").json()
    assert me["role"] == "president" and me["user"]["member_id"] == events_id  # same row, new seat
    rows = c.get("/api/cabinet").json()
    assert [m["email"] for m in rows].count("te02@mail.aub.edu") == 1
    assert "tp01@mail.aub.edu" not in [m["email"] for m in rows]
    assert c.post("/api/auth/dev", json={"email": "tp01@mail.aub.edu"}, headers=HEADERS).status_code == 403
    c.cookies.clear()
    c.cookies.set("clubops_session", president_session)
    assert c.get("/api/me").status_code == 401  # the outgoing president was signed out, with no Leave


def test_a_cabinet_member_accepting_the_link_becomes_president_at_once(tmp_path: Path) -> None:
    """Existing officers are invitable: their own row takes the seat, the old seat is vacated (D-398, D-405)."""
    with make_app(tmp_path) as c:
        token, president_session, events_id = president_invites_events_officer(c)
        c.cookies.clear()
        done = accept(c, token, "te02@mail.aub.edu")
        assert done.status_code == 200 and done.json()["status"] == "done"
        assert_events_officer_is_president(c, events_id, president_session)


def test_a_cabinet_member_signing_in_as_usual_becomes_president_at_once(tmp_path: Path) -> None:
    """F-722 as seen on 4 Dec: the social media officer accepted, signed in, and was still social media."""
    with make_app(tmp_path) as c:
        _, president_session, events_id = president_invites_events_officer(c)
        c.cookies.clear()
        GOOGLE["email"] = "te02@mail.aub.edu"
        signed = c.post("/api/auth/google", json={"credential": "x" * 20}, headers=HEADERS)
        assert signed.status_code == 200 and signed.json()["role"] == "president"
        assert_events_officer_is_president(c, events_id, president_session)
        sign_in(c, "te02@mail.aub.edu")  # later sign-ins are ordinary
        assert c.get("/api/me").json()["role"] == "president"


def test_inviting_an_e_mail_from_another_club_is_refused(tmp_path: Path) -> None:
    from clubops.api.security import MemberStore
    from clubops.contracts.common import Role

    people = MemberStore(tmp_path)
    people.add("other-club", "Other President", "op09@mail.aub.edu", Role.PRESIDENT)
    people.close()
    with make_app(tmp_path) as c:
        interview = start_events(c)
        body = {"interview_id": interview["id"], "name": "O", "email": "op09@mail.aub.edu"}
        refused = c.post("/api/handover-interviews/events/hand-over", json=body, headers=HEADERS)
        assert refused.status_code == 422 and "another club" in refused.json()["detail"]
