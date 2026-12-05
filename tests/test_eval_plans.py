"""The planning evaluation (T-06): labels, baselines, the no-leakage rule and the scoring maths.
Synthetic events only; the real test events stay private (eval/FROZEN.md)."""

from __future__ import annotations

import csv
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from clubops.agent.planner import Planner, Tool
from clubops.config import ModelMode, Settings
from clubops.evaluation.plans import (
    PLAIN_VERSION,
    UNKNOWN_DATE,
    AnswerBank,
    Case,
    ClubOpsSystem,
    NeedsAnswer,
    Prediction,
    askable_points,
    checklist,
    codes_by_rule,
    describe,
    event_date,
    every_event_rules,
    facts_before,
    load_cases,
    model_baseline,
    rulebook_text,
    score,
    simulated_answer,
    summary,
    summary_table,
    table,
    truth_codes,
    wilson,
)
from clubops.knowhow.directory import Directory
from clubops.knowhow.store import KnowHowStore
from clubops.model.budget import Budget
from clubops.model.client import ModelClient
from tests.factories import rule, verified
from tests.test_planner_agent import Script, full_plan, step

ROW = {
    "id": "S01",
    "date": "2026-03-14",
    "event": "Sunrise fun run",
    "place": "Green Field",
    "people": "40",
    "outside_guests": "yes, friends",
    "sponsors_prizes": "",
    "money": "",
    "partners": "",
    "notes": "SECRET NOTE: needed GUEST approval",
    "approvals_real (you fill)": "PROP ADV GUEST HOST, no SPON",
}


def case(cid: str = "S01", on: str = "2026-03-14", truth: str = "PROP GUEST", text: str = "Run") -> Case:
    return Case(cid, date.fromisoformat(on), text, truth_codes(truth))


