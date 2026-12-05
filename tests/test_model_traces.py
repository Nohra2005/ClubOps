"""J-37: every model call writes one metadata-only trace line to the right club's file.

Synthetic data only; the provider is an ``httpx.MockTransport``, so nothing reaches the network.
"""

from __future__ import annotations

import ast
import contextlib
import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, SecretStr

from clubops.agent import planner as planner_module
from clubops.agent import rules_judge
from clubops.api import app as app_module
from clubops.capabilities import registry
from clubops.capabilities.runner import CapabilityError
from clubops.config import ModelMode, Settings
from clubops.contracts.common import ErrorCode, TraceMeta
from clubops.model.budget import Budget
from clubops.model.client import ModelClient, ModelRequest
from clubops.model.trace import trace_to
from clubops.reports.live_usage import usage_metrics
from clubops.reports.runs import BEIRUT
from clubops.reports.traces import record_trace, trace_path
from clubops.reports.usage import usage_details
from tests.factories import quoted
from tests.test_api import HEADERS, NOW, PLAN, data_dir, sign_in

__all__ = ["data_dir"]  # a pytest fixture, imported for these tests

KEY = "sk-synthetic-secret-key"
PERSONAL = ("Zed Synthetic", "zed.synthetic@example.test", "70-000000")
PROMPT_TEXT = f"Ask {PERSONAL[0]} ({PERSONAL[1]}, {PERSONAL[2]}) about the SENTINEL-PROMPT booking."
ANSWER_TEXT = f"SENTINEL-ANSWER from {PERSONAL[0]} at {PERSONAL[1]}"
LINE_FIELDS = set(TraceMeta.model_fields) | {"status", "error"}


class Reply(BaseModel):
    text: str


REQUEST = ModelRequest("trace-v1", f"System for {PERSONAL[0]}", PROMPT_TEXT, capability="ask")


@pytest.fixture(autouse=True)
def _no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("clubops.model.client.time.sleep", lambda _seconds: None)


def settings(tmp_path: Path, mode: ModelMode = ModelMode.LIVE, **over: Any) -> Settings:
    values: dict[str, Any] = {
        "base_url": "https://provider.test/v1",
        "api_key": SecretStr(KEY),
        "model": "fake-model",
        "price_in_per_mtok": Decimal(1),
        "price_out_per_mtok": Decimal(5),
        "budget_usd_per_packet": Decimal("0.05"),
        "max_steps_per_plan": 60,
        "mode": mode,
        "recordings_dir": tmp_path / "recordings",
        "trace_path": tmp_path / "unscoped" / "trace.jsonl",
    }
    return Settings(**(values | over))


def completion(content: str, stop: str = "stop") -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}, "finish_reason": stop}],
            "usage": {"prompt_tokens": 900, "completion_tokens": 300},
        },
    )


def client(tmp_path: Path, *replies: httpx.Response, mode: ModelMode = ModelMode.LIVE, **over: Any) -> ModelClient:
    queue = list(replies) or [completion(json.dumps({"text": ANSWER_TEXT}))]

    def handle(_: httpx.Request) -> httpx.Response:
        return queue.pop(0) if len(queue) > 1 else queue[0]

    return ModelClient(settings(tmp_path, mode, **over), transport=httpx.MockTransport(handle))


def club(tmp_path: Path, club_id: str = "running-club") -> Any:
    return trace_to(partial(record_trace, tmp_path, club_id))


def lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(row) for row in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def club_lines(tmp_path: Path, club_id: str = "running-club") -> list[dict[str, Any]]:
    """The model-call lines only; the planner's own lines carry ``event`` (D-240, tests/test_run_traces.py)."""
    return [row for row in lines(trace_path(tmp_path, club_id)) if "event" not in row]


# ------------------------------------------------------------- one line per call


def test_one_call_writes_one_line_for_its_club(tmp_path: Path) -> None:
    with club(tmp_path):
        client(tmp_path).complete(REQUEST, Reply)
    (line,) = club_lines(tmp_path)
    assert set(line) == LINE_FIELDS
    assert (line["capability"], line["capability_version"]) == ("ask", registry.get("ask").version)
    assert (line["prompt_version"], line["model"]) == ("trace-v1", "fake-model")
    assert (line["tokens_in"], line["tokens_out"]) == (900, 300)
    assert Decimal(line["cost_usd"]) == Decimal("0.0024")
    assert (line["status"], line["error"], line["retries"], line["replayed"]) == ("ok", None, 0, False)
    assert line["latency_ms"] >= 0 and datetime.fromisoformat(line["started_at"]).tzinfo is not None
    assert not (tmp_path / "unscoped").exists()


