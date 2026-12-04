"""Backend objects -> the screen shapes in the UI spec (web/src/api/types.ts). Plain dicts, JSON-ready.

The capability contracts stay as they are; these are HTTP view models only. Where the backend has no
data yet (proposal answers before T-16), the field is empty,
never made up.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from clubops.agent.readiness import ASSUMED_END, fact_label, missing_facts, only_for_osa
from clubops.agent.rules_judge import every_event
from clubops.api.store import PlannedEvent, UploadRecord
from clubops.contracts.calendar import CalendarItem
from clubops.contracts.common import Role, SourceKind, SourceRef
from clubops.contracts.drafts import Draft, DraftType
from clubops.contracts.event import CLUB_PAYS_NOTHING, Audience, EventRecord, EventSpec, Funding, Organizer
from clubops.contracts.knowhow import (
    ItemStatus,
    Kind,
    KnowHowItem,
    KnowHowProposal,
    RelationshipDetails,
    RequirementKind,
    RuleDetails,
    Scope,
)
from clubops.contracts.planning import PlanTask, TaskState
from clubops.contracts.rules import Applicability, DerivedRequirement, RuleVerdict
from clubops.knowhow.store import AUTO_MEMBER

BEIRUT = ZoneInfo("Asia/Beirut")

_KIND = {
    SourceKind.DOCUMENT: "document",
    SourceKind.FORM: "document",
    SourceKind.EMAIL: "email",
    SourceKind.RETROSPECTIVE: "debrief",
}
_AUTHORITY = {
    SourceKind.DOCUMENT: "official_document",
    SourceKind.FORM: "official_document",
    SourceKind.EMAIL: "office_email",
    SourceKind.USER_INPUT: "stated_by_president",
}


_NAMED = {
    SourceKind.EMAIL: "E-mail",
    SourceKind.USER_INPUT: "Told to ClubOps",
    SourceKind.CHAT_MESSAGE: "Chat message",
    SourceKind.RETROSPECTIVE: "After-event notes",
    SourceKind.INTERVIEW: "Interview",
    SourceKind.EVENT_LOG: "Event log",
    SourceKind.FORM: "Form",
    SourceKind.DOCUMENT: "Document",
}


def label(ref: SourceRef) -> str:
    """What the source chip says. Never an internal id such as "gmail/1a1c..." (F-534): with no locator, the kind of
    source and its day."""
    if ref.locator:
        return ref.locator
    return f"{_NAMED.get(ref.kind, 'Note')}, {ref.observed_at.astimezone(BEIRUT):%d %b %Y}"


def source(item: KnowHowItem, ref: SourceRef | None = None) -> dict[str, Any]:
    ref = ref or item.sources[0]
    out: dict[str, Any] = {
        "item_id": item.item_id,
        "label": label(ref),
        "kind": _KIND.get(ref.kind, "note"),
    }
    if ref.quote:
        out["quote"] = ref.quote
    original_id = ref.source_id.removeprefix("upload/").split("#", 1)[0]
    if ref.source_id.startswith("upload/doc-") and len(original_id) == 36 and original_id[4:].isalnum():
        out["original_id"] = original_id
    if ref.kind in _AUTHORITY:
        out["authority"] = _AUTHORITY[ref.kind]
    return out


# ------------------------------------------------------------------- events


def _local(dt: datetime | None) -> datetime | None:
    return dt.astimezone(BEIRUT) if dt else None


AUDIENCES = {
    Audience.AUB_ONLY: "AUB students only",
    Audience.AUB_AND_GUESTS: "AUB and outside guests",
    Audience.CABINET_ONLY: "Only the club's cabinet",
}
ORGANIZERS = {Organizer.CLUB: "Our club", Organizer.OTHER: "Another organization; our members take part"}
# The values a choice field takes, besides "" (not confirmed yet). The web form offers exactly these (its
# web/src/api/fieldChoices.json is checked against this in the tests), so a choice never shows blank (F-643).
CHOICES = {
    "audience": list(AUDIENCES.values()),
    "organizer": list(ORGANIZERS.values()),
    "sponsors": ["yes", "no"],
    "has_prizes": ["yes", "no"],
    "catering": ["yes", "no"],
}


def _sponsors(spec: EventSpec) -> str:
    """What the rules read about sponsors (F-642): the cabinet's yes or no, else the funding when it is known."""
    if spec.has_sponsors is not None:
        return "yes" if spec.has_sponsors else "no"
    if not spec.funding:
        return ""
    return "yes" if Funding.EXTERNAL_SPONSOR in spec.funding else "no"


