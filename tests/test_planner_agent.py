"""The event planner agent (T-14). A scripted model stands in for the real one, so every test
is free and gives the same result each time. Synthetic data only."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from clubops.agent.planner import (
    NO_DAY_QUESTION,
    NO_DAY_SAVED,
    SYSTEM,
    EventFacts,
    ModelDecider,
    NextStep,
    Planner,
    RunState,
    Tool,
    build_prompt,
    earlier_reading,
)
from clubops.agent.readiness import planning_questions
from clubops.agent.rules_check import check_rules
from clubops.agent.rules_judge import quote_found
from clubops.agent.runs import RunStore
from clubops.capabilities.plan import derive_requirements
from clubops.capabilities.runner import CapabilityError, Usage, explain
from clubops.config import ModelMode, Settings
from clubops.contracts.agent import PlanEventRequest, RunStatus, StepState
from clubops.contracts.common import ErrorCode, Money, SourceKind, SourceRef, Untrusted
from clubops.contracts.event import (
    Admission,
    AttendanceRange,
    Audience,
    Catering,
    EventRecord,
    EventSpec,
    EventStatus,
    EventType,
    Funding,
    Materials,
    Organizer,
    Speaker,
    Venue,
    VenueKind,
    pinned_detail,
)
from clubops.contracts.knowhow import Requirement, RequirementKind, RuleDetails, Scope
from clubops.contracts.rules import Applicability
from clubops.knowhow.directory import Directory
from clubops.knowhow.store import KnowHowStore
from clubops.model.budget import Budget
from clubops.model.client import ModelClient
from tests.factories import CLUB, NOW, contact_fact, item, quoted, rule, verified

TODAY = date(2026, 10, 1)
BEIRUT = ZoneInfo("Asia/Beirut")
START = datetime(2026, 10, 25, 6, 0, tzinfo=UTC)
STEP_COST = Decimal("0.001")


class Script:
    """Answers with the next scripted step; charges the budget like the real client does."""

    def __init__(self, *steps: NextStep | CapabilityError, repeat: NextStep | None = None) -> None:
        self.steps = list(steps)
        self.repeat = repeat
        self.prompts: list[str] = []

    def __call__(self, prompt: str, budget: Budget) -> NextStep:
        budget.check()
        budget.charge(Usage(cost_usd=STEP_COST))
        self.prompts.append(prompt)
        if self.steps:
            nxt = self.steps.pop(0)
        elif self.repeat is not None:
            nxt = self.repeat.model_copy(update={"query": f"{self.repeat.query} {len(self.prompts)}"})
        else:
            raise AssertionError("the script ran out of steps")
        if isinstance(nxt, CapabilityError):
            raise nxt
        return quoted(nxt, prompt)


def step(tool: Tool, **kw: Any) -> NextStep:
    return NextStep(tool=tool, say=kw.pop("say", f"doing {tool}"), **kw)


FACTS = EventFacts(
    title="Campus fun run",
    event_type=EventType.SPORT,
    start=START,
    end=START.replace(hour=9),
    venue=Venue(kind=VenueKind.GREEN_FIELD, name="Green Field"),
    audience=Audience.AUB_AND_GUESTS,
    has_prizes=False,
    has_catering=False,
    # what the OSA proposal also needs, so a complete event finishes without the self-check asking (D-276)
    expected_attendance=AttendanceRange(low=20, high=40),
    admission=Admission.FREE,
    funding=[Funding.NO_EXPENSES],
    needs_materials=False,
    sdgs=["SDG 3: Good Health and Well-Being"],  # chosen, so the SDG check at finish does not ask (F-637)
)


def full_plan() -> list[NextStep]:
    return [
        step(Tool.UPDATE_EVENT, facts=FACTS, say="Noting the date, place and who can come"),
        step(Tool.SEARCH_MEMORY, query="green field booking"),
        step(Tool.CHECK_RULES, say="Outside guests: checking the guest rule"),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH, say="Plan ready for approval"),
    ]


def request(text: str = "Fun run on Green Field on 25 Oct, open to friends from outside AUB") -> PlanEventRequest:
    words = Untrusted(content=text, source=SourceRef(kind=SourceKind.CHAT_MESSAGE, source_id="ui", observed_at=NOW))
    return PlanEventRequest(club_id=CLUB, description=words, today=TODAY)


@pytest.fixture
def directory(tmp_path: Path) -> Iterator[Directory]:
    d = Directory(tmp_path, CLUB)
    yield d
    d.close()


@pytest.fixture
def memory(store: KnowHowStore) -> KnowHowStore:
    store.backend.append(verified(rule()))
    return store


def planner(memory: KnowHowStore, directory: Directory, script: Script, **kw: Any) -> Planner:
    return Planner(script, memory, directory, **kw)


# ------------------------------------------------------------------ end to end


def test_it_plans_an_event_end_to_end_and_shows_its_steps(memory: KnowHowStore, directory: Directory) -> None:
    state = planner(memory, directory, Script(*full_plan())).start(request(), "run-a1")

    run = state.run
    assert run.status is RunStatus.DONE and run.event_id == "ev-a1"
    assert [s.tool for s in run.steps] == ["update-event", "search-memory", "check-rules", "plan-tasks", "finish"]
    assert all(s.state is StepState.DONE for s in run.steps)
    assert run.steps_used == 5 and run.cost_usd == 5 * STEP_COST
    assert state.plan is not None
    # 14 days before 25 Oct, then the standard steps every event has (D-280)
    assert [(t.task_id, t.due) for t in state.plan.tasks] == [
        ("guest-approval", date(2026, 10, 11)),
        ("announcement", date(2026, 10, 18)),
        ("day-before-reminder", date(2026, 10, 24)),
        ("impact-report", date(2026, 10, 27)),
    ]
    assert [t.draft_type for t in state.plan.tasks][1:] == [
        "whatsapp_announcement",
        "reminder_message",
        "impact_report",
    ]
    saved = directory.event("ev-a1")
    assert saved is not None and saved.status is EventStatus.PLANNED  # waits for a person (D-41)


def test_it_asks_when_information_is_missing_and_continues_with_the_answer(
    memory: KnowHowStore, directory: Directory
) -> None:
    script = Script(step(Tool.ASK_USER, question="Which day is the run?"), *full_plan())
    agent = planner(memory, directory, script)

    waiting = agent.start(request("A fun run with outside friends"), "run-b2")
    assert waiting.run.status is RunStatus.WAITING_FOR_USER
    assert waiting.run.steps[-1].state is StepState.QUESTION
    assert waiting.run.steps[-1].text == "Which day is the run?"

    done = agent.answer(waiting, "Sunday 25 October, 6 to 9 AM")
    assert done.run.status is RunStatus.DONE
    assert done.run.steps[0].state is StepState.DONE  # the question is answered now
    assert "Sunday 25 October" in script.prompts[1]


def test_answering_a_run_that_is_not_waiting_is_refused(memory: KnowHowStore, directory: Directory) -> None:
    agent = planner(memory, directory, Script(*full_plan()))
    done = agent.start(request(), "run-c3")
    with pytest.raises(CapabilityError) as err:
        agent.answer(done, "hello")
    assert err.value.code is ErrorCode.CONFLICT


# ----------------------------------------------------------------------- limits


def test_it_stops_at_the_step_limit_and_can_be_continued(memory: KnowHowStore, directory: Directory) -> None:
    script = Script(repeat=step(Tool.SEARCH_MEMORY, query="anything"))
    agent = planner(memory, directory, script)

    stopped = agent.start(request(), "run-d4")
    assert stopped.run.status is RunStatus.AT_LIMIT
    assert stopped.run.steps_used == 8 and len(stopped.run.steps) == 8 and len(script.prompts) == 8

    more = agent.keep_going(stopped)
    assert more.run.status is RunStatus.AT_LIMIT
    assert more.run.steps_used == 16 and more.run.step_limit == 16


def test_it_stops_at_the_cost_limit(memory: KnowHowStore, directory: Directory) -> None:
    script = Script(repeat=step(Tool.SEARCH_MEMORY, query="anything"))
    agent = planner(memory, directory, script, cost_limit_usd=Decimal("0.003"))
    stopped = agent.start(request(), "run-e5")
    assert stopped.run.status is RunStatus.AT_LIMIT
    assert stopped.run.steps_used == 3 and stopped.run.cost_usd == Decimal("0.003")


def test_only_a_run_at_its_limit_can_be_continued(memory: KnowHowStore, directory: Directory) -> None:
    agent = planner(memory, directory, Script(*full_plan()))
    with pytest.raises(CapabilityError):
        agent.keep_going(agent.start(request(), "run-f6"))


# ---------------------------------------------------------------- guard rails


def test_it_cannot_finish_without_a_plan(memory: KnowHowStore, directory: Directory) -> None:
    script = Script(step(Tool.FINISH), *full_plan())
    state = planner(memory, directory, script).start(request(), "run-g7")
    first = state.run.steps[0]
    assert first.tool == "finish" and first.state is StepState.FAILED
    assert "no plan" in first.text
    assert state.run.status is RunStatus.DONE  # it recovered and finished properly


def test_a_plan_made_before_the_event_changed_is_not_enough(memory: KnowHowStore, directory: Directory) -> None:
    later = EventFacts(has_prizes=True)
    script = Script(
        *full_plan()[:4],
        step(Tool.UPDATE_EVENT, facts=later),
        step(Tool.FINISH),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),
    )
    state = planner(memory, directory, script, step_limit=10).start(request(), "run-h8")
    assert [s.state for s in state.run.steps][4:] == [
        StepState.DONE,
        StepState.FAILED,
        StepState.DONE,
        StepState.DONE,
        StepState.DONE,
    ]


def test_the_same_step_twice_in_a_row_is_refused(memory: KnowHowStore, directory: Directory) -> None:
    again = step(Tool.SEARCH_MEMORY, query="green field booking")
    script = Script(again, again, *full_plan()[:1], *full_plan()[2:])
    state = planner(memory, directory, script).start(request(), "run-i9")
    assert state.run.steps[1].state is StepState.FAILED
    assert state.run.status is RunStatus.DONE


def test_facts_that_do_not_fit_together_are_refused(memory: KnowHowStore, directory: Directory) -> None:
    backwards = EventFacts(start=START, end=START.replace(hour=5))
    script = Script(step(Tool.UPDATE_EVENT, facts=backwards), *full_plan())
    state = planner(memory, directory, script).start(request(), "run-j1")
    assert state.run.steps[0].state is StepState.FAILED
    assert state.run.status is RunStatus.DONE


def test_an_unreadable_model_answer_is_a_failed_step_not_a_crash(memory: KnowHowStore, directory: Directory) -> None:
    script = Script(CapabilityError(ErrorCode.MALFORMED_MODEL_OUTPUT, "bad json"), *full_plan())
    state = planner(memory, directory, script).start(request(), "run-k2")
    assert state.run.steps[0].state is StepState.FAILED
    assert state.run.status is RunStatus.DONE and state.run.steps_used == 6


def test_the_model_is_told_why_its_last_answer_was_rejected(memory: KnowHowStore, directory: Directory) -> None:
    bad = CapabilityError(ErrorCode.MALFORMED_MODEL_OUTPUT, "model answer did not match NextStep: facts.venue: bad")
    script = Script(bad, *full_plan())
    planner(memory, directory, script).start(request(), "run-k3")
    assert "your last answer was rejected (facts.venue: bad)" in script.prompts[1]


def test_when_the_model_cannot_be_reached_the_run_fails_cleanly(memory: KnowHowStore, directory: Directory) -> None:
    script = Script(CapabilityError(ErrorCode.UPSTREAM_TIMEOUT, "slow"))
    state = planner(memory, directory, script).start(request(), "run-l3")
    assert state.run.status is RunStatus.FAILED
    assert directory.event("ev-l3") is None  # nothing saved


def test_a_dropped_connection_names_the_cause_and_the_run_can_be_tried_again(
    memory: KnowHowStore, directory: Directory
) -> None:
    # F-614: OpenRouter was unreachable mid-run in the live round; the run ended with no cause and no way back.
    down = CapabilityError(ErrorCode.UPSTREAM_ERROR, "could not reach the model provider: ConnectError")
    plan = full_plan()
    script = Script(plan[0], down, *plan[1:])
    agent = planner(memory, directory, script)
    failed = agent.start(request(), "run-l4")
    last = failed.run.steps[-1]
    assert failed.run.status is RunStatus.FAILED and last.tool == "reach-model"
    assert "AI service could not be reached" in last.text and "ConnectError" in last.text and "Try again" in last.text
    assert failed.spec.title == "Campus fun run"  # the facts already read are kept

    done = agent.keep_going(failed)
    assert done.run.status is RunStatus.DONE
    assert done.run.step_limit == failed.run.step_limit  # trying again grants no new allowance: the cap holds
    assert done.run.cost_limit_usd == failed.run.cost_limit_usd
    assert [s.tool for s in done.run.steps].count("update-event") == 1  # work before the drop is not redone


def test_a_lasting_model_failure_names_the_cause_and_is_not_retried(memory: KnowHowStore, directory: Directory) -> None:
    script = Script(CapabilityError(ErrorCode.INTERNAL, "model provider refused the API key"))
    agent = planner(memory, directory, script)
    failed = agent.start(request(), "run-l5")
    assert failed.run.status is RunStatus.FAILED
    assert "refused the API key" in failed.run.steps[-1].text
    with pytest.raises(CapabilityError) as err:
        agent.keep_going(failed)
    assert err.value.code is ErrorCode.CONFLICT


def test_the_description_is_redacted_and_marked_as_data(memory: KnowHowStore, directory: Directory) -> None:
    script = Script(*full_plan())
    planner(memory, directory, script).start(
        request("Run on 25 Oct, call 76 123456 or a@b.com, ID 202312345"), "run-m4"
    )
    prompt = script.prompts[0]
    assert "202312345" not in prompt
    assert "76 123456" in prompt and "a@b.com" in prompt  # contacts pass (D-174)
    assert "<user_description>" in prompt


def test_search_memory_also_finds_similar_past_events(memory: KnowHowStore, directory: Directory) -> None:
    directory.put_event(
        EventRecord(
            event_id="ev-old-run",
            club_id=CLUB,
            title="Spring fun run",
            event_type=EventType.SPORT,
            on=date(2026, 4, 12),
            status=EventStatus.CLOSED,
            outcome="40 runners; 6 to 9 AM worked best",
        )
    )
    script = Script(full_plan()[0], step(Tool.SEARCH_MEMORY, query="fun run"), *full_plan()[2:])
    state = planner(memory, directory, script).start(request(), "run-n5")
    found = next(n for n in state.notes if n.startswith("memory 'fun run'"))
    assert "Spring fun run" in found and "6 to 9 AM worked best" in found


def test_search_memory_gives_the_contact_from_the_club_list(memory: KnowHowStore, directory: Directory) -> None:
    """F-524: the planner sees who to reach even when the fact's statement is cut at 140 letters (D-271)."""
    memory.backend.append(verified(contact_fact()))
    script = Script(full_plan()[0], step(Tool.SEARCH_MEMORY, query="water sponsor"), *full_plan()[2:])
    state = planner(memory, directory, script).start(request(), "run-c1")
    found = next(n for n in state.notes if n.startswith("memory 'water sponsor'"))
    assert "Rami Synthetic (events), rami@example.com, +961 76 123 456" in found


