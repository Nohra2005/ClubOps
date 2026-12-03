"""Fill the versioned OSA proposal from confirmed event, club and requester facts."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from clubops.contracts.common import Origin, SourceKind, SourceRef
from clubops.contracts.event import CLUB_PAYS_NOTHING, Admission, Audience, EventSpec, Funding, Speaker
from clubops.contracts.forms import (
    AttachmentKind,
    AttachmentNeed,
    DraftProposalRequest,
    FieldAnswer,
    FormField,
    ProposalDraft,
)


def _source(kind: SourceKind, source_id: str, locator: str) -> SourceRef:
    return SourceRef(kind=kind, source_id=source_id, locator=locator, observed_at=datetime.now(UTC))


def _day(moment: datetime) -> str:
    return f"{moment.strftime('%A')} {moment.day} {moment.strftime('%B %Y')}"


def _description(spec: EventSpec) -> str | None:
    """Q18 from the event's current facts, so later answers and edits show and the first typed words (which may name
    an old date) never do (F-622). Only facts ClubOps holds: an assumed end is left out, nothing is added; what happens
    at the event comes from `activities`, which never names a date, time, place or number (F-624)."""
    kind = spec.event_type_other or (spec.event_type.value.replace("_", " ") if spec.event_type else None)
    head = [f" a {kind}" if kind else ""]
    if spec.start:
        head.append(f" on {_day(spec.start)}, {spec.start.strftime('%H:%M')}")
        if spec.end and "end" not in spec.assumed:
            other_day = f"{_day(spec.end)}, " if spec.end.date() != spec.start.date() else ""
            head.append(f" to {other_day}{spec.end.strftime('%H:%M')}")
    if spec.venue and spec.venue.name:
        head.append(f", at {spec.venue.name}" if spec.start else f" at {spec.venue.name}")
    crowd = []
    if spec.audience:
        crowd.append(
            {
                Audience.AUB_AND_GUESTS: "for AUB students and guests",
                Audience.CABINET_ONLY: "for the club's cabinet only",
            }.get(spec.audience, "for AUB students only")
        )
    if spec.expected_attendance:
        n = spec.expected_attendance
        crowd.append(f"about {n.low if n.low == n.high else f'{n.low}-{n.high}'} people")
    entry = {Admission.FREE: "Free entry."}.get(spec.admission) if spec.admission else None
    if spec.ticket_price:
        entry = f"Tickets {spec.ticket_price.amount} {spec.ticket_price.currency}."
    parts = [
        f"{spec.title or 'The event'}:{''.join(head)}." if "".join(head) else None,
        # What happens, as the planner wrote it from the latest words; it holds no date, time, place or number (F-624).
        spec.activities.rstrip(".") + "." if spec.activities else None,
        f"{', '.join(crowd)}.".capitalize().replace("aub", "AUB") if crowd else None,
        entry,
        # A part not given is named, never shown as "()" (F-648).
        "Speakers: "
        + "; ".join(_name(s) + (f" ({s.topic.strip()})" if s.topic.strip() else "") for s in spec.speakers)
        + "."
        if spec.speakers
        else None,
        f"Food and drinks: {', '.join(spec.catering_items)}." if spec.catering_items else None,
        "Prizes are given." if spec.has_prizes else None,
        "Items are sold." if spec.has_sales else None,
    ]
    return " ".join(p for p in parts if p) or None


def _event_value(spec: EventSpec, field: FormField) -> str | list[str] | None:
    name = field.source.removeprefix("event.")
    if name == "description":
        return _description(spec)
    if name == "catering.menu":
        return _menu(spec)
    value: Any = spec
    for part in name.split("."):  # "materials.tables", "catering.people": nested facts the cabinet gave (F-629)
        value = getattr(value, part, None)
    if value is None or value == []:
        return None
    if name in {"start", "end"}:
        return str(value.date().isoformat() if field.type.value == "date" else value.strftime("%H:%M"))
    if name == "venue":
        return value.name or None
    if name == "expected_attendance":
        return str(value.low) if value.low == value.high else f"{value.low}-{value.high}"
    if name == "ticket_price":
        return f"{value.amount} {value.currency}"
    if name == "sdgs":
        # Only the form's own choice text; a number with no choice is dropped, never written as "" (F-629).
        picked = [choice for n in value for choice in field.choices if choice.startswith(f"SDG {n}:")]
        return picked or None
    if name == "catering_items":
        suppliers = spec.catering.suppliers if spec.catering else []
        return ", ".join(value) + (f" (from {', '.join(suppliers)})" if suppliers else "")
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if name == "catering.price_per_person":
        return f"{value.amount} {value.currency}"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if name == "funding":
        return _funding(value, field.choices)
    if isinstance(value, list):
        return _choices(value, field.choices)
    if isinstance(value, StrEnum):
        return _choice(value, field.choices)
    return str(value)


def _menu(spec: EventSpec) -> str | None:
    """Q44 asks "Caterer - Menu": the suppliers and items the cabinet gave, a missing half named (F-629)."""
    suppliers = ", ".join(spec.catering.suppliers) if spec.catering else ""
    if not suppliers and not spec.catering_items:
        return None
    return f"{suppliers or 'caterer not given'} - {', '.join(spec.catering_items) or 'menu not given'}"


def _funding(value: list[Funding], choices: list[str]) -> list[str] | None:
    """'Each person pays for themselves' is not a form choice: the club covers nothing, so with no club source the
    form's answer is 'No expenses' (D-181)."""
    return _choices([f for f in value if f not in CLUB_PAYS_NOTHING] or [Funding.NO_EXPENSES], choices)


