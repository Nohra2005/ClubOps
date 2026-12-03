"""The Proposal tab: the OSA form filled from what the app already knows (J-12 drafter, issue #83).

Nothing is invented. The student ID and phone are never stored, so they stay empty for the person to type;
a missing adviser account leaves the adviser fields empty too.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from pydantic import SecretStr

from clubops.contracts.club import CabinetSeat, ClubProfile, Person, RequesterDetails
from clubops.contracts.common import CABINET_ROLES, Role
from clubops.contracts.event import EventSpec
from clubops.contracts.forms import DraftProposalRequest, FormTemplate
from clubops.contracts.rules import Applicability, RuleApplication
from clubops.drafts.proposal import FILE_TEXT_OPEN, FILE_WITH_TEXT, MISSING_NOTE, draft_proposal

# Relative to the working directory, like the rulebook: the image runs from /app and copies data/forms there.
TEMPLATE = Path("data/forms/osa_event_proposal_2026_2027.json")
_FALLBACK_ADVISER = Person(first_name="-", last_name="-", aub_email="none@invalid.example")
_BLANK_WHEN_NO_ADVISER = {"profile.adviser.name", "profile.adviser.aub_email"}
_AUB_EMAIL_FIELDS = {"requester.aub_email", "profile.adviser.aub_email"}
# What the person does when ClubOps cannot fill a row (F-632).
FILE_NOTE = "A file: attach it on the OSA form if it applies. ClubOps cannot upload files."
NO_ADVISER_NOTE = "This club has no adviser account yet. Add the adviser in Settings, or type the answer here."
# A words-and-file question the rules call for while its fact is empty: the fact the rule read (F-635).
_RULE_FACT = {"attachment.speaker_cv": "spec.speakers"}


def _speaker_note(quote: str) -> str:
    return (
        f'The rules found a speaker ("{quote}") but none is recorded. Type each speaker\'s name, nationality and '
        "subject here, and attach their CVs on the OSA form."
    )


NO_SDG_NOTE = "ClubOps chose no SDG for this event. Type the ones it works toward, or leave it empty (optional)."
NOT_AUB_NOTE = "The sign-in address is not an AUB e-mail. Type the AUB e-mail here."


def _person(name: str, email: str) -> Person:
    first, _, last = name.strip().partition(" ")
    return Person(first_name=first or "-", last_name=last, aub_email=email)


# Answers a person may not save on the server: the student ID and phone are never stored (see above).
NEVER_STORED = frozenset({"requester.aub_id", "requester.phone"})


def _rule_quote(applied: RuleApplication | None, fact: str | None) -> str | None:
    """The quote of a rule that applies because of ``fact`` (the model read it in the event's words), if any."""
    if applied is None or fact is None:
        return None
    hit = next((v for v in applied.verdicts if v.verdict is Applicability.APPLIES and fact in v.facts_used), None)
    return None if hit is None else hit.quote or "the event's words"


def editable_field(field_id: str) -> str | None:
    """Why a typed answer for this question cannot be kept, or None when it can (F-608)."""
    template = FormTemplate.model_validate(json.loads(TEMPLATE.read_text()))
    field = next((f for f in template.fields if f.field_id == field_id), None)
    if field is None or (field.source.startswith("attachment.") and field.source not in FILE_WITH_TEXT):
        return "That question is not on the OSA proposal form."
    if field.source in NEVER_STORED:
        return "ClubOps never stores student IDs or phone numbers. Type it straight into the OSA form."
    return None


def proposal_rows(
    spec: EventSpec,
    members: list[Any],
    requester_id: str,
    today: date,
    saved: dict[str, str] | None = None,
    *,
    applied: RuleApplication | None = None,
) -> list[dict[str, Any]]:
    """``members`` are the club's accounts (``api.security.Member``). Returns the rows the web tab shows.
    ``saved`` holds the answers people typed on the tab; each wins over the filled-in value. ``applied`` is the
    plan's rule check: a rule that applies because of a fact still empty keeps its question on the tab (F-635)."""
    saved = saved or {}
    template = FormTemplate.model_validate(json.loads(TEMPLATE.read_text()))
    adviser = next((m for m in members if m.role is Role.ADVISER), None)
    profile = ClubProfile(
        club_id=spec.club_id,
        form_name=spec.club_id.replace("-", " ").title(),
        adviser=_person(adviser.name, adviser.email) if adviser else _FALLBACK_ADVISER,
        cabinet=[
            CabinetSeat(role=m.role, member_id=m.member_id, person=_person(m.name, m.email), since=today)
            for m in members
            if m.role in CABINET_ROLES
        ],
        version=1,
    )
    # The drafter does not read the rule verdicts, so an empty application for this revision is enough.
    rules = RuleApplication(
        event_id=spec.event_id, spec_revision=spec.revision, rulebook=[], verdicts=[], requirements=[]
    )
    requester = RequesterDetails(member_id=requester_id, aub_id=SecretStr(""), phone=SecretStr(""))
    draft = draft_proposal(
        DraftProposalRequest(spec=spec, rules=rules, profile=profile, requester=requester, template=template)
    )
    rows: list[dict[str, Any]] = []
    for field in template.fields:
        # A row that only matters for another answer (tents, a second caterer...) is left out.
        cond = field.required_if
        if cond is not None:
            shown = draft.answers.get(cond.field_id)
            if shown is None or shown.value != cond.equals:
                continue
        answer = draft.answers.get(field.field_id)
        # Q21 with no speaker recorded stays on the tab to type when the rules quoted one: the planner can miss a
        # speaker the words describe (live L06, L08, F-635). With no such rule there is nothing to ask.
        found = _rule_quote(applied, _RULE_FACT.get(field.source)) if answer is None else None
        if answer is None and field.source in FILE_WITH_TEXT and found is None and field.field_id not in saved:
            continue
        speakerless = answer is None and field.source in FILE_WITH_TEXT
        if answer is None and not speakerless:  # a file with no words: listed so nobody forgets it (F-632)
            rows.append(
                {
                    "field_id": field.field_id,
                    "label": field.label,
                    "value": "",
                    "origin": "missing",
                    "file": True,
                    "editable": False,
                    "note": FILE_NOTE,
                }
            )
            continue
        value, note = (None, _speaker_note(found or "")) if answer is None else (answer.value, answer.note)
        if value in ("", []):
            value = None
        if adviser is None and field.source in _BLANK_WHEN_NO_ADVISER:
            value, note = None, NO_ADVISER_NOTE
        if field.source in _AUB_EMAIL_FIELDS and value is not None and "aub.edu" not in str(value):
            value, note = None, NOT_AUB_NOTE  # a sign-in address that is not an AUB one must not go into this field
        typed = field.field_id in saved and field.source not in NEVER_STORED
        if typed:
            value = saved[field.field_id].strip() or None
            note = None if value is not None else MISSING_NOTE
        # Q12 stays when ClubOps chose no SDG, so the cabinet can add them (F-637); other optional empty rows go.
        no_sdg = field.source == "event.sdgs" and value is None and not typed
        if no_sdg:
            note = NO_SDG_NOTE
        if cond is None and value is None and not field.required and not typed and not speakerless and not no_sdg:
            continue  # optional and empty
        # Words with a part not given ("name not given") are kept to edit but are not an answer yet (F-648).
        unfinished = not typed and answer is not None and field.source in FILE_TEXT_OPEN
        unfinished = unfinished and FILE_TEXT_OPEN[field.source](spec)
        row = {
            "field_id": field.field_id,
            "label": field.label,
            "value": "" if value is None else ", ".join(value) if isinstance(value, list) else value,
            "origin": "missing"
            if value is None or unfinished
            else "stated"
            if typed or answer is None
            else answer.origin.value,
            "editable": field.source not in NEVER_STORED,
        }
        note = note or (MISSING_NOTE if value is None else None)
        if note:
            row["note"] = note
        rows.append(row)
    return rows
