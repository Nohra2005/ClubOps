"""What still stops a plan from being approved (D-276, F-530).

A plan can be approved only when the OSA proposal can be filled in full and no rule is left as an open question.
The planner asks about these while planning (up to four grouped questions); whatever is still open is shown in the
"Before you approve" box, and Approve stays blocked until it is answered (or, for a rule, marked "ask OSA").

The student ID and phone are never stored (they are typed into the form by the person), and the adviser comes from
the club's setup, so they are not listed here.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from clubops.contracts.event import Admission, EventSpec, EventType
from clubops.contracts.knowhow import RequirementKind
from clubops.contracts.rules import Applicability, DerivedRequirement, RuleApplication, RuleVerdict
from clubops.redaction import redact

BEIRUT = ZoneInfo("Asia/Beirut")
MAX_DESCRIPTION = 2000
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


def blockers(spec: EventSpec, rules: RuleApplication | None, statuses: dict[str, str]) -> list[dict[str, Any]]:
    return missing_facts(spec) + open_questions(rules, statuses)


def answered_tag(name: str) -> str:
    """How an answer names the approval it settles; the rule judge looks for exactly this (F-538)."""
    return "Q (about: " + " ".join(name.replace("(", " ").replace(")", " ").split())[:120] + "):"


def with_answers(spec: EventSpec, answers: list[tuple[str, str]], about: list[str | None] | None = None) -> EventSpec:
    """Keep each answer with its question inside the event, so a bare "no" still says what it answers (F-531).

    `about` names the approval a "Before you approve" answer settles, written as "Q (about: <name>):", so the rule
    judge knows which rule was answered and sends it to OSA instead of asking the cabinet again (F-538).
    The answers stay when the plan is rebuilt; the description is shortened, never the answers."""
    names = about or [None] * len(answers)
    lines = "".join(
        f"\n{answered_tag(n) if n else 'Q:'} {redact(q).text.strip()}\nA: {redact(a).text.strip()}"
        for (q, a), n in zip(answers, names, strict=True)
        if a.strip()
    )
    if not lines:
        return spec
    head = "" if ANSWERS in (spec.description or "") else "\n" + ANSWERS
    block = (head + lines)[: MAX_DESCRIPTION - 1]
    base = (spec.description or "")[: MAX_DESCRIPTION - len(block)]
    return spec.model_copy(update={"description": base + block, "revision": spec.revision + 1})
