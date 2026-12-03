"""The plain-code part of the rule check (T-15). Facts the code can read are judged here, for free;
what only the event description can tell (publicity, risk, filming...) is left to the model judge
(`agent/rules_judge.py`), and stays 'not sure' when the model can't tell either.

Each rule lists triggers (event facts such as 'non_aub_guests' or 'prizes'). A rule:
- applies when one of its triggers is true for the event,
- is uncertain when a trigger depends on a fact we don't know yet, or is a trigger this
  code doesn't recognise (never silently skipped, D-49),
- does not apply only when every trigger is known to be false.
"""

from __future__ import annotations

from collections.abc import Callable

from clubops.capabilities.plan import derive_requirements
from clubops.contracts.event import CLUB_PAYS_NOTHING, Admission, Audience, EventSpec, EventType, Funding, VenueKind
from clubops.contracts.knowhow import KnowHowItem, RuleDetails
from clubops.contracts.rules import Applicability, RuleApplication, RuleVerdict

BUDGET = "spec.estimated_budget"  # what the club itself spends: the one fact the money rules wait for (F-676)

# trigger -> (field it reads, test). The test returns None when the fact is not known yet.
_Test = Callable[[EventSpec], bool | None]


def _venue_is(kind: VenueKind) -> _Test:
    return lambda s: None if s.venue is None else s.venue.kind is kind


def _funding_has(source: Funding) -> _Test:
    return lambda s: None if not s.funding else source in s.funding


def club_pays_nothing(s: EventSpec) -> bool:
    """No expenses, or each person pays for themselves: the club handles no money (D-181)."""
    return bool(s.funding) and set(s.funding) <= CLUB_PAYS_NOTHING


def _budget_over(limit: int) -> _Test:
    def test(s: EventSpec) -> bool | None:
        if s.estimated_budget is None:
            return False if club_pays_nothing(s) else None
        return s.estimated_budget.currency == "USD" and s.estimated_budget.amount > limit

    return test


def _expenses(s: EventSpec) -> bool | None:
    if club_pays_nothing(s):
        return False
    if Funding.CLUB_ACCOUNT in s.funding:
        return True
    if s.estimated_budget is not None:  # the club says what it spends; zero (a sponsor pays) means no expenses (F-658)
        return s.estimated_budget.amount > 0
    return None


def _major(s: EventSpec) -> bool | None:
    if s.event_type in (EventType.CONFERENCE, EventType.GALA_DINNER):
        return True
    over = _budget_over(1000)(s)
    if over:
        return True
    return False if over is False and s.event_type is not None else None


def _hostler(s: EventSpec) -> bool | None:
    """Only the Green Field is a Hostler facility by its kind. A name that mentions CHSC or the track may be just a
    meeting point (F-366), so other campus places and routes are left to the model, which reads the rule's line."""
    if s.venue is None:
        return None
    if s.venue.kind is VenueKind.GREEN_FIELD:
        return True
    return None if s.venue.kind in (VenueKind.OTHER_ON_CAMPUS, VenueKind.ROUTE) else False


def _indoor_room(s: EventSpec) -> bool | None:
    if s.venue is None:
        return None
    if s.venue.kind in (VenueKind.WEST_HALL, VenueKind.CLASSROOM):
        return True
    return None if s.venue.kind is VenueKind.OTHER_ON_CAMPUS else False  # a route or the Green Field is no room


# Triggers only the event description can settle; the model judge decides them.
MODEL_TRIGGERS = frozenset({"publicity", "external_org", "risky_activity", "filming", "fundraiser"})

TRIGGERS: dict[str, tuple[str, _Test]] = {
    "always": ("spec", lambda s: True),
    "non_aub_guests": (
        "spec.audience",
        lambda s: None if s.audience is None else s.audience is Audience.AUB_AND_GUESTS,
    ),
    "prizes": ("spec.has_prizes", lambda s: s.has_prizes),
    "catering": ("spec.has_catering", lambda s: s.has_catering),
    "food": ("spec.has_catering", lambda s: s.has_catering),
    "sales": ("spec.has_sales", lambda s: s.has_sales),
    "tickets": ("spec.admission", lambda s: None if s.admission is None else s.admission is Admission.TICKET),
    # The cabinet's yes or no on sponsors (Edit details) settles it even before the funding is known (F-642).
    "external_sponsor": (
        "spec.funding",
        lambda s: s.has_sponsors if s.has_sponsors is not None else _funding_has(Funding.EXTERNAL_SPONSOR)(s),
    ),
    "club_account": ("spec.funding", _funding_has(Funding.CLUB_ACCOUNT)),
    # speakers and partner clubs: none recorded = none assumed; the planner says so in its steps
    "speaker": ("spec.speakers", lambda s: bool(s.speakers)),
    "partner_club": ("spec.collaborating_clubs", lambda s: bool(s.collaborating_clubs)),
    "usfc": ("spec.funding", _funding_has(Funding.USFC)),
    "expenses": (BUDGET, _expenses),
    "budget_over_200": (BUDGET, _budget_over(200)),
    "major_event": (BUDGET, _major),
    "hostler_venue": ("spec.venue", _hostler),
    "indoor_room": ("spec.venue", _indoor_room),
    "off_campus": ("spec.venue", _venue_is(VenueKind.OFF_CAMPUS)),
    "green_field": ("spec.venue", _venue_is(VenueKind.GREEN_FIELD)),
    "materials": ("spec.needs_materials", lambda s: s.needs_materials),
}


