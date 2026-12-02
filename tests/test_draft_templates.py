"""Synthetic checks for the six non-WhatsApp draft templates."""

from __future__ import annotations

import json

import pytest

from clubops.capabilities.runner import Usage
from clubops.contracts.drafts import DraftRequest, DraftType
from clubops.drafts.answer import DraftText
from clubops.drafts.templates import draft_template
from clubops.drafts.whatsapp import StyleExample
from clubops.model import ModelRequest


class FakeModel:
    def __init__(self) -> None:
        self.prompt: ModelRequest | None = None

    def complete(
        self, request: ModelRequest, output: type[DraftText], budget: object = None
    ) -> tuple[DraftText, Usage]:
        self.prompt = request
        payload = json.loads(request.user)
        subject = "Sponsorship request" if payload["draft_type"] == DraftType.SPONSOR_EMAIL else None
        return output(subject=subject, body="Draft for cabinet review."), Usage()


@pytest.mark.parametrize(
    "draft_type",
    [
        DraftType.SPONSOR_EMAIL,
        DraftType.INSTAGRAM_CAPTION,
        DraftType.POSTER_TEXT,
        DraftType.EXPENSE_FORM,
        DraftType.IMPACT_REPORT,
    ],
)
def test_each_template_returns_an_unsent_club_specific_draft(draft_type: DraftType) -> None:
    model = FakeModel()
    draft = draft_template(
        DraftRequest(club_id="math-club", event_id="ev-puzzle", draft_type=draft_type),
        event_facts={"title": "Puzzle night", "contact": "ID 202312345"},
        examples=[
            StyleExample("math-club", "Friendly note from 202312345", True),
            StyleExample("other-club", "Foreign style", True),
            StyleExample("math-club", "Unapproved private draft", False),
        ],
        model=model,
    )
    assert draft.state == "draft"
    assert draft.subject is not None if draft_type is DraftType.SPONSOR_EMAIL else draft.subject is None
    assert model.prompt is not None
    payload = json.loads(model.prompt.user)
    assert payload["verified_event_facts"]["contact"] == "ID [AUB_ID]"
    assert payload["style_examples"] == ["Friendly note from [AUB_ID]"]


def test_missing_title_and_whatsapp_type_are_rejected() -> None:
    poster = DraftRequest(club_id="math-club", event_id="ev-puzzle", draft_type=DraftType.POSTER_TEXT)
    with pytest.raises(ValueError, match="title"):
        draft_template(poster, event_facts={}, examples=[], model=FakeModel())
    whatsapp = DraftRequest(club_id="math-club", event_id="ev-puzzle", draft_type=DraftType.WHATSAPP_ANNOUNCEMENT)
    with pytest.raises(ValueError, match="WhatsApp"):
        draft_template(whatsapp, event_facts={"title": "Puzzle night"}, examples=[], model=FakeModel())