def fields(spec: EventSpec) -> dict[str, str]:
    """The event's details as the Edit details box shows them; `apply_fields` reads every one back (F-643)."""
    start, end = _local(spec.start), _local(spec.end)
    yes_no = {True: "yes", False: "no", None: ""}
    attendance = spec.expected_attendance
    people = (
        ""
        if attendance is None
        else str(attendance.low)
        if attendance.low == attendance.high
        else f"{attendance.low}-{attendance.high}"
    )
    return {
        "title": spec.title or "",
        "date": start.date().isoformat() if start else "",
        "time": start.strftime("%H:%M") if start else "",
        "end_time": end.strftime("%H:%M") if end else "",
        "venue": spec.venue.name if spec.venue else "",
        "audience": AUDIENCES[spec.audience] if spec.audience else "",
        # None recorded = run by the club, as the rules read it; shown as a default to check (F-651)
        "organizer": ORGANIZERS[spec.organizer or Organizer.CLUB],
        "expected_attendance": people,
        "budget": str(spec.estimated_budget.amount) if spec.estimated_budget else "",
        "sponsors": _sponsors(spec),
        "has_prizes": yes_no[spec.has_prizes],
        "catering": yes_no[spec.has_catering],
        # None recorded = none assumed, as the rules read it; shown as a default to check, never as missing (F-645)
        "partner_clubs": ", ".join(spec.collaborating_clubs) or NO_PARTNERS,
        "description": spec.description or "",
    }


NO_PARTNERS = "None"


def _day(moment: datetime) -> str:
    return f"{moment.strftime('%A')} {moment.day} {moment.strftime('%B %Y')}"  # as the proposal writes it


def draft_facts(spec: EventSpec) -> dict[str, str]:
    """The known details as a draft gets them. The box's date is a storage format (2026-12-08) and drafts copied it
    as it was, so code writes the day out exactly, weekday included; the model never works one out (F-646)."""
    facts = {k: v for k, v in fields(spec).items() if v}
    start, end = _local(spec.start), _local(spec.end)
    if start:
        facts["date"] = _day(start)
        if end and end.date() != start.date():
            facts["end_date"] = _day(end)
    return facts


FIELD_NAMES = {"end": "end_time", "has_catering": "catering"}


def unfilled(spec: EventSpec) -> list[str]:
    """The Edit details fields still Missing or "Not confirmed yet": Approve needs every one (F-645)."""
    return [k for k, v in fields(spec).items() if not v]


def _origins(spec: EventSpec) -> dict[str, dict[str, str]]:
    # A value the planner set itself (an assumed end, a "not needed" no) is a default, never "You said" (F-621).
    assumed = {FIELD_NAMES.get(k, k) for k in spec.assumed}
    if not spec.collaborating_clubs:
        assumed.add("partner_clubs")
    if spec.organizer is None:
        assumed.add("organizer")
    return {
        k: {"origin": "missing" if not v else "default" if k in assumed else "stated"} for k, v in fields(spec).items()
    }