def write_csv(path: Path, rows: list[dict[str, str]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


# ------------------------------------------------------------------ labels


def test_codes_written_as_no_x_and_unknown_words_are_not_counted() -> None:
    assert truth_codes("PROP ADV GUEST, no SPON, maybe LATER") == {"PROP", "ADV", "GUEST"}


def test_the_description_never_uses_the_notes_or_the_label() -> None:
    text = describe(ROW)
    assert "Green Field" in text and "friends" in text
    assert "SECRET" not in text and "approvals" not in text.lower()
    assert "Sponsors" not in text  # empty fields are left out


def test_unlabelled_and_dropped_events_are_skipped(tmp_path: Path) -> None:
    rows = [
        ROW,
        {**ROW, "id": "S02", "approvals_real (you fill)": ""},
        {**ROW, "id": "S03", "approvals_real (you fill)": "DROP: duplicate"},
    ]
    cases = load_cases(write_csv(tmp_path / "events.csv", rows))
    assert [c.case_id for c in cases] == ["S01"]
    assert cases[0].on == date(2026, 3, 14) and cases[0].truth == {"PROP", "ADV", "GUEST", "HOST"}


# ------------------------------------------------------------------ systems


def test_the_checklist_ticks_by_keywords_and_costs_nothing() -> None:
    pred = checklist(case(text="Charity run on Green Field with a sponsor and prizes"))
    assert {"PROP", "ADV", "IMPACT", "HOST", "SPON", "PRIZE", "FUND"} <= pred.codes
    assert pred.cost_usd == 0 and pred.calls == 0


def settings(tmp_path: Path) -> Settings:
    return Settings(  # type: ignore[call-arg]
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


def fake_model(tmp_path: Path, content: str, seen: list[dict[str, Any]], status: int = 200) -> ModelClient:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(
            status,
            json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 500, "completion_tokens": 50},
            },
        )

    return ModelClient(settings(tmp_path), transport=httpx.MockTransport(handle))


def test_the_model_baseline_keeps_only_known_codes_and_counts_its_cost(tmp_path: Path) -> None:
    seen: list[dict[str, Any]] = []
    client = fake_model(tmp_path, json.dumps({"codes": ["prop", "GUEST", "MADEUP"]}), seen)
    pred = model_baseline(client, "- [GUEST] Guests: need approval")(case(text="Run with outside guests"))
    assert pred.codes == {"PROP", "GUEST"} and pred.calls == 1 and pred.cost_usd > 0
    prompt = json.dumps(seen[0])
    assert "AUB rules" in prompt and "<event>" in prompt


def test_without_the_rulebook_no_rules_are_sent(tmp_path: Path) -> None:
    seen: list[dict[str, Any]] = []
    model_baseline(fake_model(tmp_path, json.dumps({"codes": []}), seen), None)(case())
    assert "AUB rules" not in json.dumps(seen[0])


def test_a_failed_model_call_scores_as_no_codes_and_an_error(tmp_path: Path) -> None:
    pred = model_baseline(fake_model(tmp_path, "not json at all", []), None)(case())
    assert pred.codes == frozenset() and pred.error is not None


def test_each_repeated_run_has_its_own_recordings(tmp_path: Path) -> None:
    calls: list[str] = []

    class Spy(ModelClient):
        def complete(self, request: Any, schema: Any, budget: Budget) -> Any:
            calls.append(request.prompt_version)
            raise RuntimeError("stop")

    client = Spy(settings(tmp_path))
    model_baseline(client, None)(case())
    model_baseline(client, None, run=2)(case())
    assert calls == [PLAIN_VERSION, f"{PLAIN_VERSION}#r2"]


def test_clubops_reads_the_codes_from_the_rules_it_applied(tmp_path: Path) -> None:
    guests = verified(rule()).model_copy(update={"tags": ["guests", "guest"]})

    def store_for(_: Case) -> KnowHowStore:
        store = KnowHowStore()
        store.backend.append(guests)
        return store

    def make(store: KnowHowStore, directory: Directory, _: object) -> Planner:
        return Planner(Script(*full_plan()), store, directory)

    system = ClubOpsSystem(
        make, store_for, lambda c: Directory(tmp_path / c.case_id, "eval-club"), codes_by_rule([guests])
    )
    pred = system(case(text="Fun run on Green Field on 25 Oct, open to friends from outside AUB"))
    assert pred.codes == {"GUEST"} and pred.error is None and pred.calls == 5
    assert rulebook_text([guests]).startswith("- [GUEST] Non-AUB guests need approval")


def test_a_clubops_crash_is_scored_as_an_error_not_a_crash(tmp_path: Path) -> None:
    class Broken:
        def start(self, *_: object) -> None:
            raise RuntimeError("provider down")

    system = ClubOpsSystem(
        lambda *_: Broken(),  # type: ignore[arg-type, return-value]
        lambda _: KnowHowStore(),
        lambda c: Directory(tmp_path / c.case_id, "eval-club"),
    )
    pred = system(case())
    assert pred.codes == frozenset() and pred.error == "RuntimeError"


# ------------------------------------------------------------------ no leakage


def test_only_facts_from_earlier_events_are_given_to_clubops(tmp_path: Path) -> None:
    cases = [case("S01", "2026-03-01"), case("S02", "2026-04-01"), case("S03", "2026-05-01")]
    facts = write_csv(
        tmp_path / "facts.csv",
        [
            {
                "fact_id": "F1",
                "statement": "Book Green Field three weeks ahead",
                "scope": "club",
                "learned_from_event": "S01",
            },
            {
                "fact_id": "F2",
                "statement": "Coffee sponsor needs a logo on the poster",
                "scope": "club",
                "learned_from_event": "S02",
            },
            {"fact_id": "F3", "statement": "OSA answers in about a week", "scope": "aub", "learned_from_event": ""},
            {
                "fact_id": "F4",
                "statement": "From an event we do not know",
                "scope": "club",
                "learned_from_event": "X99",
            },
        ],
    )
    got = {i.item_id for i in facts_before(facts, cases, date(2026, 4, 1), "eval-club")}
    assert got == {"kh-fact-f1", "kh-fact-f3"}  # S02 is the same day: not before; X99 unknown: left out
    assert all(i.scope.value == "club" for i in facts_before(facts, cases, date(2026, 6, 1), "eval-club"))


# ------------------------------------------------------------------ scoring


def test_scores_count_misses_false_alarms_and_unsure_flags() -> None:
    cases = [case("S01", truth="PROP GUEST HOST"), case("S02", truth="PROP")]
    answers = {
        "S01": Prediction(frozenset({"PROP", "FOOD"}), frozenset({"GUEST"}), Decimal("0.01"), 2),
        "S02": Prediction(frozenset({"PROP"}), error="at_limit"),
    }
    s = score(cases, lambda c: answers[c.case_id])
    # S02 did not finish: it is counted, paid for, and not scored (its PROP is not credited)
    assert (s.caught, s.missed, s.false_alarms, s.unsure_caught, s.errors, s.calls) == (1, 2, 1, 1, 1, 2)
    assert s.recall == pytest.approx(1 / 3) and s.precision == 0.5 and s.scored == 1
    assert s.rows[0]["missed"] == ["GUEST", "HOST"] and s.rows[1]["finished"] is False
    assert s.found_or_flagged == pytest.approx(2 / 3) and s.silent_misses == 1
    assert s.usable is None  # one-call answers make no plan rows
    out = table({"test": s}, 2)
    assert "| test | 0.33 | 0.67 | 0.50 | 0.40 | 2 | 1 | 1 | 2 | 0.0100 | 0.0050 | 1 |" in out


def test_a_usable_plan_needs_all_four_checks_and_an_unfinished_run_is_not_usable() -> None:
    cases = [case(c, truth="PROP GUEST") for c in ("S01", "S02", "S03", "S04", "S05", "S06")]
    sure, ask = frozenset({"PROP", "GUEST"}), frozenset({"GUEST"})
    answers = {
        "S01": Prediction(sure, unsourced=0),  # usable
        "S02": Prediction(frozenset({"PROP"}), ask, unsourced=0),  # GUEST asked: caught as a question, usable
        "S03": Prediction(frozenset({"PROP"}), unsourced=0),  # GUEST missed silently
        "S04": Prediction(sure | {"FOOD", "FILM"}, unsourced=0),  # two extra rows
        "S05": Prediction(sure, unsourced=1),  # a row with no quote or question
        "S06": Prediction(sure, error="at_limit", unsourced=0),  # did not finish
    }
    s = score(cases, lambda c: answers[c.case_id])
    assert [r["usable"] for r in s.rows] == [True, True, False, False, False, False]
    assert s.usable == 2 and s.unfinished == 1 and s.scored == 5
    row = summary("clubops", [s, s], 6)
    assert row["usable_per_run"] == [2, 2] and row["usable_mean"] == 2 and row["plans"] == 12
    assert row["silent_misses"] == 2 and row["unfinished"] == 2
    assert "2.0 of 6; 2, 2" in summary_table([row], 6)


def test_every_event_rules_back_their_row_without_a_quote() -> None:
    always = verified(rule()).model_copy(
        update={"details": rule().details.model_copy(update={"triggers": ["always"]})}  # type: ignore[union-attr]
    )
    assert every_event_rules([always, verified(rule())]) == {always.item_id}


def test_the_wilson_interval_is_wide_for_small_samples() -> None:
    lo, hi = wilson(12, 15)
    assert 0.54 < lo < 0.56 and 0.92 < hi < 0.94


def test_partial_or_missing_dates_still_load() -> None:
    assert event_date("2025-11-06 to 2025-11-07") == date(2025, 11, 6)
    assert event_date("2025-12 (day not given)") == date(2025, 12, 15)
    assert event_date("2026-09/10 (two days, ends 2026-10-01)") == date(2026, 9, 15)
    assert event_date("not given") == UNKNOWN_DATE
    assert "a date not given" in describe({**ROW, "date": "not given"})


# ------------------------------------------------------------------ short start


def test_short_start_gives_only_the_event_and_date(tmp_path: Path) -> None:
    [c] = load_cases(write_csv(tmp_path / "events.csv", [ROW]), short_start=True)
    assert c.description == "Sunrise fun run on 2026-03-14."
    assert "Green Field" not in c.description and c.short_start


def test_the_simulated_user_answers_only_what_was_asked_from_the_row(tmp_path: Path) -> None:
    [c] = load_cases(write_csv(tmp_path / "events.csv", [ROW]), short_start=True)
    assert simulated_answer(c, "Where will it be held?") == "Place: Green Field."
    assert simulated_answer(c, "Can people from outside AUB come?") == "Outside guests: yes, friends."
    assert simulated_answer(c, "Will there be sponsors or prizes?") == "I don't know."  # empty in the row
    assert simulated_answer(c, "Will you serve food?") == "I don't know."  # no column: never invented
    assert "SECRET" not in simulated_answer(c, "Anything in the notes about guests or approvals?")


def test_full_start_keeps_repeating_the_description(tmp_path: Path) -> None:
    [c] = load_cases(write_csv(tmp_path / "events.csv", [ROW]))
    assert simulated_answer(c, "Where?") == f"That's all I know: {c.description}"


def test_in_short_start_the_agent_gets_its_answer_from_the_row(tmp_path: Path) -> None:
    from clubops.agent.planner import Tool
    from tests.test_planner_agent import step

    [c] = load_cases(write_csv(tmp_path / "events.csv", [ROW]), short_start=True)
    guests = verified(rule()).model_copy(update={"tags": ["guests", "guest"]})
    scripts: list[Script] = []

    def store_for(_: Case) -> KnowHowStore:
        store = KnowHowStore()
        store.backend.append(guests)
        return store

    def make(store: KnowHowStore, directory: Directory, _: object) -> Planner:
        first, *rest = full_plan()
        scripts.append(
            Script(first, step(Tool.ASK_USER, question="Can outside guests come?"), step(Tool.CHECK_RULES), *rest)
        )
        return Planner(scripts[0], store, directory)

    system = ClubOpsSystem(
        make, store_for, lambda x: Directory(tmp_path / x.case_id, "eval-club"), codes_by_rule([guests])
    )
    pred = system(c)
    assert pred.error is None and pred.codes == {"GUEST"}
    assert "A: Outside guests: yes, friends." in scripts[0].prompts[-1]  # the row's answer, nothing more


# ------------------------------------------------------------------ the president's answers


def test_the_answer_bank_answers_by_point_and_stops_on_a_point_it_lacks(tmp_path: Path) -> None:
    bank = AnswerBank(tmp_path / "answers.json", {"S01": {"venue": "Green Field", "poster-approval": "No posters"}})
    c = case()
    assert bank(c, "Where is it, and any posters?", ["venue", "poster-approval"]) == "Green Field No posters"
    with pytest.raises(NeedsAnswer):
        bank(c, "Will there be food?", ["has_catering"])
    with pytest.raises(NeedsAnswer):  # a question naming no point is kept by its words
        bank(c, "Anything else?", [])
    bank.save()
    again = AnswerBank.load(tmp_path / "answers.json")
    assert set(again.pending["S01"]) == {"has_catering", "q: anything else?"}
    assert again.answers["S01"]["venue"] == "Green Field"


def test_a_blank_answer_is_not_an_answer_and_the_template_lists_every_point(tmp_path: Path) -> None:
    bank = AnswerBank(tmp_path / "a.json")
    bank.template([case()], askable_points([verified(rule())]))
    assert {"venue", "audience", "estimated_budget"} <= set(bank.answers["S01"])
    with pytest.raises(NeedsAnswer):
        bank(case(), "Where?", ["venue"])


def test_a_run_waiting_for_an_answer_is_not_scored_and_an_answered_one_goes_on(tmp_path: Path) -> None:
    asks = step(Tool.ASK_USER, question="Which day is the run?")

    def system(bank: AnswerBank) -> ClubOpsSystem:
        return ClubOpsSystem(
            lambda store, directory, _: Planner(Script(asks, *full_plan()), store, directory),
            lambda _: KnowHowStore(),
            lambda c: Directory(tmp_path / f"{c.case_id}-{len(bank.answers)}", "eval-club"),
            answer=bank,
        )

    empty = AnswerBank(tmp_path / "a.json")
    pred = system(empty)(case(text="Fun run on Green Field"))
    assert pred.error == "needs_answer" and pred.codes == frozenset() and not pred.finished
    assert list(empty.pending["S01"]) == ["q: which day is the run?"]

    filled = AnswerBank(tmp_path / "b.json", {"S01": {"q: which day is the run?": "Saturday 25 October, 7am"}})
    assert system(filled)(case(text="Fun run on Green Field")).error is None


def test_the_checklist_reads_values_not_field_labels_or_empty_answers() -> None:
    text = describe({**ROW, "outside_guests": "no", "sponsors_prizes": "none", "money": "", "partners": "none"})
    codes = checklist(Case("S01", date(2026, 3, 14), text, frozenset())).codes
    assert not codes & {"SPON", "NOBAN", "PRIZE", "GUEST", "COLLAB"}
    assert "HOST" in codes  # Green Field is a value
    with_guests = checklist(Case("S01", date(2026, 3, 14), describe(ROW), frozenset())).codes
    assert "GUEST" in with_guests and "SPON" not in with_guests