def test_a_deadline_on_a_holiday_moves_to_the_day_before(memory: KnowHowStore, directory: Directory) -> None:
    # guest approval is 14 days before the event; an 8 Jan event puts it on 25 Dec (Christmas)
    jan = START.replace(year=2027, month=1, day=8)
    facts = FACTS.model_copy(update={"start": jan, "end": jan.replace(hour=9)})
    script = Script(step(Tool.UPDATE_EVENT, facts=facts), *full_plan()[2:])
    state = planner(memory, directory, script).start(request(), "run-q8")
    assert state.plan is not None
    assert state.plan.tasks[0].due == date(2026, 12, 23)  # 25 and 24 Dec are both holidays
    assert any("is Christmas" in n for n in state.notes)


def test_a_run_survives_a_restart(tmp_path: Path, memory: KnowHowStore, directory: Directory) -> None:
    waiting = planner(memory, directory, Script(step(Tool.ASK_USER, question="When?"))).start(request(), "run-o6")
    runs = RunStore(tmp_path, CLUB)
    runs.save(waiting)
    runs.close()

    again = RunStore(tmp_path, CLUB)
    try:
        loaded = again.get("run-o6")
        assert loaded == waiting
        assert again.get("run-missing") is None
    finally:
        again.close()


# -------------------------------------------------------------------- rule check


def spec(**kw: Any) -> EventSpec:
    return EventSpec(event_id="ev-test", club_id=CLUB, revision=1, **kw)


def test_rules_apply_when_a_trigger_fits_and_are_uncertain_when_a_fact_is_missing() -> None:
    guests = verified(rule())
    assert check_rules(spec(audience=Audience.AUB_AND_GUESTS), [guests]).verdicts[0].verdict is Applicability.APPLIES
    assert check_rules(spec(audience=Audience.AUB_ONLY), [guests]).verdicts[0].verdict is Applicability.NOT_APPLICABLE
    unsure = check_rules(spec(), [guests])
    assert unsure.verdicts[0].verdict is Applicability.UNCERTAIN
    assert unsure.requirements[0].uncertain  # still listed, marked to confirm


def test_a_trigger_the_code_does_not_know_is_never_skipped() -> None:
    req = Requirement(requirement_id="adviser-ok", kind=RequirementKind.APPROVAL, name="Adviser approval")
    base = rule("kh-rule-odd")
    odd = verified(base.model_copy(update={"details": RuleDetails(triggers=["full_moon"], requirements=[req])}))
    result = check_rules(spec(audience=Audience.AUB_ONLY), [odd])
    assert result.verdicts[0].verdict is Applicability.UNCERTAIN
    assert "needs a person" in result.verdicts[0].reason


# ---------------------------------------------------------------- real client


def test_the_model_decider_uses_the_model_client(tmp_path: Path) -> None:
    answer = json.dumps({"tool": "check-rules", "say": "Checking the rules"})

    def handle(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": answer}}],
                "usage": {"prompt_tokens": 800, "completion_tokens": 40},
            },
        )

    settings = Settings(  # type: ignore[call-arg]
        base_url="https://provider.test/v1",
        api_key=SecretStr("sk-test"),
        model="fake-model",
        price_in_per_mtok=Decimal("1"),
        price_out_per_mtok=Decimal("2"),
        budget_usd_per_packet=Decimal("0.05"),
        max_steps_per_plan=8,
        mode=ModelMode.LIVE,
        recordings_dir=tmp_path / "rec",
        trace_path=tmp_path / "trace.jsonl",
    )
    budget = Budget(max_usd=Decimal("0.05"), max_steps=8)
    decided = ModelDecider(ModelClient(settings, transport=httpx.MockTransport(handle)))("prompt", budget)
    assert decided.tool is Tool.CHECK_RULES
    assert budget.steps == 1 and budget.spent_usd == Decimal("0.00088")


def test_the_planner_asks_for_plain_json_with_the_shape_in_the_instructions(tmp_path: Path) -> None:
    """F-344: a strict schema this size made the provider hang until timeout; plain JSON answers in seconds."""
    seen: list[dict[str, Any]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        answer = json.dumps({"tool": "check-rules", "say": "Checking the rules"})
        return httpx.Response(200, json={"choices": [{"message": {"content": answer}}], "usage": {}})

    settings = Settings(  # type: ignore[call-arg]
        base_url="https://provider.test/v1",
        api_key=SecretStr("sk-test"),
        model="fake-model",
        price_in_per_mtok=Decimal("1"),
        price_out_per_mtok=Decimal("2"),
        budget_usd_per_packet=Decimal("0.05"),
        max_steps_per_plan=8,
        mode=ModelMode.LIVE,
        recordings_dir=tmp_path / "rec",
        trace_path=tmp_path / "trace.jsonl",
    )
    budget = Budget(max_usd=Decimal("0.05"), max_steps=8)
    ModelDecider(ModelClient(settings, transport=httpx.MockTransport(handle)))("prompt", budget)
    assert [b["response_format"]["type"] for b in seen] == ["json_object"]
    assert "Answer JSON matching this schema" in seen[0]["messages"][0]["content"]


def test_the_prompt_stays_short(memory: KnowHowStore, directory: Directory) -> None:
    state = planner(memory, directory, Script(*full_plan())).start(request(), "run-p7")
    assert len(build_prompt(RunState.model_validate(state.model_dump()))) < 3000


def test_a_new_club_with_no_know_how_is_told_to_ask_not_guess(memory: KnowHowStore, directory: Directory) -> None:
    script = Script(full_plan()[0], step(Tool.SEARCH_MEMORY, query="sponsor contact"), *full_plan()[2:])
    state = planner(memory, directory, script).start(request(), "run-n6")
    found = next(n for n in state.notes if n.startswith("memory 'sponsor contact'"))
    assert "nothing approved found" in found and "never guess" in found


def test_an_aub_tip_from_a_club_is_not_shown_as_an_official_rule(memory: KnowHowStore, directory: Directory) -> None:
    tip = item("kh-west-hall", scope=Scope.AUB, club_id=None, title="West Hall rooms", tags=["west-hall"])
    memory.backend.append(verified(tip))
    script = Script(full_plan()[0], step(Tool.SEARCH_MEMORY, query="west hall"), *full_plan()[2:])
    state = planner(memory, directory, script).start(request(), "run-n7")
    found = next(n for n in state.notes if n.startswith("memory 'west hall'"))
    assert "West Hall rooms (AUB tip learned from a club, not an official rule)" in found


def test_each_step_records_model_and_tool_time(memory: KnowHowStore, directory: Directory) -> None:
    state = planner(memory, directory, Script(*full_plan())).start(request(), "run-t1")
    assert all(st.model_ms is not None and st.model_ms >= 0 for st in state.run.steps)
    assert all(st.tool_ms is not None for st in state.run.steps if st.state.value == "done")


def test_self_check_asks_before_finishing_when_a_rule_is_unsure_and_a_fact_is_missing(
    memory: KnowHowStore, directory: Directory
) -> None:
    vague = FACTS.model_copy(update={"audience": None})  # who can come is unknown: the guest rule is unsure
    script = Script(
        step(Tool.UPDATE_EVENT, facts=vague),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),  # refused once by the self-check
        step(Tool.ASK_USER, question="Can people from outside AUB come?"),
    )
    state = planner(memory, directory, script).start(request(), "run-s1")
    assert state.run.status.value == "waiting_for_user"
    refused = next(n for n in state.notes if n.startswith("refused finish: Before finishing:"))
    # a missing fact and the open rule are both listed with their keys, so either can be asked in the chat (F-592)
    assert "audience: " in refused and "AUB students only" in refused and "guest-approval: " in refused
    # F-430: the check is deliberate, so the steps panel gets a completed step saying what it found, not a failure
    check = state.run.steps[-2]
    assert (check.tool, check.state) == ("finish", StepState.DONE)
    assert re.fullmatch(r"Checked before finishing: \d+ open points? found", check.text)
    assert state.run.steps[-1].state is StepState.QUESTION


def test_self_check_runs_twice_so_the_agent_can_still_finish(memory: KnowHowStore, directory: Directory) -> None:
    """D-276: a model that won't ask can't loop; what stays open becomes a plan note (F-592)."""
    vague = FACTS.model_copy(update={"audience": None})
    script = Script(
        step(Tool.UPDATE_EVENT, facts=vague),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),
        step(Tool.FINISH),
        step(Tool.FINISH),  # the user can't know: finishing is allowed the third time
    )
    state = planner(memory, directory, script).start(request(), "run-s2")
    assert state.run.status.value == "done"


def test_a_rule_question_is_asked_in_the_chat_kept_with_its_approval_and_not_asked_again(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-592: the "Before you approve" box was a second place to answer after the chat. A rule question is now
    asked in the planner chat with its approval's key; the answer keeps that key, so it is never asked again."""
    vague = FACTS.model_copy(update={"audience": None})  # the guest rule is unsure
    rule_question = "Will guests from outside AUB need OSA approval for this run?"
    script = Script(
        step(Tool.UPDATE_EVENT, facts=vague),
        step(Tool.CHECK_RULES),
        step(Tool.ASK_USER, question=rule_question, question_keys=["guest-approval"]),
        step(Tool.CHECK_RULES),  # the answer made a new revision
        step(Tool.ASK_USER, question="Does the guest approval apply here?", question_keys=["guest-approval"]),
        step(Tool.ASK_USER, question="Can people from outside AUB come?", question_keys=["audience"]),
    )
    p = planner(memory, directory, script)
    waiting = p.start(request(), "run-rule-chat")
    assert waiting.run.steps[-1].text == rule_question
    state = p.answer(waiting, "We will ask OSA")
    assert [(a.question, a.about) for a in state.spec.answers] == [(rule_question, "guest-approval")]
    assert state.run.steps[-2].state is StepState.FAILED  # the repeat is declined
    assert state.run.steps[-1].text == "Can people from outside AUB come?"


def test_facts_and_rules_are_asked_in_one_question_and_never_again(memory: KnowHowStore, directory: Directory) -> None:
    """F-594: rules were asked one by one and re-asked in new words (L02 asked the room 3 times, L06 took 33 steps).
    Now one question covers facts and rules; its answer is kept against every key, so none is asked again."""
    vague = FACTS.model_copy(update={"audience": None})
    script = Script(
        step(Tool.UPDATE_EVENT, facts=vague),
        step(Tool.CHECK_RULES),
        step(
            Tool.ASK_USER,
            question="Can outside guests come, and do they need OSA approval?",
            question_keys=["audience", "guest-approval"],
        ),
        step(Tool.ASK_USER, question="Will people from outside AUB be there?", question_keys=["audience"]),
        step(Tool.ASK_USER, question="Is OSA approval needed for guests?", question_keys=["guest-approval"]),
        step(Tool.CHECK_RULES),  # sent back once to read the answer (F-679)
        step(Tool.CHECK_RULES),  # the declined repeats used no step, so the plan still finishes (F-609)
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),
    )
    agent = planner(memory, directory, script, step_limit=8)
    state = agent.start(request("Fun run on Green Field on 25 Oct"), "run-grouped")
    assert state.run.status is RunStatus.WAITING_FOR_USER
    assert state.question_keys == ["audience", "guest-approval"]
    state = agent.answer(state, "Not sure yet")
    assert state.spec.answers[-1].keys == ["audience", "guest-approval"]
    declined = [s for s in state.run.steps if s.text == "Using the cabinet's earlier answer"]
    assert [s.state for s in declined] == [StepState.FAILED, StepState.FAILED]  # neither asked again
    assert state.run.status is RunStatus.DONE


