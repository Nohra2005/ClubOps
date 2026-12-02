"""The event / club / both labeller (F-342): proposals only, never a guess, never a crash."""

from __future__ import annotations

from typing import Any

from clubops.capabilities.runner import CapabilityError, Usage
from clubops.contracts.common import ErrorCode
from clubops.contracts.knowhow import RuleDetails
from clubops.learning.scope_labeller import Label, Labels, ScopeLabeller, with_label
from tests.factories import rule


class FakeModel:
    def __init__(self, answer: Labels | None) -> None:
        self.answer, self.calls = answer, 0

    def complete(self, request: Any, output: Any, budget: Any = None) -> tuple[Labels, Usage]:
        self.calls += 1
        if self.answer is None:
            raise CapabilityError(ErrorCode.UPSTREAM_ERROR, "down")
        return self.answer, Usage()


def test_labels_only_unlabelled_rules_and_only_the_ones_it_was_asked_about() -> None:
    new, done = rule("kh-r-new"), rule("kh-r-done")
    done = with_label(done, "event")
    model = FakeModel(
        Labels(labels=[Label(item_id="kh-r-new", applies_to="club"), Label(item_id="kh-not-asked", applies_to="club")])
    )
    found = ScopeLabeller(model).label([new, done])  # type: ignore[arg-type]
    assert found == {"kh-r-new": "club"} and model.calls == 1


def test_a_failed_call_labels_nothing_and_a_labelled_rule_is_not_sent_again() -> None:
    model = FakeModel(None)
    assert ScopeLabeller(model).label([rule("kh-r-1")]) == {}  # type: ignore[arg-type]
    assert FakeModel(None).calls == 0
    again = FakeModel(Labels(labels=[]))
    assert ScopeLabeller(again).label([with_label(rule("kh-r-2"), "both")]) == {} and again.calls == 0  # type: ignore[arg-type]
    assert isinstance(with_label(rule("kh-r-3"), "club").details, RuleDetails)


def test_a_president_can_set_the_label_on_a_rule_and_the_old_version_stays(tmp_path: Any) -> None:
    from datetime import UTC, datetime

    from clubops.contracts.common import Actor, Role
    from clubops.knowhow.store import KnowHowStore
    from tests.factories import verified

    store = KnowHowStore()
    store.backend.append(verified(rule("kh-r-4")))
    boss = Actor(member_id="m-pres", club_id="running-club", roles=frozenset({Role.PRESIDENT}), verified=True)
    changed = store.revise("kh-r-4", boss, datetime(2026, 11, 29, tzinfo=UTC), applies_to="club")
    assert isinstance(changed.details, RuleDetails) and changed.details.applies_to == "club"
    assert len(store.history("kh-r-4")) == 2


def test_an_unsure_label_is_left_for_the_president_never_saved_as_both_or_event() -> None:
    """F-522: since D-187 "both" goes to Tips only, so "unsure" saved as "both" dropped the rule from every plan, and
    saved as "event" it could bring general rules back onto events. It stays unlabelled; Review asks."""
    model = FakeModel(
        Labels(labels=[Label(item_id="kh-r-a", applies_to="unsure"), Label(item_id="kh-r-b", applies_to="both")])
    )
    assert ScopeLabeller(model).label([rule("kh-r-a"), rule("kh-r-b")]) == {"kh-r-b": "both"}  # type: ignore[arg-type]
