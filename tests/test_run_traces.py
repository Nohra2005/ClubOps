"""D-240: one run id ties a planner run's request, model calls, tool steps and final state together.

The planner, its model client and its rule judge are the real ones; only the provider is an
``httpx.MockTransport`` with scripted answers, so nothing reaches the network. Synthetic data only.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from dataclasses import replace
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from scripts.show_run import main as show_run

from clubops.agent import planner as planner_module
from clubops.agent import rules_judge
from clubops.agent.planner import EventFacts, ModelDecider, NextStep, Planner, RunState, Tool
from clubops.agent.rules_judge import RuleJudge
from clubops.config import ModelMode, Settings
from clubops.contracts.agent import RunStatus
from clubops.contracts.common import SCHEMA_VERSION, TraceMeta
from clubops.knowhow.directory import Directory
from clubops.knowhow.store import KnowHowStore
from clubops.model.client import ModelClient
from clubops.model.trace import current_run, trace_to
from clubops.reports.otel_input import validate_observation
from clubops.reports.timeline import read_trace
from clubops.reports.traces import record_event, record_trace, summarize_traces, trace_path
from tests.factories import quoted, rule, verified
from tests.otel_fixtures import observation
from tests.test_api import HEADERS, PLAN, Scripts, client, data_dir, scripts, sign_in
from tests.test_planner_agent import FACTS, directory, full_plan, request, step

__all__ = ["client", "data_dir", "directory", "scripts"]  # pytest fixtures, imported for these tests

CLUB_ID = "running-club"
SENTINEL = "SENTINEL-7Q"
PERSONAL = ("Zed Synthetic", "zed.synthetic@example.test", "70-000000")


@pytest.fixture(autouse=True)
def _no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("clubops.model.client.time.sleep", lambda _seconds: None)


@pytest.fixture
def memory(store: KnowHowStore) -> Iterator[KnowHowStore]:
    store.backend.append(verified(rule()))
    yield store


def plan_to_done() -> list[NextStep]:
    """The usual plan. The judge here answers nothing, so every rule it reads is open and the finish check holds
    the plan back twice before letting it through (D-276)."""
    return [*full_plan(), step(Tool.FINISH), step(Tool.FINISH)]


class Provider:
    """Scripted planner answers; an exception in the script is a dropped connection. The judge answers nothing."""

    def __init__(self, *answers: NextStep | Exception) -> None:
        self.answers = list(answers)

    def __call__(self, sent: httpx.Request) -> httpx.Response:
        system, user = (m["content"] for m in json.loads(sent.content)["messages"])
        if system.startswith(rules_judge.SYSTEM):
            content = json.dumps({"verdicts": []})
        else:
            assert system.startswith(planner_module.SYSTEM)
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            content = quoted(answer, user).model_dump_json()
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 900, "completion_tokens": 100},
            },
        )


def model_client(tmp_path: Path, provider: Provider) -> ModelClient:
    settings = Settings(  # type: ignore[call-arg]
        base_url="https://provider.test/v1",
        api_key=SecretStr("sk-synthetic-secret-key"),
        model="fake-model",
        price_in_per_mtok=Decimal(1),
        price_out_per_mtok=Decimal(5),
        budget_usd_per_packet=Decimal("0.05"),
        max_steps_per_plan=60,
        mode=ModelMode.LIVE,
        recordings_dir=tmp_path / "recordings",
        trace_path=tmp_path / "unscoped.jsonl",
    )
    return ModelClient(settings, transport=httpx.MockTransport(provider))


def agent(tmp_path: Path, memory: KnowHowStore, directory: Directory, provider: Provider) -> Planner:
    model = model_client(tmp_path, provider)
    return Planner(ModelDecider(model), memory, directory, step_limit=20, rules=RuleJudge(model))


def club(tmp_path: Path) -> Any:
    return trace_to(partial(record_trace, tmp_path, CLUB_ID), partial(record_event, tmp_path, CLUB_ID))


def rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def kind(row: dict[str, Any]) -> str:
    return str(row.get("event", "model"))


def check_linked(found: list[dict[str, Any]], state: RunState) -> None:
    """Every line carries the run id; it opens with the request, closes with the saved final state, has one tool
    line per saved step, and each step the model chose follows its model call."""
    assert {row["run_id"] for row in found} == {state.run.run_id}
    assert kind(found[0]) == "request" and kind(found[-1]) == "run"
    steps = [row for row in found if kind(row) == "tool"]
    assert [(r["step"], r["tool"]) for r in steps] == [(s.n, s.tool) for s in state.run.steps]
    end = found[-1]
    assert (end["status"], end["steps"]) == (state.run.status.value, len(state.run.steps))
    assert Decimal(end["cost_usd"]) == state.run.cost_usd
    assert end["plan_revision"] == (state.plan.spec_revision if state.plan else None)
    assert end["tasks"] == (len(state.plan.tasks) if state.plan else 0)
    calls = [row for row in found if kind(row) == "model"]
    assert sum(Decimal(c["cost_usd"]) for c in calls) == state.run.cost_usd


# ------------------------------------------------------------- success and failure, end to end


def test_a_successful_run_is_one_linked_timeline(
    tmp_path: Path, memory: KnowHowStore, directory: Directory, capsys: pytest.CaptureFixture[str]
) -> None:
    with club(tmp_path):
        state = agent(tmp_path, memory, directory, Provider(*plan_to_done())).start(request(), "run-ok1")
        assert current_run() is None  # nothing leaks to the next request
    assert state.run.status is RunStatus.DONE
    found = rows(trace_path(tmp_path, CLUB_ID))
    check_linked(found, state)
    assert [kind(r) if kind(r) != "model" else r["capability"] for r in found] == [
        "request",
        "plan-event",
        "tool",  # update-event
        "plan-event",
        "tool",  # search-memory
        "plan-event",
        "apply-rules",  # the rule judge's call, inside check-rules
        "tool",
        "plan-event",
        "tool",  # plan-tasks
        "plan-event",
        "tool",  # finish, held: open points
        "plan-event",
        "tool",  # finish, held again
        "plan-event",
        "tool",  # finish
        "run",
    ]
    assert [r["outcome"] for r in found if r.get("tool") == "finish"] == ["held", "held", "ok"]
    checked = next(r for r in found if r.get("tool") == "check-rules")
    assert checked["outcome"] == "ok" and checked["result"]["rules"] >= 1
    assert "start" in next(r for r in found if r.get("tool") == "update-event")["args"]["facts"]

    assert show_run([str(trace_path(tmp_path, CLUB_ID))]) == 0
    shown = capsys.readouterr().out
    for expected in ("Run run-ok1", "request  start", "-> chose check-rules", "model    apply-rules", "state    DONE"):
        assert expected in shown
    assert "Final state: done" in shown


def test_a_run_stopped_by_repeated_refusals_shows_where_and_why(
    tmp_path: Path, memory: KnowHowStore, directory: Directory, capsys: pytest.CaptureFixture[str]
) -> None:
    early = step(Tool.FINISH)  # no plan yet: refused every time
    provider = Provider(full_plan()[0], early, early, early)
    with club(tmp_path):
        state = agent(tmp_path, memory, directory, provider).start(request(), "run-no1")
    assert state.run.status is RunStatus.FAILED
    found = rows(trace_path(tmp_path, CLUB_ID))
    check_linked(found, state)
    refused = [(r["tool"], r["outcome"], r["reason"]) for r in found if r.get("outcome") == "refused"]
    assert refused == [("finish", "refused", "no-current-plan")] * 3 + [("finish", "refused", "repeated-refusal")]
    assert found[-1]["status"] == "failed" and found[-1]["plan_revision"] is None

    assert show_run([str(trace_path(tmp_path, CLUB_ID)), "--run-id", "run-no1"]) == 0
    shown = capsys.readouterr().out
    assert "finish  REFUSED (no-current-plan)" in shown and "Final state: failed" in shown


def test_an_outage_is_located_in_the_trace_and_the_retry_continues_the_same_run(
    tmp_path: Path, memory: KnowHowStore, directory: Directory
) -> None:
    down = httpx.ConnectError("synthetic outage")
    plan = plan_to_done()
    provider = Provider(plan[0], down, down, down, *plan[1:])  # the client tries 3 times
    planner = agent(tmp_path, memory, directory, provider)
    path = trace_path(tmp_path, CLUB_ID)
    with club(tmp_path):
        failed = planner.start(request(), "run-out1")
        before = rows(path)
        done = planner.keep_going(failed)
    check_linked(before, failed)
    call, broken, end = before[-3:]
    assert (call["capability"], call["status"], call["error"], call["retries"]) == (
        "plan-event",
        "failed",
        "upstream_error",
        2,
    )
    assert (broken["tool"], broken["outcome"], broken["error"]) == ("reach-model", "failed", "upstream_error")
    assert end["status"] == "failed"

    assert done.run.status is RunStatus.DONE
    after = rows(path)
    assert {r["run_id"] for r in after} == {"run-out1"}
    assert [r["kind"] for r in after if kind(r) == "request"] == ["start", "continue"]
    assert [r["status"] for r in after if kind(r) == "run"] == ["failed", "done"]


def test_a_question_and_its_answer_stay_in_one_run(tmp_path: Path, memory: KnowHowStore, directory: Directory) -> None:
    ask = step(Tool.ASK_USER, question="Which day is the event?", question_keys=["start"])
    planner = agent(tmp_path, memory, directory, Provider(ask, *plan_to_done()))
    with club(tmp_path):
        waiting = planner.start(request(), "run-ask1")
        done = planner.answer(waiting, "25 Oct at 07:00")
    assert done.run.status is RunStatus.DONE
    found = rows(trace_path(tmp_path, CLUB_ID))
    assert {r["run_id"] for r in found} == {"run-ask1"}
    assert [(r["kind"], r["input_chars"]) for r in found if kind(r) == "request"][1] == ("answer", 15)
    assert [r["status"] for r in found if kind(r) == "run"] == ["waiting_for_user", "done"]
    assert next(r for r in found if r.get("tool") == "ask-user")["outcome"] == "question"


def test_with_no_club_bound_the_whole_timeline_goes_to_the_configured_file(
    tmp_path: Path, memory: KnowHowStore, directory: Directory
) -> None:
    """Evaluation scripts bind no club: their planner lines follow their model lines."""
    state = agent(tmp_path, memory, directory, Provider(*plan_to_done())).start(request(), "run-free1")
    check_linked(rows(tmp_path / "unscoped.jsonl"), state)


def test_a_crash_in_the_planner_still_closes_the_run(
    tmp_path: Path, memory: KnowHowStore, directory: Directory
) -> None:
    planner = agent(tmp_path, memory, directory, Provider(full_plan()[0], RuntimeError(f"boom {SENTINEL}")))
    with club(tmp_path), pytest.raises(RuntimeError):
        planner.start(request(), "run-crash1")
    end = rows(trace_path(tmp_path, CLUB_ID))[-1]
    assert (end["event"], end["status"], end["reason"], end["steps"]) == ("run", "failed", "stopped-by-error", 1)
    assert SENTINEL not in trace_path(tmp_path, CLUB_ID).read_text(encoding="utf-8")


def test_a_final_state_changed_by_the_app_is_traced(
    client: TestClient, scripts: Scripts, data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """F-485: the planner finished, but the event had changed, so the saved run failed."""
    sign_in(client)
    scripts.queue.append(PLAN)
    first = client.post("/api/events/plan", json={"description": "Fun run"}, headers=HEADERS).json()["run_id"]
    url = f"/api/events/{client.get(f'/api/runs/{first}').json()['event_id']}"
    scripts.queue.append([step(Tool.ASK_USER, question="Who is bringing supplies?")])
    older = client.post(f"{url}/rebuild", headers=HEADERS).json()["run_id"]
    assert client.patch(url, json={"fields": {"date": "2026-11-18"}}, headers=HEADERS).status_code == 200
    scripts.queue.append(PLAN)
    newer = client.post(f"{url}/rebuild", headers=HEADERS).json()["run_id"]
    assert client.get(f"/api/runs/{newer}").json()["status"] == "done"
    scripts.queue.append(PLAN)
    stale = client.post(f"/api/runs/{older}/answer", json={"text": "The captain"}, headers=HEADERS)
    assert stale.json()["status"] == "failed"

    states = [x for x in read_trace(trace_path(data_dir, CLUB_ID)).runs[older] if getattr(x, "event", "") == "run"]
    assert [(s.status.value, s.reason) for s in states[-2:]] == [("done", None), ("failed", "event-changed")]  # type: ignore[union-attr]
    assert show_run([str(trace_path(data_dir, CLUB_ID)), "--run-id", older]) == 0
    assert "Final state: failed. 2 request(s) closed" in capsys.readouterr().out


# ------------------------------------------------------------- privacy and safety


def test_no_trace_line_holds_what_the_model_or_the_person_wrote(
    tmp_path: Path, memory: KnowHowStore, directory: Directory
) -> None:
    """F-484: queries, questions, fact values, step texts and refusal messages all come from outside text."""
    words = f"{SENTINEL} run on Green Field, ask {PERSONAL[0]} ({PERSONAL[1]}, {PERSONAL[2]})"
    nasty = f"{SENTINEL} {PERSONAL[0]} {PERSONAL[1]}"
    provider = Provider(
        step(Tool.UPDATE_EVENT, facts=FACTS.model_copy(update={"title": nasty[:150]}), say=nasty),
        step(Tool.SEARCH_MEMORY, query=nasty, say=nasty),
        step(Tool.UPDATE_EVENT, facts=EventFacts(not_needed={nasty: nasty}, quotes={nasty: nasty}), say=nasty),
        step(Tool.CHECK_RULES, say=nasty),
        step(Tool.PLAN_TASKS, habits=[nasty], say=nasty),  # refused: the message quotes the habit id
        step(Tool.ASK_USER, question=f"Is {nasty} coming?", say=nasty),
    )
    with club(tmp_path):
        agent(tmp_path, memory, directory, provider).start(request(words), "run-private1")
    text = trace_path(tmp_path, CLUB_ID).read_text(encoding="utf-8")
    assert '"unknown-habit"' in text and '"ask-user"' in text
    for private in (SENTINEL, *PERSONAL, "sk-synthetic-secret-key", "@"):
        assert private not in text


def test_a_planner_trace_that_cannot_be_written_does_not_stop_the_run(
    tmp_path: Path, memory: KnowHowStore, directory: Directory, caplog: pytest.LogCaptureFixture
) -> None:
    """F-483."""
    caplog.set_level(logging.WARNING, logger="clubops")

    def full_disk(*_: Any) -> None:
        raise OSError(f"disk full near {SENTINEL}")

    with trace_to(full_disk, full_disk):
        state = agent(tmp_path, memory, directory, Provider(*plan_to_done())).start(request(), "run-disk1")
    assert state.run.status is RunStatus.DONE
    assert "planner trace line not written (OSError)" in caplog.text and SENTINEL not in caplog.text


# ------------------------------------------------------------- readers


OLD_LINE = {  # as written before D-240: no run_id key at all
    "trace_id": "0" * 32,
    "capability": "plan-event",
    "capability_version": "0.2.0",
    "prompt_version": "planner-v30",
    "model": "fake-model",
    "started_at": "2026-10-05T10:00:00Z",
    "latency_ms": 5,
    "tokens_in": 10,
    "tokens_out": 2,
    "cost_usd": "0.001",
    "retries": 0,
    "replayed": False,
    "status": "ok",
    "error": None,
}


def test_old_lines_and_planner_lines_do_not_upset_the_usage_report(
    tmp_path: Path, memory: KnowHowStore, directory: Directory
) -> None:
    """F-482: a planner line read as a model call would mark the whole file damaged."""
    path = trace_path(tmp_path, CLUB_ID)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(OLD_LINE) + "\n", encoding="utf-8")
    with club(tmp_path):
        agent(tmp_path, memory, directory, Provider(*plan_to_done())).start(request(), "run-mix1")
    sent = [r for r in rows(path) if kind(r) == "model"]
    months = {r["started_at"][:7] for r in sent}  # the old line is dated October; the new ones carry the real clock
    assert sum(int(row["calls"]) for month in months for row in summarize_traces(path, month)) == len(sent)
    found = read_trace(path)
    assert (found.no_run, found.damaged, list(found.runs)) == (1, [], ["run-mix1"])


def test_the_command_lists_runs_and_skips_a_damaged_line(
    tmp_path: Path, memory: KnowHowStore, directory: Directory, capsys: pytest.CaptureFixture[str]
) -> None:
    path = trace_path(tmp_path, CLUB_ID)
    assert show_run([str(path)]) == 1  # no file yet
    path.parent.mkdir(parents=True)
    # a torn line, and a line that is valid JSON but not an object
    path.write_text(json.dumps(OLD_LINE) + "\n" + '{"trace_id": "torn\n' + '"torn"\n', encoding="utf-8")
    assert show_run([str(path)]) == 1  # no planner run in it
    with club(tmp_path):
        for run_id in ("run-first", "run-second"):
            agent(tmp_path, memory, directory, Provider(*plan_to_done())).start(request(), run_id)
    capsys.readouterr()
    assert show_run([str(path)]) == 0
    out = capsys.readouterr()
    assert out.out.startswith("Run run-second") and "Skipped damaged line(s): 2, 3" in out.err
    assert show_run([str(path), "--list"]) == 0
    assert [line.split(":")[0] for line in capsys.readouterr().out.splitlines()] == ["run-first", "run-second"]
    assert show_run([str(path), "--run-id", "run-absent"]) == 1


def test_a_run_with_no_closing_line_says_so(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "cut.jsonl"
    path.write_text(json.dumps(OLD_LINE | {"run_id": "run-cut1"}) + "\n", encoding="utf-8")
    assert show_run([str(path)]) == 0
    shown = capsys.readouterr().out
    assert "-> no step" in shown and "no closing state line" in shown


def test_the_contract_accepts_a_line_with_or_without_a_run_id() -> None:
    old = {k: v for k, v in OLD_LINE.items() if k not in ("status", "error")}
    assert TraceMeta.model_validate(old).run_id is None
    assert TraceMeta.model_validate(old | {"run_id": "run-abc123"}).run_id == "run-abc123"
    assert SCHEMA_VERSION >= "0.16.1"

    value = observation()
    call = value.calls[0]
    same = replace(call, trace=call.trace.model_copy(update={"run_id": value.run.run_id}))
    assert validate_observation(replace(value, calls=(same,))).calls[0].trace.run_id == value.run.run_id
    other = replace(call, trace=call.trace.model_copy(update={"run_id": "run-someone-else"}))
    with pytest.raises(ValueError, match="Invalid telemetry observation"):
        validate_observation(replace(value, calls=(other,)))
