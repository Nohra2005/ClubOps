"""CLI uses the app's encrypted Gmail key and recovery policy. Synthetic HTTP only."""

from __future__ import annotations

from functools import partial
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest
from scripts import fetch_inbox

from clubops.gmail_connect import KEY, GmailService, gmail_settings_from_env
from tests.test_api import NOW


@pytest.fixture
def inbox_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[GmailService, list[str], set[str]]:
    values = {
        "CLUBOPS_DATA_DIR": str(tmp_path),
        "CLUBOPS_SESSION_SECRET": "synthetic-session-secret",
        "CLUBOPS_GMAIL_CLIENT_ID": "synthetic-client",
        "CLUBOPS_GMAIL_CLIENT_SECRET": "synthetic-client-secret",
        "CLUBOPS_GMAIL_REFRESH_TOKEN": "host-refresh",
        "CLUBOPS_OSA_SENDERS": "osa@example.test",
    }
    refreshed: list[str] = []
    valid = {"host-refresh", "app-refresh"}

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth2.googleapis.com":
            token = parse_qs(request.content.decode())["refresh_token"][0]
            refreshed.append(token)
            if token not in valid:
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "synthetic-access"})
        assert request.method == "GET" and request.url.path.endswith("/messages")
        return httpx.Response(200, json={"messages": []})

    transport = httpx.MockTransport(handle)
    monkeypatch.setattr(fetch_inbox, "_read_dotenv", lambda _: {})
    monkeypatch.setattr(fetch_inbox.os, "environ", values)
    monkeypatch.setattr(fetch_inbox.sys, "argv", ["fetch_inbox.py"])
    monkeypatch.setattr(fetch_inbox, "GmailService", partial(GmailService, transport=transport))
    service = GmailService(tmp_path, gmail_settings_from_env(values), session_secret=values["CLUBOPS_SESSION_SECRET"])
    return service, refreshed, valid


def test_cli_prefers_app_key_then_recovers_after_reconnect(
    inbox_cli: tuple[GmailService, list[str], set[str]], capsys: pytest.CaptureFixture[str]
) -> None:
    service, refreshed, valid = inbox_cli
    service.vault.save(KEY, "app-refresh", "operator-synthetic", NOW)
    assert fetch_inbox.main() == 0
    assert refreshed == ["app-refresh"]
    valid.remove("app-refresh")
    assert fetch_inbox.main() == 2
    assert service.state()["state"] == "reconnect"
    assert refreshed == ["app-refresh", "app-refresh"]  # never falls back to another inbox's host key
    assert fetch_inbox.main() == 2
    assert len(refreshed) == 2  # marked key is not sent again
    service.vault.save(KEY, "app-refresh", "operator-synthetic", NOW)
    valid.add("app-refresh")
    assert fetch_inbox.main() == 0
    assert service.state()["state"] == "connected"
    output = capsys.readouterr()
    assert "Reconnect Gmail" in output.err
    assert "0 new e-mails queued" in output.out
    assert "app-refresh" not in output.out + output.err
    assert "host-refresh" not in output.out + output.err


def test_cli_still_supports_host_key(inbox_cli: tuple[GmailService, list[str], set[str]]) -> None:
    _, refreshed, _ = inbox_cli
    assert fetch_inbox.main() == 0
    assert refreshed == ["host-refresh"]


def test_cli_temporary_outage_preserves_connection(
    inbox_cli: tuple[GmailService, list[str], set[str]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service, _, _ = inbox_cli
    service.vault.save(KEY, "app-refresh", "operator-synthetic", NOW)

    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("synthetic private diagnostic", request=request)

    monkeypatch.setattr(fetch_inbox, "GmailService", partial(GmailService, transport=httpx.MockTransport(down)))
    assert fetch_inbox.main() == 2
    assert service.state()["state"] == "connected"
    assert capsys.readouterr().err == "Gmail: Gmail could not be reached. Try again in a minute.\n"
