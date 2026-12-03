"""Questions the planner can ask and open details to show with the finished plan.

The student ID and phone are never stored (they are typed into the form by the person), and the adviser comes from
the club's setup, so they are not listed here.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from clubops.agent.rules_check import club_pays_nothing, waits_on_budget
from clubops.contracts.event import Admission, AttendanceRange, Audience, CabinetAnswer, EventSpec, EventType, Funding
from clubops.contracts.knowhow import RequirementKind
from clubops.contracts.rules import Applicability, DerivedRequirement, RuleApplication, RuleVerdict
from clubops.redaction import redact

BEIRUT = ZoneInfo("Asia/Beirut")
ANSWERS = "Answers from the cabinet:"
# EventSpec.assumed reason for an end the planner set itself (start + 2 h): a default, never a stated fact (F-621).
ASSUMED_END = "assumed two hours after the start; change it if wrong"

# Event facts the OSA proposal requires (data/forms/osa_event_proposal_2026_2027.json), with the question to ask.
_FACTS: tuple[tuple[str, str, str], ...] = (
    ("title", "Event title", "What is the event's title?"),
    ("event_type", "Type of event", "What type of event is it (sport, lecture, workshop, trip...)?"),
    ("venue", "Venue", "Where will it take place?"),
    (
        "audience",
        "Who can come",
        "Is it for AUB students only, are outside guests welcome, or is it only the club's cabinet?",
    ),
    ("expected_attendance", "Expected attendance", "About how many people do you expect?"),
    ("admission", "Admission", "Is entry free or by ticket?"),
    ("funding", "Funding", "How are the costs covered (club account, sponsor, each person pays, no expenses)?"),
    ("has_catering", "Food or drinks", "Will the club provide food or drinks?"),
    ("needs_materials", "Tables, chairs or other materials", "Do you need tables, chairs, tents or other materials?"),
)


BUDGET_QUESTION = "About how much will the club itself spend, in USD? Say 0 if a sponsor or someone else pays for all."


def fact_label(key: str) -> str:
    return next((label for k, label, _ in _FACTS if k == key), key.replace("has_", "").replace("_", " ").capitalize())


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
    # The club's own spending decides the $200 and $1,000 rules and the expense form. Without it each stayed its own
    # question, re-asked after "the club pays nothing" (F-676). One fact, asked once; 0 when a sponsor pays it all.
    if spec.funding and spec.estimated_budget is None and not club_pays_nothing(spec):
        out.append({"key": "estimated_budget", "label": "What the club spends", "question": BUDGET_QUESTION})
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


def open_questions(
    rules: RuleApplication | None, statuses: dict[str, str], answered: set[str] | None = None
) -> list[dict[str, Any]]:
    """Approvals that are only an open question. Limits (restrictions) are warnings and never block (F-349).
    One the cabinet already answered is never asked again, whatever the rule check made of the answer (F-548)."""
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
        if req.requirement_id in (answered or set()):
            continue
        waiting = [verdicts[i] for i in d.from_items if i in verdicts]
        waiting = [v for v in waiting if v.verdict is Applicability.UNCERTAIN]
        if waiting and all(waits_on_budget(v) for v in waiting):
            continue  # asked once as the fact "estimated_budget", not once per rule (F-676)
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


def asked(spec: EventSpec) -> set[str]:
    """Every point a cabinet answer covered: proposal fields and approval ids. None is asked again (F-594)."""
    return {k for x in spec.answers for k in (x.about, *x.keys) if k}


def planning_questions(
    spec: EventSpec, rules: RuleApplication | None, statuses: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    """What the planner may still ask: each point once. One asked and left open shows as "Not confirmed" (F-594)."""
    done = asked(spec)
    return [r for r in missing_facts(spec) if r["key"] not in done] + open_questions(rules, statuses or {}, done)


def answered_tag(name: str) -> str:
    """How answers given before F-548 named their approval inside the description; still read for older events."""
    return "Q (about: " + " ".join(name.replace("(", " ").replace(")", " ").split())[:120] + "):"


def with_answers(
    spec: EventSpec,
    answers: list[tuple[str, str]],
    about: list[str | None] | None = None,
    keys: list[list[str]] | None = None,
) -> EventSpec:
    """Keep each answer whole with its question in the event's own list, never inside the description (F-531, F-548).

    The description was capped at 2000 characters, so each round cut off earlier answers and the judge's date line
    cut off the newest; an edit of the description could drop them all. `about` is the requirement_id of the
    approval an answer settles (F-538): a newer answer about the same thing replaces the older. `keys` are all the
    points a grouped question covered, so none of them is asked again (F-594)."""
    names = about or [None] * len(answers)
    covered = keys or [[] for _ in answers]
    new = [
        CabinetAnswer(question=redact(q).text.strip()[:400], answer=redact(a).text.strip()[:1000], about=n, keys=k[:20])
        for (q, a), n, k in zip(answers, names, covered, strict=True)
        if a.strip() and q.strip()
    ]
    if not new:
        return spec
    replaced = {(x.about or x.question) for x in new}
    kept = [x for x in spec.answers if (x.about or x.question) not in replaced]
    return spec.model_copy(update={"answers": [*kept, *new][-40:], "revision": spec.revision + 1})


def answers_text(spec: EventSpec) -> str:
    """The answers as the models read them; empty when there are none."""
    if not spec.answers:
        return ""
    return ANSWERS + "".join(
        f"\n{f'Q (about: {x.about}):' if x.about else 'Q:'} {x.question}\nA: {x.answer}" for x in spec.answers
    )


def migrate_inline_answers(spec: EventSpec, rules: RuleApplication | None) -> EventSpec:
    """Recover older answers before edits replace the event description."""
    original, marker, old = (spec.description or "").partition("\n" + ANSWERS + "\n")
    if not marker:
        return spec
    approvals = {
        answered_tag(row.requirement.name): row.requirement.requirement_id
        for row in (rules.requirements if rules else [])
    }
    entries = re.split(r"(?m)^Q(?: \(about: ([^\n]*)\))?: ", old)
    updated = spec
    existing = {answer.about or question_identity(answer.question) for answer in spec.answers}
    for name, body in zip(entries[1::2], entries[2::2], strict=True):
        question, separator, answer = body.partition("\nA: ")
        approval = approvals.get(f"Q (about: {name}):") if name else None
        if separator and (approval or question_identity(question)) not in existing:
            updated = with_answers(updated, [(question, answer)], [approval])
    return updated.model_copy(update={"description": original or None, "revision": spec.revision})


def question_identity(question: str) -> str:
    return " ".join(re.findall(r"\w+", question.casefold()))


def answer_fact(spec: EventSpec, key: str, question: str, answer: str) -> EventSpec:
    """Record an unambiguous reply to one still-missing proposal field."""
    missing = {row["key"]: row["question"] for row in missing_facts(spec)}
    if key not in missing:
        return spec
    text = question_identity(answer)
    changes: dict[str, Any] = {}
    if (
        key in {"has_catering", "needs_materials"}
        and text in {"yes", "no"}
        and question_identity(question).endswith(question_identity(missing[key]))
    ):
        changes[key] = text == "yes"
    elif key == "admission" and text in {"free", "free entry", "no charge", "ticket", "by ticket"}:
        changes[key] = Admission.TICKET if "ticket" in text else Admission.FREE
    elif key == "audience" and text in {
        "aub only",
        "aub students only",
        "aub and outside guests",
        "outside guests welcome",
        "only the club s cabinet",
        "only the cabinet",
    }:
        changes[key] = (
            Audience.CABINET_ONLY
            if "cabinet" in text
            else Audience.AUB_ONLY
            if "only" in text
            else Audience.AUB_AND_GUESTS
        )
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
