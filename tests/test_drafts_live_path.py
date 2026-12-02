"""F-608: drafts through the real model client, with a fake provider that answers like a real model.

The unit tests used a fake model that always returned a perfect ``Draft``, so they passed while every draft
on the live site failed. These tests go through ``ModelClient`` (provider schema, fences, retries, cost) with
httpx.MockTransport and synthetic event facts: no network, no API key, no cost.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from clubops.config import ModelMode, Settings
from clubops.model import ModelClient
from tests.test_api import HEADERS, Scripts, data_dir, make_client, plan, scripts, sign_in

__all__ = ["data_dir", "scripts"]  # pytest fixtures, imported for these tests

WEB_TYPES = ["announcement", "reminder", "sponsor_email", "instagram", "poster", "expense", "impact_report"]


@pytest.fixture(autouse=True)
def _no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("clubops.model.client.time.sleep", lambda _seconds: None)


def settings(tmp_path: Path, **over: object) -> Settings:
    values: dict[str, object] = {
        "base_url": "https://provider.test/v1",
        "api_key": SecretStr("sk-test-secret"),
        "model": "fake-model",
        "price_in_per_mtok": Decimal("1.00"),
        "price_out_per_mtok": Decimal("5.00"),
        "budget_usd_per_packet": Decimal("0.05"),
        "max_steps_per_plan": 60,
        "mode": ModelMode.LIVE,
        "recordings_dir": tmp_path / "recordings",
        "trace_path": tmp_path / "trace.jsonl",
    }
    values.update(over)
    return Settings(**values)  # type: ignore[arg-type]


def answer(content: str, stop: str = "stop") -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}, "finish_reason": stop}],
            "usage": {"prompt_tokens": 900, "completion_tokens": 300},
        },
    )


# What real models wrote: a subject on every draft (the provider schema has no "or null"), the wrong id and
# version, the old fields copied back, inside a ```json fence.
REALISTIC = (
    "```json\n"
    + json.dumps(
        {
            "event_id": "ev-something-else",
            "draft_type": "poster_text",
            "template_version": "v1",
            "subject": "Campus fun run",
            "body": "Join us for the campus fun run!",
            "based_on": ["not an id"],
            "state": "final",
        }
    )
    + "\n```"
)


class Provider:
    def __init__(self, *replies: httpx.Response) -> None:
        self.replies = list(replies)
        self.seen: list[dict[str, Any]] = []

    def transport(self) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            self.seen.append(json.loads(request.content))
            return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]

        return httpx.MockTransport(handle)


def client_for(
    data_dir: Path, scripts: Scripts, provider: Provider, **over: object
) -> tuple[Any, Callable[[], ModelClient]]:
    def model() -> ModelClient:
        return ModelClient(settings(data_dir, **over), transport=provider.transport())

    return make_client(data_dir, scripts, model_client=model), model


def event(c: Any, scripts: Scripts) -> str:
    sign_in(c)
    return str(c.get(f"/api/runs/{plan(c, scripts)}").json()["event_id"])


@pytest.mark.parametrize("web_type", WEB_TYPES)
def test_every_draft_type_survives_a_realistic_model_answer(data_dir: Path, scripts: Scripts, web_type: str) -> None:
    provider = Provider(answer(REALISTIC))
    c, _ = client_for(data_dir, scripts, provider)
    with c:
        event_id = event(c, scripts)
        r = c.post(f"/api/events/{event_id}/drafts/{web_type}", json={}, headers=HEADERS)
        assert r.status_code == 200, r.text
        draft = r.json()
        assert draft["event_id"] == event_id and draft["state"] == "draft" and draft["based_on"] == []
        assert draft["body"] == "Join us for the campus fun run!"
        # Only the sponsor email keeps a subject; the app, not the model, sets the version.
        assert (draft["subject"] is not None) == (web_type == "sponsor_email")
        assert draft["template_version"] != "v1"
        assert c.get(f"/api/events/{event_id}").json()["drafts"][web_type]["text"] == draft["body"]
    # The model is asked for the words only, not ids it could get wrong.
    schema = provider.seen[0]["response_format"]["json_schema"]["schema"]
    assert set(schema["properties"]) == {"subject", "body"}
    assert provider.seen[0]["max_tokens"] >= 2000  # 800 cut thinking models' drafts off


def test_sponsor_email_without_a_subject_gets_one(data_dir: Path, scripts: Scripts) -> None:
    provider = Provider(answer(json.dumps({"body": "Dear sponsor, ..."})))
    c, _ = client_for(data_dir, scripts, provider)
    with c:
        event_id = event(c, scripts)
        r = c.post(f"/api/events/{event_id}/drafts/sponsor_email", json={}, headers=HEADERS)
        assert r.status_code == 200, r.text
        assert r.json()["subject"].startswith("Sponsorship request: ")


def test_one_unusable_answer_is_retried_within_the_cap(data_dir: Path, scripts: Scripts) -> None:
    provider = Provider(answer('{"body": "cut off', stop="length"), answer(json.dumps({"body": "Second try"})))
    c, _ = client_for(data_dir, scripts, provider)
    with c:
        event_id = event(c, scripts)
        r = c.post(f"/api/events/{event_id}/drafts/poster", json={}, headers=HEADERS)
        assert r.status_code == 200, r.text
        assert r.json()["body"] == "Second try"
        assert len(provider.seen) == 2
        assert c.get("/api/usage").json()["calls"] >= 2  # both calls are counted


@pytest.mark.parametrize(
    ("reply", "over", "status", "words"),
    [
        (answer("Sorry, I can't help with that."), {}, 502, "not a usable draft"),
        (answer(json.dumps({"body": "   "})), {}, 502, "not a usable draft"),
        (httpx.Response(429, json={"error": "slow down"}), {}, 503, "busy"),
        (httpx.Response(500, json={"error": "provider secret detail"}), {}, 502, "could not be reached"),
        (httpx.Response(401, json={"error": "bad key"}), {}, 503, "refused this server's settings"),
        (answer("{}"), {"api_key": None}, 503, "not set up"),
        (answer("{}"), {"price_in_per_mtok": Decimal("0")}, 503, "not set up"),
    ],
)
def test_a_failed_draft_says_what_went_wrong_in_plain_words(  # noqa: PLR0917 (one parametrized case)
    data_dir: Path, scripts: Scripts, reply: httpx.Response, over: dict[str, object], status: int, words: str
) -> None:
    provider = Provider(reply)
    c, _ = client_for(data_dir, scripts, provider, **over)
    with c:
        event_id = event(c, scripts)
        r = c.post(f"/api/events/{event_id}/drafts/instagram", json={}, headers=HEADERS)
        assert r.status_code == status, r.text
        detail = r.json()["detail"]
        assert words in detail and ("Nothing was saved" in detail or "not set up" in detail)
        assert "provider secret detail" not in detail and "sk-test" not in detail
        assert "instagram" not in c.get(f"/api/events/{event_id}").json()["drafts"]
        assert len(provider.seen) <= 3  # the client's own retries of a passing provider error, nothing more


# ------------------------------------------------- the OSA proposal draft (J-12)


def test_a_typed_proposal_answer_is_kept_and_shown(data_dir: Path, scripts: Scripts) -> None:
    """F-608: the live Proposal tab had no save route, so every typed answer said "not available yet"."""
    with make_client(data_dir, scripts) as c:
        event_id = event(c, scripts)
        rows = {r["field_id"]: r for r in c.get(f"/api/events/{event_id}").json()["proposal"]}
        assert rows["q09"]["value"]  # filled from the event's title
        url = f"/api/events/{event_id}/proposal"
        r = c.put(f"{url}/q18", json={"value": "  A synthetic description.  "}, headers=HEADERS)
        assert r.status_code == 200, r.text
        assert r.json() == {
            "field_id": "q18",
            "label": rows["q18"]["label"],
            "value": "A synthetic description.",
            "origin": "stated",
            "editable": True,
        }
        rows = {r["field_id"]: r for r in c.get(f"/api/events/{event_id}").json()["proposal"]}
        assert rows["q18"]["value"] == "A synthetic description." and rows["q18"]["origin"] == "stated"

        never = c.put(f"{url}/q05", json={"value": "202300000"}, headers=HEADERS)
        assert never.status_code == 422 and "never stores" in never.json()["detail"]
        assert c.put(f"{url}/q99", json={"value": "x"}, headers=HEADERS).status_code == 404
        assert c.put("/api/events/ev-nope/proposal/q18", json={"value": "x"}, headers=HEADERS).status_code == 404
        rows = {r["field_id"]: r for r in c.get(f"/api/events/{event_id}").json()["proposal"]}
        assert rows["q05"]["value"] == ""
