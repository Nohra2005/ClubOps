"""The event planner as an agent run (D-42): the steps it chose, the question it is waiting on,
and how much of its limits it used. The UI's agent steps panel shows exactly this."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from clubops.contracts.common import ClubId, Contract, ErrorCode, EventId, Slug, Untrusted

# A field name. The pattern keeps free text (and so outside or personal text) out of a trace line (D-241).
FieldName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
TraceDetail = dict[FieldName, bool | int | list[FieldName]]


class RunStatus(StrEnum):
    RUNNING = "running"
    WAITING_FOR_USER = "waiting_for_user"  # the last step is a question
    DONE = "done"
    AT_LIMIT = "at_limit"  # stopped at the cost limit (or the step ceiling); the user may continue or stop
    FAILED = "failed"


class StepState(StrEnum):
    RUNNING = "running"
    DONE = "done"
    QUESTION = "question"
    FAILED = "failed"


class AgentStep(Contract):
    n: int = Field(ge=1)
    tool: Slug = Field(description="what the agent chose to do, e.g. 'search-memory', 'apply-rules', 'ask-user'")
    text: str = Field(
        max_length=400,
        description="one plain line for the steps panel (200 characters); a question to the user is kept whole (F-537)",
    )
    state: StepState
    model_ms: int | None = Field(default=None, ge=0, description="time the model took to choose this step")
    tool_ms: int | None = Field(default=None, ge=0, description="time the tool took (including any model call in it)")


class PlanEventRequest(Contract):
    club_id: ClubId
    description: Untrusted = Field(description="the cabinet member's own words about the event")
    today: date
    event_id: EventId | None = Field(default=None, description="set when re-planning an existing event")
    answer: str | None = Field(default=None, max_length=1000, description="the user's reply to the agent's question")


class AgentRun(Contract):
    run_id: Slug
    club_id: ClubId
    event_id: EventId | None = None
    status: RunStatus
    steps: list[AgentStep]
    steps_used: int = Field(ge=0)
    step_limit: int = Field(ge=1)
    cost_usd: Decimal = Field(ge=0)
    cost_limit_usd: Decimal = Field(gt=0)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if [s.n for s in self.steps] != list(range(1, len(self.steps) + 1)):
            raise ValueError("steps are numbered 1..n in order")
        if self.steps_used > self.step_limit:
            raise ValueError("steps_used cannot exceed step_limit")
        waiting = bool(self.steps) and self.steps[-1].state is StepState.QUESTION
        if (self.status is RunStatus.WAITING_FOR_USER) != waiting:
            raise ValueError("a run waits for the user exactly when its last step is a question")
        if self.status is RunStatus.DONE and self.event_id is None:
            raise ValueError("a finished run names the event it planned")
        return self


# ------------------------------------------------------------------------- trace
# The planner's own lines in a trace file, next to the model-call lines (`TraceMeta`). Each carries ``event``, which
# a model-call line never does. Metadata only: names, counts and codes, never text (D-240, D-241).


class RequestTrace(Contract):
    """A person started a run, answered its question, or asked it to continue."""

    event: Literal["request"] = "request"
    run_id: Slug
    at: datetime
    kind: Literal["start", "answer", "continue"]
    spec_revision: int = Field(ge=1)
    input_chars: int = Field(default=0, ge=0, description="length of the description or answer; never its text")


class ToolOutcome(StrEnum):
    OK = "ok"
    QUESTION = "question"  # the run stops here to ask the user
    HELD = "held"  # a deliberate check held the step back once; the run goes on
    REFUSED = "refused"  # code would not run what the model chose; `reason` says why
    FAILED = "failed"  # the model call for this step failed; `error` says how


class ToolTrace(Contract):
    """One planner step: the tool the model chose, what it was given and what came of it."""

    event: Literal["tool"] = "tool"
    run_id: Slug
    at: datetime
    step: int = Field(ge=1, description="the step's number in `AgentRun.steps`")
    tool: Slug
    outcome: ToolOutcome
    reason: Slug | None = Field(default=None, description="fixed code of a refusal or held check")
    error: ErrorCode | None = None
    args: TraceDetail = Field(default_factory=dict, description="field names and sizes of the model's arguments")
    result: TraceDetail = Field(default_factory=dict, description="field names and counts of what the tool produced")
    model_ms: int | None = Field(default=None, ge=0)
    tool_ms: int | None = Field(default=None, ge=0)


class RunTrace(Contract):
    """Where a run stands when the planner stops. The last such line of a run is its final state."""

    event: Literal["run"] = "run"
    run_id: Slug
    at: datetime
    status: RunStatus
    reason: Slug | None = Field(default=None, description="set when something other than a step ended the run")
    spec_revision: int = Field(ge=1)
    plan_revision: int | None = Field(default=None, ge=1, description="event revision the plan was made for")
    steps: int = Field(ge=0)
    failed_steps: int = Field(ge=0)
    steps_used: int = Field(ge=0)
    tasks: int = Field(ge=0)
    rules_applying: int = Field(ge=0)
    rules_uncertain: int = Field(ge=0)
    cost_usd: Decimal = Field(ge=0, description="the run's cost so far, all its requests together")
    latency_ms: int | None = Field(default=None, ge=0, description="planning time of this request, without waits")


RunEvent = RequestTrace | ToolTrace | RunTrace