# Enum values whose words differ from the OSA form's choice text (F-620).
_FORM_WORDING: dict[StrEnum, str] = {
    Audience.AUB_AND_GUESTS: "AUB students and Non-AUB students",
    Audience.CABINET_ONLY: "AUB students only",  # the cabinet are AUB students; the form has no narrower choice
    Funding.FACULTY_AID: "Faculty/Department Aid",
}


def _choice(value: StrEnum, choices: list[str]) -> str | None:
    """The form's exact choice text, or None so a person picks it: a value that is not a form choice is never written
    (F-620)."""
    wanted = _FORM_WORDING.get(value, value.value.replace("_", " ")).casefold()
    return next((choice for choice in choices if choice.casefold() == wanted), None)


def _choices(values: list[StrEnum], choices: list[str]) -> list[str] | None:
    picked = [_choice(v, choices) for v in values]
    return None if None in picked else [c for c in picked if c is not None]


def _profile_value(request: DraftProposalRequest, source: str) -> str | None:
    if source == "profile.form_name":
        return request.profile.form_name
    if source == "profile.adviser.name":
        adviser = request.profile.adviser
        name = f"{adviser.first_name} {adviser.last_name}".strip()
        return name if name.split()[0].rstrip(".").casefold() not in {"dr", "prof"} else " ".join(name.split()[1:])
    if source == "profile.adviser.aub_email":
        return str(request.profile.adviser.aub_email)
    return None


def _requester_value(request: DraftProposalRequest, source: str) -> str | None:
    seat = next((s for s in request.profile.cabinet if s.member_id == request.requester.member_id), None)
    if source == "requester.aub_id":
        return request.requester.aub_id.get_secret_value()
    if source == "requester.phone":
        return request.requester.phone.get_secret_value()
    if seat is None:
        return None
    if source == "requester.first_name":
        return seat.person.first_name
    if source == "requester.last_name":
        return seat.person.last_name
    if source == "requester.role":
        return seat.role.value.replace("_", " ").title()
    if source == "requester.aub_email":
        return str(seat.person.aub_email)
    return None


_ATTACHMENTS = {
    "attachment.speaker_cv": AttachmentKind.SPEAKER_CV,
    "attachment.guest_list": AttachmentKind.GUEST_LIST,
    "attachment.poster": AttachmentKind.POSTER,
    "attachment.expense_form": AttachmentKind.EXPENSE_FORM,
    "attachment.funding_confirmation": AttachmentKind.FUNDING_CONFIRMATION,
}


def _name(s: Speaker) -> str:
    return f"{s.first_name.strip()} {s.last_name.strip()}".strip() or "name not given"


def _speakers(spec: EventSpec) -> str | None:
    """Q21 asks for each speaker's name, nationality and subject as well as a CV: the words go on the tab, every
    part kept, a missing part named so a person fills it (F-623)."""
    rows = []
    for s in spec.speakers:
        rows.append(
            f"{_name(s)}, {s.nationality.strip() or 'nationality not given'}, {s.topic.strip() or 'subject not given'}"
        )
    return "; ".join(rows) or None


def _speakers_open(spec: EventSpec) -> bool:
    """A recorded speaker misses a part Q21 asks for, exactly the parts `_speakers` names as not given: the row is
    not answered yet, so it must not count as filled (F-648)."""
    return any(_name(s) == "name not given" or not s.nationality.strip() or not s.topic.strip() for s in spec.speakers)