def not_known(path: str) -> str:
    return f"{path.removeprefix('spec.')} not known yet"


def waits_on_budget(v: RuleVerdict) -> bool:
    """An open rule that waits only for the club's own spending, a fact the planner asks for once (F-676)."""
    return v.verdict is Applicability.UNCERTAIN and v.reason == not_known(BUDGET)


def _norm(trigger: str) -> str:
    return trigger.strip().lower().replace("-", "_").replace(" ", "_")


# A learned rule whose events fit none of the names above (F-544). Code can't test it, so it stays a visible
# "check this" row in the plain-code check; the model judge reads its "applies when" line instead.
UNSURE = "unsure"


def trigger_names() -> list[str]:
    """Every trigger name code or the model judge understands: the closed list a learned rule picks from."""
    return sorted({*TRIGGERS, *MODEL_TRIGGERS})


def known_trigger(raw: str) -> str | None:
    name = _norm(raw)
    return name if name in TRIGGERS or name in MODEL_TRIGGERS else None


def _plain(path: str) -> str:
    """'spec.has_prizes' -> 'prizes'; a bare 'spec' is the rule that fits every event."""
    name = path.removeprefix("spec").removeprefix(".").removeprefix("has_")
    return name.replace("_", " ") or "every event"


def question_for(rule: KnowHowItem) -> str:
    """The plain question an open rule puts to the cabinet when nobody wrote a better one (D-184)."""
    about = rule.details.applies_when if isinstance(rule.details, RuleDetails) and rule.details.applies_when else None
    text = f"Is this true for the event: {about}?" if about else f"Does this rule concern the event: {rule.title}?"
    return text[:300]


def judge(spec: EventSpec, rule: KnowHowItem) -> RuleVerdict:
    if not isinstance(rule.details, RuleDetails):
        raise TypeError(f"{rule.item_id} is not a rule")
    true_facts: list[str] = []
    false_facts: list[str] = []
    unknown: list[str] = []
    soft: list[str] = []  # unknown only because a free-text trigger cannot be tested: not a missing event fact
    club_only: list[str] = []
    if rule.details.applies_to == "club":  # labelled by the model and the president, not guessed from words
        return RuleVerdict(
            item_id=rule.item_id,
            item_version=rule.version,
            verdict=Applicability.NOT_APPLICABLE,
            reason="about running the club, not about this event",
            facts_used=["spec"],
        )
    for raw in rule.details.triggers:
        known = TRIGGERS.get(_norm(raw))
        if known is None:
            if _norm(raw) in MODEL_TRIGGERS:
                unknown.append(f"'{raw}' depends on the event description")
            elif "event" in raw.lower():  # may concern this event (a deadline, a cut-off): keep it visible
                unknown.append(f"'{raw}' may concern this event; check it")
                soft.append(unknown[-1])
            elif rule.details.applies_to is None and " " in raw.strip():  # unlabelled free text about the club (F-339)
                club_only.append(raw)
            else:  # a key the code does not know yet: never silently skipped (D-49)
                unknown.append(f"'{raw}' needs a person to judge")
                soft.append(unknown[-1])
            continue
        path, test = known
        value = test(spec)
        if value is True:
            true_facts.append(path)
        elif value is False:
            false_facts.append(path)
        else:
            unknown.append(not_known(path))
    if true_facts:
        verdict, reason, used = (
            Applicability.APPLIES,
            "applies because of: " + ", ".join(_plain(f) for f in true_facts),
            true_facts,
        )
    elif unknown and rule.details.applies_to == "both" and len(soft) == len(unknown):
        # Labelled "both" (a general rule, a tip on every plan): the code cannot tie it to this event either.
        # It is still shown in Tips, so it is not lost, but it is not a "check this" row in the approvals (F-346).
        verdict, reason, used = (
            Applicability.NOT_APPLICABLE,
            "a general rule, shown in Tips rather than as an approval",
            ["spec"],
        )
    elif unknown:
        verdict, reason, used = Applicability.UNCERTAIN, "; ".join(unknown), false_facts
    elif club_only and not false_facts:
        verdict, reason, used = Applicability.NOT_APPLICABLE, "about running the club, not about this event", ["spec"]
    else:
        verdict, reason, used = Applicability.NOT_APPLICABLE, "none of its triggers fit the event", false_facts
    return RuleVerdict(
        item_id=rule.item_id,
        item_version=rule.version,
        verdict=verdict,
        reason=reason[:400],
        facts_used=sorted(set(used)),
        question=question_for(rule) if verdict is Applicability.UNCERTAIN else None,
    )


def check_rules(spec: EventSpec, rules: list[KnowHowItem], budget: object = None) -> RuleApplication:
    """Judge every current rule from the event facts. Same input, same output; never costs money
    (``budget`` is accepted so it can stand in for the model judge)."""
    rulebook = [r for r in rules if isinstance(r.details, RuleDetails)]
    verdicts = [judge(spec, r) for r in rulebook]
    return RuleApplication(
        event_id=spec.event_id,
        spec_revision=spec.revision,
        rulebook=[(r.item_id, r.version) for r in rulebook],
        verdicts=verdicts,
        requirements=derive_requirements(verdicts, {r.item_id: r for r in rulebook}),
    )
