"""What still stops a plan from being approved (D-276, F-530).

A plan can be approved only when the OSA proposal can be filled in full and no rule is left as an open question.
The planner asks about these while planning (up to four grouped questions); whatever is still open is shown in the
"Before you approve" box, and Approve stays blocked until it is answered (or, for a rule, marked "ask OSA").

The student ID and phone are never stored (they are typed into the form by the person), and the adviser comes from
the club's setup, so they are not listed here.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from clubops.contracts.event import Admission, AttendanceRange, Audience, EventSpec, EventType, Funding
from clubops.contracts.knowhow import RequirementKind
from clubops.contracts.rules import Applicability, DerivedRequirement, RuleApplication, RuleVerdict
from clubops.redaction import redact

BEIRUT = ZoneInfo("Asia/Beirut")
ANSWERS = "Answers from the cabinet:"

# Event facts the OSA proposal requires (data/forms/osa_event_proposal_2026_2027.json), with the question to ask.
_FACTS: tuple[tuple[str, str, str], ...] = (
    ("title", "Event title", "What is the event's title?"),
    ("event_type", "Type of event", "What type of event is it (sport, lecture, workshop, trip...)?"),
    ("venue", "Venue", "Where will it take place?"),
    ("audience", "Who can come", "Is it for AUB students only, or are outside guests welcome?"),
    ("expected_attendance", "Expected attendance", "About how many people do you expect?"),
    ("admission", "Admission", "Is entry free or by ticket?"),
    ("funding", "Funding", "How are the costs covered (club account, sponsor, each person pays, no expenses)?"),
    ("has_catering", "Food or drinks", "Will the club provide food or drinks?"),
    ("needs_materials", "Tables, chairs or other materials", "Do you need tables, chairs, tents or other materials?"),
)


def time_unknown(start: datetime | None) -> bool:
    """A day with no time is recorded at 00:00 Beirut (planner prompt); the form needs the real start time."""
    if start is None:
        return True
    local = start.astimezone(BEIRUT)
    return local.hour == 0 and local.minute == 0


def missing_facts(spec: EventSpec) -> list[dict[str, Any]]:
    out = []
    if spec.start is None:
        out.append({"key": "start", "label": "Date and start time", "question": "What day and time does it start?"})
    elif time_unknown(spec.start):
        out.append({"key": "start", "label": "Start time", "question": "What time does it start?"})
    for key, label, question in _FACTS:
        if getattr(spec, key) in (None, []):
            out.append({"key": key, "label": label, "question": question})
    if spec.event_type is EventType.OTHER and not spec.event_type_other:
        out.append({"key": "event_type_other", "label": "Type of event", "question": "What kind of event is it?"})
    if spec.admission is Admission.TICKET and spec.ticket_price is None:
        out.append({"key": "ticket_price", "label": "Ticket price", "question": "How much is a ticket?"})
    if spec.has_catering and not spec.catering_items:
        out.append(
            {"key": "catering_items", "label": "Food items", "question": "Which food and drinks will be served?"}
        )
    return out


def for_osa(v: RuleVerdict) -> bool:
    """An open rule only OSA can settle: no question for the cabinet, only who to ask (F-538). The judge gives this
    when a date has passed or the cabinet's answer still leaves the rule open, so the cabinet is never asked again."""
    return v.verdict is Applicability.UNCERTAIN and not v.question and bool(v.ask)


def only_for_osa(d: DerivedRequirement, rules: RuleApplication) -> bool:
    open_ = [v for v in rules.verdicts if v.item_id in d.from_items and v.verdict is Applicability.UNCERTAIN]
    return d.uncertain and bool(open_) and all(for_osa(v) for v in open_)


def open_questions(rules: RuleApplication | None, statuses: dict[str, str]) -> list[dict[str, Any]]:
    """Approvals that are only an open question. Limits (restrictions) are warnings and never block (F-349)."""
    if rules is None:
        return []
    verdicts = {v.item_id: v for v in rules.verdicts}
    out = []
    for d in rules.requirements:
        req = d.requirement
        if not d.uncertain or req.kind is RequirementKind.RESTRICTION or only_for_osa(d, rules):
            continue
        if statuses.get(req.requirement_id, "needed") != "needed":  # marked "ask OSA" or "not needed"
            continue
        rule = next((verdicts[i] for i in d.from_items if i in verdicts and verdicts[i].question), None)
        row = {
            "key": req.requirement_id,
            "label": req.name,
            "question": rule.question if rule else f"Does this apply to the event: {req.name}?",
            "approval_id": req.requirement_id,
        }
        if rule is not None and rule.ask:
            row["ask"] = rule.ask
        out.append(row)
    return out


