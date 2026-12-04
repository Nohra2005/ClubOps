"""Cited chat answers with synthetic facts and a fake model."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from clubops.capabilities.runner import CapabilityError, Usage
from clubops.chat.ask import ask
from clubops.contracts.common import ErrorCode
from clubops.contracts.knowhow import Answer, AskRequest, ItemStatus, KnowHowItem
from clubops.model.budget import Budget
from tests.factories import TODAY, contact_fact, item, verified


class FakeStore:
    def __init__(self, facts: list[KnowHowItem]) -> None:
        self.facts = facts

    def search(self, club_id: str, text: str) -> list[KnowHowItem]:
        return [fact for fact in self.facts if fact.club_id == club_id]


class FakeModel:
    def __init__(self, answer: Answer) -> None:
        self.answer = answer
        self.called = False
        self.user = ""
        self.budget: Budget | None = None
        self.max_tokens = 0

    def complete(self, request: object, output: object, budget: Budget) -> tuple[Any, Usage]:
        if getattr(output, "__name__", "") == "Smalltalk":  # the greeting check: these tests ask real questions
            from clubops.chat.ask import Smalltalk

            return Smalltalk(greeting=False), Usage()
        self.called = True
        self.user = request.user  # type: ignore[attr-defined]
        self.budget = budget
        self.max_tokens = request.max_tokens  # type: ignore[attr-defined]
        budget.check()
        budget.charge(Usage())
        return self.answer, Usage()


def question(club: str = "running-club", text: str = "Who books Green Field?") -> AskRequest:
    return AskRequest(club_id=club, question=text, as_of=TODAY)


def known(citations: list[str]) -> Answer:
    return Answer(known=True, text="Ask the events officer.", citations=citations, basis="verified")


def test_answer_uses_visible_verified_fact_and_redacts_question() -> None:
    fact = verified(item())
    model = FakeModel(known([fact.item_id]))
    answer = ask(question(text="Who books Green Field? My ID is 202312345"), FakeStore([fact]), model)  # type: ignore[arg-type]
    assert answer.known
    assert answer.citations == [fact.item_id]
    assert "202312345" not in model.user
    assert "[AUB_ID]" in json.loads(model.user)["question"]


def test_empty_or_other_club_facts_do_not_call_model() -> None:
    fact = verified(item())
    model = FakeModel(known([fact.item_id]))
    answer = ask(question(club="another-club"), FakeStore([fact]), model)  # type: ignore[arg-type]
    assert not answer.known
    assert answer.ask is not None
    assert not model.called


def test_model_cannot_cite_unseen_fact() -> None:
    fact = verified(item())
    answer = ask(question(), FakeStore([fact]), FakeModel(known(["kh-other-club-secret"])))  # type: ignore[arg-type]
    assert not answer.known
    assert answer.citations == []


def test_stale_fact_is_not_sent_to_model() -> None:
    fact = verified(item()).model_copy(update={"valid_to": date(2026, 10, 4)})
    model = FakeModel(known([fact.item_id]))
    answer = ask(question(), FakeStore([fact]), model)  # type: ignore[arg-type]
    assert not answer.known
    assert not model.called


def test_one_step_budget_is_passed_to_model() -> None:
    fact = verified(item())
    model = FakeModel(known([fact.item_id]))
    ask(question(), FakeStore([fact]), model)  # type: ignore[arg-type]
    assert model.budget is not None
    assert model.budget.max_steps == 1
    assert model.budget.max_usd == Decimal("0.05")
    assert model.budget.steps == 1


def test_model_uncertainty_is_preserved() -> None:
    fact = verified(item())
    uncertain = Answer(
        known=False,
        text="I don't know from these facts.",
        citations=[],
        basis="none",
        ask={"who": "Club president"},
        look_in="Club handover",
    )
    answer = ask(question(), FakeStore([fact]), FakeModel(uncertain))  # type: ignore[arg-type]
    assert not answer.known
    assert answer.ask == uncertain.ask


@pytest.mark.parametrize(
    "status", [ItemStatus.RETIRED, ItemStatus.SUPERSEDED, ItemStatus.DISPUTED, ItemStatus.PROPOSED]
)
def test_inactive_facts_never_reach_model(status: str) -> None:
    fact = verified(item()).model_copy(update={"status": status})
    model = FakeModel(known([fact.item_id]))
    assert not ask(question(), FakeStore([fact]), model).known  # type: ignore[arg-type]
    assert not model.called


def test_future_fact_never_reaches_model() -> None:
    fact = verified(item()).model_copy(update={"valid_from": date(2027, 1, 1)})
    model = FakeModel(known([fact.item_id]))
    assert not ask(question(), FakeStore([fact]), model).known  # type: ignore[arg-type]
    assert not model.called


def test_the_answer_limit_leaves_room_for_a_long_fact_list() -> None:
    """F-319: 600 tokens cut a real answer off mid-JSON and the cabinet member got an error."""
    fact = verified(item())
    model = FakeModel(known([fact.item_id]))
    ask(question(), FakeStore([fact]), model)  # type: ignore[arg-type]
    assert model.max_tokens >= 1500


def test_a_placeholder_is_filled_back_from_the_cited_fact_and_the_model_never_sees_the_number() -> None:
    """F-321: the model only sees "[AUB_ID]"; the cabinet member asking gets the original from the cited fact."""
    fact = verified(item(statement="The room is booked under student 202312345 at OSA."))
    model = FakeModel(
        Answer(known=True, text="It is booked under [AUB_ID].", citations=[fact.item_id], basis="verified")
    )
    answer = ask(question(text="Who booked the room?"), FakeStore([fact]), model)  # type: ignore[arg-type]
    assert answer.text == "It is booked under 202312345."
    assert "202312345" not in model.user and "[AUB_ID]" in model.user


def test_a_placeholder_that_two_numbers_could_fill_is_left_alone() -> None:
    first = verified(item("kh-room-a", statement="Rooms: student 202312345."))
    second = verified(item("kh-room-b", statement="Gym: student 202398765."))
    model = FakeModel(Answer(known=True, text="Ask [AUB_ID].", citations=["kh-room-a", "kh-room-b"], basis="verified"))
    answer = ask(question(), FakeStore([first, second]), model)  # type: ignore[arg-type]
    assert answer.text == "Ask [AUB_ID]."


def test_the_chat_model_sees_the_full_link_and_can_give_it() -> None:
    """F-523: a learned link reached the chat model as "[LINK site]", so the answer could never contain it."""
    link = "https://rooms.example.test/book/abc?x=1"
    fact = verified(item(statement=f"To book any room, cabinet members open {link} now."))
    model = FakeModel(Answer(known=True, text=f"Open {link}.", citations=[fact.item_id], basis="verified"))
    answer = ask(question(text="Where do we book a room?"), FakeStore([fact]), model)  # type: ignore[arg-type]
    assert link in model.user and answer.text == f"Open {link}."


class BrokenModel:
    def __init__(self, code: ErrorCode) -> None:
        self.code = code

    def complete(self, request: object, output: object, budget: Budget) -> tuple[Answer, Usage]:
        raise CapabilityError(self.code, "model answer did not match Answer: an unknown answer has no citations")


def test_a_badly_formed_model_reply_becomes_a_safe_ask_again_not_an_error() -> None:
    """F-331: one real question (Q34) came back as an error because the model broke the Answer rules."""
    fact = verified(item())
    answer = ask(question(), FakeStore([fact]), BrokenModel(ErrorCode.MALFORMED_MODEL_OUTPUT))  # type: ignore[arg-type]
    assert not answer.known and answer.citations == [] and answer.basis == "none"
    assert "ask again" in answer.text and answer.ask is not None


def test_other_model_failures_are_still_errors() -> None:
    fact = verified(item())
    with pytest.raises(CapabilityError):
        ask(question(), FakeStore([fact]), BrokenModel(ErrorCode.UPSTREAM_ERROR))  # type: ignore[arg-type]


def test_the_chatbot_reads_the_contact_of_a_club_fact() -> None:
    """F-524: "who do we call" gets the person and number from the club's contact list (D-271)."""
    fact = verified(contact_fact())
    model = FakeModel(known([fact.item_id]))
    ask(question(text="Who do we call about water?"), FakeStore([fact]), model)  # type: ignore[arg-type]
    [sent] = json.loads(model.user)["facts"]
    assert sent["contact"] == "Rami Synthetic (events), rami@example.com, +961 76 123 456"