def test_a_call_with_no_club_goes_to_the_configured_trace_path(tmp_path: Path) -> None:
    client(tmp_path).complete(REQUEST, Reply)
    assert len(lines(tmp_path / "unscoped" / "trace.jsonl")) == 1
    assert not (tmp_path / "reports").exists()


def test_record_and_replay_are_traced_and_replay_is_marked(tmp_path: Path) -> None:
    with club(tmp_path):
        client(tmp_path, mode=ModelMode.RECORD).complete(REQUEST, Reply)
        client(tmp_path, mode=ModelMode.REPLAY).complete(REQUEST, Reply)
    recorded, replayed = club_lines(tmp_path)
    assert (recorded["replayed"], recorded["status"]) == (False, "ok")
    assert (replayed["replayed"], replayed["status"], replayed["tokens_in"]) == (True, "ok", 900)
    assert Decimal(replayed["cost_usd"]) == 0
    assert recorded["trace_id"] != replayed["trace_id"]


# ------------------------------------------------------------- failures are traced


@pytest.mark.parametrize(
    ("replies", "code", "retries", "tokens"),
    [
        ([httpx.Response(500, json={"error": "SENTINEL-BODY"})], ErrorCode.UPSTREAM_ERROR, 2, 0),
        ([httpx.Response(429, json={})], ErrorCode.RATE_LIMITED, 2, 0),
        ([httpx.Response(401, json={})], ErrorCode.INTERNAL, 0, 0),
        ([completion(ANSWER_TEXT)], ErrorCode.MALFORMED_MODEL_OUTPUT, 0, 900),
        ([completion('{"text": "cut', stop="length")], ErrorCode.MALFORMED_MODEL_OUTPUT, 0, 900),
    ],
)
def test_a_failed_call_is_traced_with_what_it_spent(
    tmp_path: Path, replies: list[httpx.Response], code: ErrorCode, retries: int, tokens: int
) -> None:
    with club(tmp_path), pytest.raises(CapabilityError) as raised:
        client(tmp_path, *replies).complete(REQUEST, Reply)
    assert raised.value.code is code
    (line,) = club_lines(tmp_path)
    assert (line["status"], line["error"], line["retries"], line["tokens_in"]) == (
        "failed",
        code.value,
        retries,
        tokens,
    )
    assert (Decimal(line["cost_usd"]) > 0) == (tokens > 0)
    assert "SENTINEL" not in json.dumps(line)


def test_a_retried_call_that_then_works_is_one_line_with_its_retries(tmp_path: Path) -> None:
    flaky = [httpx.Response(503, json={}), completion(json.dumps({"text": "fine"}))]
    with club(tmp_path):
        client(tmp_path, *flaky).complete(REQUEST, Reply)
    (line,) = club_lines(tmp_path)
    assert (line["status"], line["retries"]) == ("ok", 1)


def test_calls_refused_before_the_provider_are_traced(tmp_path: Path) -> None:
    spent = Budget(max_usd=Decimal("0.05"), max_steps=0)
    with club(tmp_path):
        for mode, budget in ((ModelMode.LIVE, spent), (ModelMode.REPLAY, None)):
            with pytest.raises(CapabilityError):
                client(tmp_path, mode=mode).complete(REQUEST, Reply, budget)
    over, missing = club_lines(tmp_path)
    assert (over["error"], over["tokens_in"], over["replayed"]) == ("budget_exceeded", 0, False)
    assert (missing["error"], missing["tokens_in"], missing["replayed"]) == ("not_found", 0, True)


def test_an_unexpected_error_is_traced_as_internal_and_still_raised(tmp_path: Path) -> None:
    def broken(_: httpx.Request) -> httpx.Response:
        raise RuntimeError("boom")

    with club(tmp_path), pytest.raises(RuntimeError):
        ModelClient(settings(tmp_path), transport=httpx.MockTransport(broken)).complete(REQUEST, Reply)
    (line,) = club_lines(tmp_path)
    assert (line["status"], line["error"]) == ("failed", "internal")


# ------------------------------------------------------------- privacy and safety


def test_no_trace_line_holds_prompt_answer_person_or_key(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="clubops")
    replies: list[list[httpx.Response]] = [
        [completion(json.dumps({"text": ANSWER_TEXT}))],
        [completion(ANSWER_TEXT)],
        [httpx.Response(500, json={"error": ANSWER_TEXT})],
    ]
    with club(tmp_path):
        for queue in replies:
            with contextlib.suppress(CapabilityError):
                client(tmp_path, *queue).complete(REQUEST, Reply)
    text = trace_path(tmp_path, "running-club").read_text(encoding="utf-8")
    assert len(text.splitlines()) == len(replies)
    for private in (*PERSONAL, "SENTINEL", KEY, "@"):
        assert private not in text
    assert all(set(row) == LINE_FIELDS for row in club_lines(tmp_path))


