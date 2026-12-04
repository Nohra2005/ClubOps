"""T-47: connecting the ClubOps Gmail inbox in the app, keeping the key locked, and fetching the inbox for free.
A fake Google (an httpx mock) stands in for the real one. Synthetic people and mail only."""

from __future__ import annotations

import base64
import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from clubops.api.app import ApiConfig, create_app
from clubops.gmail_connect import BEIRUT, SCOPE, SEND_SCOPE, GmailConnectError, GmailService, GmailSettings
from tests import test_api as base
from tests.test_api import HEADERS, NOW, Scripts, sign_in
from tests.test_inbox_routes import OSA, _mail

data_dir = base.data_dir
scripts = base.scripts
APP = {
    "client_id": "gmail-id",
    "client_secret": "gmail-secret",
    "redirect_uri": "https://clubops.test/api/inbox/gmail/callback",
}
ADMIN = "admin@clubops.test"  # J-38: the host's admin, no club's member
SETTINGS = GmailSettings(**APP, operators=frozenset({ADMIN}), osa_senders=frozenset({OSA}))
PRESIDENT, EVENTS, ADVISER = "tp01@mail.aub.edu", "te02@mail.aub.edu", "ta03@aub.edu.lb"
INBOX = "clubops.agent@gmail.com"


class FakeGoogle:
    def __init__(self) -> None:
        self.valid = {"host-refresh"}
        self.account = INBOX
        self.mails: dict[str, bytes] = {}
        self.refreshed: list[str] = []
        self.revoked: list[str] = []
        self.lists = 0
        self.client_rejected = False
        self.sent: list[bytes] = []  # J-39: raw messages the app sent
        self.send_status = 200
        self.send_reason = "insufficientPermissions"

    def transport(self) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            path = request.url.path
            if request.url.host == "oauth2.googleapis.com":
                form = parse_qs(request.content.decode())
                if path == "/revoke":
                    self.revoked.append(form["token"][0])
                    return httpx.Response(200)
                if form["grant_type"] == ["authorization_code"]:
                    code = form["code"][0]
                    if code in {"good", "read-only"}:  # "read-only": the person unticked sending (D-215)
                        self.valid.add("app-refresh")
                        scope = SCOPE if code == "read-only" else f"{SCOPE} {SEND_SCOPE}"
                        return httpx.Response(
                            200, json={"refresh_token": "app-refresh", "access_token": "at", "scope": scope}
                        )
                    if code == "other-scope":
                        return httpx.Response(
                            200, json={"refresh_token": "r2", "access_token": "at", "scope": "openid email"}
                        )
                    return httpx.Response(400, json={"error": "invalid_grant"})
                token = form["refresh_token"][0]
                self.refreshed.append(token)
                if self.client_rejected:
                    return httpx.Response(401, json={"error": "invalid_client"})
                if token not in self.valid:
                    return httpx.Response(400, json={"error": "invalid_grant"})
                return httpx.Response(200, json={"access_token": "short-lived"})
            if path.endswith("/messages/send"):
                if self.send_status != 200:
                    errors = [{"reason": self.send_reason}]
                    return httpx.Response(
                        self.send_status, json={"error": {"code": self.send_status, "errors": errors}}
                    )
                raw = json.loads(request.content)["raw"]
                self.sent.append(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
                return httpx.Response(200, json={"id": f"sent-{len(self.sent)}"})
            if path.endswith("/profile"):
                return httpx.Response(200, json={"emailAddress": self.account})
            if path.endswith("/messages"):
                self.lists += 1
                return httpx.Response(200, json={"messages": [{"id": m} for m in self.mails]})
            message_id = path.rsplit("/", 1)[-1]
            raw = base64.urlsafe_b64encode(self.mails[message_id]).decode()
            return httpx.Response(200, json={"raw": raw})

        return httpx.MockTransport(handle)


@pytest.fixture
def google() -> FakeGoogle:
    google = FakeGoogle()
    google.mails = {"m1": _mail("running-club", "Sponsor note")}
    return google


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


def make(data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock, settings: GmailSettings) -> TestClient:
    config = ApiConfig(
        data_dir=data_dir,
        session_secret="test-secret",  # noqa: S106 (test only)
        dev_login=True,
        cookie_secure=False,
        gmail=settings,
    )
    return TestClient(create_app(config, scripts.factory(), clock=clock, calendar_transport=google.transport()))


@pytest.fixture
def client(data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock) -> Iterator[TestClient]:
    with make(data_dir, scripts, google, clock, SETTINGS) as c:
        yield c


def state_of(c: TestClient) -> str:
    url = c.post("/api/inbox/gmail/connect", headers=HEADERS).json()["url"]
    return str(parse_qs(urlparse(url).query)["state"][0])


def callback(c: TestClient, state: str, code: str = "good") -> str:
    reply = c.get(f"/api/inbox/gmail/callback?state={state}&code={code}", follow_redirects=False)
    assert reply.status_code == 303, reply.text
    return str(reply.headers["location"])


def stored(data_dir: Path) -> list[bytes]:
    with closing(sqlite3.connect(data_dir / "calendar-auth.db")) as db:
        return [bytes(r[0]) for r in db.execute("SELECT token FROM connection WHERE club_id = 'gmail'")]


def connect(c: TestClient) -> None:
    """The admin connects the inbox, then the president is signed in again for the club's own screens."""
    sign_in(c, ADMIN)
    assert callback(c, state_of(c)).endswith("gmail=connected")
    sign_in(c, PRESIDENT)


def admin_state(c: TestClient) -> dict[str, object]:
    sign_in(c, ADMIN)
    found: dict[str, object] = c.get("/api/admin/gmail").json()
    return found


def test_only_the_admin_connects_and_only_the_cabinet_fetches(client: TestClient) -> None:
    assert client.get("/api/inbox/gmail").status_code == 401
    assert client.post("/api/inbox/fetch", headers=HEADERS).status_code == 401
    assert client.get("/api/inbox/gmail/callback?state=x&code=y", follow_redirects=False).status_code == 401
    sign_in(client, PRESIDENT)  # J-25: the inbox is a role feature; the secretary has it, Events does not
    secretary = {"name": "Synthetic Secretary", "email": "ts06@example.org", "role_key": "secretary"}
    assert client.post("/api/cabinet", json=secretary, headers=HEADERS).status_code == 201
    for member in ("ts06@example.org", PRESIDENT):  # inbox feature, but no club member is the admin (J-38)
        sign_in(client, member)
        assert client.get("/api/inbox/gmail").json()["can_manage"] is False
        assert client.post("/api/inbox/gmail/connect", headers=HEADERS).status_code == 403
    sign_in(client, ADMIN)  # the admin manages the inbox but has no club: no club inbox, no fetch (F-439)
    assert client.get("/api/admin/gmail").json()["can_manage"] is True
    assert client.get("/api/inbox/gmail").status_code == 403
    assert client.post("/api/inbox/fetch", headers=HEADERS).status_code == 403
    sign_in(client, "ts06@example.org")
    assert client.post("/api/inbox/gmail/connect", headers=HEADERS).status_code == 403
    assert client.delete("/api/inbox/gmail/connect", headers=HEADERS).status_code == 403
    assert client.get("/api/inbox/gmail/callback?state=x&code=y", follow_redirects=False).status_code == 403
    sign_in(client, EVENTS)  # cabinet, but its role has no inbox feature
    assert client.get("/api/inbox/gmail").status_code == 403
    assert client.post("/api/inbox/fetch", headers=HEADERS).status_code == 403
    client.post("/api/auth/logout", headers=HEADERS)
    sign_in(client, ADVISER)  # the adviser is not cabinet: no fetch, no state
    assert client.get("/api/inbox/gmail").status_code == 403
    assert client.post("/api/inbox/fetch", headers=HEADERS).status_code == 403


def test_connect_says_not_set_up_without_an_operator_list(
    data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock
) -> None:
    with make(data_dir, scripts, google, clock, GmailSettings(**APP)) as c:
        sign_in(c, PRESIDENT)
        assert c.get("/api/inbox/gmail").json()["state"] == "not_set_up"
        assert c.post("/api/inbox/gmail/connect", headers=HEADERS).status_code == 403  # nobody is the admin


def test_connect_asks_google_for_reading_and_sending_and_nothing_else(client: TestClient) -> None:
    """D-215 (J-38): sending joins reading so decisions on club requests reach the requester by e-mail."""
    sign_in(client, ADMIN)
    url = client.post("/api/inbox/gmail/connect", headers=HEADERS).json()["url"]
    query = parse_qs(urlparse(url).query)
    assert query["scope"] == [f"{SCOPE} {SEND_SCOPE}"] and query["access_type"] == ["offline"]
    assert "gmail-secret" not in url


def test_connecting_keeps_the_key_locked_and_the_fetch_uses_it(
    client: TestClient, google: FakeGoogle, data_dir: Path
) -> None:
    sign_in(client, PRESIDENT)
    assert client.get("/api/inbox/gmail").json()["state"] == "not_connected"
    assert client.post("/api/inbox/fetch", headers=HEADERS).status_code == 409  # no key yet
    sign_in(client, ADMIN)
    assert callback(client, state_of(client)) == "/admin/platform?gmail=connected"
    sign_in(client, PRESIDENT)
    (token,) = stored(data_dir)
    assert b"app-refresh" not in token and b"app-refresh" not in (data_dir / "calendar-auth.db").read_bytes()
    counts = client.post("/api/inbox/fetch", headers=HEADERS).json()
    assert counts["queued"] == 1 and google.refreshed == ["app-refresh"]
    assert [m["subject"] for m in client.get("/api/inbox").json()] == ["FW: Sponsor note"]
    shown = client.get("/api/inbox/gmail").text + str(counts)
    assert "app-refresh" not in shown and "Sponsor" not in str(counts)  # counts only, never mail text


def test_a_connect_link_works_once_and_expires(client: TestClient, clock: Clock, data_dir: Path) -> None:
    sign_in(client, ADMIN)
    state = state_of(client)
    assert callback(client, state).endswith("gmail=connected")
    assert callback(client, state).endswith("gmail=failed")  # replay
    assert callback(client, "forged").endswith("gmail=failed")
    client.delete("/api/inbox/gmail/connect", headers=HEADERS)
    late = state_of(client)
    clock.now += timedelta(minutes=11)
    assert callback(client, late).endswith("gmail=failed") and stored(data_dir) == []


def test_nothing_is_kept_for_the_wrong_account_or_a_missing_permission(
    data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock
) -> None:
    only_inbox = GmailSettings(**APP, operators=SETTINGS.operators, osa_senders=SETTINGS.osa_senders, address=INBOX)
    with make(data_dir, scripts, google, clock, only_inbox) as c:
        sign_in(c, ADMIN)
        google.account = "someone.else@gmail.com"
        assert callback(c, state_of(c)).endswith("gmail=failed") and stored(data_dir) == []
        google.account = INBOX
        assert callback(c, state_of(c), "other-scope").endswith("gmail=failed") and stored(data_dir) == []
        assert callback(c, state_of(c), "bad-code").endswith("gmail=failed") and stored(data_dir) == []
        assert callback(c, state_of(c)).endswith("gmail=connected") and len(stored(data_dir)) == 1


def test_a_key_google_ended_asks_for_a_reconnect_and_never_uses_the_host_key(
    data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock
) -> None:
    with_host_key = GmailSettings(
        **APP,
        refresh_token="host-refresh",  # noqa: S106 (a made-up key)
        operators=SETTINGS.operators,
        osa_senders=SETTINGS.osa_senders,
    )
    with make(data_dir, scripts, google, clock, with_host_key) as c:
        sign_in(c, PRESIDENT)
        assert c.get("/api/inbox/gmail").json()["source"] == "host"  # the older pasted key still works
        connect(c)
        google.valid.discard("app-refresh")
        clock.now += timedelta(minutes=1)
        refused = c.post("/api/inbox/fetch", headers=HEADERS)
        assert refused.status_code == 409 and "Reconnect Gmail" in refused.json()["detail"]
        assert c.get("/api/inbox/gmail").json()["state"] == "reconnect" and "host-refresh" not in google.refreshed
        sign_in(c, ADMIN)
        assert callback(c, state_of(c)).endswith("gmail=connected")
        sign_in(c, PRESIDENT)
        clock.now += timedelta(minutes=1)
        assert c.post("/api/inbox/fetch", headers=HEADERS).json()["queued"] == 1


def test_fetch_needs_the_osa_sender_list_and_two_quick_clicks_ask_gmail_once(
    data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock
) -> None:
    with make(data_dir, scripts, google, clock, GmailSettings(**APP, operators=SETTINGS.operators)) as c:
        connect(c)
        refused = c.post("/api/inbox/fetch", headers=HEADERS)
        assert refused.status_code == 409 and "OSA senders" in refused.json()["detail"] and google.lists == 0
    with make(data_dir, scripts, google, clock, SETTINGS) as c:
        sign_in(c, PRESIDENT)
        first = c.post("/api/inbox/fetch", headers=HEADERS).json()
        assert c.post("/api/inbox/fetch", headers=HEADERS).json() == first and google.lists == 1
        clock.now += timedelta(seconds=30)
        c.post("/api/inbox/fetch", headers=HEADERS)
        assert google.lists == 2


def test_disconnecting_forgets_and_cancels_the_key(client: TestClient, google: FakeGoogle, data_dir: Path) -> None:
    connect(client)
    assert client.delete("/api/inbox/gmail/connect", headers=HEADERS).status_code == 403  # a president can't
    sign_in(client, ADMIN)
    assert client.delete("/api/inbox/gmail/connect", headers=HEADERS).status_code == 204
    assert stored(data_dir) == [] and google.revoked == ["app-refresh"]
    assert admin_state(client)["state"] == "not_connected"


def test_an_ended_host_key_offers_reconnect_and_the_app_key_says_when_to_renew(
    data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock
) -> None:
    """J-30: an ended pasted key never asks for an .env edit when the app can connect, and an in-app key shows the
    last day to renew it, which a Reconnect while still connected moves on."""
    with_host_key = GmailSettings(
        **APP,
        refresh_token="host-refresh",  # noqa: S106 (a made-up key)
        operators=SETTINGS.operators,
        osa_senders=SETTINGS.osa_senders,
    )
    google.valid.discard("host-refresh")
    with make(data_dir, scripts, google, clock, with_host_key) as c:
        sign_in(c, PRESIDENT)
        refused = c.post("/api/inbox/fetch", headers=HEADERS)
        assert refused.status_code == 409
        assert "Reconnect Gmail inbox" in refused.json()["detail"] and ".env" not in refused.json()["detail"]
        assert c.get("/api/inbox/gmail").json()["state"] == "reconnect"
        sign_in(c, ADMIN)
        assert callback(c, state_of(c)).endswith("gmail=connected")
        first = c.get("/api/admin/gmail").json()
        assert first["state"] == "connected" and first["source"] == "app"
        assert first["renew_by"] == (NOW + timedelta(days=6)).astimezone(BEIRUT).date().isoformat()
        clock.now += timedelta(days=3)
        assert callback(c, state_of(c)).endswith("gmail=connected")  # renew early, while still connected
        assert c.get("/api/admin/gmail").json()["renew_by"] > first["renew_by"]


def test_a_rejected_client_is_not_mistaken_for_an_ended_key(
    data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock
) -> None:
    with make(data_dir, scripts, google, clock, SETTINGS) as c:
        connect(c)
        google.client_rejected = True
        refused = c.post("/api/inbox/fetch", headers=HEADERS)
        assert refused.status_code == 409 and "client rejected" in refused.json()["detail"]
        assert c.get("/api/inbox/gmail").json()["state"] == "connected"  # a new key would not help


def test_no_key_at_all_points_to_connect_not_to_env(
    data_dir: Path, scripts: Scripts, google: FakeGoogle, clock: Clock
) -> None:
    with make(data_dir, scripts, google, clock, SETTINGS) as c:
        sign_in(c, PRESIDENT)
        refused = c.post("/api/inbox/fetch", headers=HEADERS)
        assert refused.status_code == 409 and "Connect Gmail inbox" in refused.json()["detail"]


# ------------------------------------------------------------------ sending (J-39, D-215)


def service(data_dir: Path, google: FakeGoogle, settings: GmailSettings = SETTINGS) -> GmailService:
    """The same service the app runs, reading the key the app's Connect saved (same files, same secret)."""
    return GmailService(data_dir, settings, transport=google.transport(), session_secret="test-secret")  # noqa: S106


def test_a_connected_inbox_with_sending_allowed_sends_a_plain_e_mail(
    client: TestClient, google: FakeGoogle, data_dir: Path
) -> None:
    connect(client)
    assert client.get("/api/inbox/gmail").json()["can_send"] is True
    service(data_dir, google).send_notice("founder@example.org", "Your club is approved", "Sign in here: /login")
    (mail,) = google.sent
    text = mail.decode()
    assert "To: founder@example.org" in text and "Subject: Your club is approved" in text
    assert "Sign in here: /login" in text and "app-refresh" not in text
    assert google.refreshed == ["app-refresh"]  # a short-lived token from the stored key, never the key itself


def test_sending_is_refused_without_the_send_permission(client: TestClient, google: FakeGoogle, data_dir: Path) -> None:
    """F-445: a key connected before D-215, or with sending unticked, never sends; the person is told to reconnect."""
    with pytest.raises(GmailConnectError, match="allow sending"):
        service(data_dir, google).send_notice("founder@example.org", "Hello", "Text")  # nothing connected
    sign_in(client, ADMIN)  # J-38: only the admin connects
    assert callback(client, state_of(client), "read-only").endswith("gmail=connected")
    assert client.get("/api/admin/gmail").json()["can_send"] is False
    with pytest.raises(GmailConnectError, match="allow sending"):
        service(data_dir, google).send_notice("founder@example.org", "Hello", "Text")
    assert google.sent == []
    assert callback(client, state_of(client)).endswith("gmail=connected")  # reconnect and allow it
    service(data_dir, google).send_notice("founder@example.org", "Hello", "Text")
    assert len(google.sent) == 1
    client.delete("/api/inbox/gmail/connect", headers=HEADERS)  # disconnecting also forgets sending
    assert client.get("/api/admin/gmail").json()["can_send"] is False


def test_a_failed_send_says_so_and_a_refused_permission_turns_sending_off(
    client: TestClient, google: FakeGoogle, data_dir: Path
) -> None:
    """F-445: Gmail failing gives a plain error; Google refusing (403) means the key can't send any more."""
    connect(client)
    google.send_status = 500
    with pytest.raises(GmailConnectError, match="could not send"):
        service(data_dir, google).send_notice("founder@example.org", "Hello", "Text")
    assert client.get("/api/inbox/gmail").json()["can_send"] is True  # a passing failure keeps sending on
    google.send_status, google.send_reason = 403, "userRateLimitExceeded"  # a passing limit keeps sending on
    with pytest.raises(GmailConnectError, match="could not send"):
        service(data_dir, google).send_notice("founder@example.org", "Hello", "Text")
    assert client.get("/api/inbox/gmail").json()["can_send"] is True
    google.send_reason = "insufficientPermissions"
    with pytest.raises(GmailConnectError, match="allow sending"):
        service(data_dir, google).send_notice("founder@example.org", "Hello", "Text")
    assert client.get("/api/inbox/gmail").json()["can_send"] is False
    assert google.sent == []


@pytest.mark.parametrize(
    "case",
    [
        ("not-an-address", "Hello", "Text"),
        ("founder@example.org\nBcc: x@example.org", "Hello", "Text"),
        ("x,y@example.org", "Hello", "Text"),
        ("Founder <founder@example.org>", "Hello", "Text"),
        ("founder@example.org", "Hello\x00", "Text"),
        ("founder@example.org", "  ", "Text"),
        ("founder@example.org", "Hello", " "),
    ],
)
def test_a_bad_address_subject_or_text_is_never_sent(
    client: TestClient, google: FakeGoogle, data_dir: Path, case: tuple[str, str, str]
) -> None:
    """No header injection and no empty mail: the address must be one address, and nothing may be blank."""
    connect(client)
    with pytest.raises(GmailConnectError, match="not sent"):
        service(data_dir, google).send_notice(*case)
    assert google.sent == []


def test_a_subject_with_a_line_break_stays_one_header(client: TestClient, google: FakeGoogle, data_dir: Path) -> None:
    connect(client)
    service(data_dir, google).send_notice("founder@example.org", "Hello\r\nBcc: x@example.org", "Text")
    (mail,) = google.sent
    assert b"\nBcc:" not in mail and b"Subject: Hello Bcc: x@example.org" in mail


def test_a_read_only_reconnect_after_sending_turns_sending_off(
    client: TestClient, google: FakeGoogle, data_dir: Path
) -> None:
    connect(client)
    assert client.get("/api/inbox/gmail").json()["can_send"] is True
    sign_in(client, ADMIN)
    assert callback(client, state_of(client), "read-only").endswith("gmail=connected")
    assert client.get("/api/admin/gmail").json()["can_send"] is False
    with pytest.raises(GmailConnectError, match="allow sending"):
        service(data_dir, google).send_notice("founder@example.org", "Hello", "Text")


def test_an_ended_key_asks_for_a_reconnect_instead_of_sending(
    client: TestClient, google: FakeGoogle, data_dir: Path
) -> None:
    connect(client)
    google.valid.discard("app-refresh")  # Google ended the key (Testing mode, 7 days)
    with pytest.raises(GmailConnectError, match="Reconnect Gmail inbox"):
        service(data_dir, google).send_notice("founder@example.org", "Hello", "Text")
    assert client.get("/api/inbox/gmail").json()["can_send"] is False and google.sent == []


def test_a_pasted_host_key_reads_but_never_sends(data_dir: Path, google: FakeGoogle) -> None:
    """The older key in the host's settings was given for reading only, so it is never used to send."""
    host = GmailSettings(**APP, refresh_token="host-refresh", operators=SETTINGS.operators)  # noqa: S106
    found = service(data_dir, google, host)
    assert found.state()["can_send"] is False
    with pytest.raises(GmailConnectError, match="allow sending"):
        found.send_notice("founder@example.org", "Hello", "Text")
    assert google.sent == [] and google.refreshed == []
