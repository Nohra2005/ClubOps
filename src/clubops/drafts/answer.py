"""The model writes only the words of a draft; the app fills in everything else (D-299, F-602).

Asking the model for a whole ``Draft`` failed on the live site for every draft type: providers are sent the
answer shape without "or null" (F-162), so a real model filled ``subject`` for a WhatsApp message or a poster,
and the contract refused it; it also had to copy back the event id, type and template version exactly. Now
the model answers ``DraftText`` (subject and body) and the app builds the ``Draft`` from the request, so those
mismatches cannot happen. One unusable answer is retried once inside the same per-plan cap.
"""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from clubops.capabilities.runner import CapabilityError, Usage
from clubops.contracts.common import ErrorCode
from clubops.contracts.drafts import EMAIL_TYPES, Draft, DraftRequest
from clubops.model import Budget, ModelRequest

# A draft answer is short, but a thinking model spends part of the answer limit before it writes (F-602):
# 800 tokens cut real drafts off. 2000 output tokens stay far below the $0.05 cap at the deployed prices.
DRAFT_TOKENS = 2000


class DraftText(BaseModel):
    """What the model writes. Extra fields a model adds (event_id, state...) are ignored, not refused."""

    model_config = ConfigDict(extra="ignore")
    subject: str | None = Field(default=None, description="email subject line; only for emails")
    body: str = Field(description="the full draft text")


class DraftModel(Protocol):
    def complete(
        self, request: ModelRequest, output: type[DraftText], budget: Budget | None = None
    ) -> tuple[DraftText, Usage]: ...


def write_draft_text(
    request: DraftRequest,
    prompt: ModelRequest,
    model: DraftModel,
    budget: Budget | None,
    *,
    title: str,
) -> Draft:
    """Ask once, retry one unusable answer if the cap allows, and build the Draft from the request."""
    try:
        answer, _ = model.complete(prompt, DraftText, budget)
    except CapabilityError as err:
        no_room = budget is not None and (budget.steps >= budget.max_steps or budget.spent_usd >= budget.max_usd)
        if err.code is not ErrorCode.MALFORMED_MODEL_OUTPUT or no_room:
            raise
        answer, _ = model.complete(prompt, DraftText, budget)  # the one retry
    body = answer.body.strip()
    if not body:
        raise CapabilityError(ErrorCode.MALFORMED_MODEL_OUTPUT, "the model wrote an empty draft")
    subject: str | None = None
    if request.draft_type in EMAIL_TYPES:
        subject = (answer.subject or "").strip() or f"Sponsorship request: {title}"
        subject = subject[:200]
    return Draft(
        event_id=request.event_id,
        draft_type=request.draft_type,
        template_version=prompt.prompt_version,
        subject=subject,
        body=body[:5000],
    )
