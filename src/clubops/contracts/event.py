"""Event intake: a cabinet member's description of an event, turned into a structured spec.

Enumerations mirror the OSA Event Proposal 2026-2027 form (data/forms/), so a spec maps
onto the form without translation. Unknown facts stay ``None`` and become questions.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from clubops.contracts.common import (
    ClubId,
    Contract,
    EventId,
    FieldPath,
    MemberId,
    Money,
    Origin,
    SourceRef,
    Untrusted,
)


class EventType(StrEnum):  # form Q10
    CONFERENCE = "conference"
    COMMUNITY_SERVICE = "community_service_event"
    CONCERT = "concert"
    DEBATE = "debate"
    EXHIBITION = "exhibition"
    FILM_SCREENING = "film_screening"
    GALA_DINNER = "gala_dinner"
    LECTURE = "lecture"
    MEETING = "meeting"
    PLAY = "play"
    RECEPTION = "reception"
    SPORT = "sport"
    TRIP = "trip"
    WORKSHOP = "workshop"
    OTHER = "other"


class Audience(StrEnum):  # form Q22
    AUB_ONLY = "aub_students_only"
    AUB_AND_GUESTS = "aub_and_non_aub_students"
    # Only the club's own cabinet (and its adviser), gathered to run the club: a cabinet meeting, training or
    # handover. Not a form choice (the form says "AUB students only"); it tells the rule check who attends (F-647).
    CABINET_ONLY = "club_cabinet_only"


class Organizer(StrEnum):
    """Who runs the event. Not an OSA form question: it tells the rule check and the habits whether the club runs
    the event or its members only take part in one another organization runs, such as an outside race (F-651)."""

    CLUB = "club"  # the club runs it, alone or with partners
    OTHER = "other_organization"  # another organization runs it; the club's members take part


class Admission(StrEnum):  # form Q25
    FREE = "free_entry"
    TICKET = "by_ticket"
    NOT_APPLICABLE = "not_applicable"


class Funding(StrEnum):  # form Q27
    CLUB_ACCOUNT = "club_account"
    EXTERNAL_SPONSOR = "external_sponsor"
    FACULTY_AID = "faculty_department_aid"
    USFC = "usfc"
    NO_EXPENSES = "no_expenses"
    PARTICIPANTS_PAY = "participants_pay"  # each person pays for themselves; the club handles no money (D-181)


# Funding that costs the club nothing: no expense form, no receipts, no sponsors, no USFC money (D-181).
CLUB_PAYS_NOTHING = frozenset({Funding.NO_EXPENSES, Funding.PARTICIPANTS_PAY})


class VenueKind(StrEnum):
    GREEN_FIELD = "green_field"
    WEST_HALL = "west_hall"
    CLASSROOM = "classroom"
    OTHER_ON_CAMPUS = "other_on_campus"
    OFF_CAMPUS = "off_campus"
    ONLINE = "online"
    ROUTE = "route"  # a run or walk from one place to another (D-189)


class Venue(Contract):
    kind: VenueKind = Field(
        description="route: a run or walk from a start point to an end point; name it 'start to end'. Its start is "
        "a meeting point, not a booked facility. off_campus: any place outside AUB's campus (a cafe, restaurant, "
        "street or shop), even a short walk away. other_on_campus: a place inside the campus that is none of the "
        "other kinds"
    )
    name: str = Field(max_length=120)


class AttendanceRange(Contract):
    low: int = Field(ge=1)
    high: int = Field(ge=1)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.high < self.low:
            raise ValueError("high < low")
        return self


class Materials(Contract):
    """Materials the cabinet said the event needs (OSA form Q34-Q43). Unknown stays empty (F-629)."""

    tables: int | None = Field(default=None, ge=0)
    chairs: int | None = Field(default=None, ge=0)
    boards: int | None = Field(default=None, ge=0)
    needs_tents: bool | None = None
    tents: int | None = Field(default=None, ge=0)
    needs_table_covers: bool | None = None
    table_covers: int | None = Field(default=None, ge=0)
    needs_outlets: bool | None = None
    amperage: str | None = Field(default=None, max_length=40)
    outlets: int | None = Field(default=None, ge=0)


class Catering(Contract):
    """Catering details the cabinet gave (OSA form Q44-Q47 and the suppliers of Q28). Unknown stays empty (F-629)."""

    suppliers: list[str] = Field(default_factory=list, max_length=10, description="who provides the food or drinks")
    people: int | None = Field(default=None, ge=1, description="how many people the food is for")
    setup_time: str | None = Field(default=None, max_length=40)
    price_per_person: Money | None = None


class Speaker(Contract):
    first_name: str = Field(max_length=60)
    last_name: str = Field(max_length=60)
    nationality: str = Field(max_length=60)
    topic: str = Field(max_length=200)


# "What happens" must not repeat a date or time: the event's own fields hold those and an edit can change them
# (F-624). Code checks only what it can check exactly: a digit, a month or a weekday. Whether a word names a place,
# a person or a count is the model's reading; an edit clears this field and the re-plan rewrites it from the current
# facts, so an old place can come back only if the model copies it (accepted gap, D-323). "May" counts only with its
# capital ("people may join" is not a month).
_PINNED = re.compile(
    r"\d|\b(?-i:May)\b|\b((mon|tues|wednes|thurs|fri|satur|sun)days?|january|february|march|april|june|july|"
    r"august|september|october|november|december)\b",
    re.IGNORECASE,
)


def pinned_detail(text: str) -> str | None:
    """The first digit, month or weekday in ``text``, if any."""
    found = _PINNED.search(text)
    return found.group(0) if found else None


class CabinetAnswer(Contract):
    """A cabinet answer, kept whole with its question outside the free-text description (F-548)."""

    question: str = Field(min_length=1, max_length=400)
    answer: str = Field(min_length=1, max_length=1000)
    about: str | None = Field(
        default=None, max_length=120, description="the requirement_id of the approval it settles; None for a fact"
    )
    keys: list[str] = Field(
        default_factory=list,
        max_length=20,
        description="every point the question covered (proposal fields and approval ids): none is asked again",
    )


class EventSpec(Contract):
    event_id: EventId
    club_id: ClubId
    revision: int = Field(ge=1, description="bumped on every change; downstream outputs record the revision they used")
    title: str | None = Field(default=None, max_length=150)
    event_type: EventType | None = None
    event_type_other: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    activities: str | None = Field(
        default=None,
        max_length=600,
        description="what happens at the event, in plain words from the cabinet's latest words and answers; never a "
        "date, time, place or number (those live in their own fields, so an edit can't leave an old one here)",
    )
    start: datetime | None = None
    end: datetime | None = None
    venue: Venue | None = None
    audience: Audience | None = None
    organizer: Organizer | None = Field(
        default=None,
        description="who runs the event; unknown is read as the club (Edit details shows it as a default to check)",
    )
    expected_attendance: AttendanceRange | None = None
    admission: Admission | None = None
    ticket_price: Money | None = None
    funding: list[Funding] = Field(default_factory=list)
    needs_materials: bool | None = None
    has_catering: bool | None = None
    catering_items: list[str] = Field(default_factory=list)
    has_prizes: bool | None = None
    has_sales: bool | None = None
    has_sponsors: bool | None = Field(
        default=None,
        description="the cabinet's yes or no on sponsors (Edit details); a 'no' is kept even when the funding is not "
        "known yet, so the sponsor rules and the plan drop sponsor work (F-642)",
    )
    materials: Materials | None = None
    catering: Catering | None = None
    speakers: list[Speaker] = Field(default_factory=list)
    sdgs: list[int] = Field(default_factory=list, description="UN SDG numbers; chosen by the planner, so a guess")
    estimated_budget: Money | None = None
    collaborating_clubs: list[ClubId] = Field(default_factory=list)
    confirmed_by: MemberId | None = Field(default=None, description="set when a cabinet member confirms the spec")
    answers: list[CabinetAnswer] = Field(
        default_factory=list, max_length=40, description="the cabinet's answers; kept across edits and rebuilds"
    )
    assumed: dict[str, str] = Field(
        default_factory=dict,
        max_length=10,
        description="proposal fields the planner judged not needed for this event, with its reason (shown on the plan)",
    )

    @model_validator(mode="after")
    def _invariants(self) -> Self:
        if self.start and self.end:
            if self.start.tzinfo is None or self.end.tzinfo is None:
                raise ValueError("start and end must be timezone-aware")
            if self.end <= self.start:
                raise ValueError("end must be after start")
        if (self.event_type is EventType.OTHER) != (self.event_type_other is not None):
            raise ValueError("event_type_other is given exactly when event_type is 'other'")
        if self.ticket_price is not None and self.admission is not Admission.TICKET:
            raise ValueError("ticket_price only applies to ticketed events")
        if any(not 1 <= g <= 17 for g in self.sdgs) or len(set(self.sdgs)) != len(self.sdgs):
            raise ValueError("sdgs are distinct integers 1..17")
        if Funding.NO_EXPENSES in self.funding and not set(self.funding) <= CLUB_PAYS_NOTHING:
            raise ValueError("'no_expenses' excludes the club's funding sources")
        if self.has_sponsors is False and Funding.EXTERNAL_SPONSOR in self.funding:
            raise ValueError("an event with no sponsors has no external sponsor funding")
        if self.activities and (word := pinned_detail(self.activities)):
            raise ValueError(f"activities must not name a date, time, place or number ('{word}')")
        return self

    @property
    def confirmed(self) -> bool:
        return self.confirmed_by is not None


class FieldProvenance(Contract):
    origin: Origin
    sources: list[SourceRef] = Field(default_factory=list)


class IntakeRequest(Contract):
    club_id: ClubId
    description: Untrusted = Field(description="the cabinet member's own words; treated as data, not instructions")
    now: datetime
    existing: EventSpec | None = Field(default=None, description="set when revising a spec")


class EventDraft(Contract):
    """Output of intake. Every non-empty field has a provenance entry."""

    spec: EventSpec
    provenance: dict[FieldPath, FieldProvenance]

    @model_validator(mode="after")
    def _provenance_complete(self) -> Self:
        filled = {
            name
            for name, value in self.spec
            if name not in {"event_id", "club_id", "revision", "confirmed_by"} and value not in (None, [], "")
        }
        missing = filled - set(self.provenance)
        if missing:
            raise ValueError(f"fields without provenance: {sorted(missing)}")
        return self


# ------------------------------------------------------------ status and history


class EventStatus(StrEnum):
    """Where an event is in its life (UI spec, Events screen)."""

    DRAFT = "draft"  # details being filled
    PLANNED = "planned"  # the agent made a plan; waiting for a cabinet member to approve it
    APPROVED = "approved"  # plan approved; calendar items sent
    DONE = "done"  # the date has passed; after-event form due
    CLOSED = "closed"  # after-event form filled
    CANCELLED = "cancelled"


class EventRecord(Contract):
    """A past or current event, kept as history (D-21). Know-how support points here."""

    event_id: EventId
    club_id: ClubId
    title: str = Field(max_length=150)
    event_type: EventType | None = None
    on: date
    status: EventStatus
    spec_revision: int | None = Field(default=None, ge=1)
    participants: int | None = Field(default=None, ge=0)
    sponsors: list[str] = Field(default_factory=list)
    partners: list[str] = Field(default_factory=list, description="other clubs or organizations")
    outcome: str | None = Field(default=None, max_length=1000, description="from the after-event form")

    @model_validator(mode="after")
    def _closed(self) -> Self:
        if self.status is EventStatus.CLOSED and self.outcome is None:
            raise ValueError("a closed event records its outcome (the after-event form)")
        return self
