"""Drafts an event does not need are hidden from its recorded facts, never from words (F-660)."""

from __future__ import annotations

from clubops.api.views import hidden_drafts
from clubops.contracts.drafts import DraftType
from clubops.contracts.event import Audience, EventSpec, Funding, Organizer


def spec() -> EventSpec:
    return EventSpec(event_id="ev-test", club_id="running-club", revision=1)


def hidden(**facts: object) -> dict[str, str]:
    return {h["type"]: h["why"] for h in hidden_drafts(spec().model_copy(update=facts))}


def test_unknown_facts_hide_nothing() -> None:
    assert hidden(funding=[], has_sponsors=None, audience=None, organizer=None) == {}


def test_no_sponsors_hides_the_sponsor_email_and_a_yes_brings_it_back() -> None:
    assert "sponsor_email" in hidden(has_sponsors=False)
    assert "sponsor_email" not in hidden(has_sponsors=True, funding=[Funding.EXTERNAL_SPONSOR])
    assert "sponsor_email" in hidden(has_sponsors=None, funding=[Funding.CLUB_ACCOUNT])


def test_an_event_where_the_club_pays_nothing_hides_the_expense_form() -> None:
    assert "expense" in hidden(funding=[Funding.NO_EXPENSES])
    assert "expense" in hidden(funding=[Funding.PARTICIPANTS_PAY])
    assert "expense" not in hidden(funding=[Funding.CLUB_ACCOUNT])
    assert "expense" not in hidden(funding=[Funding.EXTERNAL_SPONSOR])


def test_a_cabinet_only_or_outside_event_has_no_poster_or_caption() -> None:
    assert {"poster", "instagram"} <= hidden(audience=Audience.CABINET_ONLY).keys()
    assert {"poster", "instagram"} <= hidden(organizer=Organizer.OTHER).keys()


def test_a_written_draft_is_never_hidden() -> None:
    out = hidden_drafts(spec().model_copy(update={"has_sponsors": False}), {DraftType.SPONSOR_EMAIL})
    assert out == []