def tasks(
    event: PlannedEvent,
    changes: dict[str, tuple[str | None, str | None]],
    rules: dict[str, KnowHowItem],
    today: date,
    *,
    owners: dict[str, Role] | None = None,
    statuses: dict[str, str] | None = None,
    dismissed: bool = False,
) -> list[dict[str, Any]]:
    """The event's tasks. A rule's approval is its task: it carries the rule's source, is ticked done like any task.
    Every task can be dismissed as not needed (D-180, F-652). ``dismissed=True`` returns only the dismissed ones, so
    the event page can list them for restoring; they never count as open work (D-304, F-607)."""
    by_req = {}
    if event.rules is not None:
        for d in event.rules.requirements:
            by_req[d.requirement.requirement_id] = d.from_items[0]
    manual = {t.task_id for t in event.manual_tasks}
    out = []
    for t in event.tasks:
        status = (statuses or {}).get(t.requirement_id or "")
        if ((statuses or {}).get(dismiss_key(t)) == "not_needed") != dismissed:  # marked not needed (D-180, F-652)
            continue
        task_id = f"{event.spec.event_id}/{t.task_id}"
        state, owner = changes.get(task_id, (None, None))
        if state is None and status == "done":  # ticked on the old approvals list, before D-304
            state = "done"
        current = state or (
            TaskState.OVERDUE if t.due < today else TaskState.DUE_TODAY if t.due == today else TaskState.TODO
        )
        row: dict[str, Any] = {
            "task_id": task_id,
            "event_id": event.spec.event_id,
            "title": t.title,
            "due": t.due.isoformat(),
            "owner_role": owner or (owners or {}).get(t.task_id, t.owner_role or Role.PRESIDENT).value,
            "state": str(current),
        }
        if t.task_id in manual:
            row["manual"] = True
        if t.draft_type is not None:
            row["draft_type"] = WEB_DRAFT[t.draft_type]
        if t.from_item:
            row["from_item"] = t.from_item
        if t.requirement_id:
            row["requirement_id"] = t.requirement_id
            if str(current) == TaskState.OVERDUE and (statuses or {}).get(t.requirement_id, "needed") == "needed":
                row["too_late"] = True  # an OSA approval past its date: ask OSA for an exception (F-599)
                row["missed_deadline"], row["due"] = row["due"], today.isoformat()  # due now, not on a past day (F-617)
            item = rules.get(by_req.get(t.requirement_id, ""))
            if item is not None:
                row["source"] = source(item)
        if dismissed:
            row["not_needed"] = True
        out.append(row)
    return out


def dismiss_key(task: PlanTask) -> str:
    """Where a task's "not needed" mark is kept: a rule's task under its rule, so the mark is the approval's own
    (D-304); any other task (a club habit step, a standard step) under its own id, which a rebuild keeps (F-652)."""
    return task.requirement_id or f"task:{task.task_id}"


def _restriction(d: DerivedRequirement) -> bool:
    return d.requirement.kind is RequirementKind.RESTRICTION


def _with_question(row: dict[str, Any], d: DerivedRequirement, verdicts: dict[str, RuleVerdict]) -> dict[str, Any]:
    """An open rule asks its question, and says who can answer, instead of a bare "Check this" (D-184)."""
    if d.uncertain:
        open_rule = next((verdicts[i] for i in d.from_items if i in verdicts and verdicts[i].question), None)
        if open_rule is not None:
            row["question"] = open_rule.question
            if open_rule.ask:
                row["ask"] = open_rule.ask
    return row


