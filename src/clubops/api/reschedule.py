"""Update dates in a saved plan using its existing rule and task decisions."""

from datetime import date

from clubops.agent.planner import HabitChoice
from clubops.api.store import PlannedEvent
from clubops.capabilities.plan import before_proposal, event_steps, plan_backward
from clubops.contracts.event import EventSpec
from clubops.contracts.knowhow import KnowHowItem
from clubops.contracts.planning import Plan, PlanRequest, TaskState
from clubops.contracts.rules import RuleApplication
from clubops.holidays import move_off_holidays


def reschedule_plan(
    event: PlannedEvent, spec: EventSpec, today: date, habits: list[KnowHowItem], choice: HabitChoice | None
) -> tuple[Plan, RuleApplication | None]:
    plan = event.plan
    assert plan is not None  # noqa: S101 (the caller checked for a current plan)
    rules = event.rules
    if rules:
        rules = rules.model_copy(update={"event_id": spec.event_id, "spec_revision": spec.revision})
    plan = plan.model_copy(update={"spec_revision": spec.revision})
    previous = event.spec
    if (
        not spec.start
        or not previous.start
        or (spec.start.date(), spec.end and spec.end.date())
        == (previous.start.date(), previous.end and previous.end.date())
    ):
        return plan, rules

    backward = plan_backward(PlanRequest(spec=spec, rules=rules, today=today)).data if rules else None
    selected = {task.from_item for task in plan.tasks}
    generated = event_steps(spec, [habit for habit in habits if habit.item_id in selected], today)
    dates = {task.task_id: task.due for task in generated}
    dates.update({task.task_id: task.due for task in backward.tasks} if backward else {})
    delta = spec.start.date() - previous.start.date()
    tasks = []
    for task in plan.tasks:
        # Older plans may have a task whose original habit is no longer in Knowledge.
        due = dates.get(task.task_id, task.due + delta)
        state = TaskState.OVERDUE if due < today else TaskState.DUE_TODAY if due == today else TaskState.TODO
        tasks.append(task.model_copy(update={"due": due, "state": state}))
    plan = plan.model_copy(
        update={
            "tasks": tasks,
            "feasible": backward.feasible if backward else plan.feasible,
            "earliest_feasible_date": backward.earliest_feasible_date if backward else plan.earliest_feasible_date,
        }
    )
    plan, _ = move_off_holidays(plan, today)
    if choice and choice.proposal_steps:
        feeds = frozenset(
            f"{habit.removeprefix('kh-')[:58]}-{order}"
            for habit, order in (step.rsplit("#", 1) for step in choice.proposal_steps)
        )
        plan, _ = before_proposal(plan, feeds, today)
    return plan, rules