def test_clubs_are_isolated(tmp_path: Path) -> None:
    with club(tmp_path, "running-club"):
        client(tmp_path).complete(REQUEST, Reply)
        with club(tmp_path, "asme"):
            client(tmp_path).complete(REQUEST, Reply)
            client(tmp_path).complete(REQUEST, Reply)
        client(tmp_path).complete(REQUEST, Reply)
    client(tmp_path).complete(REQUEST, Reply)  # the club is unbound again
    assert len(club_lines(tmp_path, "running-club")) == 2
    assert len(club_lines(tmp_path, "asme")) == 2
    assert len(lines(tmp_path / "unscoped" / "trace.jsonl")) == 1


def test_a_trace_write_failure_never_fails_the_call(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    def full_disk(*_: Any) -> None:
        raise OSError(f"disk full near {ANSWER_TEXT}")

    with trace_to(full_disk):
        answer, usage = client(tmp_path).complete(REQUEST, Reply)
        assert answer.text == ANSWER_TEXT and usage.tokens_in == 900
        with pytest.raises(CapabilityError) as raised:  # the call's own error still comes out, not the disk's
            client(tmp_path, httpx.Response(401, json={})).complete(REQUEST, Reply)
        assert raised.value.code is ErrorCode.INTERNAL
    assert "model call trace not written (OSError)" in caplog.text
    assert "SENTINEL" not in caplog.text and PERSONAL[0] not in caplog.text

    blocker = tmp_path / "a-file"
    blocker.write_text("", encoding="utf-8")
    client(tmp_path, trace_path=blocker / "trace.jsonl").complete(REQUEST, Reply)  # the fallback path too


def test_every_model_request_in_the_app_names_its_capability() -> None:
    unnamed = []
    for path in sorted(Path("src/clubops").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            builds_request = isinstance(node, ast.Call) and getattr(node.func, "id", "") == "ModelRequest"
            if builds_request and isinstance(node, ast.Call) and "capability" not in {k.arg for k in node.keywords}:
                unnamed.append(f"{path}:{node.lineno}")
    assert not unnamed


# ------------------------------------------------------------- the app writes them


def app_provider(prompts_seen: list[str]) -> Callable[[httpx.Request], httpx.Response]:
    """Answers each kind of prompt the app sends; the planner follows the usual four-step script."""
    steps = list(PLAN)

    def handle(request: httpx.Request) -> httpx.Response:
        system, user = (m["content"] for m in json.loads(request.content)["messages"])
        prompts_seen.append(user)
        if system.startswith(planner_module.SYSTEM):
            return completion(quoted(steps.pop(0), user).model_dump_json())
        if system.startswith(rules_judge.SYSTEM):
            return completion(json.dumps({"verdicts": []}))
        if system.startswith("Answer the question"):
            return completion(json.dumps({"known": False, "text": "Not known", "basis": "none", "citations": []}))
        if system.startswith("Return only JSON"):
            return completion(json.dumps({"body": "Join the synthetic run."}))
        return completion(json.dumps({"facts": []}))

    return handle


def test_the_app_traces_every_model_call_to_the_signed_in_club(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The production planner factory and model client, with only the provider faked."""
    sent: list[str] = []
    configured = settings(data_dir)
    monkeypatch.setattr(app_module, "load_settings", lambda: configured)
    monkeypatch.setattr(
        app_module, "ModelClient", partial(ModelClient, transport=httpx.MockTransport(app_provider(sent)))
    )
    now = [NOW]  # a fixed day for planning; traces are stamped with the real time
    config = app_module.ApiConfig(data_dir=data_dir, session_secret="test-secret", dev_login=True, cookie_secure=False)  # noqa: S106
    api = app_module.create_app(config, clock=lambda: now[0])
    with TestClient(api) as c:
        sign_in(c)
        before = c.get("/api/usage").json()
        assert before["trace_metrics_available"] is False

        started = c.post("/api/events/plan", json={"description": "Fun run on Green Field"}, headers=HEADERS)
        run = c.get(f"/api/runs/{started.json()['run_id']}").json()
        assert run["status"] == "done", run
        c.post("/api/chat/ask", json={"text": "Green Field booking"}, headers=HEADERS)
        draft = c.post(f"/api/events/{run['event_id']}/drafts/poster", json={}, headers=HEADERS)
        assert draft.status_code == 200, draft.text
        taught = c.post("/api/chat/teach", json={"text": "The synthetic tent is in the blue room."}, headers=HEADERS)
        assert taught.status_code == 200, taught.text
        ours = club_lines(data_dir)

        sign_in(c, "op04@mail.aub.edu")  # another club's president answers a setup question
        c.post("/api/setup/next", json={}, headers=HEADERS)
        answered = c.post("/api/setup/next", json={"answer": "We meet on synthetic Mondays."}, headers=HEADERS)
        assert answered.status_code == 200, answered.text
        theirs = club_lines(data_dir, "asme")

        # Every request that reached the provider has exactly one line, in one club's file.
        assert len(ours) + len(theirs) == len(sent)
        assert {row["capability"] for row in ours} >= {"plan-event", "apply-rules", "draft", "capture"}
        assert {row["capability"] for row in theirs} == {"capture"}
        assert club_lines(data_dir) == ours
        assert not (data_dir / "unscoped").exists()

        now[0] = datetime.now(BEIRUT)
        usage = c.get("/api/usage").json()
        assert usage["trace_metrics_available"] and {r["name"] for r in usage["trace_metrics"]} == {"capture"}
    metrics = usage_metrics(data_dir, datetime.now(UTC))
    assert "clubops_detailed_model_metrics_available 1" in metrics
    assert 'clubops_month_model_calls{feature="plan-event"}' in metrics


def test_a_continued_run_is_traced_to_its_club(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Answering the planner's question goes through the other planning path."""
    steps = [
        {"tool": "ask-user", "say": "Which day?", "question": "Which day is it?", "question_keys": ["start"]},
        {"tool": "ask-user", "say": "Which day?", "question": "Which day is it?", "question_keys": ["start"]},
    ]

    def handle(_: httpx.Request) -> httpx.Response:
        return completion(json.dumps(steps.pop(0) if steps else {"tool": "finish", "say": "Done"}))

    monkeypatch.setattr(app_module, "load_settings", lambda: settings(data_dir))
    monkeypatch.setattr(app_module, "ModelClient", partial(ModelClient, transport=httpx.MockTransport(handle)))
    api = app_module.create_app(
        app_module.ApiConfig(data_dir=data_dir, session_secret="test-secret", dev_login=True, cookie_secure=False)  # noqa: S106
    )
    with TestClient(api) as c:
        sign_in(c)
        run_id = c.post("/api/events/plan", json={"description": "A synthetic run"}, headers=HEADERS).json()["run_id"]
        assert c.get(f"/api/runs/{run_id}").json()["status"] == "waiting_for_user"
        before = len(club_lines(data_dir))
        c.post(f"/api/runs/{run_id}/answer", json={"text": "Not sure yet"}, headers=HEADERS)
        assert len(club_lines(data_dir)) > before


# ------------------------------------------------------------- reports


def test_a_damaged_trace_file_does_not_take_the_usage_screen_down(tmp_path: Path) -> None:
    path = trace_path(tmp_path, "running-club")
    path.parent.mkdir(parents=True)
    path.write_text('{"trace_id": "torn', encoding="utf-8")
    report = usage_details(tmp_path, "running-club", "2026-10")
    assert report["trace_metrics"] == [] and report["trace_metrics_available"] is False
    assert "damaged" in report["metrics_note"] and "torn" not in report["metrics_note"]


def test_cost_per_successful_plan_is_all_planning_cost_over_completed_plans(tmp_path: Path) -> None:
    """Two completed plans and one failed run: (0.02 + 0.03 + 0.01) / 2, across clubs for the monitoring gauge."""
    at = datetime(2026, 10, 5, tzinfo=UTC)
    for club_id, run_id, status, cost in (
        ("running-club", "run-one", "done", "0.02"),
        ("running-club", "run-failed", "failed", "0.01"),
        ("asme", "run-two", "done", "0.03"),
    ):
        folder = tmp_path / "reports" / club_id
        folder.mkdir(parents=True, exist_ok=True)
        record = {"run_id": run_id, "observed_at": at.isoformat(), "status": status, "steps_used": 1, "cost_usd": cost}
        with (folder / "runs.jsonl").open("a", encoding="utf-8") as out:
            out.write(json.dumps(record) + "\n")
    own = usage_details(tmp_path, "running-club", "2026-10")["run_metrics"]
    assert (own["successful_plans"], own["cost_per_successful_plan"]) == (1, 0.03)
    assert "clubops_month_cost_per_successful_plan_usd 0.03\n" in usage_metrics(tmp_path, at)