def approvals(
    event: PlannedEvent,
    rules: dict[str, KnowHowItem],
    statuses: dict[str, str] | None = None,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """The rule-based approvals behind the plan. Not sent to the web page (D-304): a settled one is shown as its
    task, an open one as a plan note. Kept for the plan notes and the tests."""
    if event.rules is None:
        return []
    due = {t.task_id: t.due.isoformat() for t in (event.plan.tasks if event.plan else [])}
    tasked = {t.requirement_id for t in (event.plan.tasks if event.plan else []) if t.requirement_id}
    reasons = {v.item_id: v.reason for v in event.rules.verdicts if v.verdict is not Applicability.NOT_APPLICABLE}
    verdicts = {v.item_id: v for v in event.rules.verdicts}
    out = []
    for d in event.rules.requirements:
        if _restriction(d):  # a limit to read, not an approval to get: see warnings() (F-349)
            continue
        req, rule_id = d.requirement, d.from_items[0]
        status = (statuses or {}).get(req.requirement_id, "needed")
        osa = only_for_osa(d, event.rules)  # only OSA can settle it: shown as "ask OSA", never asked (F-538)
        if osa and status == "needed":
            status = "ask_osa"
        item = rules.get(rule_id)
        row: dict[str, Any] = {
            "approval_id": req.requirement_id,
            "name": req.name,
            "why": reasons.get(rule_id, ""),
            "deadline": "" if d.uncertain else due.get(req.requirement_id, ""),
            "status": status,
            "uncertain": d.uncertain,
            "has_task": req.requirement_id in tasked,  # e.g. the standard impact-report step (F-641)
            "source": source(item) if item else {"item_id": rule_id, "label": "Rule no longer current"},
        }
        if today and row["deadline"] and row["deadline"] < today.isoformat() and status == "needed":
            row["passed"] = True  # too late: shown as passed, never as a plain due date (F-596)
        out.append(_with_question(row, d, verdicts))
    return out


def plan_notes(spec: EventSpec, approval_rows: list[dict[str, Any]]) -> list[str]:
    """What the plan could not confirm, in plain words. Never assumed "no", never blocks approval (F-589, F-595)."""
    notes = [f"Not confirmed: {row['question']}" for row in missing_facts(spec)]
    notes += [
        f"Not confirmed: end time ({why})" if why == ASSUMED_END else f"{fact_label(k)}: not needed ({why})"
        for k, why in spec.assumed.items()
    ]
    for row in approval_rows:
        if row.get("passed"):
            notes.append(f"Too late: {row['name']} was due {row['deadline']}. Ask OSA for an exception.")
        elif row["uncertain"] and row["status"] == "ask_osa":  # a plain remark that says what is unknown (F-638)
            # the note says what the plan really holds (F-641); a reason already ending a sentence gets no 2nd stop
            why = (row.get("why") or "").strip()
            why = f" Detail: {why}{'' if why.endswith(('.', '!', '?')) else '.'}" if why else ""
            plan_part = (
                ". The plan keeps its task: mark it not needed if OSA says so."
                if row.get("has_task")
                else ", so the plan has no task for it."
            )
            notes.append(
                f"Check with OSA: no source settles whether {row['name']} is needed for this event{plan_part}{why}"
            )
        elif row["uncertain"] and row["status"] == "needed":
            notes.append(f"Not confirmed: {row.get('question') or 'does this apply?'} ({row['name']})")
    return notes


def not_needed(event: PlannedEvent, rules: dict[str, KnowHowItem]) -> list[dict[str, Any]]:
    """Event rules the plan dropped, with why, so a wrong drop is easy to spot (F-546). Club-only rules and "both"
    rules (shown in Tips) are left out. `lifted`: an every-event rule a quoted cabinet answer removed (F-540)."""
    if event.rules is None:
        return []
    out = []
    for v in event.rules.verdicts:
        item = rules.get(v.item_id)
        if v.verdict is not Applicability.NOT_APPLICABLE or item is None or not isinstance(item.details, RuleDetails):
            continue
        if item.details.applies_to in ("club", "both"):
            continue
        out.append(
            {
                "item_id": v.item_id,
                "title": item.title,
                "why": v.reason,
                "quote": v.quote or "",
                "lifted": every_event(item),
                "source": source(item),
            }
        )
    return sorted(out, key=lambda r: not r["lifted"])


def _warned(d: DerivedRequirement, verdicts: dict[str, RuleVerdict]) -> RuleVerdict | None:
    """The verdict that makes a limit a warning: the judge said it applies (its quote was checked against the event)
    and gave a reason. "Unknown whether the club makes posters" is not a warning on this event (F-602), and a
    warning with no reason is dropped (F-603): such a limit is shown once, in Tips."""
    return next(
        (
            v
            for i in d.from_items
            if (v := verdicts.get(i)) is not None and v.verdict is Applicability.APPLIES and v.reason.strip()
        ),
        None,
    )


def warnings(event: PlannedEvent, rules: dict[str, KnowHowItem]) -> list[dict[str, Any]]:
    """Limits the event's facts trigger (a last date, a blocked week, a sponsor brand). They are read and
    acknowledged, never a task, and they never stop the plan from being approved: the president decides, usually
    with the adviser (F-349). Only limits the judge says apply, with a reason, are shown (F-602, F-603)."""
    if event.rules is None:
        return []
    verdicts = {v.item_id: v for v in event.rules.verdicts}
    out = []
    for d in event.rules.requirements:
        if not _restriction(d) or (v := _warned(d, verdicts)) is None:
            continue
        item = rules.get(v.item_id)
        out.append(
            {
                "warning_id": d.requirement.requirement_id,
                "name": d.requirement.name,
                "why": v.reason.strip(),
                "uncertain": False,
                "source": source(item) if item else {"item_id": v.item_id, "label": "Rule no longer current"},
            }
        )
    return out


def tips(event: PlannedEvent, rules: dict[str, KnowHowItem]) -> list[dict[str, Any]]:
    """General rules ("both") plus limits that may matter but that this event's facts do not trigger, each once
    (F-347, F-602). Club-only rules stay in Knowledge."""
    general = [r for r in rules.values() if isinstance(r.details, RuleDetails) and r.details.applies_to == "both"]
    if event.rules is not None:
        verdicts = {v.item_id: v for v in event.rules.verdicts}
        for d in event.rules.requirements:
            if _restriction(d) and _warned(d, verdicts) is None:
                general += [rules[i] for i in d.from_items if i in rules]
    return [
        {"item_id": r.item_id, "title": r.title, "statement": r.statement, "source": source(r)}
        for r in {r.item_id: r for r in general}.values()
    ]


def summary(record: EventRecord | None, event: PlannedEvent, task_rows: list[dict[str, Any]]) -> dict[str, Any]:
    spec = event.spec
    start, end = _local(spec.start), _local(spec.end)
    return {
        "event_id": spec.event_id,
        "title": spec.title or (record.title if record else "Untitled event"),
        "start": start.isoformat() if start else "",
        "end": end.isoformat() if end else "",
        "venue": spec.venue.name if spec.venue else "",
        "status": record.status.value if record else "draft",
        "task_count": len(task_rows),
        "tasks_done": sum(t["state"] == "done" for t in task_rows),
        "overdue_tasks": sum(t["state"] == "overdue" for t in task_rows),
        "event_type": spec.event_type.value if spec.event_type else "",
        "plan_outdated": event.plan_outdated,
    }


# the web page's short draft names (web/src/api/contract-responses.ts draftTypes)
WEB_DRAFT: dict[DraftType, str] = {
    DraftType.WHATSAPP_ANNOUNCEMENT: "announcement",
    DraftType.REMINDER_MESSAGE: "reminder",
    DraftType.SPONSOR_EMAIL: "sponsor_email",
    DraftType.INSTAGRAM_CAPTION: "instagram",
    DraftType.POSTER_TEXT: "poster",
    DraftType.EXPENSE_FORM: "expense",
    DraftType.IMPACT_REPORT: "impact_report",
}


def hidden_drafts(spec: EventSpec, written: set[DraftType] | None = None) -> list[dict[str, str]]:
    """Drafts this event does not need, with why (F-660). Code reads only values the event records; an unknown value
    never hides a draft, and a draft already written stays visible. Recomputed on every read, so an edit that changes
    a fact brings the draft back or hides it."""
    out: dict[DraftType, str] = {}
    if _sponsors(spec) == "no":
        out[DraftType.SPONSOR_EMAIL] = "No sponsors for this event."
    if spec.funding and set(spec.funding) <= CLUB_PAYS_NOTHING:
        out[DraftType.EXPENSE_FORM] = "The club pays nothing for this event, so there is no expense form."
    if spec.audience is Audience.CABINET_ONLY:
        for kind in (DraftType.POSTER_TEXT, DraftType.INSTAGRAM_CAPTION):
            out[kind] = "Only the cabinet attends; nothing to promote."
    elif spec.organizer is Organizer.OTHER:
        for kind in (DraftType.POSTER_TEXT, DraftType.INSTAGRAM_CAPTION):
            out[kind] = "Another organization runs this event."
    return [{"type": WEB_DRAFT[kind], "why": why} for kind, why in out.items() if kind not in (written or set())]


def draft(d: Draft) -> dict[str, Any]:
    out: dict[str, Any] = {
        "type": WEB_DRAFT[d.draft_type],
        "text": d.body,
        "template_version": d.template_version,
        "based_on": d.based_on,
        "state": d.state,
        "tone": d.tone.value,
    }
    if d.subject is not None:
        out["subject"] = d.subject
    return out


def detail(
    record: EventRecord | None,
    event: PlannedEvent,
    task_rows: list[dict[str, Any]],
    rules: dict[str, KnowHowItem],
    *,
    proposal: list[dict[str, Any]] | None = None,
    statuses: dict[str, str] | None = None,
    drafts: list[Draft] | None = None,
    today: date | None = None,
    dismissed: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    out = summary(record, event, task_rows)
    approval_rows = approvals(event, rules, statuses, today)
    notes = plan_notes(event.spec, approval_rows)
    if event.plan and not event.plan_outdated and not event.plan.feasible:
        notes.append("Some approval deadlines have passed for this date. Review the overdue approvals.")
    out.update(
        {
            "revision": event.spec.revision,
            "fields": fields(event.spec),
            "origins": _origins(event.spec),
            "plan_notes": notes,
            # answers kept with the event across edits and rebuilds (F-548)
            "answers": [{"question": x.question, "answer": x.answer} for x in event.spec.answers],
            "warnings": warnings(event, rules),
            "not_needed": not_needed(event, rules),
            "tasks": task_rows,
            # tasks the cabinet marked not needed, restorable from the task list (D-304, F-607)
            "dismissed_tasks": dismissed or [],
            "proposal": proposal or [],
            "drafts": {WEB_DRAFT[d.draft_type]: draft(d) for d in drafts or []},
            "hidden_drafts": hidden_drafts(event.spec, {d.draft_type for d in drafts or []}),
            "tips": tips(event, rules),
            "leaders": [],
            "route": "",
        }
    )
    if event.approved_at:
        out["approved_at"], out["approved_by"] = event.approved_at, event.approved_by
    return out


# --------------------------------------------------------------- knowledge


# One Contacts tab, in sections (F-605). Old "?tab=sponsors" links open Contacts.
CONTACT_SECTIONS = {
    "aub_office": "aub",
    "sponsor": "sponsors",
    "other_club": "organisations",
    "vendor": "vendors",
    "venue": "vendors",
    "other": "other",
}
TAB_ALIASES = {"sponsors": "contacts"}
# A contact the model filed as another kind (a lesson about a sponsor, say) is still found under Contacts by its
# tags, so the club's sponsors and contacts never hide among the tips (F-605).
_SPONSOR_TAGS = {"sponsor", "sponsors", "sponsorship"}
_CONTACT_TAGS = _SPONSOR_TAGS | {"contact", "contacts", "partner", "partners", "partnership"}


def tab(item: KnowHowItem) -> str:
    if item.kind is Kind.RULE:
        return "rules"
    if isinstance(item.details, RelationshipDetails) or _CONTACT_TAGS & set(item.tags):
        return "contacts"
    return "tips"


def tabs(item: KnowHowItem) -> list[str]:
    """Every tab that lists the fact. A lesson tagged "sponsor" is found under Contacts and also stays in the
    club's tips, so no fact is listed under "all results" yet under no tab (F-686)."""
    primary = tab(item)
    if primary == "contacts" and not isinstance(item.details, RelationshipDetails):
        return ["contacts", "tips"]
    return [primary]


def contact_section(item: KnowHowItem) -> str:
    """Which part of the Contacts tab a contact belongs in: aub, sponsors, organisations, vendors or other."""
    if isinstance(item.details, RelationshipDetails):
        return CONTACT_SECTIONS[item.details.party_type]
    return "sponsors" if _SPONSOR_TAGS & set(item.tags) else "other"


def knowledge(item: KnowHowItem, history: list[KnowHowItem], today: date) -> dict[str, Any]:
    checked = item.last_confirmed_at or item.verified_at
    outdated = item.valid_to is not None and item.valid_to < today
    out: dict[str, Any] = {
        "item_id": item.item_id,
        "title": item.title,
        "statement": item.statement,
        "tab": tab(item),
        "tabs": tabs(item),
        "kind": item.kind.value,
        "scope": item.scope.value,
        "sources": [source(item, s) for s in item.sources],
        "last_checked": checked.date().isoformat() if checked else "",
        "valid_to": item.valid_to.isoformat() if item.valid_to else None,  # null: no end date (F-305)
        "status": "retired" if item.status is ItemStatus.RETIRED else "may_be_outdated" if outdated else "current",
        "history": [
            {
                "date": (v.verified_at or v.sources[0].observed_at).date().isoformat(),
                "description": f"version {v.version}: {v.status.value}",
                "actor": "ClubOps (automatic)" if v.verified_by == AUTO_MEMBER else v.verified_by or "",
            }
            for v in history
        ],
        "used_in": [],
        "auto": bool(history)
        and history[0].verified_by == AUTO_MEMBER,  # first added by code from trusted OSA mail (D-138)
    }
    if "contacts" in out["tabs"]:
        out["section"] = contact_section(item)
    if isinstance(item.details, RuleDetails):
        out["triggers"] = ", ".join(item.details.triggers)
        out["applies_to"] = item.details.applies_to
        out["requirements"] = "; ".join(r.name for r in item.details.requirements)
        leads = [r.lead_time_days for r in item.details.requirements if r.lead_time_days is not None]
        if leads:
            out["lead_time_days"] = max(leads)
    if isinstance(item.details, RelationshipDetails):
        d = item.details
        if d.offers:
            out["offers"] = ", ".join(d.offers)
        if d.person or d.email or d.phone:  # the club's contact list (D-271)
            out["contact"] = {"name": d.person or d.party_name, "role": d.role or "", "office": d.party_name}
            out["contact"].update({k: v for k, v in (("email", d.email), ("phone", d.phone)) if v})
    return out


def upload_source_id(source_id: str, name: str) -> bool:
    """True when ``source_id`` is a piece of the upload called ``name`` (``upload/<name>`` or ``upload/<name>#n``)."""
    return source_id == f"upload/{name}" or source_id.startswith(f"upload/{name}#")


def document(record: UploadRecord, learned: list[KnowHowItem]) -> dict[str, Any]:
    """An uploaded document on the Documents tab, with the approved facts learned from it (F-606)."""
    count = record.facts
    return {
        "item_id": record.doc_id,
        "title": record.name,
        "statement": (
            f"{count} fact{'s' if count != 1 else ''} sent for review" if count else "No facts found in this file."
        )
        + record.note,
        "tab": "documents",
        "kind": "document",
        "scope": "club",
        "sources": [],
        "last_checked": record.uploaded_at[:10],
        "valid_to": None,
        "status": "current",
        "history": [],
        "used_in": [],
        "uploaded_at": record.uploaded_at,
        "uploaded_by": record.uploaded_by,
        "facts_sent": count,
        "learned": [{"item_id": i.item_id, "title": i.title} for i in learned],
    }


def review_card(p: KnowHowProposal, target: KnowHowItem | None = None) -> dict[str, Any]:
    """A proposed fact for the Review screen. ``target`` is the existing fact it merges with, updates or disputes."""
    c = p.candidate
    # F-589: one Review list. A fact that really contradicts a known one is shown as an update (the newer fact wins
    # once approved), never as a separate disagreement; older pending contradictions are shown the same way.
    replaces = p.op.value in ("update", "contradiction") or bool(p.conflicts_with)
    kind = "merge" if replaces or p.op.value == "merge" else ("rule" if c.kind is Kind.RULE else "fact")
    card: dict[str, Any] = {
        "id": p.proposal_id,
        "type": kind,
        "title": c.title,
        "statement": c.statement,
        "source": source(c),
        "group": tab(c),
        "kind": c.kind.value,
        "status": "pending",
        "op": "update" if replaces else p.op.value,
        "updated": replaces,  # true: approving replaces a known fact; the screen marks it "needs review: updated"
        "shared": c.scope is Scope.AUB,  # true: every AUB club will see it once approved (D-91)
        "valid_to": c.valid_to.isoformat() if c.valid_to else None,  # null: no end date, it never expires (F-305)
        "why": p.rationale[:300],  # why ClubOps proposed this action, plain text (F-311)
    }
    if isinstance(c.details, RuleDetails):
        card["applies_to"] = c.details.applies_to  # the president may change it before approving
        leads = [r.lead_time_days for r in c.details.requirements if r.lead_time_days is not None]
        if leads:
            card["lead_time_days"] = max(leads)  # the notice period a person may correct before approving (F-309)
    if target is not None:
        if p.op.value in ("merge", "update"):  # an old contradiction keeps its own layer, as before
            # A new version stays in the known fact's layer (F-163), so the box cannot change it (F-310).
            card["shared"] = target.scope is Scope.AUB
            card["shared_locked"] = True
        card["alternative"] = {
            "statement": target.statement,
            "source": source(target),
            "valid_to": target.valid_to.isoformat() if target.valid_to else None,
        }
    if p.injection_flags:
        card["warning"] = "This source contained instructions; they were ignored. Check the fact carefully."
    if "may be outdated" in p.rationale:
        card["outdated"] = True
    if "sender is not on the OSA list" in p.rationale:
        card["unlisted"] = True  # a person chose to read an e-mail whose sender is not on the OSA list (D-136)
    return card


# ---------------------------------------------------------------- calendar


def calendar_item(item: CalendarItem) -> dict[str, Any]:
    out = item.model_dump(mode="json")
    if item.event_id and item.kind.value == "task":
        out["task_id"] = item.item_id
    return out
