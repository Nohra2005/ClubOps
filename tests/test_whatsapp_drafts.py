from __future__ import annotations

import json

import pytest

from clubops.capabilities.runner import Usage
from clubops.contracts.drafts import DraftRequest, DraftType
from clubops.drafts.answer import DraftText
from clubops.drafts.whatsapp import StyleExample, draft_event_messages, draft_whatsapp
from clubops.model import ModelRequest


class FakeModel:
    def __init__(self) -> None:
        self.prompt: ModelRequest | None = None

    def complete(
        self, request: ModelRequest, output: type[DraftText], budget: object = None
    ) -> tuple[DraftText, Usage]:
        self.prompt = request
        return output(body="See you there!"), Usage()


def test_whatsapp_uses_only_approved_examples_from_this_club_and_redacts() -> None:
    model = FakeModel()
    draft = draft_whatsapp(
        DraftRequest(club_id="math-club", event_id="ev-example", draft_type=DraftType.WHATSAPP_ANNOUNCEMENT),
        event_facts={"title": "Puzzle night", "contact": "ID 202312345"},
        examples=[
            StyleExample("math-club", "Hey team! My ID 202312345", True),
            StyleExample("running-club", "Run with us!", True),
            StyleExample("math-club", "private draft", False),
        ],
        model=model,
    )
    assert draft.state == "draft"
    assert (draft.event_id, draft.draft_type, draft.template_version) == (
        "ev-example",
        DraftType.WHATSAPP_ANNOUNCEMENT,
        "whatsapp-style-2",
    )
    assert model.prompt is not None
    payload = json.loads(model.prompt.user)
    assert payload["style_examples"] == ["Hey team! My ID [AUB_ID]"]
    assert payload["verified_event_facts"]["contact"] == "ID [AUB_ID]"
    assert "Run with us!" not in model.prompt.user
    assert "private draft" not in model.prompt.user


def test_whatsapp_requires_event_facts_and_matching_type() -> None:
    request = DraftRequest(club_id="math-club", event_id="ev-example", draft_type=DraftType.SPONSOR_EMAIL)
    with pytest.raises(ValueError, match="WhatsApp"):
        draft_whatsapp(request, event_facts={"title": "Puzzle night"}, examples=[], model=FakeModel())
    request = DraftRequest(club_id="math-club", event_id="ev-example", draft_type=DraftType.REMINDER_MESSAGE)
    with pytest.raises(ValueError, match="title"):
        draft_whatsapp(request, event_facts={}, examples=[], model=FakeModel())


def test_event_message_set_contains_announcement_and_reminder() -> None:
    drafts = draft_event_messages(
        "math-club",
        "ev-example",
        event_facts={"title": "Puzzle night"},
        examples=[],
        model=FakeModel(),
    )
    assert [draft.draft_type for draft in drafts] == [
        DraftType.WHATSAPP_ANNOUNCEMENT,
        DraftType.REMINDER_MESSAGE,
    ]