class SmalltalkModel:
    """Answers the small-talk call with a scripted verdict."""

    def __init__(self, greeting: bool, reply: str = "") -> None:
        from clubops.chat.ask import Smalltalk

        self.verdict = Smalltalk(greeting=greeting, reply=reply)

    def complete(self, request: object, output: object, budget: Budget) -> tuple[object, Usage]:
        budget.check()
        budget.charge(Usage())
        return self.verdict, Usage()


def test_a_greeting_gets_a_friendly_reply_not_i_dont_know() -> None:
    """F-712: "Hi!" in Chat answered "I don't know this yet"."""
    from clubops.chat.ask import smalltalk

    budget = Budget(max_usd=Decimal("0.05"), max_steps=2)
    reply = smalltalk("Hi!", SmalltalkModel(True, "Hi! Ask me about your club's rules."), budget)  # type: ignore[arg-type]
    assert reply == "Hi! Ask me about your club's rules."


def test_a_question_is_never_taken_for_a_greeting_and_a_failed_call_changes_nothing() -> None:
    from clubops.chat.ask import smalltalk

    budget = Budget(max_usd=Decimal("0.05"), max_steps=2)
    assert smalltalk("How many members?", SmalltalkModel(False), budget) is None  # type: ignore[arg-type]
    assert smalltalk("hello", SmalltalkModel(True, "  "), budget) is None  # type: ignore[arg-type]

    class Broken:
        def complete(self, *_: object) -> None:
            raise CapabilityError(ErrorCode.MALFORMED_MODEL_OUTPUT, "bad")

    assert smalltalk("hello", Broken(), budget) is None  # type: ignore[arg-type]