def test_a_fact_is_recorded_only_with_its_words_or_as_not_needed_with_a_reason(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-594: questions came from a fixed list of fields, so a classroom meeting was asked about tents. The model
    now gives each fact with the user's words (checked to be really there), or marks a field it plainly does not
    need with a reason, shown on the plan; anything else stays unknown and is asked."""
    facts = EventFacts(
        venue=Venue(kind=VenueKind.CLASSROOM, name="Room 101"),
        audience=Audience.AUB_AND_GUESTS,  # the quote below is not in the event: not recorded
        quotes={"venue": "in Room 101", "audience": "friends from outside AUB"},
        not_needed={"needs_materials": "a classroom meeting needs no tables or tents", "venue": "ignored"},
    )
    script = Script(
        step(Tool.UPDATE_EVENT, facts=facts),
        step(Tool.UPDATE_EVENT, facts=EventFacts(title="Made up", quotes={"title": "Made up"})),
    )
    state = planner(memory, directory, script, step_limit=2).start(request("Members meeting in Room 101"), "run-quotes")
    spec = state.spec
    assert spec.venue is not None and spec.venue.name == "Room 101"
    assert spec.audience is None and spec.title is None  # no quote, no fact: it stays a question
    assert spec.needs_materials is False and spec.assumed == {
        "needs_materials": "a classroom meeting needs no tables or tents"
    }
    assert "not recorded without a quote: audience" in state.notes[0]
    assert state.run.steps[1].state is StepState.FAILED and "no exact words" in state.notes[1]
    assert "audience" in {q["key"] for q in planning_questions(spec, None)}
    from clubops.api.views import plan_notes

    notes = plan_notes(spec, [])
    assert "Tables, chairs or other materials: not needed (a classroom meeting needs no tables or tents)" in notes
    assert (
        "Not confirmed: Is it for AUB students only, are outside guests welcome, or is it only the club's cabinet?"
        in notes
    )


def test_a_partial_answer_does_not_leave_the_planner_re_asking_until_the_step_limit(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-609 (seen in a live run): the user answered only part of a grouped question. Each point is asked once
    (F-594), so every re-ask was declined, but the model kept trying and spent the step limit with no plan. After
    three declined repeats (which use no step) the planner stops asking and finishes; what was not said stays a
    plan note."""
    vague = FACTS.model_copy(update={"event_type": None, "expected_attendance": None})
    keys = ["event_type", "expected_attendance"]
    again = step(Tool.ASK_USER, question="What type of event is it, and how many people?", question_keys=keys)
    script = Script(
        step(Tool.UPDATE_EVENT, facts=vague),
        step(Tool.CHECK_RULES),
        step(
            Tool.ASK_USER, question="What type of event is it, and about how many people will come?", question_keys=keys
        ),
        again,
        again.model_copy(update={"question": "Is it a sport event, and how many will come?"}),
        again.model_copy(update={"question": "Which type of event, and what attendance?"}),
        again.model_copy(update={"question": "Type of event and attendance, please?"}),  # no longer asked at all
        step(Tool.CHECK_RULES),  # sent back once to read the answer (F-679)
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),
    )
    p = planner(memory, directory, script)
    state = p.answer(p.start(request(), "run-partial"), "It starts at 7 in the morning")
    assert state.run.status is RunStatus.DONE
    declined = [n for n in state.notes if n.startswith("declined repeat question:")]
    assert len(declined) == 3 and "event_type" in declined[0]
    assert any(s.text == "Not asking again; going on with what is known" for s in state.run.steps)