def _never_asked(spec: EventSpec, name: str) -> tuple[str | None, str] | None:
    """Q48 and Q52 are never asked (F-632). With one caterer or none and no partner club, the plain answer is "No",
    shown as a default to check; otherwise only a person knows, and the note says why."""
    if name == "catering.needs_second_option":
        if spec.catering is not None and len(spec.catering.suppliers) > 1:
            return None, "You named more than one caterer: say whether the second one is an additional option."
        return "No", "No second caterer was named, so no second option. Change it if wrong."
    if name == "catering.shared_with":
        if spec.collaborating_clubs:
            clubs = ", ".join(spec.collaborating_clubs)
            return None, f"You plan this with {clubs}: list the clubs that split the catering cost, or say No."
        return "No", "No partner club was recorded, so the cost is not shared. Change it if wrong."
    return None


# Why a value is empty or what to check, for the person reading the tab (F-632).
NEVER_STORED_NOTE = "ClubOps never stores student IDs or phone numbers. Type it straight into the OSA form."
MISSING_NOTE = "ClubOps does not know this yet. Type it here, or add it with Edit details and rebuild the plan."
GUESSED_NOTE = "Chosen by ClubOps from the event's words: check or change"
CV_NOTE = "Attach each speaker's CV on the OSA form: ClubOps cannot upload files."
SPEAKER_GAP_NOTE = (
    'Not finished: replace each "not given" with the speaker\'s real detail (edit this answer). ' + CV_NOTE
)


# A file question that also asks for words: the words the app knows, beside the file a person attaches.
FILE_WITH_TEXT = {"attachment.speaker_cv": _speakers}
# Whether those words still miss a part the question asks for: the row then counts as one to fill (F-648).
FILE_TEXT_OPEN = {"attachment.speaker_cv": _speakers_open}


def draft_proposal(request: DraftProposalRequest) -> ProposalDraft:
    """Return a reviewable draft; unknown values and required files remain pending."""
    spec = request.spec
    answers: dict[str, FieldAnswer] = {}
    attachments: list[AttachmentNeed] = []
    for field in request.template.fields:
        if field.source.startswith("attachment."):
            kind = _ATTACHMENTS.get(field.source)
            if kind is not None:
                attachments.append(AttachmentNeed(field_id=field.field_id, kind=kind, ready=False))
            words = FILE_WITH_TEXT.get(field.source)
            text = words(spec) if words else None
            if text is not None:
                said = _source(SourceKind.USER_INPUT, spec.event_id, "event.speakers")
                told = SPEAKER_GAP_NOTE if FILE_TEXT_OPEN[field.source](spec) else CV_NOTE
                answers[field.field_id] = FieldAnswer(value=text, origin=Origin.STATED, sources=[said], note=told)
            continue
        note: str | None = None
        if field.source.startswith("event."):
            value = _event_value(spec, field)
            # A value the planner set itself (assumed end, "not needed" no) is a default for a person to check (F-621).
            origin = Origin.DEFAULT if field.source.removeprefix("event.") in spec.assumed else Origin.STATED
            origin = Origin.COMPUTED if field.source == "event.description" else origin
            # SDGs are the model's reading of what the event works toward, never the cabinet's words (F-629).
            origin = Origin.INFERRED if field.source == "event.sdgs" else origin
            note = spec.assumed.get(field.source.removeprefix("event.")) if origin is Origin.DEFAULT else None
            asked = value is not None or not spec.has_catering
            default = None if asked else _never_asked(spec, field.source.removeprefix("event."))
            if default is not None:
                value, note = default
                origin = Origin.DEFAULT if value is not None else origin
            source = _source(SourceKind.USER_INPUT, spec.event_id, field.source)
        elif field.source.startswith("profile."):
            value = _profile_value(request, field.source)
            origin = Origin.RETRIEVED
            source = _source(SourceKind.USER_INPUT, request.profile.club_id, field.source)
        elif field.source.startswith("requester."):
            value = _requester_value(request, field.source)
            origin = Origin.STATED
            source = _source(SourceKind.USER_INPUT, request.requester.member_id, field.source)
        else:
            value = None
            origin = Origin.STATED
            source = None
        if field.source in {"requester.aub_id", "requester.phone"} and not value:
            note = NEVER_STORED_NOTE
        answers[field.field_id] = FieldAnswer(
            value=value,
            origin=origin,
            sources=[source] if source is not None and value is not None else [],
            note=note or (MISSING_NOTE if value is None else GUESSED_NOTE if origin is Origin.INFERRED else None),
        )
    return ProposalDraft(
        form_id=request.template.form_id,
        form_version=request.template.version,
        event_id=spec.event_id,
        spec_revision=spec.revision,
        answers=answers,
        attachments=attachments,
    )