def blockers(
    spec: EventSpec,
    rules: RuleApplication | None,
    statuses: dict[str, str],
    history: list[PlanningAnswer] | None = None,
) -> list[dict[str, Any]]:
    facts = missing_facts(spec)
    for row in facts:
        if any(
            row["key"] in a.keys or question_identity(row["question"]) == question_identity(a.question)
            for a in history or []
        ):
            row["question"] = f"We saved your earlier reply. Please clarify this detail: {row['question']}"
    return facts + open_questions(rules, statuses)


def answered_tag(name: str) -> str:
    """How an answer names the approval it settles; the rule judge looks for exactly this (F-538)."""
    return "Q (about: " + " ".join(name.replace("(", " ").replace(")", " ").split())[:120] + "):"


class PlanningAnswer(BaseModel):
    """Private, persisted planning context. The description stays editable independently."""

    question: str
    answer: str
    keys: list[str] = Field(default_factory=list)
    approval: str | None = None

    @classmethod
    def recorded(cls, question: str, answer: str, keys: list[str], approval: str | None = None) -> PlanningAnswer:
        return cls(
            question=redact(question).text.strip(), answer=redact(answer).text.strip(), keys=keys, approval=approval
        )

    def line(self) -> str:
        tag = answered_tag(self.approval) if self.approval else "Q:"
        return f"{tag} {' '.join(self.question.split())}\nA: {' '.join(self.answer.split())}"


def question_identity(question: str) -> str:
    return " ".join(re.findall(r"\w+", question.casefold()))


def merge_answers(history: list[PlanningAnswer], new: list[PlanningAnswer]) -> list[PlanningAnswer]:
    """A correction to the same question replaces the old answer."""
    answers = {question_identity(row.question): row for row in [*history, *new] if row.answer}
    return list(answers.values())


def describe_answers(description: str, history: list[PlanningAnswer], extra: list[str] | None = None) -> str:
    """Render the complete Q&A for planning and rule judging, outside the description's storage limit."""
    lines = [*[answer.line() for answer in history], *(extra or [])]
    return description + f"\n{ANSWERS}\n" + "\n".join(lines) if lines else description


def answer_facts(spec: EventSpec, history: list[PlanningAnswer]) -> EventSpec:
    """Record unambiguous replies to a single required fact without running another model call."""
    missing = {row["key"]: row["question"] for row in missing_facts(spec)}
    changes: dict[str, Any] = {}
    for row in history:
        if len(row.keys) != 1 or row.keys[0] not in missing:
            continue
        key = row.keys[0]
        text = question_identity(row.answer)
        if (
            key in {"has_catering", "needs_materials"}
            and text in {"yes", "no"}
            and question_identity(row.question).endswith(question_identity(missing[key]))
        ):
            changes[key] = text == "yes"
        elif key == "admission" and text in {"free", "free entry", "no charge", "ticket", "by ticket"}:
            changes[key] = Admission.TICKET if "ticket" in text else Admission.FREE
        elif key == "audience" and text in {
            "aub only",
            "aub students only",
            "aub and outside guests",
            "outside guests welcome",
        }:
            changes[key] = Audience.AUB_ONLY if "only" in text else Audience.AUB_AND_GUESTS
        elif key == "expected_attendance" and (match := re.fullmatch(r"(\d{1,5})(?: people)?", text)):
            number = int(match[1])
            if number:
                changes[key] = AttendanceRange(low=number, high=number)
        elif key == "funding":
            funding = {
                "no expenses": Funding.NO_EXPENSES,
                "each person pays": Funding.PARTICIPANTS_PAY,
                "each person pays for themselves": Funding.PARTICIPANTS_PAY,
            }.get(text)
            if funding is not None:
                changes[key] = [funding]
    return EventSpec.model_validate({**spec.model_dump(), **changes}) if changes else spec


def legacy_description(description: str) -> tuple[str, list[PlanningAnswer]]:
    """Read answers already stored inline by earlier versions."""
    original, marker, old = description.partition("\n" + ANSWERS + "\n")
    if not marker:
        return description, []
    entries = re.split(r"(?m)^Q(?: \(about: ([^\n]*)\))?: ", old)
    history = []
    for approval, body in zip(entries[1::2], entries[2::2], strict=True):
        question, separator, answer = body.partition("\nA: ")
        if separator:
            history.append(PlanningAnswer.recorded(question, answer, [], approval))
    return original, history
