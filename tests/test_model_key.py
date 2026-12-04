"""C-75: a president pastes an OpenRouter key in Settings; it is checked, stored encrypted and used by AI calls."""

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from clubops.api import model_key
from clubops.api.app import ApiConfig, create_app
from clubops.api.model_key import ModelKeyStore, check_key, fernet_key
from clubops.api.security import MemberStore
from clubops.config import load_settings
from clubops.contracts.common import Role

HEADERS = {"X-Requested-With": "ClubOps"}
SESSION_TEXT = "synthetic-model-key-secret"
KEY = "synthetic-provider-test-key-0000000000001234"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("CLUBOPS_BASE_URL", "https://openrouter.ai/api/v1")
    monkeypatch.setenv("CLUBOPS_API_KEY", "synthetic-provider-host-key")
    checked: list[str] = []

    def fake_check(base_url: str | None, key: str, transport: Any = None) -> dict[str, Any]:
        checked.append(key)
        if "bad" in key:
            raise HTTPException(422, "OpenRouter did not accept this key.")
        return {"limit": 5, "usage": 0.25}

    monkeypatch.setattr(model_key, "check_key", fake_check)
    members = MemberStore(tmp_path)
    members.add("key-club", "Synthetic President", "president@example.com", Role.PRESIDENT)
    members.add("key-club", "Synthetic Officer", "officer@example.com", Role.EVENTS)
    members.close()
    config = ApiConfig(tmp_path, SESSION_TEXT, dev_login=True, cookie_secure=False)
    with TestClient(create_app(config)) as c:
        c.checked = checked
        yield c


def login(c: TestClient, email: str = "president@example.com") -> None:
    assert c.post("/api/auth/dev", json={"email": email}, headers=HEADERS).status_code == 200


def test_president_saves_checks_and_removes_a_key(client: TestClient, tmp_path: Path) -> None:
    login(client)
    assert client.get("/api/model-key").json()["source"] == "host"
    reply = client.post("/api/model-key", json={"key": f"  {KEY}  "}, headers=HEADERS)
    assert reply.status_code == 200, reply.text
    body = reply.json()
    assert body["source"] == "app" and body["last4"] == "1234" and body["set_by"] == "Synthetic President"
    assert body["credit"] == {"limit": 5, "usage": 0.25}
    assert client.checked == [KEY]
    assert KEY not in reply.text and KEY not in client.get("/api/model-key").text  # never sent back

    raw = (tmp_path / model_key.FILE).read_bytes()
    assert KEY.encode() not in raw  # stored encrypted
    restarted = ModelKeyStore(tmp_path, fernet_key(SESSION_TEXT))  # survives a restart
    settings = restarted.apply(load_settings(env={"CLUBOPS_API_KEY": "host"}))
    assert settings.api_key is not None and settings.api_key.get_secret_value() == KEY

    assert client.delete("/api/model-key", headers=HEADERS).json()["source"] == "host"
    host = ModelKeyStore(tmp_path, fernet_key(SESSION_TEXT)).apply(load_settings(env={"CLUBOPS_API_KEY": "host"}))
    assert host.api_key is not None and host.api_key.get_secret_value() == "host"


def test_refused_or_malformed_key_is_not_saved(client: TestClient, tmp_path: Path) -> None:
    login(client)
    bad = client.post("/api/model-key", json={"key": "synthetic-bad-provider-key-000000"}, headers=HEADERS)
    assert bad.status_code == 422
    spaced = client.post("/api/model-key", json={"key": "synthetic key with spaces in it 00"}, headers=HEADERS)
    assert spaced.status_code == 422
    assert client.post("/api/model-key", json={"key": "short"}, headers=HEADERS).status_code == 422
    assert client.get("/api/model-key").json()["source"] == "host"
    assert ModelKeyStore(tmp_path, fernet_key(SESSION_TEXT)).get() is None


def test_only_a_president_changes_the_key(client: TestClient) -> None:
    login(client, "officer@example.com")
    assert client.get("/api/model-key").json()["source"] == "host"  # anyone signed in sees which key is used
    assert client.post("/api/model-key", json={"key": KEY}, headers=HEADERS).status_code == 403
    assert client.delete("/api/model-key", headers=HEADERS).status_code == 403
    assert client.post("/api/model-key", json={"key": KEY}).status_code == 403  # CSRF header required
    assert client.checked == []


def test_a_changed_session_secret_drops_the_key_instead_of_failing(tmp_path: Path) -> None:
    ModelKeyStore(tmp_path, fernet_key("old-secret")).save(KEY, "Synthetic President", datetime.now(UTC))
    assert ModelKeyStore(tmp_path, fernet_key("new-secret")).get() is None


def test_check_key_asks_the_provider() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.headers["Authorization"] == f"Bearer {KEY}":
            return httpx.Response(200, json={"data": {"limit": 10, "usage": 1.5}})
        return httpx.Response(401, json={"error": "no"})

    transport = httpx.MockTransport(handler)
    assert check_key("https://openrouter.ai/api/v1", KEY, transport) == {"limit": 10, "usage": 1.5}
    assert str(seen[0].url) == "https://openrouter.ai/api/v1/key"
    with pytest.raises(HTTPException) as refused:
        check_key("https://openrouter.ai/api/v1", "synthetic-wrong-key", transport)
    assert refused.value.status_code == 422
    with pytest.raises(HTTPException) as unset:
        check_key(None, KEY, transport)
    assert unset.value.status_code == 409
