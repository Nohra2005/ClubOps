"""Deterministic pieces of the event packet: requirement derivation and the backward plan."""

from __future__ import annotations

from datetime import date, timedelta

from clubops.capabilities.runner import CapabilityError, Outcome
from clubops.contracts.common import ErrorCode, ItemId, Question
from clubops.contracts.drafts import DraftType
from clubops.contracts.event import EventSpec
from clubops.contracts.knowhow import KnowHowItem, ProcedureDetails, RequirementKind, RuleDetails
from clubops.contracts.planning import Plan, PlanRequest, PlanTask, TaskState
from clubops.contracts.rules import Applicability, DerivedRequirement, RuleVerdict
from clubops.holidays import working_days_before

# The plan tasks that are the OSA proposal's own deadline: the online form, and 6 weeks before for a major event.
PROPOSAL_DEADLINES = ("osa-proposal", "major-lead-time")


def derive_requirements(verdicts: list[RuleVerdict], rules: dict[ItemId, KnowHowItem]) -> list[DerivedRequirement]:
    """Union of the requirements of every rule judged APPLIES or UNCERTAIN.

    A requirement is ``uncertain`` only if no APPLIES verdict supports it.
    """
    merged: dict[str, tuple[DerivedRequirement, bool]] = {}
    for verdict in verdicts:
        if verdict.verdict is Applicability.NOT_APPLICABLE:
            continue
        item = rules.get(verdict.item_id)
        if item is None or item.version != verdict.item_version or not isinstance(item.details, RuleDetails):
            raise CapabilityError(
                ErrorCode.STALE_INPUT, f"verdict refers to an unknown rule version: {verdict.item_id}"
            )
        certain = verdict.verdict is Applicability.APPLIES
        for req in item.details.requirements:
            if req.requirement_id in merged:
                prev, prev_certain = merged[req.requirement_id]
                merged[req.requirement_id] = (
                    DerivedRequirement(
                        requirement=prev.requirement,
                        from_items=sorted({*prev.from_items, item.item_id}),
                        uncertain=not (prev_certain or certain),
                    ),
                    prev_certain or certain,
                )
            else:
                merged[req.requirement_id] = (
                    DerivedRequirement(requirement=req, from_items=[item.item_id], uncertain=not certain),
                    certain,
                )
    return [d for d, _ in sorted(merged.values(), key=lambda pair: pair[0].requirement.requirement_id)]


def plan_backward(request: PlanRequest) -> Outcome[Plan]:
    spec, rules, today = request.spec, request.rules, request.today
    if (rules.event_id, rules.spec_revision) != (spec.event_id, spec.revision):
        raise CapabilityError(ErrorCode.STALE_INPUT, "rules were computed for an older revision of the event")
    if spec.start is None:
        return Outcome(
            questions=[Question(question_id="event-start", text="When does the event start?", path="spec.start")]
        )

    event_day = spec.start.date()
    tasks: list[PlanTask] = []
    shortfall = 0
    for derived in rules.requirements:
        req = derived.requirement
        # An open rule is a question for the cabinet, not a task: "(to confirm)" tasks filled plans with forms the
        # event never needed (F-362, D-184). Once answered, the re-check makes it a task or drops it.
        if derived.uncertain or req.kind is RequirementKind.RESTRICTION:
            continue
        if req.lead_time_days is None:
            # No notice period (e.g. "receipts within 1 week after the event"): still an approval the cabinet must do,
            # so it is a task, due on the event day or today if that has passed, never "too late" (F-619, D-315).
            due = max(event_day, today)
            tasks.append(
                PlanTask(
                    task_id=req.requirement_id,
                    title=req.name,
                    due=due,
                    requirement_id=req.requirement_id,
                    state=_state(due, today),
                )
            )
            continue
        due = (
            working_days_before(event_day, req.lead_time_days)
            if req.working_days
            else event_day - timedelta(days=req.lead_time_days)
        )
        state = TaskState.OVERDUE if due < today else TaskState.DUE_TODAY if due == today else TaskState.TODO
        if state is TaskState.OVERDUE:
            shortfall = max(shortfall, (today - due).days)
        tasks.append(
            PlanTask(
                task_id=req.requirement_id, title=req.name, due=due, requirement_id=req.requirement_id, state=state
            )
        )

    tasks.sort(key=lambda t: (t.due, t.task_id))
    feasible = shortfall == 0
    earliest: date | None = None if feasible else event_day + timedelta(days=shortfall)
    plan = Plan(
        event_id=spec.event_id,
        spec_revision=spec.revision,
        tasks=tasks,
        feasible=feasible,
        earliest_feasible_date=earliest,
    )
    return Outcome(data=plan)