def test_when_nothing_can_be_asked_and_the_plan_is_current_the_planner_finishes(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-609 (live run): after its last question the model kept re-checking and trying to ask until the step limit,
    so the cabinet got no plan. An ask that is no longer allowed, with a current plan, finishes the run."""
    questions = ["Which venue?", "What time?", "How many people?", "Free or ticket?"]
    script = Script(
        *[step(Tool.ASK_USER, question=q) for q in questions],
        *full_plan()[:4],  # update, search, check rules, plan tasks
        step(Tool.ASK_USER, question="Will there be posters?"),  # a fifth question: not asked, the plan finishes
    )
    agent = planner(memory, directory, script, step_limit=16)
    state = agent.start(request(), "run-max-finish")
    for reply in ["Green Field", "8 am", "30 people", "Free"]:
        state = agent.answer(state, reply)
    assert state.run.status is RunStatus.DONE
    assert state.run.steps[-1].tool == "finish" and state.run.steps[-1].state is StepState.DONE


def test_a_vague_event_without_a_day_does_not_ask_until_the_step_limit(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-610 (live round, batch 3): "something fun, maybe outside, maybe food" gave no day, and the answer did not
    give one either. Asking had stopped (F-609), but each further ask-user was refused without being counted, so
    the model asked 56 times until the 60-step limit and nothing was saved. Three identical refusals now stop it,
    and since the day was asked and not given, the event is saved without a plan (F-626)."""
    ask = step(Tool.ASK_USER, question="What day and time does it start?", question_keys=["start"])
    p = planner(memory, directory, Script(ask, repeat=ask))
    state = p.answer(p.start(request("Something fun, maybe outside, maybe food"), "run-vague"), "Not sure yet")
    assert state.run.status is RunStatus.DONE and state.run.event_id == state.spec.event_id
    assert state.run.steps_used < 10
    assert state.run.steps[-1].text == NO_DAY_SAVED and state.spec.start is None


def test_a_vague_event_whose_day_is_never_given_is_saved_without_a_plan(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-626 (verification 2 Dec, T06/T07/T15): the cabinet was asked for the day and the answer gave none. The run
    retried plan-tasks and re-asked the day for 16 to 37 steps ($0.02-0.04), then failed with nothing saved. Now the
    first plan step without the day ends the run: what was said is kept, no date is invented."""
    script = Script(
        step(Tool.ASK_USER, question="What day and time does it start?", question_keys=["start"]),
        step(Tool.UPDATE_EVENT, facts=EventFacts(title="Something fun outside")),
        step(Tool.PLAN_TASKS),
    )
    p = planner(memory, directory, script)
    state = p.answer(p.start(request("Something fun outside, maybe food"), "run-no-day"), "Not sure yet")
    assert state.run.status is RunStatus.DONE and state.run.event_id == "ev-no-day"
    assert state.run.steps_used == 3  # ask, update, the plan step that ends it: no retries
    assert state.spec.title == "Something fun outside" and state.spec.start is None and state.plan is None
    assert state.run.steps[-1].text == NO_DAY_SAVED
    assert directory.event("ev-no-day") is None  # a directory record needs a day; the cabinet adds it and rebuilds


def test_a_day_never_asked_is_asked_once_before_the_event_is_saved_without_a_plan(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-626: with no day and the day never asked, three refused plan steps ask the day once (F-610); an answer
    without a day then saves the event at the next plan step instead of failing."""
    plan_step = step(Tool.PLAN_TASKS)
    p = planner(memory, directory, Script(plan_step, plan_step, plan_step, plan_step))
    state = p.start(request("Something fun outside"), "run-ask-day")
    assert state.run.status is RunStatus.WAITING_FOR_USER and state.run.steps[-1].text == NO_DAY_QUESTION
    state = p.answer(state, "We don't know yet")
    assert state.run.status is RunStatus.DONE and state.run.steps[-1].text == NO_DAY_SAVED


def test_an_ask_after_asking_stopped_without_a_plan_ends_the_run_with_the_reason(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-610: the day is known but the model keeps asking instead of planning. The third identical refusal fails the
    run with the reason shown, instead of spending the step limit."""
    ask = step(Tool.ASK_USER, question="Will there be posters?")
    p = planner(memory, directory, Script(step(Tool.UPDATE_EVENT, facts=FACTS), repeat=ask), step_limit=60)
    state = p.start(request(), "run-ask-loop")
    for _ in range(4):  # the questions allowed, answered with nothing useful
        if state.run.status is not RunStatus.WAITING_FOR_USER:
            break
        state = p.answer(state, "No idea")
    assert state.run.status is RunStatus.FAILED
    assert state.run.steps_used < 20
    assert state.run.steps[-1].text.startswith("Stopped after 3 identical refusals")


def test_the_planner_is_told_a_question_holds_400_characters() -> None:
    """F-609 (live run): told to cover every open point in one question, the model wrote more than 400 characters
    three times and the run failed. The prompt and the self-check now say the limit and to ask what matters most."""
    from clubops.agent.planner import SYSTEM

    assert "at most 400 characters" in SYSTEM


LONG_QUESTION = "Could you tell us " + "the room, the time, the head count, the trainer's name and the kit list, " * 7


def test_a_question_over_400_characters_is_sent_back_with_the_limit_not_ending_the_run(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-611 (live run L06): a question over 400 characters failed the model-answer check three times and the run
    stopped with nothing saved. Code takes the long question, says its length and the limit, and lets the model
    ask a shorter one."""
    assert len(LONG_QUESTION) > 400
    script = Script(step(Tool.ASK_USER, question=LONG_QUESTION), step(Tool.ASK_USER, question="Which room?"))
    state = planner(memory, directory, script).start(request(), "run-long-q")
    assert state.run.status is RunStatus.WAITING_FOR_USER
    assert state.run.steps[-1].text == "Which room?"
    assert f"{len(LONG_QUESTION.strip())} characters, at most 400" in script.prompts[1]


def test_a_planner_that_keeps_writing_long_questions_still_ends_with_a_plan(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-611: after three questions over the limit, asking stops; with a current plan the next ask finishes the run,
    and what was not asked stays a plan note."""
    long_ask = step(Tool.ASK_USER, question=LONG_QUESTION)
    script = Script(*full_plan()[:4], long_ask, long_ask, long_ask, long_ask)
    state = planner(memory, directory, script, step_limit=16).start(request(), "run-long-q3")
    assert state.run.status is RunStatus.DONE
    assert state.run.steps[-1].tool == "finish" and state.run.steps[-1].state is StepState.DONE


# ------------------------------------------------- clutter, questions and time (F-337 to F-339)


def test_a_plan_asks_at_most_four_questions(memory: KnowHowStore, directory: Directory) -> None:
    questions = [
        "Which venue will it use?",
        "What time does it start?",
        "About how many people do you expect?",
        "Is entry free or by ticket?",
        "Do you need tables, chairs, tents or other materials?",
    ]
    asks = [step(Tool.ASK_USER, question=question) for question in questions]
    agent = planner(memory, directory, Script(*asks, *full_plan()), step_limit=16)
    state = agent.start(request(), "run-q1")
    for question, reply in zip(questions[:4], ["Green Field", "8 am", "30 people", "Free"], strict=True):
        assert state.run.steps[-1].text == question
        state = agent.answer(state, reply)
    assert state.run.status is RunStatus.DONE  # the fifth question was not put to the user
    assert any(s.text == "Not asking more; going on with what is known" for s in state.run.steps)


def test_a_yes_or_no_to_a_catering_question_is_recorded_by_code(memory: KnowHowStore, directory: Directory) -> None:
    ask = step(Tool.ASK_USER, question="Will there be catering (food or drinks)?")
    agent = planner(memory, directory, Script(ask, *full_plan()), step_limit=16)
    state = agent.answer(agent.start(request(), "run-q2"), "No")
    assert state.spec.has_catering is False
    assert state.spec.revision >= 2


def test_a_time_with_the_summer_offset_keeps_its_clock_time_in_beirut(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-338: the prompt example said +03:00, so 8:00 in December showed as 7:00."""
    eight = datetime.fromisoformat("2026-12-19T08:00:00+03:00")
    script = Script(step(Tool.UPDATE_EVENT, facts=EventFacts(start=eight)))
    state = planner(memory, directory, script, step_limit=1).start(request(), "run-q3")
    assert state.spec.start is not None and state.spec.start.hour == 8
    assert state.spec.start.utcoffset().total_seconds() == 2 * 3600  # type: ignore[union-attr]


def test_an_event_given_only_a_start_gets_an_end_and_keeps_its_length_when_moved(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-355: approving failed with "add the times" because the end was never set."""
    first = datetime.fromisoformat("2026-12-19T08:00:00+02:00")
    later = datetime.fromisoformat("2026-12-20T09:00:00+02:00")
    script = Script(
        step(Tool.UPDATE_EVENT, facts=EventFacts(start=first)),
        step(Tool.UPDATE_EVENT, facts=EventFacts(start=later)),
    )
    state = planner(memory, directory, script, step_limit=2).start(request(), "run-q4")
    assert state.spec.start == later and state.spec.end == later + timedelta(hours=2)
    # F-621: the two hours are an assumption, never "stated"; a stated end clears it.
    from clubops.agent.readiness import ASSUMED_END
    from clubops.api.views import _origins, plan_notes

    assert state.spec.assumed == {"end": ASSUMED_END}
    assert _origins(state.spec)["end_time"] == {"origin": "default"}
    assert f"Not confirmed: end time ({ASSUMED_END})" in plan_notes(state.spec, [])
    from clubops.api.app import apply_fields

    assert apply_fields(state.spec, {"title": "Run"}).assumed == {"end": ASSUMED_END}
    assert apply_fields(state.spec, {"end_time": "12:00"}).assumed == {}  # the person gave the end
    stated = Script(step(Tool.UPDATE_EVENT, facts=EventFacts(start=first, end=first + timedelta(hours=3))))
    state = planner(memory, directory, stated, step_limit=1).start(request(), "run-q5")
    assert state.spec.assumed == {} and _origins(state.spec)["end_time"] == {"origin": "stated"}


def test_a_free_text_club_rule_is_not_an_event_approval_but_a_deadline_stays() -> None:
    req = Requirement(requirement_id="adviser-ok", kind=RequirementKind.APPROVAL, name="Adviser approval")
    base = rule("kh-rule-club")
    club = verified(
        base.model_copy(update={"details": RuleDetails(triggers=["semester evaluation"], requirements=[req])})
    )
    deadline = verified(
        base.model_copy(
            update={
                "item_id": "kh-rule-deadline",
                "details": RuleDetails(triggers=["planning events in the fall semester"], requirements=[req]),
            }
        )
    )
    result = check_rules(spec(audience=Audience.AUB_ONLY), [club, deadline])
    by_id = {v.item_id: v for v in result.verdicts}
    assert by_id["kh-rule-club"].verdict is Applicability.NOT_APPLICABLE
    assert "running the club" in by_id["kh-rule-club"].reason
    assert by_id["kh-rule-deadline"].verdict is Applicability.UNCERTAIN
    assert "may concern this event" in by_id["kh-rule-deadline"].reason


def test_every_rule_trigger_field_can_be_recorded_or_is_assumed_none():
    """A rule may only ask about facts the agent can record, or ones assumed 'none' (F-340)."""
    from clubops.agent.planner import EventFacts
    from clubops.agent.rules_check import TRIGGERS

    assumed_none = {"speakers", "collaborating_clubs"}
    fields = set(EventFacts.model_fields)
    for key, (path, _test) in TRIGGERS.items():
        name = path.removeprefix("spec").removeprefix(".")
        assert not name or name in fields | assumed_none, f"trigger '{key}' reads {name}, which the agent cannot record"


def test_empty_speakers_and_partner_clubs_mean_none_not_unknown():
    from clubops.agent.rules_check import TRIGGERS

    empty = spec()
    assert TRIGGERS["speaker"][1](empty) is False
    assert TRIGGERS["partner_club"][1](empty) is False


def test_an_unsure_rule_the_code_cannot_tie_to_the_event_is_a_tip_not_a_check_this_row() -> None:
    """F-346: "both" rules with only free-text triggers cluttered plans; they stay in Tips, event rules stay checked."""
    req = Requirement(requirement_id="adviser-ok", kind=RequirementKind.APPROVAL, name="Adviser approval")
    base = rule("kh-rule-unsure")

    def labelled(item_id: str, applies_to: str | None, triggers: list[str]) -> Any:
        details = RuleDetails(triggers=triggers, requirements=[req], applies_to=applies_to)  # type: ignore[arg-type]
        return verified(base.model_copy(update={"item_id": item_id, "details": details}))

    rules = [
        labelled("kh-both-text", "both", ["any club or society activity"]),
        labelled("kh-both-fact", "both", ["prizes"]),
        labelled("kh-both-true", "both", ["prizes", "any club or society activity"]),
        labelled("kh-event-text", "event", ["election week"]),
        labelled("kh-none-text", None, ["election week"]),
    ]
    by_id = {v.item_id: v.verdict for v in check_rules(spec(), rules).verdicts}
    assert by_id == {
        "kh-both-text": Applicability.NOT_APPLICABLE,  # a tip
        "kh-both-fact": Applicability.UNCERTAIN,  # an event fact is missing: still asked
        "kh-both-true": Applicability.UNCERTAIN,  # prizes unknown, so not hidden by its free-text trigger
        "kh-event-text": Applicability.UNCERTAIN,  # an event rule the code cannot test is never skipped (D-49)
        "kh-none-text": Applicability.NOT_APPLICABLE,  # unlabelled: the old word-match fallback (F-339), unchanged
    }
    by_id = {v.item_id: v.verdict for v in check_rules(spec(has_prizes=True), rules).verdicts}
    assert by_id["kh-both-true"] is Applicability.APPLIES  # a known fact still makes it an approval


def test_a_rule_labelled_by_scope_is_judged_from_the_label_not_from_words() -> None:
    """F-342: club-only rules leave the plan, "both" and unlabelled rules keep their old behaviour."""
    req = Requirement(requirement_id="adviser-ok", kind=RequirementKind.APPROVAL, name="Adviser approval")
    base = rule("kh-rule-scope")

    def labelled(item_id: str, applies_to: str | None) -> Any:
        details = RuleDetails(triggers=["prizes"], requirements=[req], applies_to=applies_to)  # type: ignore[arg-type]
        return verified(base.model_copy(update={"item_id": item_id, "details": details}))

    rules = [labelled("kh-club", "club"), labelled("kh-both", "both"), labelled("kh-none", None)]
    result = check_rules(spec(has_prizes=True), rules)
    by_id = {v.item_id: v.verdict for v in result.verdicts}
    assert by_id == {
        "kh-club": Applicability.NOT_APPLICABLE,
        "kh-both": Applicability.APPLIES,
        "kh-none": Applicability.APPLIES,
    }


def test_the_planner_is_told_not_to_ask_whether_an_event_is_allowed() -> None:
    """F-350: a late date made the planner stop and ask whether OSA had coordinated it. Rules are warnings the
    user reads; the plan does not wait on a permission question."""
    from clubops.agent.planner import PROMPT_VERSION, SYSTEM

    assert "Never ask whether the event is allowed" in SYSTEM
    assert PROMPT_VERSION == "planner-v31"


def test_rules_are_checked_only_after_the_description_s_facts_are_recorded(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-361 / D-185: checking rules before recording the facts made every unknown fact an open rule. The planner
    refuses check-rules until update-event has run (or had nothing to record)."""
    script = Script(step(Tool.CHECK_RULES), *full_plan())
    state = planner(memory, directory, script).start(request(), "run-facts")
    first = state.run.steps[0]
    assert (first.tool, first.state, first.text) == ("check-rules", StepState.FAILED, "Recording the event facts first")
    assert state.run.status is RunStatus.DONE


def test_the_rule_check_reads_the_cabinet_s_answers(memory: KnowHowStore, directory: Directory) -> None:
    """The judge quotes the event's words; answers to the agent's questions are part of them."""
    seen: list[EventSpec] = []

    def rules(spec: EventSpec, items: list[Any], budget: Any = None) -> Any:
        seen.append(spec)
        return check_rules(spec, items)

    script = Script(
        step(Tool.ASK_USER, question="Does the club pay for anything?"),
        *full_plan(),
    )
    p = planner(memory, directory, script, rules=rules)
    state = p.start(request(), "run-ans")
    p.answer(state, "No, each person pays for themselves")
    # kept with its question (F-531, F-548); the judge gets today's date (F-532) apart from the event's own (F-539)
    said = seen[-1].description or ""
    assert [(a.question, a.answer) for a in seen[-1].answers] == [
        ("Does the club pay for anything?", "No, each person pays for themselves")
    ]
    assert said.startswith("(Planned on 2026-10-01, today; the event is on 2026-10-25.)")


def test_a_long_question_is_shown_and_kept_whole(memory: KnowHowStore, directory: Directory) -> None:
    """F-537: a grouped question was cut at 200 characters (it ended "...has passed, h"), on screen and in the
    answer kept with it. A question is kept whole; other steps stay one short line."""
    question = "Will the materials use the club's logo? Does the run use public roads? " * 4 + "Who leads it?"
    assert 200 < len(question) <= 400
    script = Script(step(Tool.ASK_USER, question=question), *full_plan())
    p = planner(memory, directory, script)
    waiting = p.start(request(), "run-long")
    assert waiting.run.steps[-1].text == question
    done = p.answer(waiting, "Only our logo; sidewalks; the captain")
    assert done.spec.answers[-1].question == question


def test_an_answer_is_kept_in_the_event_and_the_rules_are_read_again(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-531: a bare "no" was stored without its question and the rules were not read again, so the answered
    "budget over $1,000?" stayed an open question at approval. Now the answer joins the event with its question,
    the revision moves on, and finish is refused until the rules and plan are redone."""
    script = Script(
        *full_plan()[:4],
        step(Tool.ASK_USER, question="Is the total event budget over $1,000?"),
        step(Tool.FINISH),  # refused: the answer made a new revision
        step(Tool.CHECK_RULES),  # sent back once to read the answer (F-679)
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),
    )
    p = planner(memory, directory, script, step_limit=17)
    state = p.answer(p.start(request(), "run-f530"), "no")
    assert state.run.status is RunStatus.DONE
    assert [(a.question, a.answer) for a in state.spec.answers] == [("Is the total event budget over $1,000?", "no")]
    assert state.rules is not None and state.rules.spec_revision == state.spec.revision
    assert any(s.tool == "finish" and s.state is StepState.FAILED for s in state.run.steps)


def test_a_start_time_left_at_midnight_is_asked_before_finishing(memory: KnowHowStore, directory: Directory) -> None:
    """F-530: only the day was known, so 00:00 went to the proposal and Approve was not blocked."""
    day_only = FACTS.model_copy(update={"start": datetime(2026, 10, 25, 0, 0, tzinfo=BEIRUT), "end": None})
    script = Script(
        step(Tool.UPDATE_EVENT, facts=day_only),
        *full_plan()[2:4],
        step(Tool.FINISH),
        step(Tool.ASK_USER, question="What time does it start?"),
    )
    state = planner(memory, directory, script).start(request(), "run-time")
    assert state.run.status is RunStatus.WAITING_FOR_USER
    assert any("What time does it start?" in n for n in state.notes if n.startswith("refused finish"))


def test_the_planner_is_told_how_to_record_who_pays() -> None:
    """F-361: nothing told the model how to record "each person pays for themselves", so funding stayed unknown."""
    from clubops.agent.planner import SYSTEM

    assert "participants_pay when each person pays for themselves" in SYSTEM
    assert "participants_pay" in (EventFacts.model_fields["funding"].description or "")


def test_an_approved_club_habit_becomes_tasks_on_the_events_it_fits(memory: KnowHowStore, directory: Directory) -> None:
    """Live retest item 13 (F-542, D-280): plans had only AUB-rule tasks. The model names the club habits the
    event follows; code checks each id is an approved habit of this club and adds its steps as tasks."""
    habit = verified(
        item(
            "kh-speakers-each-run",
            title="Speakers for every run",
            statement="For each run, remind participants to bring speakers so each pace group has music.",
            details={
                "kind": "procedure",
                "goal": "Music in every pace group",
                "steps": [{"order": 1, "action": "Remind participants to bring speakers for their pace group"}],
                "applies_when": ["each run"],
            },
        )
    )
    unapproved = item("kh-unapproved-habit")  # still in Review: never offered
    memory.backend.append(habit)
    memory.backend.append(unapproved)
    steps = full_plan()
    plan_at = next(i for i, s in enumerate(steps) if s.tool is Tool.PLAN_TASKS)
    steps[plan_at:plan_at] = [step(Tool.PLAN_TASKS, habits=["kh-unapproved-habit"])]  # refused, then retried
    steps[plan_at + 1] = step(Tool.PLAN_TASKS, habits=["kh-speakers-each-run"], keep_steps=["kh-speakers-each-run#1"])
    script = Script(*steps)
    state = planner(memory, directory, script).start(request(), "run-h1")

    assert state.run.status is RunStatus.DONE and state.plan is not None
    assert "kh-speakers-each-run" in script.prompts[0] and "kh-unapproved-habit" not in script.prompts[0]
    assert any(s.tool == "plan-tasks" and s.state is StepState.FAILED for s in state.run.steps)
    task = next(t for t in state.plan.tasks if t.from_item == "kh-speakers-each-run")
    assert task.title.startswith("Remind participants to bring speakers")
    assert task.due == date(2026, 10, 24)  # no lead time given: the day before


def test_a_habit_step_the_facts_rule_out_is_left_out(memory: KnowHowStore, directory: Directory) -> None:
    """F-642: a club habit's steps all became tasks, so a fun run with no sponsors still got "get sponsor
    signatures". The model sees each step and leaves out the ones the facts rule out; code checks only that the id
    is a step of a chosen habit and has a reason."""
    habit = verified(
        item(
            "kh-fun-run-habit",
            title="Fun run checklist",
            statement="For each fun run, book the route and get sponsor signatures.",
            details={
                "kind": "procedure",
                "goal": "A smooth fun run",
                "steps": [
                    {"order": 1, "action": "Walk the route with the cabinet"},
                    {"order": 2, "action": "Talk to sponsors and get their signatures"},
                ],
                "applies_when": ["each fun run"],
            },
        )
    )
    memory.backend.append(habit)
    steps = full_plan()
    plan_at = next(i for i, s in enumerate(steps) if s.tool is Tool.PLAN_TASKS)
    fun, keep1 = ["kh-fun-run-habit"], ["kh-fun-run-habit#1"]
    steps[plan_at:plan_at] = [  # a made-up step id and a step with no reason are refused, then retried
        step(Tool.PLAN_TASKS, habits=fun, keep_steps=keep1, skip_steps={"kh-fun-run-habit#9": "no sponsors"}),
        step(Tool.PLAN_TASKS, habits=fun, keep_steps=keep1, skip_steps={"kh-fun-run-habit#2": " "}),
    ]
    steps[plan_at + 2] = step(
        Tool.PLAN_TASKS, habits=fun, keep_steps=keep1, skip_steps={"kh-fun-run-habit#2": "the event has no sponsors"}
    )
    script = Script(*steps)
    state = planner(memory, directory, script).start(request(), "run-h2")

    assert state.run.status is RunStatus.DONE and state.plan is not None
    assert "kh-fun-run-habit#2: Talk to sponsors and get their signatures" in script.prompts[0]
    assert sum(s.tool == "plan-tasks" and s.state is StepState.FAILED for s in state.run.steps) == 2
    # F-673: the steps panel shows a plain line, never the model-facing text with habit ids (live, 3 Dec: "Not a step
    # of a chosen habit ... kh-announce-a-club-run-...#1" was listed as a step).
    failed = [s.text for s in state.run.steps if s.tool == "plan-tasks" and s.state is StepState.FAILED]
    assert failed and all("#" not in t and "kh-" not in t for t in failed)
    # F-673: the two faults are told apart, so the retry knows what to fix.
    assert any("Not a step of a chosen habit: kh-fun-run-habit#9" in p for p in script.prompts)
    assert any("named correctly but have no reason: kh-fun-run-habit#2" in p for p in script.prompts)
    titles = [t.title for t in state.plan.tasks if t.from_item == "kh-fun-run-habit"]
    assert titles == ["Walk the route with the cabinet"]
    assert any("left out: Talk to sponsors" in n and "no sponsors" in n for n in state.notes)


def test_a_habit_step_that_feeds_the_proposal_is_due_before_it(memory: KnowHowStore, directory: Directory) -> None:
    """F-644: a habit step with no lead time is due the day before the event, so "get sponsor signatures", which the
    OSA proposal needs, came after the proposal deadline. The model names the kept steps that feed the proposal;
    code checks the ids and moves each to the working day before the proposal. With a proposal to file it must
    say, even [], so a step is not forgotten silently."""
    from clubops.agent.planner import SYSTEM
    from clubops.capabilities.plan import before_proposal
    from clubops.holidays import working_days_before

    form = Requirement(
        requirement_id="osa-proposal",
        kind=RequirementKind.FORM,
        name="OSA event proposal",
        lead_time_days=10,
        working_days=True,
    )
    memory.backend.append(verified(rule("kh-rule-proposal", form)))
    habit = verified(
        item(
            "kh-fun-run-habit",
            title="Fun run checklist",
            statement="For each fun run, walk the route and get sponsor signatures.",
            details={
                "kind": "procedure",
                "goal": "A smooth fun run",
                "steps": [
                    {"order": 1, "action": "Walk the route with the cabinet"},
                    {"order": 2, "action": "Talk to sponsors and get their signatures"},
                    {"order": 3, "action": "Buy the prizes"},
                ],
                "applies_when": ["each fun run"],
            },
        )
    )
    memory.backend.append(habit)
    steps = full_plan()
    plan_at = next(i for i, s in enumerate(steps) if s.tool is Tool.PLAN_TASKS)
    chose = {
        "habits": ["kh-fun-run-habit"],
        "keep_steps": ["kh-fun-run-habit#1", "kh-fun-run-habit#2"],
        "skip_steps": {"kh-fun-run-habit#3": "no prizes"},
    }
    steps[plan_at:plan_at] = [
        step(Tool.PLAN_TASKS, **chose),  # silent on the proposal: refused
        step(Tool.PLAN_TASKS, **chose, proposal_steps=["kh-fun-run-habit#3"]),  # a left-out step: refused
    ]
    steps[plan_at + 2] = step(Tool.PLAN_TASKS, **chose, proposal_steps=["kh-fun-run-habit#2"])
    script = Script(*steps)
    state = planner(memory, directory, script).start(request(), "run-h3")

    assert state.run.status is RunStatus.DONE and state.plan is not None
    assert 'In "proposal_steps"' in SYSTEM
    assert sum(s.tool == "plan-tasks" and s.state is StepState.FAILED for s in state.run.steps) == 2
    due = {t.task_id: t.due for t in state.plan.tasks}
    assert due["osa-proposal"] == working_days_before(START.date(), 10)
    assert due["fun-run-habit-2"] == working_days_before(due["osa-proposal"], 1)
    assert due["fun-run-habit-1"] == START.date() - timedelta(days=1)  # not for the proposal: unchanged
    assert any("for the proposal: Talk to sponsors" in n for n in state.notes)
    # No proposal to file (its window closed): nothing moves.
    later = state.plan.model_copy(update={"tasks": [t for t in state.plan.tasks if t.task_id != "osa-proposal"]})
    assert before_proposal(later, frozenset({"fun-run-habit-1"}), TODAY) == (later, [])


def test_the_cabinets_no_on_sponsors_wins_over_a_reading_of_the_words() -> None:
    """F-642: "no sponsors" from Edit details settles the sponsor rules even with funding unknown, and a rebuild
    that reads a sponsor in the old words cannot put it back."""
    from clubops.agent.rules_check import TRIGGERS

    test = TRIGGERS["external_sponsor"][1]
    base = EventSpec(event_id="ev-xmas", club_id=CLUB, revision=1)
    assert test(base) is None
    assert test(base.model_copy(update={"has_sponsors": False})) is False
    assert test(base.model_copy(update={"has_sponsors": True})) is True
    with pytest.raises(ValueError, match="no sponsors"):
        EventSpec.model_validate({**base.model_dump(), "has_sponsors": False, "funding": ["external_sponsor"]})


def test_a_rebuild_cannot_put_back_a_sponsor_the_cabinet_said_no_to(memory: KnowHowStore, directory: Directory) -> None:
    """F-642: the old words name a sponsor; after "no sponsors" in Edit details the rebuild's funding drops it."""
    spec = EventSpec(event_id="ev-xmas", club_id=CLUB, revision=2, has_sponsors=False)
    facts = FACTS.model_copy(
        update={
            "funding": [Funding.EXTERNAL_SPONSOR, Funding.CLUB_ACCOUNT],
            "estimated_budget": Money(amount=Decimal("100"), currency="USD"),  # the club's spending is known
        }
    )
    script = Script(step(Tool.UPDATE_EVENT, facts=facts), *full_plan()[1:])
    state = planner(memory, directory, script).start(request("Fun run, Cedar Coffee sponsors water"), "run-s1", spec)
    assert state.spec.funding == [Funding.CLUB_ACCOUNT] and state.spec.has_sponsors is False


def test_a_plan_without_habits_still_has_the_standard_steps_and_no_late_step_breaks_it() -> None:
    from clubops.capabilities.plan import event_steps

    spec = EventSpec(event_id="ev-soon", club_id=CLUB, revision=1, start=START, end=START.replace(hour=9))
    late = event_steps(spec, [], START.date())  # planned on the event day itself
    assert {t.task_id for t in late} == {"announcement", "day-before-reminder", "impact-report"}
    assert all(t.due >= START.date() for t in late)  # due today at the latest, never overdue by design


def test_prizes_are_not_asked_and_related_club_facts_go_with_the_rules() -> None:
    """F-549: "prizes?" was listed as unknown for every event, so a plain meeting was asked about prizes.
    F-550: a taught fact is picked for the rule it speaks to, an unrelated one is not."""
    from clubops.agent.planner import related_facts

    spec = EventSpec(event_id="ev-meeting", club_id=CLUB, revision=1)
    from clubops.contracts.agent import AgentRun

    run = AgentRun(
        run_id="run-meeting",
        club_id=CLUB,
        status=RunStatus.RUNNING,
        steps=[],
        steps_used=0,
        step_limit=8,
        cost_usd=Decimal("0"),
        cost_limit_usd=Decimal("0.05"),
    )
    state = RunState(
        run=run,
        description=Untrusted(content="", source=SourceRef(kind=SourceKind.USER_INPUT, source_id="x", observed_at=NOW)),
        today=date(2026, 10, 1),
        spec=spec,
    )
    assert "has_prizes" not in build_prompt(state)
    election = rule("kh-no-election-week").model_copy(
        update={"title": "No events during election week", "statement": "No events then."}
    )
    fact = item("kh-election-week", title="Election week 2026-2027", statement="Elections are in October.")
    other = item("kh-book-green-field")
    assert related_facts([election], [election, fact, other]) == [fact]


def test_follow_up_uses_the_prior_answer_to_ask_only_for_the_new_detail(
    memory: KnowHowStore, directory: Directory
) -> None:
    question = "Is entry free or by ticket?"
    script = Script(
        step(Tool.ASK_USER, question=question, question_keys=["admission"]),
        step(Tool.ASK_USER, question=question, question_keys=["admission"]),
        step(
            Tool.ASK_USER,
            question="Is it ticketed and how much does it cost?",
            question_keys=["admission", "ticket_price"],
        ),
        step(Tool.ASK_USER, question="How much is a ticket?", question_keys=["ticket_price"]),
    )
    p = planner(memory, directory, script)
    state = p.answer(p.start(request(), "run-adaptive"), "By ticket")
    assert state.spec.admission is Admission.TICKET and state.spec.ticket_price is None
    assert [s.state for s in state.run.steps[-3:-1]] == [StepState.FAILED, StepState.FAILED]
    assert state.run.steps[-1].text == "How much is a ticket?"
    assert f"Q: {question}\nA: By ticket" in script.prompts[-1]


# ------------------------------------------------------------ refusal loop (F-597)


def test_a_refused_edit_names_the_field_and_three_identical_refusals_ask_the_cabinet(
    memory: KnowHowStore, directory: Directory
) -> None:
    # Live S03 (merch sale): "1 validation error for EventSpec" named nothing, so the model retried 53 times.
    # a ticket price with free entry is now dropped by code (F-656), so an end before the start stands in for a
    # facts-that-don't-fit refusal
    backwards = EventFacts(start=START, end=START - timedelta(hours=2))
    script = Script(*[step(Tool.UPDATE_EVENT, facts=backwards)] * 3)
    state = planner(memory, directory, script, step_limit=60).start(request("Merch sale, free entry, $5 a shirt"), "r1")

    assert "end must be after start" in script.prompts[1]
    assert "refused 2 times: do not repeat it" in script.prompts[2]
    assert state.run.status is RunStatus.WAITING_FOR_USER and state.run.steps_used == 3
    assert "end must be after start" in state.run.steps[-1].text
    # the cabinet's answer clears the count, so the run goes on normally
    script.steps = full_plan()
    done = planner(memory, directory, script, step_limit=60).answer(state, "Entry is free; shirts cost $5")
    assert done.run.status is RunStatus.DONE and done.refusals == {}


def test_three_identical_refusals_of_another_step_stop_the_run(memory: KnowHowStore, directory: Directory) -> None:
    # the day is recorded: with no day, the day would be asked instead (F-610, F-626)
    script = Script(step(Tool.UPDATE_EVENT, facts=FACTS), *[step(Tool.FINISH)] * 3)
    state = planner(memory, directory, script, step_limit=60).start(request(), "r2")
    assert state.run.status is RunStatus.FAILED and state.run.steps_used == 4
    assert "Stopped after 3 identical refusals: Can't finish yet" in state.run.steps[-1].text


def test_a_validation_error_is_explained_by_field_without_echoing_the_value() -> None:
    with pytest.raises(ValidationError) as err:
        EventFacts(title="x" * 151, start="SECRET-not-a-date")  # type: ignore[arg-type]
    why = explain(err.value)
    assert "title:" in why and "start:" in why and "SECRET" not in why
    assert explain(ValueError("first line\nsecond")) == "first line"


def _judge_saying(verdict: Applicability, quote: str | None = None) -> Any:
    """A stand-in judge: the code check, with the guest rule's verdict set to what the model 'says'."""

    def rules(spec: EventSpec, items: list[Any], budget: Any = None) -> Any:
        base = check_rules(spec, items)
        by_id = {i.item_id: i for i in items if isinstance(i.details, RuleDetails)}
        said = {"verdict": verdict, "reason": "synthetic", "facts_used": ["spec.description"], "quote": quote}
        if verdict is Applicability.UNCERTAIN:
            said |= {"question": "Will there be guests from outside AUB?", "facts_used": [], "quote": None}
        verdicts = [v.model_copy(update=said) if v.item_id == "kh-rule-guests" else v for v in base.verdicts]
        return base.model_copy(update={"verdicts": verdicts, "requirements": derive_requirements(verdicts, by_id)})

    return rules


def _moved(memory: KnowHowStore, directory: Directory, first: Any, again: Any) -> RunState:
    """Plan an event, move only its date by four days, and plan it again (the Rebuild button)."""
    done = planner(memory, directory, Script(*full_plan()), rules=first).start(request("AUB students only"), "run-m1")
    spec = done.spec.model_copy(
        update={"start": done.spec.start + timedelta(days=4), "end": done.spec.end + timedelta(days=4), "revision": 9}
    )
    script = Script(*full_plan()[2:], repeat=step(Tool.FINISH, say="Plan ready"))
    return planner(memory, directory, script, rules=again).start(
        request("AUB students only"), "run-m2", spec, earlier=earlier_reading(done)
    )


def test_a_date_only_edit_keeps_the_earlier_rule_verdicts(memory: KnowHowStore, directory: Directory) -> None:
    """F-598: moving a workshop from 19 to 23 Dec re-read every rule, and the model now left the guest rule open,
    so "Speaker names, nationality, subject and CV" appeared on an AUB-only event. A verdict now changes only on
    new evidence: the words it rested on are gone, or the new verdict quotes words that were not there before."""
    state = _moved(
        memory, directory, _judge_saying(Applicability.NOT_APPLICABLE), _judge_saying(Applicability.UNCERTAIN)
    )
    assert state.run.status is RunStatus.DONE and state.rules is not None
    [guest] = [v for v in state.rules.verdicts if v.item_id == "kh-rule-guests"]
    assert guest.verdict is Applicability.NOT_APPLICABLE
    assert state.rules.requirements == [] and state.rules.spec_revision == state.spec.revision


def test_a_new_verdict_resting_on_the_new_date_is_taken(memory: KnowHowStore, directory: Directory) -> None:
    """The date can matter (a rule about exam weeks): a verdict that quotes the new date replaces the old one."""
    new_date = "the event is on 2026-10-29"
    state = _moved(
        memory,
        directory,
        _judge_saying(Applicability.NOT_APPLICABLE),
        _judge_saying(Applicability.APPLIES, quote=new_date),
    )
    assert state.rules is not None
    [guest] = [v for v in state.rules.verdicts if v.item_id == "kh-rule-guests"]
    assert guest.verdict is Applicability.APPLIES and guest.quote == new_date


def test_an_earlier_verdict_whose_words_are_gone_is_read_again(memory: KnowHowStore, directory: Directory) -> None:
    """The edit removed what the old verdict quoted: its basis is gone, so the new reading stands."""
    state = _moved(
        memory,
        directory,
        _judge_saying(Applicability.NOT_APPLICABLE, quote="the event is on 2026-10-25"),
        _judge_saying(Applicability.UNCERTAIN),
    )
    assert state.rules is not None
    [guest] = [v for v in state.rules.verdicts if v.item_id == "kh-rule-guests"]
    assert guest.verdict is Applicability.UNCERTAIN


def test_a_type_of_its_own_is_recorded_with_the_one_quote_for_the_type(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-618 (live T12, "Online Q&A with a coach"): a type outside the form's list is event_type "other" plus its
    name in event_type_other, one fact with one quote. The name needed a quote of its own, so it was dropped, the
    pair no longer fit together and the whole update was refused: the type stayed "Not confirmed"."""
    facts = EventFacts(
        event_type=EventType.OTHER,
        event_type_other="Q&A with a coach",
        title="Coach Q&A",
        quotes={"event_type": "Online Q&A with a coach", "title": "Q&A with a coach"},
    )
    script = Script(step(Tool.UPDATE_EVENT, facts=facts))
    state = planner(memory, directory, script, step_limit=1).start(
        request("Online Q&A with a coach on 19 December at 8pm on Zoom"), "run-other-type"
    )
    assert (state.spec.event_type, state.spec.event_type_other) == (EventType.OTHER, "Q&A with a coach")
    assert "event_type" not in {q["key"] for q in planning_questions(state.spec, None)}


def test_a_speaker_the_user_describes_is_recorded_for_the_proposal(memory: KnowHowStore, directory: Directory) -> None:
    """F-623 (live L02): "A dietitian from outside AUB speaks" had nowhere to go, so the plan said "Assumed: no
    speakers" and Q21 stayed empty. The planner records the speaker it is told about, parts not given left empty."""
    who = Speaker(first_name="", last_name="", nationality="", topic="sports nutrition")
    facts = EventFacts(speakers=[who], quotes={"speakers": "A dietitian from outside AUB speaks"})
    script = Script(step(Tool.UPDATE_EVENT, facts=facts))
    state = planner(memory, directory, script, step_limit=1).start(
        request("Guest lecture on sports nutrition on 19 December at 5pm. A dietitian from outside AUB speaks."),
        "run-speaker",
    )
    assert state.spec.speakers == [who]


def test_a_speaker_the_rules_quote_but_the_facts_lack_is_recorded_before_finishing(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-635 (live L06, L08): the judge applied the speaker rule quoting "A trainer from the Red Cross comes", but the
    planner never recorded a speaker, so the CV task came and Q21 stayed hidden. Code sees the two readings disagree;
    the check-rules note and one refused finish name it, the model records the speaker; a second finish passes."""
    cv = Requirement(requirement_id="speaker-details", kind=RequirementKind.DOCUMENT, name="Speaker CV")
    speakers = rule("kh-rule-speakers", cv).model_copy(
        update={"details": RuleDetails(triggers=["speaker"], requirements=[cv])}
    )
    memory.backend.append(verified(speakers))
    words = "Fun run on Green Field on 25 Oct, open to friends from outside AUB. A trainer from the Red Cross comes."

    def judge(spec: EventSpec, items: list[Any], budget: Any = None) -> Any:
        base = check_rules(spec, items)
        by_id = {i.item_id: i for i in items if isinstance(i.details, RuleDetails)}
        said = {"verdict": Applicability.APPLIES, "reason": "synthetic", "quote": "A trainer from the Red Cross comes"}
        said["facts_used"] = ["spec.description", "spec.speakers"]
        verdicts = [v.model_copy(update=said) if v.item_id == "kh-rule-speakers" else v for v in base.verdicts]
        return base.model_copy(update={"verdicts": verdicts, "requirements": derive_requirements(verdicts, by_id)})

    who = Speaker(first_name="", last_name="", nationality="", topic="first aid")
    named = EventFacts(speakers=[who], quotes={"speakers": "A trainer from the Red Cross comes"})
    again = [step(Tool.CHECK_RULES), step(Tool.PLAN_TASKS), step(Tool.FINISH)]
    script = Script(*full_plan(), step(Tool.UPDATE_EVENT, facts=named), *again)
    state = planner(memory, directory, script, rules=judge, step_limit=12).start(request(words), "run-f635")
    assert state.run.status is RunStatus.DONE and state.spec.speakers == [who]
    assert any("The rules and the recorded facts disagree:" in n and "no speakers" in n for n in state.notes)
    assert sum(n.startswith("refused finish: The rules and the recorded facts disagree:") for n in state.notes) == 1

    # a model that has nothing to record is reminded once, never looped
    skip = Script(*full_plan(), step(Tool.FINISH, say="No speaker to record"))
    state = planner(memory, directory, skip, rules=judge).start(request(words), "run-f635b")
    assert state.run.status is RunStatus.DONE and state.spec.speakers == []
    _shown_as_check(state, "Checked the facts against the rules: one point to look at again")  # F-430


def test_what_happens_is_recorded_with_a_quote_and_without_dates(memory: KnowHowStore, directory: Directory) -> None:
    """F-624: what happens at the event lived only in the typed words, so Q18 left it out. The planner writes it in the
    same update with a quote like any fact; code refuses only a digit, month or weekday (D-323)."""
    words = "Sunrise run on 19 December at 6am at the Green Field. We warm up, run together and share breakfast."
    venue = Venue(kind=VenueKind.GREEN_FIELD, name="Green Field")
    dated = EventFacts(venue=venue, activities="A run at 6am.", quotes={"venue": "Green Field", "activities": "6am"})
    summary = "A warm-up, a run together and a shared breakfast."
    invented = EventFacts(activities=summary, quotes={"activities": "we jog by the sea"})  # not the user's words
    good = EventFacts(activities=summary, quotes={"activities": "We warm up, run together and share breakfast"})
    script = Script(*(step(Tool.UPDATE_EVENT, facts=f) for f in (dated, invented, good)))
    state = planner(memory, directory, script, step_limit=3).start(request(words), "run-activities")
    assert any("activities not recorded: it names '6'" in n for n in state.notes)
    assert any("no exact words" in n and "activities" in n for n in state.notes)
    assert state.spec.activities == summary
    with pytest.raises(ValidationError, match="activities must not name"):
        EventSpec.model_validate({**state.spec.model_dump(), "activities": "Run on Friday."})


def test_an_edit_clears_what_happens_until_the_re_plan_rewrites_it(memory: KnowHowStore, directory: Directory) -> None:
    """F-624 (5c): a summary written before an edit may name the old place; the edit clears it and the re-plan writes
    it again from the current facts."""
    from clubops.api.app import apply_fields

    spec = EventSpec(event_id="ev-5c", club_id=CLUB, revision=1, activities="Members run laps on the oval.")
    edited = apply_fields(spec, {"venue": "Synthetic hall"})
    assert edited.activities is None and edited.revision == 2
    redo = EventFacts(activities="Members run laps together.", quotes={"activities": "run laps together"})
    words = "Members run laps together, then stretch."
    state = planner(memory, directory, Script(step(Tool.UPDATE_EVENT, facts=redo)), step_limit=1).start(
        request(words), "run-5c", spec=edited
    )
    assert state.spec.activities == "Members run laps together."


@pytest.mark.parametrize(
    ("text", "word"),
    [
        ("Runs at 7.", "7"),
        ("A talk in May.", "May"),
        ("A run every friday.", "friday"),
        ("Since December.", "December"),
    ],
)
def test_what_happens_never_names_a_digit_month_or_weekday(text: str, word: str) -> None:
    """D-323: code checks only what it can check exactly; a place or a count is the model's reading."""
    assert pinned_detail(text) == word


def test_plain_words_about_what_happens_pass() -> None:
    plain = "Members may warm up near Jafet on the green field. Two laps, then breakfast; no one is timed."
    assert pinned_detail(plain) is None


def test_a_start_given_in_two_sentences_is_recorded_from_its_quoted_pieces(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-625 (live T06, T07, T15): the day and the time came in different sentences, so no single run of the user's
    words held both and "start" was refused 3 times; the run failed with nothing saved. A quote may join exact
    pieces with "..."; each piece must still be in the user's words, so an invented time is still refused."""
    words = "Something fun for members. It is on 30 December 2026. Title: Fun night. It starts at 6pm."
    when = datetime(2026, 12, 30, 18, tzinfo=BEIRUT)
    made_up = EventFacts(start=when, quotes={"start": "It is on 30 December 2026 ... It starts at 9pm"})
    joined = EventFacts(start=when, quotes={"start": "It is on 30 December 2026 ... It starts at 6pm"})
    script = Script(step(Tool.UPDATE_EVENT, facts=made_up), step(Tool.UPDATE_EVENT, facts=joined))
    state = planner(memory, directory, script, step_limit=2).start(request(words), "run-split-start")
    assert "no exact words from the event in quotes for start" in script.prompts[1]
    assert state.spec.start == when
    # Whole sentences one after the other are pieces too; a piece too short to check is not accepted.
    assert quote_found("It is on 30 December 2026. It starts at 6pm.", state.spec, words)
    assert not quote_found("It is on 30 December 2026 ... 9", state.spec, words)
    assert 'joined with " ... "' in SYSTEM


def test_a_short_answer_is_recorded_when_its_quote_is_a_whole_word(memory: KnowHowStore, directory: Directory) -> None:
    """F-650 (live, a trail run): the cabinet answered a grouped question with "50" for how many people; the model
    quoted "50", a quote under 3 letters was always refused, and the run stopped after 3 tries. A short quote is
    accepted only as a whole word of the event's words or answers, so "5" inside "50" or "15" is still refused."""
    script = Script(
        step(Tool.ASK_USER, question="How many people, and is entry free?"),
        step(
            Tool.UPDATE_EVENT,
            facts=EventFacts(
                expected_attendance=AttendanceRange(low=50, high=50), quotes={"expected_attendance": "50"}
            ),
        ),
    )
    agent = planner(memory, directory, script, step_limit=2)
    state = agent.answer(agent.start(request(), "run-short-quote"), "50, free")
    assert state.spec.expected_attendance == AttendanceRange(low=50, high=50)
    assert quote_found("50", state.spec) and quote_found("free", state.spec)
    assert not quote_found("5", state.spec) and not quote_found("0", state.spec)


def test_catering_materials_and_sdgs_are_recorded_with_quotes(memory: KnowHowStore, directory: Directory) -> None:
    """F-629 (live S01, S03): the people count, the caterer and "a table" had no field to go to, and no SDG was ever
    chosen. The planner records each with its quote; a later answer adds to the counts given; an SDG without the
    event's words is not recorded, and one that is not the form's choice is not a valid answer."""
    words = (
        "Heart health fun run on 19 December at 6am. We set up one table. Bread from Synthetic Bakery for 40 runners"
    )
    first = EventFacts(
        catering_items=["bread"],
        catering=Catering(suppliers=["Synthetic Bakery"], people=40),
        materials=Materials(tables=1),
        sdgs=["SDG 3: Good Health and Well-Being", "SDG 13: Climate Action"],
        quotes={
            "catering_items": "Bread",
            "catering": "Bread from Synthetic Bakery for 40 runners",
            "materials": "one table",
            "sdgs": "Heart health fun run",
        },
    )
    more = EventFacts(materials=Materials(chairs=10), quotes={"materials": "10 chairs"})
    unquoted = EventFacts(sdgs=["SDG 4: Quality Education"], quotes={"sdgs": "a lecture on climate"})
    script = Script(*(step(Tool.UPDATE_EVENT, facts=f) for f in (first, unquoted, more)))
    state = planner(memory, directory, script, step_limit=3).start(request(words + ". We need 10 chairs."), "run-f629")
    assert state.spec.catering == Catering(suppliers=["Synthetic Bakery"], people=40)
    assert state.spec.materials == Materials(tables=1, chairs=10)
    assert state.spec.sdgs == [3, 13]
    assert any("no exact words" in n and "sdgs" in n for n in state.notes)
    with pytest.raises(ValidationError):
        EventFacts.model_validate({"sdgs": ["Good health"]})


def test_a_plan_does_not_finish_without_the_title_approve_needs_when_the_answer_gave_it(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-633: live runs (C03, T06, T07) asked for the title, got "Title: ..." in the answer, never recorded it and
    finished, so Approve refused. The finish is refused once, naming the title; the model records it and finishes."""
    untitled = FACTS.model_copy(update={"title": None})
    titled = EventFacts(title="Night talk for members", quotes={"title": "Title: Night talk for members."})
    script = Script(
        step(Tool.ASK_USER, question="What is the event's title?", question_keys=["title"]),
        step(Tool.UPDATE_EVENT, facts=untitled),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),  # refused: the answer gave a title that was never recorded
        step(Tool.UPDATE_EVENT, facts=titled),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),
    )
    p = planner(memory, directory, script, step_limit=12)
    state = p.answer(p.start(request(), "run-title"), "Title: Night talk for members.")
    assert state.run.status is RunStatus.DONE and state.spec.title == "Night talk for members"
    assert any(n.startswith("refused finish: Approve needs the event's title.") for n in state.notes)
    _shown_as_check(state, "Checked the title Approve needs: none recorded yet")


def test_a_plan_with_no_title_anywhere_still_finishes_after_one_reminder(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-633: the reminder comes once, so a model that has no title to record can't loop; the event page asks."""
    untitled = FACTS.model_copy(update={"title": None})
    script = Script(
        step(Tool.ASK_USER, question="What is the event's title?", question_keys=["title"]),
        step(Tool.UPDATE_EVENT, facts=untitled),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),
        step(Tool.FINISH, say="No title was given; the cabinet adds it"),
    )
    p = planner(memory, directory, script)
    state = p.answer(p.start(request(), "run-no-title"), "We have not picked one yet.")
    assert state.run.status is RunStatus.DONE and state.spec.title is None
    assert sum(n.startswith("refused finish: Approve needs") for n in state.notes) == 1


def _shown_as_check(state: RunState, text: str) -> None:
    """F-430: a deliberate self-check is one completed step in the panel; nothing in the run reads as failed."""
    assert [s.state for s in state.run.steps if s.text == text] == [StepState.DONE]
    assert not any(s.state is StepState.FAILED for s in state.run.steps)


def _files_a_proposal(memory: KnowHowStore) -> None:
    """A verified rule that puts the OSA proposal (task "osa-proposal") in the plan."""
    form = Requirement(
        requirement_id="osa-proposal", kind=RequirementKind.FORM, name="OSA event proposal", lead_time_days=10
    )
    memory.backend.append(verified(rule("kh-rule-proposal", form)))


def test_a_plan_is_asked_once_to_choose_the_sdgs_before_it_finishes(memory: KnowHowStore, directory: Directory) -> None:
    """F-637 (live 3 Dec, 0 of 17 events): SDGs are the model's judgement, not a fact the words state, so the
    fact-recording step never chose them. The finish is refused once, naming them; the model chooses and finishes."""
    _files_a_proposal(memory)
    plain = FACTS.model_copy(update={"sdgs": None})
    chosen = EventFacts(sdgs=["SDG 3: Good Health and Well-Being"], quotes={"sdgs": "Fun run"})
    script = Script(
        step(Tool.UPDATE_EVENT, facts=plain),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),  # refused: no SDG chosen
        step(Tool.UPDATE_EVENT, facts=chosen),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),
    )
    state = planner(memory, directory, script, step_limit=12).start(request(), "run-sdgs")
    assert state.run.status is RunStatus.DONE and state.spec.sdgs == [3]
    assert sum(n.startswith("refused finish: No SDG chosen") for n in state.notes) == 1
    _shown_as_check(state, "Checked the OSA proposal: no SDG chosen yet")


def test_a_plan_where_no_sdg_fits_still_finishes_after_one_reminder(memory: KnowHowStore, directory: Directory) -> None:
    """F-637: the reminder comes once, so a model that finds no SDG can't loop; the Proposal tab keeps Q12 to type."""
    _files_a_proposal(memory)
    plain = FACTS.model_copy(update={"sdgs": None})
    script = Script(
        step(Tool.UPDATE_EVENT, facts=plain),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),
        step(Tool.FINISH, say="No SDG fits this event"),
    )
    state = planner(memory, directory, script).start(request(), "run-no-sdg")
    assert state.run.status is RunStatus.DONE and state.spec.sdgs == []
    assert sum(n.startswith("refused finish: No SDG chosen") for n in state.notes) == 1


def test_a_plan_with_no_osa_proposal_is_not_pressed_to_choose_sdgs(memory: KnowHowStore, directory: Directory) -> None:
    """F-649 (live batch 3 Dec, L01 and A05): an internal meeting was pressed at finish to choose SDGs and came back
    with "SDG 16". The SDGs are only for the OSA proposal (Q12), so with no proposal task in the plan the finish is
    not refused for them; the prompt says what decides (what the activity gives the people it reaches)."""
    from clubops.agent.planner import SYSTEM

    plain = FACTS.model_copy(update={"sdgs": None})
    script = Script(
        step(Tool.UPDATE_EVENT, facts=plain), step(Tool.CHECK_RULES), step(Tool.PLAN_TASKS), step(Tool.FINISH)
    )
    state = planner(memory, directory, script).start(request(), "run-no-proposal-sdg")
    assert state.run.status is RunStatus.DONE and state.plan is not None
    assert not any(t.task_id == "osa-proposal" for t in state.plan.tasks)
    assert not any(n.startswith("refused finish: No SDG chosen") for n in state.notes)
    assert "only manages the club itself" in " ".join(SYSTEM.split())


def test_every_step_of_a_chosen_habit_is_judged_for_this_event(memory: KnowHowStore, directory: Directory) -> None:
    """F-651: a habit's steps all became tasks unless a recorded fact ruled one out, so the club's own race habit gave
    stations, campus offices and worker vouchers to a race another organization ran. The planner records who
    organizes the event (quoted like any fact) and must judge every step of each habit it picks, keep or skip with
    a reason; code refuses a step left unjudged or given both answers, and adds only the kept ones."""
    habit = verified(
        item(
            "kh-race-habit",
            title="Race checklist",
            statement="For each race, set the stations, ask campus offices to open access, and post the meeting point.",
            details={
                "kind": "procedure",
                "goal": "A smooth race",
                "steps": [
                    {"order": 1, "action": "Determine the time needed at each station"},
                    {"order": 2, "action": "Ask the campus offices to open access"},
                    {"order": 3, "action": "Post the meeting point in the group chat"},
                ],
                "applies_when": ["each race"],
            },
        )
    )
    memory.backend.append(habit)
    words = "Members join a trail race organized by an outside group; each signs up on its website"
    joined = EventFacts(organizer=Organizer.OTHER, quotes={"organizer": "organized by an outside group"})
    race = ["kh-race-habit"]
    not_ours = {"kh-race-habit#1": "the outside group runs the race", "kh-race-habit#2": "off campus, not ours"}
    steps = full_plan()
    plan_at = next(i for i, s in enumerate(steps) if s.tool is Tool.PLAN_TASKS)
    steps[1:1] = [step(Tool.UPDATE_EVENT, facts=joined)]
    plan_at += 1
    steps[plan_at:plan_at] = [
        step(Tool.PLAN_TASKS, habits=race),  # silent on the steps: refused
        step(Tool.PLAN_TASKS, habits=race, keep_steps=["kh-race-habit#3", "kh-race-habit#1"], skip_steps=not_ours),
    ]
    steps[plan_at + 2] = step(Tool.PLAN_TASKS, habits=race, keep_steps=["kh-race-habit#3"], skip_steps=not_ours)
    script = Script(*steps)
    state = planner(memory, directory, script).start(request(words), "run-h4")

    assert state.run.status is RunStatus.DONE and state.plan is not None
    assert state.spec.organizer is Organizer.OTHER
    from clubops.agent.planner import SYSTEM

    assert "judge EVERY step" in SYSTEM
    failed = [s for s in state.run.steps if s.tool == "plan-tasks" and s.state is StepState.FAILED]
    assert len(failed) == 2
    titles = [t.title for t in state.plan.tasks if t.from_item == "kh-race-habit"]
    assert titles == ["Post the meeting point in the group chat"]


def test_a_type_and_a_leftover_other_wording_are_recorded_not_refused(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-654 (UI test, 3 Dec, a panel): the model gave a listed type with an "other" wording, and the contract
    refused the whole update twice ("event_type_other is given exactly when event_type is 'other'"). Code now
    drops the wording unless the type is "other"; the type itself is recorded."""
    facts = EventFacts(
        event_type=EventType.LECTURE,
        event_type_other="panel discussion",
        quotes={"event_type": "Panel discussion", "event_type_other": "Panel discussion"},
    )
    script = Script(step(Tool.UPDATE_EVENT, facts=facts))
    state = planner(memory, directory, script, step_limit=1).start(request("Panel discussion with alumni"), "r-type")
    assert state.run.steps[0].state is StepState.DONE
    assert state.spec.event_type is EventType.LECTURE and state.spec.event_type_other is None


def test_not_needed_never_replaces_a_recorded_fact(memory: KnowHowStore, directory: Directory) -> None:
    """F-655 (UI test, 3 Dec): free entry was recorded, then the model marked admission "not needed" because free
    entry was already recorded, and code overwrote it with "not applicable": the proposal's Q25 said so. A field
    already recorded keeps its value; "not needed" only fills an unknown one."""
    script = Script(
        step(Tool.UPDATE_EVENT, facts=EventFacts(admission=Admission.FREE, quotes={"admission": "free"})),
        step(
            Tool.UPDATE_EVENT,
            facts=EventFacts(
                title="Alumni panel",
                quotes={"title": "Alumni panel"},
                not_needed={"admission": "free entry is already recorded"},
            ),
        ),
    )
    state = planner(memory, directory, script, step_limit=2).start(request("Alumni panel, free"), "r-free")
    assert state.spec.admission is Admission.FREE
    assert "admission" not in state.spec.assumed


def test_a_planner_step_has_room_for_a_long_answer() -> None:
    """F-653 (UI test, 3 Dec, a race): a step recording many facts was cut off at 1200 tokens three times and the
    run stopped. Only the tokens used are paid for, so the ceiling is set well above a full answer."""
    from clubops.agent.planner import STEP_TOKENS

    assert STEP_TOKENS >= 3000


def test_a_ticket_price_said_before_the_entry_is_known_does_not_fail_the_update(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-656 (UI test, 3 Dec, a hike): "each pays 12 dollars" was recorded as a ticket price while entry was still
    unknown; the contract refused the whole update ("ticket_price only applies to ticketed events"). Code now keeps
    the other facts and leaves the price out until the cabinet says entry is by ticket."""
    facts = EventFacts(
        title="Day hike",
        ticket_price=Money(amount=Decimal("12.00")),
        quotes={"title": "Day hike", "ticket_price": "each pays 12 dollars"},
    )
    script = Script(step(Tool.UPDATE_EVENT, facts=facts))
    state = planner(memory, directory, script, step_limit=1).start(request("Day hike, each pays 12 dollars"), "r-price")
    assert state.run.steps[0].state is StepState.DONE
    assert state.spec.title == "Day hike" and state.spec.ticket_price is None and state.spec.admission is None


def test_an_answer_is_read_for_new_facts_before_the_rules_are_checked(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-679 (live O05, 3 Dec, a hike): the cabinet answered "each person pays the club 12 dollars", and the model went
    straight from the answer to check-rules, so the price was never recorded. Once per answer the planner is sent back
    to record what the answer says; code fixes only the order, the model reads the answer."""
    ask = step(Tool.ASK_USER, question="Is it free or by ticket?", question_keys=["admission"])
    script = Script(
        step(Tool.UPDATE_EVENT, facts=FACTS.model_copy(update={"admission": None})),
        ask,
        step(Tool.CHECK_RULES),  # sent back: the answer has not been read for facts yet
        step(
            Tool.UPDATE_EVENT,
            facts=EventFacts(
                admission=Admission.TICKET,
                ticket_price=Money(amount=Decimal("12.00")),
                quotes={"admission": "pays the club 12 dollars", "ticket_price": "pays the club 12 dollars"},
            ),
        ),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),
    )
    p = planner(memory, directory, script, step_limit=12)
    state = p.answer(p.start(request("Hike, each pays 12 dollars"), "run-f679"), "Each person pays the club 12 dollars")
    assert state.spec.ticket_price == Money(amount=Decimal("12.00")) and state.spec.admission is Admission.TICKET
    assert any(s.text == "Reading the cabinet's answer for new facts first" for s in state.run.steps)
    assert state.run.status is RunStatus.DONE


def test_a_price_left_out_for_unknown_entry_is_named_in_the_notes(memory: KnowHowStore, directory: Directory) -> None:
    """F-679: the dropped price (F-656) was invisible to the model, which never recorded it again."""
    facts = EventFacts(
        ticket_price=Money(amount=Decimal("12.00")), quotes={"ticket_price": "each pays 12 dollars"}, title="Hike"
    )
    state = planner(memory, directory, Script(step(Tool.UPDATE_EVENT, facts=facts)), step_limit=1).start(
        request("Hike, each pays 12 dollars"), "r-note"
    )
    assert any("ticket_price not recorded" in n for n in state.notes)


def test_the_expense_trigger_reads_a_recorded_budget_of_zero() -> None:
    """F-658 (UI test, 3 Dec, a sponsored breakfast): "we spend nothing, the cafe sponsors us" left the budget
    unrecorded, so the majority-vote and receipts rules stayed open after the cabinet had answered. A recorded
    budget settles the expense trigger exactly: 0 means no expenses, an amount means expenses."""
    from clubops.agent.rules_check import TRIGGERS

    def event_spec(**kw: Any) -> EventSpec:
        return EventSpec(event_id="ev-budget", club_id=CLUB, revision=1, **kw)

    test = TRIGGERS["expenses"][1]
    sponsor = {"funding": [Funding.EXTERNAL_SPONSOR]}
    assert test(event_spec(**sponsor)) is None  # nothing recorded: still unknown
    assert test(event_spec(**sponsor, estimated_budget=Money(amount=Decimal("0")))) is False
    assert test(event_spec(**sponsor, estimated_budget=Money(amount=Decimal("80")))) is True


def test_the_clubs_own_spending_is_one_question_not_one_per_money_rule() -> None:
    """F-676 (live C05, 3 Dec): with a sponsor paying and no budget recorded, the $200, $1,000 and expense-form rules
    each stayed open and were asked again after the cabinet said the club pays nothing. The budget is now one missing
    fact; the rules that wait only for it are not asked on their own, and a recorded 0 settles all of them."""
    import json

    from clubops.agent.readiness import missing_facts, planning_questions
    from clubops.agent.rules_check import check_rules
    from clubops.contracts.event import Audience, EventType, Venue, VenueKind
    from clubops.contracts.knowhow import KnowHowItem, RuleDetails

    rules = [KnowHowItem.model_validate(r) for r in json.loads(Path("data/rulebook/aub-rules.json").read_text())]
    rules = [r for r in rules if isinstance(r.details, RuleDetails)]
    base = {
        "title": "Post-run breakfast",
        "event_type": EventType.SPORT,
        "audience": Audience.AUB_ONLY,
        "venue": Venue(kind=VenueKind.OFF_CAMPUS, name="a cafe near campus"),
        "funding": [Funding.EXTERNAL_SPONSOR],
    }
    money = {"kh-aub-expense-form", "kh-aub-receipts", "kh-aub-majority-vote", "kh-aub-major-event"}

    def spec_with(**kw: Any) -> EventSpec:
        return EventSpec(event_id="ev-c05", club_id=CLUB, revision=1, **base, **kw)

    unknown = spec_with()
    assert "estimated_budget" in {m["key"] for m in missing_facts(unknown)}
    open_ids = {v.item_id for v in check_rules(unknown, rules).verdicts if v.verdict.value == "uncertain"}
    assert money <= open_ids  # code cannot settle them without the budget
    questions = planning_questions(unknown, check_rules(unknown, rules))
    keys = {q["key"] for q in questions}
    assert "estimated_budget" in keys
    waiting = {"expense-form", "receipts", "majority-vote", "major-lead-time"}
    assert not any(q.get("approval_id") in waiting for q in questions)

    zero = spec_with(estimated_budget=Money(amount=Decimal("0"), currency="USD"))
    assert "estimated_budget" not in {m["key"] for m in missing_facts(zero)}
    left = {v.item_id for v in check_rules(zero, rules).verdicts if v.verdict.value == "uncertain"}
    assert not money & left


def test_a_quote_of_a_recorded_fact_is_found_the_way_the_judge_is_told_to_write_it() -> None:
    """F-678 (live C05, 3 Dec): the judge rightly quoted "estimated_budget: 0 USD" and "venue: off_campus", but the
    check searched the JSON text of the facts, so both were refused and the $200, $1,000, Hostler and WebReserve
    rules turned back into questions in round after round. The check now reads each fact as "field: value"."""
    from clubops.agent.rules_judge import quote_found
    from clubops.contracts.event import Venue, VenueKind

    spec = EventSpec(
        event_id="ev-quote",
        club_id=CLUB,
        revision=1,
        venue=Venue(kind=VenueKind.OFF_CAMPUS, name="Local cafe near campus"),
        funding=[Funding.EXTERNAL_SPONSOR, Funding.CLUB_ACCOUNT],
        estimated_budget=Money(amount=Decimal("0"), currency="USD"),
    )
    for quote in (
        "estimated_budget: 0 USD",
        "venue: off_campus",
        "venue: off_campus, Local cafe near campus",
        "venue: Local cafe near campus",
        "funding: club_account",
        "funding: external_sponsor, club_account",
    ):
        assert quote_found(quote, spec), quote
    for invented in ("estimated_budget: 50 USD", "venue: west_hall", "funding: usfc", "audience: aub_students_only"):
        assert not quote_found(invented, spec), invented


def test_an_open_rule_the_model_gave_no_reason_for_still_says_why() -> None:
    """F-690 (live C05): the judge asked about mass e-mail with an empty reason, so the plan row was bare."""
    from clubops.agent.rules_check import judge
    from clubops.agent.rules_judge import OPEN_REASON, JudgedRule, read_answer

    r = rule("kh-no-mass")
    spec = EventSpec(event_id="ev-open", club_id=CLUB, revision=1)
    base = judge(spec, r)
    row = JudgedRule(item_id=r.item_id, verdict="ask", reason="", question="Will you send mass e-mail?")
    assert read_answer(base, r, row, spec).reason == OPEN_REASON


def test_a_rebuild_keeps_the_habit_steps_the_first_plan_kept(memory: KnowHowStore, directory: Directory) -> None:
    """F-657 (UI test, 3 Dec, a hike): the first plan left a run's steps out; the rebuild after the Edit details box,
    approved without a second look, added four of them. The same words were read differently the second time. A
    re-plan now keeps the earlier habit choice while the recorded kind of event is the same."""
    from clubops.agent.planner import earlier_habits

    habit = verified(
        item(
            "kh-fun-run-habit",
            title="Fun run checklist",
            statement="For each fun run, walk the route and talk to sponsors.",
            details={
                "kind": "procedure",
                "goal": "A smooth fun run",
                "steps": [
                    {"order": 1, "action": "Walk the route with the cabinet"},
                    {"order": 2, "action": "Talk to sponsors and get their signatures"},
                ],
                "applies_when": ["each fun run"],
            },
        )
    )
    memory.backend.append(habit)
    fun = ["kh-fun-run-habit"]
    steps = full_plan()
    plan_at = next(i for i, s in enumerate(steps) if s.tool is Tool.PLAN_TASKS)
    steps[plan_at] = step(
        Tool.PLAN_TASKS, habits=fun, keep_steps=["kh-fun-run-habit#1"], skip_steps={"kh-fun-run-habit#2": "no sponsors"}
    )
    first = planner(memory, directory, Script(*steps)).start(request(), "run-r1")
    assert [t.title for t in first.plan.tasks if t.from_item == "kh-fun-run-habit"] == [  # type: ignore[union-attr]
        "Walk the route with the cabinet"
    ]
    assert first.habit_choice is not None and first.habit_choice.skip_steps == {"kh-fun-run-habit#2": "no sponsors"}

    # the rebuild: the model now keeps both steps; the event's kind has not changed, so the first choice stands
    spec = first.spec.model_copy(update={"revision": first.spec.revision + 1})
    again = full_plan()[2:]
    again[1] = step(Tool.PLAN_TASKS, habits=fun, keep_steps=["kh-fun-run-habit#1", "kh-fun-run-habit#2"])
    state = planner(memory, directory, Script(*again, repeat=step(Tool.FINISH, say="Plan ready"))).start(
        request(), "run-r2", spec, earlier=earlier_reading(first), earlier_habits=earlier_habits(first)
    )
    titles = [t.title for t in state.plan.tasks if t.from_item == "kh-fun-run-habit"]  # type: ignore[union-attr]
    assert titles == ["Walk the route with the cabinet"]
    assert any("habit choices kept from the earlier plan" in n for n in state.notes)

    # a different kind of event (the audience changed): the model judges the habit again
    other = spec.model_copy(update={"audience": Audience.AUB_ONLY, "revision": spec.revision + 1})
    state = planner(memory, directory, Script(*again, repeat=step(Tool.FINISH, say="Plan ready"))).start(
        request(), "run-r3", other, earlier=earlier_reading(first), earlier_habits=earlier_habits(first)
    )
    assert len([t for t in state.plan.tasks if t.from_item == "kh-fun-run-habit"]) == 2  # type: ignore[union-attr]


def test_a_grouped_question_is_stored_whole_so_old_runs_and_answers_still_match(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-422: the web app splits a grouped question into lines only when it shows it. The server keeps one string,
    so a run saved before the change loads as it was and its answer is kept against that same question."""
    grouped = "Can outside guests come? How are costs covered (club account, sponsor, or no expenses)?"
    script = Script(
        step(Tool.UPDATE_EVENT, facts=FACTS.model_copy(update={"audience": None})),
        step(Tool.ASK_USER, question=grouped, question_keys=["audience"]),
        step(Tool.CHECK_RULES),
    )
    agent = planner(memory, directory, script, step_limit=3)
    waiting = agent.start(request("Fun run on Green Field on 25 Oct"), "run-stored")
    loaded = RunState.model_validate_json(waiting.model_dump_json())
    assert loaded.run.steps[-1].text == grouped
    state = agent.answer(loaded, "Not sure yet")
    assert [(a.question, a.answer, a.keys) for a in state.spec.answers] == [(grouped, "Not sure yet", ["audience"])]


def test_the_planner_is_told_to_keep_only_announcing_steps_for_an_event_another_organization_runs() -> None:
    """F-659: W01 kept 10 run habit steps (poll, meeting point, route, participant list) on a race the club only
    joined, with "organizer: other_organization" recorded. The prompt now says what the club still does."""
    from clubops.agent.planner import SYSTEM

    flat = " ".join(SYSTEM.split())
    assert "the club does not organize the event" in flat and "tells its members about it" in flat
    assert "record the first one it names" in flat


def test_recording_only_the_title_at_the_finish_check_keeps_the_plan_current(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-730 (final eval 5 Dec, E17): the title self-check said "record it with update-event, then finish". The update
    made the rule check and plan stale, finish and plan-tasks were refused, and the run failed after 3 identical
    refusals. A title feeds no rule or task, so the checked work moves to the new revision and finish goes through."""
    untitled = FACTS.model_copy(update={"title": None})
    titled = EventFacts(title="Night talk for members", quotes={"title": "Title: Night talk for members."})
    script = Script(
        step(Tool.ASK_USER, question="What is the event's title?", question_keys=["title"]),
        step(Tool.UPDATE_EVENT, facts=untitled),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),  # refused once: no title recorded
        step(Tool.UPDATE_EVENT, facts=titled),
        step(Tool.FINISH),  # no new rule check or plan needed
    )
    p = planner(memory, directory, script, step_limit=10)
    state = p.answer(p.start(request(), "run-title-kept"), "Title: Night talk for members.")
    assert state.run.status is RunStatus.DONE and state.spec.title == "Night talk for members"
    assert state.plan is not None and state.plan.spec_revision == state.spec.revision


def test_recording_only_the_sdgs_at_the_finish_check_keeps_the_plan_current(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-730 (final eval 5 Dec, E19): same loop after choosing an SDG for the OSA proposal."""
    _files_a_proposal(memory)
    plain = FACTS.model_copy(update={"sdgs": None})
    chosen = EventFacts(sdgs=["SDG 3: Good Health and Well-Being"], quotes={"sdgs": "Fun run"})
    script = Script(
        step(Tool.UPDATE_EVENT, facts=plain),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),  # refused once: no SDG chosen
        step(Tool.UPDATE_EVENT, facts=chosen),
        step(Tool.FINISH),
    )
    state = planner(memory, directory, script, step_limit=10).start(request(), "run-sdgs-kept")
    assert state.run.status is RunStatus.DONE and state.spec.sdgs == [3]


def test_a_fact_that_feeds_the_rules_still_needs_a_new_check_and_the_refusal_names_the_steps(
    memory: KnowHowStore, directory: Directory
) -> None:
    """F-730 (final eval 5 Dec, E06): after a real fact changes, finish is refused, and the refusal now names the way
    back (check-rules, plan-tasks, finish), so the model is not left retrying finish."""
    more = EventFacts(has_prizes=True, quotes={"has_prizes": "Fun run"})
    script = Script(
        step(Tool.UPDATE_EVENT, facts=FACTS),
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.UPDATE_EVENT, facts=more),
        step(Tool.FINISH),  # refused: the plan is for the previous details
        step(Tool.CHECK_RULES),
        step(Tool.PLAN_TASKS),
        step(Tool.FINISH),
    )
    state = planner(memory, directory, script, step_limit=12).start(request(), "run-fact-stale")
    assert state.run.status is RunStatus.DONE
    assert any("check-rules, then plan-tasks, then finish" in n for n in state.notes)