# Steps every club event has, whatever the club (D-280): (task id, title, days from the event day, draft).
# Negative is before the event. Each links to its draft; the draft is still written only on a click (D-41).
STANDARD_STEPS: tuple[tuple[str, str, int, DraftType], ...] = (
    ("announcement", "Post the event announcement", -7, DraftType.WHATSAPP_ANNOUNCEMENT),
    ("day-before-reminder", "Send the reminder message to participants", -1, DraftType.REMINDER_MESSAGE),
    ("impact-report", "Write the post-event impact report", 2, DraftType.IMPACT_REPORT),
)


def _state(due: date, today: date) -> TaskState:
    return TaskState.OVERDUE if due < today else TaskState.DUE_TODAY if due == today else TaskState.TODO


def step_id(habit: KnowHowItem, order: int) -> str:
    """How the planner names one step of a club habit: '<habit id>#<step number>'."""
    return f"{habit.item_id}#{order}"


def step_task_id(habit: KnowHowItem, order: int) -> str:
    """The plan task id of one step of a club habit."""
    return f"{habit.item_id.removeprefix('kh-')[:58]}-{order}"


def event_steps(
    spec: EventSpec, habits: list[KnowHowItem], today: date, skip: frozenset[str] = frozenset()
) -> list[PlanTask]:
    """The standard steps plus the steps of the club habits the planner matched to this event (D-280).

    These never make a plan infeasible: a step whose day already passed is due today. A habit step with no lead
    time is due the day before the event; its owner is the step's role, or left to the balancer. A step in ``skip``
    (`step_id`) is one the planner judged this event's facts rule out, such as a sponsor step with no sponsors (F-642).
    """
    if spec.start is None:
        return []
    day = spec.start.date()
    after = (spec.end or spec.start).date()
    tasks = [
        PlanTask(
            task_id=task_id,
            title=title,
            due=(due := max(today, (after if offset > 0 else day) + timedelta(days=offset))),
            requirement_id="impact-report" if task_id == "impact-report" else None,
            state=_state(due, today),
            draft_type=draft,
        )
        for task_id, title, offset, draft in STANDARD_STEPS
    ]
    for habit in habits:
        if not isinstance(habit.details, ProcedureDetails):
            continue
        for step in habit.details.steps:
            if step_id(habit, step.order) in skip:
                continue
            due = max(today, day - timedelta(days=1 if step.lead_time_days is None else step.lead_time_days))
            tasks.append(
                PlanTask(
                    task_id=step_task_id(habit, step.order),
                    title=step.action[:200],
                    due=due,
                    owner_role=step.actor_role,
                    calendar_all_cabinet=step.calendar_all_cabinet,
                    state=_state(due, today),
                    from_item=habit.item_id,
                )
            )
    return tasks


def with_event_steps(plan: Plan, steps: list[PlanTask]) -> Plan:
    """Adds the steps a rule task does not already cover (the same id: the rule's task keeps its due date)."""
    have = {t.task_id for t in plan.tasks}
    tasks = [*plan.tasks, *(s for s in steps if s.task_id not in have)]
    tasks.sort(key=lambda t: (t.due, t.task_id))
    return plan.model_copy(update={"tasks": tasks})


def before_proposal(plan: Plan, task_ids: frozenset[str], today: date) -> tuple[Plan, list[str]]:
    """Moves each task in ``task_ids`` (habit steps whose result goes into the OSA proposal, as the planner judged)
    to the working day before the proposal deadline when it was due later: a sponsor signature due the day before
    the event was too late for the proposal (F-644). Never before today. No proposal task: nothing changes."""
    deadlines = [t.due for t in plan.tasks if t.task_id in PROPOSAL_DEADLINES]
    if not deadlines:
        return plan, []
    proposal = min(deadlines)
    latest = max(today, working_days_before(proposal, 1))
    notes: list[str] = []
    tasks: list[PlanTask] = []
    for task in plan.tasks:
        if task.task_id in task_ids and task.due > latest:
            notes.append(f"{task.title[:60]}: due {latest}, before the proposal ({proposal})")
            tasks.append(task.model_copy(update={"due": latest, "state": _state(latest, today)}))
        else:
            tasks.append(task)
    tasks.sort(key=lambda t: (t.due, t.task_id))
    return plan.model_copy(update={"tasks": tasks}), notes
