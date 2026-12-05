"""The HTTP API the web app calls (T-22). Paths and field names follow the UI spec's API table.

Run locally:  CLUBOPS_DEV_LOGIN=1 CLUBOPS_COOKIE_SECURE=0 uv run uvicorn clubops.api.app:build --factory --reload

Conventions (agreed for C-13):
- JSON in and out; screens get the view models in ``views.py``; ``/runs/*`` returns the ``AgentRun`` contract.
- Errors are HTTP codes with ``{"detail": "<plain sentence>"}``: 401 not signed in, 403 not allowed,
  404 not found (also another club's data), 409 changed since you loaded it, 422 bad input, 501 not built yet.
- Every POST, PATCH and DELETE needs the header ``X-Requested-With: ClubOps``.
- The club comes from the sign-in, never from the URL; one club can never read another club's file.
"""

from __future__ import annotations

import dataclasses
import io
import logging
import os
import re
import threading
import time
import uuid
from collections.abc import AsyncIterator, Callable, Iterator, Mapping
from contextlib import AbstractContextManager, asynccontextmanager, contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

import httpx
import openpyxl
from fastapi import BackgroundTasks, Body, Depends, FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from clubops import late_tasks as late
from clubops.agent.planner import (
    HabitChoice,
    ModelDecider,
    Planner,
    RunState,
    earlier_habits,
    earlier_reading,
    planned_record,
    run_line,
)
from clubops.agent.rules_judge import RuleJudge
from clubops.agent.runs import RunStore
from clubops.api import handover_interview as interviews
from clubops.api import roles as perms
from clubops.api import views
from clubops.api.admin import (
    ARCHIVED_TEXT,
    Admin,
    AdminAudit,
    AdminParts,
    ClubRegistry,
    admin_dependency,
    admin_of,
    admin_router,
)
from clubops.api.branding import LogoStore, logo_router
from clubops.api.expense_sheet import MIME as EXPENSE_MIME
from clubops.api.expense_sheet import expense_sheet
from clubops.api.handover import guide_view
from clubops.api.handover_overview import overview as handover_overview
from clubops.api.invites import (
    InviteError,
    InviteStore,
    beta_test_users,
    invite_mail,
)
from clubops.api.model_key import ModelKeyStore, fernet_key, model_key_router
from clubops.api.owners import assign_owners, cabinet_roster
from clubops.api.proposal_view import editable_field, proposal_rows
from clubops.api.reschedule import reschedule_plan
from clubops.api.roles import ClubRequests, ClubRoles, Feature, RoleError
from clubops.api.security import (
    CSRF_HEADER,
    CSRF_VALUE,
    SESSION_COOKIE,
    SESSION_SECONDS,
    Member,
    MemberStore,
    google_email,
    legacy_key,
    read_session_issued,
    sign_session,
)
from clubops.api.series import MAX_REPEATS, repeat_id, week_later
from clubops.api.setup import SetupService
from clubops.api.setup import router as setup_router
from clubops.api.store import ApiStore, PlannedEvent, UploadRecord
from clubops.api.turnover import AccessChange, TurnoverError, TurnoverStore, turnover_router
from clubops.calendar.items import cancel_items, event_items, impact_form_item
from clubops.calendar.queue import proposal_version
from clubops.calendar.service import (
    CalendarKeyError,
    CalendarService,
    CalendarSettings,
    ConnectError,
    settings_from_env,
)
from clubops.capabilities.approve import authorize_execution
from clubops.capabilities.runner import CapabilityError, explain
from clubops.chat.converse import candidates_for, chat_turn, converse, missing_fact
from clubops.chat.threads import ChatThreads
from clubops.config import Settings, _read_dotenv, load_settings
from clubops.contracts.agent import AgentRun, PlanEventRequest, RunStatus, StepState
from clubops.contracts.approvals import (
    ApprovalDecision,
    ApprovePlanPayload,
    Decision,
    ProposedAction,
    Risk,
    payload_sha256,
)
from clubops.contracts.calendar import CalendarItem
from clubops.contracts.calendar import ItemStatus as CalendarStatus
from clubops.contracts.common import Actor, Error, ErrorCode, Role, SourceKind, SourceRef, Untrusted
from clubops.contracts.drafts import Draft, DraftRequest, DraftType, Tone
from clubops.contracts.event import (
    AttendanceRange,
    EventRecord,
    EventSpec,
    EventStatus,
    EventType,
    Funding,
    Venue,
    VenueKind,
)
from clubops.contracts.handover import HandoverRequest
from clubops.contracts.knowhow import (
    CaptureRequest,
    CaptureResult,
    GapRequest,
    ItemStatus,
    Kind,
    KnowHowItem,
    KnowHowProposal,
    ProposalOp,
    RuleDetails,
    Scope,
    VerifyDecision,
    VerifyRequest,
)
from clubops.contracts.planning import Plan, PlanTask, TaskState
from clubops.contracts.rules import RuleApplication
from clubops.documents import MAX_FILE, DocumentLibrary, image_type
from clubops.drafts.templates import draft_template
from clubops.drafts.whatsapp import WHATSAPP_DRAFTS, draft_whatsapp
from clubops.gmail_connect import GmailConnectError, GmailService, GmailSettings, gmail_settings_from_env
from clubops.inbox.capture import PendingInbox
from clubops.inbox.guards import InboxLedger
from clubops.inbox_daily import MAX_READS, DailyInbox
from clubops.inbox_intake import InboxNotes
from clubops.knowhow.backends import open_club_store_backend
from clubops.knowhow.directory import Directory
from clubops.knowhow.gaps import deterministic_gaps
from clubops.knowhow.handover import build_handover
from clubops.knowhow.store import KnowHowStore, rescoped, with_lead_time
from clubops.learning.capture import Candidate, Learner, price_list, rows_to_text
from clubops.learning.documents import MAX_PIECES, DocumentError, read_pdf, split_text
from clubops.learning.scope_labeller import ScopeLabeller
from clubops.model.budget import Budget
from clubops.model.client import ModelClient
from clubops.model.trace import trace_to, write_event
from clubops.reports.runs import record_run
from clubops.reports.traces import record_event, record_trace
from clubops.reports.usage import usage_details

# ------------------------------------------------------------------ settings


@dataclass(frozen=True)
class ApiConfig:
    data_dir: Path
    session_secret: str
    dev_login: bool = False
    google_client_id: str | None = None
    cookie_secure: bool = True
    calendar: CalendarSettings | None = None  # the host's private Calendar key and calendar ids (T-46)
    gmail: GmailSettings | None = None  # the host's private Gmail settings and operators (T-47, D-156)
    daily_inbox: bool = False  # fetch and read OSA mail every day without a click (D-272); live/record mode only
    daily_inbox_max_reads: int = MAX_READS
    beta_test_users: frozenset[str] = frozenset()  # beta only: invitees must be Google test users; empty = no check
    public_url: str | None = None  # the site's own address for links in invitations and decision e-mails (J-38)
    demo_aliases: Mapping[str, str] = dataclasses.field(default_factory=dict)  # demo: guest e-mail -> member (J-41)
    late_notes: bool = False  # a calendar note to owner + president when a task becomes late (D-282); live only


def demo_aliases(values: Mapping[str, str]) -> dict[str, str]:
    """``CLUBOPS_DEMO_ALIASES="guest@x=member@x,other@x=member@x"``: each guest signs in AS that member (J-41)."""
    out: dict[str, str] = {}
    for pair in (values.get("CLUBOPS_DEMO_ALIASES") or "").split(","):
        guest, _, seat = pair.partition("=")
        if guest.strip() and seat.strip():
            out[guest.strip().lower()] = seat.strip().lower()
    return out


def load_api_config(env: dict[str, str] | None = None, dotenv: Path = Path(".env")) -> ApiConfig:
    values = {**_read_dotenv(dotenv), **(dict(os.environ) if env is None else env)}
    secret = values.get("CLUBOPS_SESSION_SECRET", "")
    dev = values.get("CLUBOPS_DEV_LOGIN") == "1"
    if not secret:
        if not dev:
            raise RuntimeError("CLUBOPS_SESSION_SECRET is required")
        secret = "dev-only-secret"  # noqa: S105 (local dev sign-in only)  # nosec B105
    return ApiConfig(
        data_dir=Path(values.get("CLUBOPS_DATA_DIR") or "data/app"),
        session_secret=secret,
        dev_login=dev,
        google_client_id=values.get("CLUBOPS_GOOGLE_CLIENT_ID") or None,
        cookie_secure=values.get("CLUBOPS_COOKIE_SECURE", "1") != "0",
        calendar=settings_from_env(values),
        gmail=gmail_settings_from_env(values),
        beta_test_users=beta_test_users(values),
        demo_aliases=demo_aliases(values),
        public_url=(values.get("CLUBOPS_PUBLIC_URL") or "").rstrip("/") or None,
        # A replay-mode app has no recordings for real mail, so it never schedules paid reads (D-272)
        daily_inbox=values.get("CLUBOPS_INBOX_DAILY", "1") != "0"
        and values.get("CLUBOPS_MODEL_MODE", "replay") in {"live", "record"},
        daily_inbox_max_reads=int(values.get("CLUBOPS_INBOX_DAILY_MAX_READS") or MAX_READS),
        # Like the daily read: a test or replay app never e-mails the cabinet on its own (D-282)
        late_notes=values.get("CLUBOPS_LATE_NOTES", "1") != "0"
        and values.get("CLUBOPS_MODEL_MODE", "replay") in {"live", "record"},
    )


PlannerFactory = Callable[[KnowHowStore, Directory, Callable[[RunState], None]], Planner]


def model_planner(
    store: KnowHowStore, directory: Directory, on_step: Callable[[RunState], None], settings: Settings | None = None
) -> Planner:
    settings = settings or load_settings()
    client = ModelClient(settings)
    return Planner(
        ModelDecider(client),
        store,
        directory,
        step_limit=settings.max_steps_per_plan,
        cost_limit_usd=settings.budget_usd_per_packet,
        rules=RuleJudge(client),
        on_step=on_step,
    )


# ------------------------------------------------------------------- inputs


class AfterEventBody(BaseModel):
    answers: dict[str, str]


class RestoreBody(BaseModel):
    valid_to: date | None = None


class PlanBody(BaseModel):
    description: str = Field(min_length=3, max_length=4000)


class DraftBody(BaseModel):
    instruction: str | None = Field(default=None, max_length=1000)
    tone: Tone = Tone.USUAL  # an unknown tone is refused with 422, never passed to the model


class ProposalAnswerBody(BaseModel):
    value: str = Field(max_length=3000)


class DraftTextBody(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class ChatBody(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    thread_id: str | None = Field(default=None, max_length=64)
    event_id: str | None = Field(default=None, max_length=100)


class ChatMoveBody(BaseModel):
    event_id: str | None = Field(default=None, max_length=100)  # None files the conversation back under General


class AnswerBody(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    thread_id: str | None = Field(default=None, max_length=64)
    event_id: str | None = Field(default=None, max_length=100)


class StartInterviewBody(BaseModel):
    role: Role
    member_id: str = Field(min_length=1, max_length=100)
    retry: bool = False
    due: date | None = None  # the day the officer should have answered; the calendar note lands on it


class HandOverBody(BaseModel):
    interview_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=254)


class AcceptInviteBody(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    credential: str = Field(min_length=1, max_length=4000)


class SetPresidentBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=254)


class CancelInterviewBody(BaseModel):
    interview_id: str = Field(min_length=1, max_length=100)


class InterviewAnswer(BaseModel):
    question_id: str = Field(min_length=1, max_length=100)
    text: str = Field(max_length=1500)


class InterviewSubmission(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    interview_id: str = Field(min_length=1, max_length=100)
    round: int = Field(ge=1)
    revision: int = Field(ge=1)
    answers: list[InterviewAnswer] = Field(max_length=interviews.MAX_QUESTIONS)


class DeadlineDecisionBody(BaseModel):
    decision: Literal["approve", "reject"]


class ApproveBody(BaseModel):
    revision: int = Field(ge=1)
    # the plan the approver saw: `plan_sha256` of the event as it was shown (D-234); any change since gives 409
    plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    repeat_weeks: int = Field(default=0, ge=0, le=MAX_REPEATS, description="also approve this many weekly repeats")


class TaskBody(BaseModel):
    state: Literal["todo", "due_today", "overdue", "done"] | None = None
    owner_role: Role | None = None
    needed: bool | None = None  # false: a rule's task is not needed for this event; true restores it (D-304)


class ManualTaskBody(BaseModel):
    request_id: UUID
    revision: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    due: date
    owner_role: Role


class FieldsBody(BaseModel):
    fields: dict[str, str]


class DecisionBody(BaseModel):
    # approve/reject/edit are the plain decisions; the Review screen also sends merge and keep_both for merge and
    # update cards (F-245); keep_a, keep_b and both stay accepted from older clients (F-589)
    decision: Literal["approve", "reject", "edit", "keep_a", "keep_b", "merge", "both", "keep_both"]
    edited_text: str | None = Field(default=None, max_length=1500)
    reason: str | None = Field(default=None, max_length=300)
    # None keeps ClubOps' suggestion; True shares the fact with every AUB club, False keeps it in this club (D-91).
    shared: bool | None = None
    # None keeps the end date ClubOps found; "" means no end date; "YYYY-MM-DD" sets it (F-306).
    valid_to: str | None = Field(default=None, max_length=10)
    # A rule's notice period in days; absent keeps the number ClubOps found (F-309).
    lead_time_days: int | None = Field(default=None, ge=0, le=365)
    # A rule: asked of each event, about running the club, or both; absent keeps the label ClubOps proposed.
    applies_to: Literal["event", "club", "both"] | None = None
    opened_at: str | None = None
    decided_at: str | None = None


def _card_edits(candidate: KnowHowItem, body: DecisionBody) -> KnowHowItem:
    """The notice period and end date a person typed on a Review card (F-306, F-309)."""
    try:
        if body.lead_time_days is not None:
            candidate = with_lead_time(candidate, body.lead_time_days)
        if body.applies_to is not None and isinstance(candidate.details, RuleDetails):
            candidate = candidate.model_copy(
                update={"details": candidate.details.model_copy(update={"applies_to": body.applies_to})}
            )
        if body.valid_to is not None:
            end = date.fromisoformat(body.valid_to) if body.valid_to else None
            candidate = candidate.model_copy(update={"valid_to": end})
            KnowHowItem.model_validate(candidate.model_dump())  # an end date before the start is refused
    except CapabilityError as err:
        raise HTTPException(422, str(err)) from None
    except ValueError:
        raise HTTPException(422, "The end date must be a real date, YYYY-MM-DD, not before the start.") from None
    return candidate


class EditBody(BaseModel):
    text: str = Field(min_length=3, max_length=1500)
    # A rule's notice period in days. Editing the words alone leaves the number the planner enforces (F-309).
    lead_time_days: int | None = Field(default=None, ge=0, le=365)
    applies_to: Literal["event", "club", "both"] | None = None  # a rule: asked of each event, the club, or both


class MemberBody(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=200)
    # J-25: the club role to hold. ``role`` (the old enum field) still works: communications -> social_media.
    role_key: str | None = Field(default=None, max_length=40)
    role: Role | None = None


class RoleBody(BaseModel):
    name: str = Field(min_length=2, max_length=40)
    features: list[Feature] = Field(default_factory=list)
    task_label: Role = Role.EVENTS


class RolePatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=40)
    features: list[Feature] | None = None
    task_label: Role | None = None


class ClubRequestBody(BaseModel):
    """Ask for a new club. ``credential`` is Google's ID token; ``email`` is accepted only with dev sign-in."""

    name: str = Field(min_length=2, max_length=120)
    club_name: str = Field(min_length=2, max_length=80)
    credential: str | None = Field(default=None, min_length=10, max_length=5000)
    email: str | None = Field(default=None, max_length=200)


class MyRequestBody(BaseModel):
    """Look up one's own club request (J-38): the same Google token, or the e-mail only with dev sign-in."""

    credential: str | None = Field(default=None, min_length=10, max_length=5000)
    email: str | None = Field(default=None, max_length=200)


class RemoveBody(BaseModel):
    member_id: str


class GoogleBody(BaseModel):
    credential: str = Field(min_length=10, max_length=5000)
    as_: Literal["president", "admin"] | None = Field(default=None, alias="as")  # J-40: the pick, when both apply


class DevBody(BaseModel):
    email: str
    as_: Literal["president", "admin"] | None = Field(default=None, alias="as")


_HTTP = {
    ErrorCode.NOT_AUTHORIZED: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.CONFLICT: 409,
    ErrorCode.STALE_INPUT: 409,
    ErrorCode.INVALID_INPUT: 422,
    ErrorCode.BUDGET_EXCEEDED: 409,
}


# What a person reads when a draft cannot be written (F-608). Nothing is sent or saved in any of these cases.
_DRAFT_ERRORS: dict[ErrorCode, tuple[int, str]] = {
    ErrorCode.MALFORMED_MODEL_OUTPUT: (
        502,
        "The AI's answer was not a usable draft. Nothing was saved. Try again, or write the text yourself.",
    ),
    ErrorCode.BUDGET_EXCEEDED: (
        409,
        "This draft would cost more than the $0.05 limit for one request. Nothing was saved. Try a shorter request.",
    ),
    ErrorCode.RATE_LIMITED: (503, "The AI service is busy right now. Nothing was saved. Try again in a minute."),
    ErrorCode.UPSTREAM_TIMEOUT: (504, "The AI service took too long to answer. Nothing was saved. Try again."),
    ErrorCode.UPSTREAM_ERROR: (502, "The AI service could not be reached. Nothing was saved. Try again later."),
    ErrorCode.INTERNAL: (503, "The AI service refused this server's settings. Nothing was saved. Ask the app's admin."),
    ErrorCode.NOT_FOUND: (503, "AI drafting is not available on this server. Nothing was saved."),
}

MAX_UPLOAD = 2 * 1024 * 1024
MAX_PDF_UPLOAD = 10 * 1024 * 1024

# ---------------------------------------------------------------------- app


# Clubs that were already set up by hand before the setup questions existed, so their president is
# not asked to answer them again (D-112). Remove a club here only if it should go through setup.
SET_UP_BEFORE_C21 = frozenset({"running-club"})


# /api/usage names each paid feature by its usage record's prefix (F-601)
FEATURES = {
    "run": "Event planning",
    "draft": "Drafts",
    "teach": "Teach the club",
    "mail": "E-mail reading",
    "setup": "Club setup",
    "ask": "Chat answers",
}


def create_app(  # noqa: PLR0915 (one function per route below; kept together on purpose)
    config: ApiConfig,
    planner_factory: PlannerFactory = model_planner,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    google_transport: httpx.BaseTransport | None = None,
    model_client: Callable[[], ModelClient] | None = None,
    *,
    calendar_transport: httpx.BaseTransport | None = None,
    setup_overrides: Mapping[str, Callable[..., Any]] | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        """Starts the daily OSA inbox read when the host turned it on (D-272); stops it on shutdown."""
        stop = threading.Event()
        if config.daily_inbox:
            threading.Thread(target=daily.loop, args=(clock, stop), name="daily-inbox", daemon=True).start()
        else:
            logging.getLogger(__name__).info("daily inbox read is off (replay mode or CLUBOPS_INBOX_DAILY=0)")
        if config.late_notes:
            threading.Thread(
                target=late.loop, args=(send_late_notes, clock, stop), name="late-tasks", daemon=True
            ).start()
        if calendar_transport is None:  # the real host, not a test: clear old ClubOps reminder entries once (D-400)
            threading.Thread(target=clean_calendars, name="calendar-clean", daemon=True).start()
        yield
        stop.set()

    app = FastAPI(title="ClubOps API", docs_url="/api/docs", openapi_url="/api/openapi.json", lifespan=lifespan)
    members = MemberStore(config.data_dir)
    roles = ClubRoles(config.data_dir, members)
    roles.migrate()  # J-25: additive and idempotent; every club with members gets its roles
    club_requests = ClubRequests(config.data_dir, members, roles)
    registry = ClubRegistry(config.data_dir)  # J-38: every club's stored name and active/archived status
    registry.backfill(
        members.club_ids() | roles.club_ids(),
        {r.club_id: r.club_name for r in club_requests.decided(limit=100_000) if r.status == "approved"},
    )
    audit = AdminAudit(config.data_dir)
    turnover = TurnoverStore(config.data_dir, members, roles)
    invites = InviteStore(config.data_dir)
    setup_service = SetupService(config.data_dir)
    logos = LogoStore(config.data_dir)
    model_keys = ModelKeyStore(config.data_dir, fernet_key(config.session_secret))  # C-75: a key pasted in Settings

    def current_settings() -> Settings:
        return model_keys.apply(load_settings())

    if planner_factory is model_planner:
        planner_factory = lambda store, directory, on_step: model_planner(  # noqa: E731
            store, directory, on_step, current_settings()
        )
    new_client: Callable[[], ModelClient] = model_client or (lambda: ModelClient(current_settings()))
    calendar_service = CalendarService(
        config.data_dir,
        config.calendar or CalendarSettings({}),
        transport=calendar_transport,
        session_secret=config.session_secret,
    )
    gmail_service = GmailService(
        config.data_dir,
        config.gmail or GmailSettings(),
        transport=calendar_transport,
        session_secret=config.session_secret,
    )
    gmail_service.archived = registry.archived  # J-38: an archived club's forwarded mail is skipped
    calendar_service.paused = lambda club_id: not registry.is_active(club_id)
    app.state.calendar_service = calendar_service  # tests check the archive pause is wired (F-447)

    def clean_calendars() -> None:
        for club in sorted(calendar_service.settings.calendar_ids):
            try:
                calendar_service.remove_stale_entries(club)
            except (CalendarKeyError, OSError, httpx.HTTPError) as exc:
                logging.getLogger(__name__).warning("calendar clean-up for %s waits: %s", club, type(exc).__name__)

    starting: dict[str, str] = {}  # run_id -> club, between "plan" and the agent's first saved step
    working: set[str] = set()  # runs this process is stepping now; a saved "running" run outside it was cut off (F-697)
    crashed: dict[str, str] = {}  # run_id -> club, for a run that failed before saving any step (F-697)

    def today() -> date:
        return clock().astimezone(views.BEIRUT).date()

    @contextmanager
    def club(club_id: str) -> Iterator[tuple[KnowHowStore, Directory, RunStore, ApiStore]]:
        store = KnowHowStore(open_club_store_backend(config.data_dir, club_id))
        directory, runs, api = (
            Directory(config.data_dir, club_id),
            RunStore(config.data_dir, club_id),
            ApiStore(config.data_dir, club_id),
        )
        try:
            yield store, directory, runs, api
        finally:
            for part in (store, directory, runs, api):
                part.close()

    def traced(club_id: str) -> AbstractContextManager[None]:
        """Model calls inside are traced to this club's file, the one its usage report reads (J-37)."""
        return trace_to(
            partial(record_trace, config.data_dir, club_id), partial(record_event, config.data_dir, club_id)
        )

    @contextmanager
    def metered(club_id: str, feature: str, budget: Budget | None = None) -> Iterator[Budget]:
        """Every paid model call counts in /api/usage, even when the call then fails (F-601).
        The budget is also the cap: past it the client refuses the call (D-42)."""
        budget = budget or load_settings().new_budget()
        try:
            with traced(club_id):
                yield budget
        finally:
            if budget.steps:
                with club(club_id) as (_, _, _, api):
                    api.record_usage(f"{feature}-{uuid.uuid4().hex[:12]}", clock(), budget.steps, budget.spent_usd)

    @app.exception_handler(CapabilityError)
    def _capability_error(_: Request, err: CapabilityError) -> JSONResponse:
        return JSONResponse({"detail": err.message}, status_code=_HTTP.get(err.code, 500))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, err: RequestValidationError) -> Response:
        """Say plainly what was wrong with a request, and log which field, never its text (F-332, F-336)."""
        problems = err.errors()
        fields = ", ".join(str(p["loc"][-1]) for p in problems if p.get("loc")) or "request"
        logging.getLogger(__name__).warning(
            "request refused: %s %s: %s (%s)", request.method, request.url.path, fields, problems[0].get("type")
        )
        found = problems[0]
        name = str(found["loc"][-1]).replace("_", " ") if found.get("loc") else "request"
        ctx = found.get("ctx") or {}
        kind = found.get("type")
        if kind == "string_too_long":
            used = len(str(found.get("input") or ""))
            message = (
                f"That text is too long: the limit is {ctx.get('max_length')} characters and it has {used}. "
                "Send it in smaller parts."
            )
        elif kind == "string_too_short":
            low = ctx.get("min_length")
            message = (
                f"The {name} is empty. Type something and try again."
                if low == 1
                else f"The {name} needs at least {low} characters."
            )
        elif kind == "missing":
            message = f"The {name} is missing. Fill it in and try again."
        else:
            message = f"The {name} is not valid. Check it and try again."
        return JSONResponse({"detail": message}, status_code=422)

    @app.middleware("http")
    async def _csrf(request: Request, call_next: Callable[[Request], Any]) -> Response:
        if request.method in {"POST", "PATCH", "DELETE"} and request.headers.get(CSRF_HEADER) != CSRF_VALUE:
            return JSONResponse({"detail": "Missing the ClubOps request header."}, status_code=403)
        return await call_next(request)  # type: ignore[no-any-return]

    # ----------------------------------------------------------- who is it

    is_admin = gmail_service.is_operator
    admin = admin_dependency(config.session_secret, is_admin)

    def signed_in(request: Request) -> Member:
        found = read_session_issued(config.session_secret, request.cookies.get(SESSION_COOKIE))
        if found is not None and admin_of(config.session_secret, request.cookies.get(SESSION_COOKIE), is_admin):
            # J-38 (F-439): the admin session has no club, so no club route serves it. An address that left the
            # admin list falls through to 401 below (no member has an admin id), so the person signs in again (F-448).
            raise HTTPException(403, "Admin accounts use the admin dashboard, not club pages.")
        member = members.get(found[0]) if found else None
        if member is None or member.club_id != found[1]:  # type: ignore[index]
            raise HTTPException(401, "Please sign in to continue.")
        if found[2] <= members.session_floor(member.member_id):  # type: ignore[index]
            # A cabinet turnover changed this person's place after the session began (C-39, D-213).
            raise HTTPException(401, "Your cabinet changed. Please sign in again.")
        if not registry.is_active(member.club_id):  # J-38 (F-440): archiving ends every session of the club
            raise HTTPException(403, ARCHIVED_TEXT)
        return member

    def cabinet(member: Member = Depends(signed_in)) -> Member:  # noqa: B008
        if not member.is_cabinet:
            raise HTTPException(403, "Only cabinet members can do this.")
        return member

    def requires(feature: str) -> Callable[..., Member]:
        """A signed-in member whose club role grants ``feature`` (J-25). The adviser never passes."""
        if feature not in perms.FEATURES:
            raise ValueError(f"unknown feature {feature}")

        def check(member: Member = Depends(signed_in)) -> Member:  # noqa: B008
            if feature not in roles.features_for(member):
                raise HTTPException(403, "Your role can't do this. Ask your president.")
            return member

        check.__name__ = f"requires_{feature}"  # the route-coverage test reads this
        return check

    def calendar_reader(member: Member = Depends(signed_in)) -> Member:  # noqa: B008
        if member.role is not Role.PRESIDENT and perms.CALENDAR_ACCESS not in roles.features_for(member):
            raise HTTPException(403, "Your role can't do this. Ask your president.")
        return member

    def inbox_reader(member: Member = Depends(signed_in)) -> Member:  # noqa: B008
        if perms.INBOX not in roles.features_for(member):
            raise HTTPException(403, "Your role can't do this. Ask your president.")
        return member

    def president(member: Member = Depends(signed_in)) -> Member:  # noqa: B008
        if member.role is not Role.PRESIDENT:
            raise HTTPException(403, "Only the president can change the cabinet list.")
        return member

    app.include_router(logo_router(logos, signed_in, president))
    app.include_router(model_key_router(model_keys, load_settings, signed_in, president, clock=clock))
    app.include_router(
        admin_router(
            AdminParts(
                members=members,
                roles=roles,
                requests=club_requests,
                registry=registry,
                audit=audit,
                logos=logos,
                gmail=gmail_service,
                clock=clock,
                public_url=config.public_url,
                revoke_reader=lambda leaving, background: take_back_reader(leaving.club_id, leaving, background),
            ),
            admin,
        )
    )

    def take_back_reader(club_id: str, leaving: Member, background: BackgroundTasks) -> None:
        """Queue taking back only the calendar reader access ClubOps gave ``leaving`` (J-21; the admin's removal too,
        J-38). An archived club's queue waits until it is restored."""
        if perms.CALENDAR_ACCESS in roles.features_for(leaving):
            calendar_service.share_with(club_id, leaving.email, grant=False)
            background.add_task(calendar_service.drain, club_id)

    def turnover_access(club_id: str, change: AccessChange, background: BackgroundTasks) -> None:
        """Calendar reader access follows the new cabinet, through the queue /api/cabinet uses (J-21)."""
        for email in change.grant:
            calendar_service.share_with(club_id, email, grant=True)
        for email in change.revoke:
            calendar_service.share_with(club_id, email, grant=False)
        background.add_task(calendar_service.drain, club_id)

    app.include_router(
        turnover_router(
            turnover,
            signed_in=signed_in,
            cabinet=cabinet,
            president=president,
            clock=clock,
            today=today,
            on_access=turnover_access,
        )
    )

    plan_events = requires(perms.PLAN_EVENTS)
    approve_plans = requires(perms.APPROVE_PLANS)
    tasks_feature = requires(perms.TASKS)
    drafts = requires(perms.DRAFTS)
    chat = requires(perms.CHAT)
    upload_feature = requires(perms.UPLOAD)
    review_approve = requires(perms.REVIEW_APPROVE)
    knowledge_edit = requires(perms.KNOWLEDGE_EDIT)
    inbox_feature = requires(perms.INBOX)

    def set_session(response: Response, member_id: str, club_id: str) -> None:
        # Issued after any session floor of this person, even one set in this same millisecond by a handover that
        # this sign-in completed (D-227): ``signed_in`` refuses sessions issued at or before the floor.
        floor = members.session_floor(member_id) if club_id else 0
        response.set_cookie(
            SESSION_COOKIE,
            sign_session(config.session_secret, member_id, club_id, max(time.time(), (floor + 1) / 1000)),
            max_age=SESSION_SECONDS,
            httponly=True,
            secure=config.cookie_secure,
            samesite="lax",
        )

    def start_session(response: Response, member: Member) -> dict[str, Any]:
        if not registry.is_active(member.club_id):  # J-38 (F-441)
            raise HTTPException(403, ARCHIVED_TEXT)
        set_session(response, member.member_id, member.club_id)
        return me_of(member)

    def start_admin(response: Response, email: str) -> dict[str, Any]:
        """J-38 (D-214): an address on the host's admin list always gets the admin session, even if it is also on a
        club's cabinet list. The session holds no club."""
        found = Admin(email.strip().lower())
        set_session(response, found.member_id, "")
        return {"kind": "admin", "user": {"email": found.email}}

    def seat_of(email: str) -> Member | None:
        """The cabinet seat this address signs in to. A demo alias (J-41) opens an existing member's seat, so the
        guest sees and changes exactly that member's data; no second president is created."""
        key = email.strip().lower()
        return members.by_email(config.demo_aliases.get(key, key))

    def pick_role(email: str, wanted: str | None) -> Callable[[Response], dict[str, Any]] | None:
        """J-40 (D-226): an address on the admin list that is also on a cabinet list is asked which side to test. With
        no pick it gets ``{kind: "choose"}`` and no cookie; the pick is sent with the same Google proof, so nothing
        is stored between the two calls. Anyone else keeps the old rule: admin list means admin, else the cabinet."""
        if not gmail_service.is_operator(email):
            return None
        member = seat_of(email)
        if member is None or wanted == "admin":
            return lambda response: start_admin(response, email)
        if wanted == "president":
            return lambda response: start_session(response, member)
        return lambda response: {"kind": "choose", "choices": ["president", "admin"]}

    def verified_email(credential: str) -> str | None:
        """The e-mail Google vouches for in this ID token, or None (D-56)."""
        if not config.google_client_id:
            raise HTTPException(501, "Google sign-in is not set up yet.")
        return google_email(credential, config.google_client_id, google_transport)

    def invited_session(
        email: str, seat: Member | None, response: Response, background: BackgroundTasks
    ) -> dict[str, Any] | None:
        """Someone signs in with an address a handover invitation was sent to, a new person or an officer being
        upgraded: the handover completes now, the outgoing officer is signed out, and they are signed in to the new
        role (D-227). None when no invitation is open. An officer whose invitation can no longer complete still
        signs in to their current seat."""
        found = invites.open_for(email, clock())
        if found is None:
            return None
        try:
            return complete_invite(found, response, background)
        except HTTPException:
            if seat is None:
                raise
            return None

    @app.post("/api/auth/google")
    def google_sign_in(body: GoogleBody, response: Response, background: BackgroundTasks) -> dict[str, Any]:
        email = verified_email(body.credential)
        if email:
            picked = pick_role(email, body.as_)
            if picked is not None:
                return picked(response)
        member = seat_of(email) if email else None
        invited = invited_session(email, member, response, background) if email else None
        if invited is not None:
            return invited
        if member is None:
            raise HTTPException(403, "This account is not on a club's cabinet list. Ask your president to add you.")
        return start_session(response, member)

    @app.post("/api/auth/dev")
    def dev_sign_in(body: DevBody, response: Response, background: BackgroundTasks) -> dict[str, Any]:
        if not config.dev_login:
            raise HTTPException(404, "Not found.")
        picked = pick_role(body.email, body.as_)
        if picked is not None:
            return picked(response)
        member = seat_of(body.email)
        invited = invited_session(body.email, member, response, background)
        if invited is not None:
            return invited
        if member is None:
            raise HTTPException(403, "No member with this e-mail.")
        return start_session(response, member)

    @app.post("/api/auth/logout", status_code=204)
    def sign_out(response: Response) -> None:
        response.delete_cookie(SESSION_COOKIE)

    # ----------------------------------------------------------------- me

    def owners_of(club_id: str, event: PlannedEvent) -> dict[str, Role]:
        """Who would own each task of the plan, given the roles the cabinet holds now (D-176). A member's own task
        keeps the role they chose, and does not shift the others."""
        planned = event.plan.tasks if event.plan else []
        owners = assign_owners(planned, cabinet_roster(m.role for m in members.of_club(club_id)))
        return owners | {t.task_id: t.owner_role for t in event.manual_tasks if t.owner_role}

    def event_rows(club_id: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        with club(club_id) as (store, directory, _, api):
            rules = {r.item_id: r for r in store.current(club_id, today(), kinds=[Kind.RULE])}
            changes = api.task_changes()
            out, all_tasks = [], []
            for e in api.events():
                rows = views.tasks(
                    e,
                    changes,
                    rules,
                    today(),
                    owners=owners_of(club_id, e),
                    statuses=api.approval_statuses(e.spec.event_id),
                )
                record = directory.event(e.spec.event_id)
                if record is None or record.status is not EventStatus.CANCELLED:
                    all_tasks += rows  # a cancelled event no longer asks anything of the cabinet
                out.append(views.summary(directory.event(e.spec.event_id), e, rows))
        out.sort(key=lambda s: s["start"] or "9999")
        return out, all_tasks

    @app.get("/api/me")
    def me(request: Request) -> dict[str, Any]:
        """The signed-in person. An admin session gets ``{kind: "admin", user: {email}}`` (J-38)."""
        found = admin_of(config.session_secret, request.cookies.get(SESSION_COOKIE), gmail_service.is_operator)
        if found is not None:
            return {"kind": "admin", "user": {"email": found.email}}
        return me_of(signed_in(request))

    def me_of(member: Member) -> dict[str, Any]:
        events, tasks = event_rows(member.club_id)
        with club(member.club_id) as (store, _, _, _):
            pending = len(store.pending)
        soon = sum(t["state"] in ("due_today", "overdue") for t in tasks)
        name = registry.name(member.club_id)
        features = roles.features_for(member)
        return {
            "kind": "member",
            "user": member.view(),
            "role": member.role.value,
            "role_key": member.role_key,
            "role_name": roles.name_of(member),
            "features": [f for f in perms.FEATURES if f in features],
            "club": {
                "id": member.club_id,
                "name": name,
                "initials": "".join(w[0] for w in name.split())[:3].upper(),
                "logo": logos.view(member.club_id),
                "setup_complete": member.club_id in SET_UP_BEFORE_C21 or setup_service.complete(member.club_id),
            },
            "term": turnover.term_of(member),
            "handover_accepted": [
                invite_view(i)
                for i in invites.listing(clock(), member.club_id)
                if i["status"] == "accepted" and (member.role is Role.PRESIDENT or i["outgoing_id"] == member.member_id)
            ],
            "counts": {
                "overdue_events": sum(e["overdue_tasks"] > 0 for e in events),
                "review": pending,
                "reminders": soon,
            },
        }

    # ------------------------------------------------------------- events

    @app.get("/api/tasks/late")
    def late_tasks(member: Member = Depends(signed_in)) -> list[dict[str, Any]]:  # noqa: B008
        """Own club: every late task, most late first, with its owner, event and days late (D-282)."""
        events, tasks = event_rows(member.club_id)
        return late.late_rows(tasks, events, today())

    def send_late_notes(now: datetime) -> int:
        """Queue one calendar note per newly late task of an approved plan, for its owner and the president.
        Free and idempotent: a note already made (sent, waiting or cancelled) is never made again (F-545)."""
        made = 0
        for club_id in sorted(members.club_ids() - registry.archived()):  # J-38: an archived club gets no notes
            if not calendar_service.has_calendar(club_id):
                continue  # no calendar, no note; the home-page list still shows the task
            events, tasks = event_rows(club_id)
            approved = {e["event_id"] for e in events if e["status"] == EventStatus.APPROVED.value}
            with club(club_id) as (_, _, _, api):
                sent = {i.item_id for i in api.calendar()}
                notes = late.late_notes(club_id, late.late_rows(tasks, events, today()), approved, sent, today())
                api.put_calendar(notes)
            if notes and calendar_service.enqueue_approved(notes):
                calendar_service.drain(club_id)
            made += len(notes)
        if made:
            logging.getLogger(__name__).info("late tasks: %d calendar note(s) queued", made)
        return made

    app.state.send_late_notes = send_late_notes  # tests drive it with a fake clock

    @app.get("/api/events")
    def list_events(member: Member = Depends(signed_in)) -> list[dict[str, Any]]:  # noqa: B008
        return event_rows(member.club_id)[0]

    def event_detail(club_id: str, event_id: str, requester_id: str) -> dict[str, Any]:
        with club(club_id) as (store, directory, runs, api):
            event = api.event(event_id)
            if event is None or event.spec.club_id != club_id:
                raise HTTPException(404, "No such event.")
            rules = {r.item_id: r for r in store.current(club_id, today(), kinds=[Kind.RULE])}
            statuses = api.approval_statuses(event_id)
            changes, owners = api.task_changes(), owners_of(club_id, event)
            rows = views.tasks(event, changes, rules, today(), owners=owners, statuses=statuses)
            dismissed = views.tasks(event, changes, rules, today(), owners=owners, statuses=statuses, dismissed=True)
            saved = api.proposal_answers(event_id)
            proposal = proposal_rows(
                event.spec, members.of_club(club_id), requester_id, today(), saved, applied=event.rules
            )
            detail = views.detail(
                directory.event(event_id),
                event,
                rows,
                rules,
                proposal=proposal,
                statuses=statuses,
                drafts=api.drafts(event_id),
                today=today(),
                dismissed=dismissed,
            )
            last = runs.get(event.run_id) if event.run_id and event.rules and not event.plan_outdated else None
            if last and event.rules:
                changed_times = {
                    f"spec.{key}" for key in ("start", "end") if getattr(last.spec, key) != getattr(event.spec, key)
                }
                for verdict in event.rules.verdicts:
                    if changed_times.intersection(verdict.facts_used):
                        rule = rules.get(verdict.item_id)
                        name = rule.title if rule else verdict.item_id
                        detail["plan_notes"].append(f"Review {name}: its rule check used the previous date or time.")
            # what Approve would put on the calendar, as shown; approve-plan sends it back (D-234)
            payload = plan_payload(club_id, event, api)
            detail["plan_sha256"] = payload_sha256(payload) if payload is not None else None
            return detail

    @app.get("/api/events/{event_id}")
    def get_event(event_id: str, member: Member = Depends(signed_in)) -> dict[str, Any]:  # noqa: B008
        return event_detail(member.club_id, event_id, member.member_id)

    def run_plan(
        club_id: str,
        run_id: str,
        description: str,
        spec: EventSpec | None,
        earlier: tuple[EventSpec, RuleApplication] | None = None,
        *,
        habits: HabitChoice | None = None,
    ) -> None:
        with traced(club_id), club(club_id) as (store, directory, runs, api):

            def save(state: RunState) -> None:
                runs.save(state)
                api.record_usage(state.run.run_id, clock(), state.run.steps_used, state.run.cost_usd)
                record_run(config.data_dir, club_id, state.run, clock())

            planner = planner_factory(store, directory, save)
            words = Untrusted(
                content=description,
                source=SourceRef(kind=SourceKind.USER_INPUT, source_id=f"plan/{run_id}", observed_at=clock()),
            )
            working.add(run_id)
            try:
                state = planner.start(
                    PlanEventRequest(club_id=club_id, description=words, today=today()),
                    run_id,
                    spec,
                    defer_record=True,
                    earlier=earlier,
                    earlier_habits=habits,
                )
                finish(state, runs, api)
            except CapabilityError:
                pass  # the run's own steps say what failed
            except Exception:  # any other fault must end the run, not leave it "running" forever: F-697)
                logging.getLogger(__name__).exception("planning run %s stopped on an unexpected error", run_id)
                if runs.get(run_id) is None:
                    crashed[run_id] = club_id
            finally:
                working.discard(run_id)
                starting.pop(run_id, None)

    def finish(state: RunState, runs: RunStore, api: ApiStore) -> RunState:
        if state.run.status is RunStatus.DONE:
            if not state.spec.title:
                state = state.model_copy(
                    update={"spec": state.spec.model_copy(update={"title": suggested_title(state.spec)})}
                )
            old = api.event(state.spec.event_id)
            saved = api.save_event(
                PlannedEvent(
                    spec=state.spec,
                    plan=state.plan,
                    rules=state.rules,
                    run_id=state.run.run_id,
                    approved_by=old.approved_by if old else None,
                    approved_at=old.approved_at if old else None,
                    approved_revision=old.approved_revision if old else None,
                ),
                expected_revision=state.base_revision,
                record=planned_record(state.spec) if state.spec.start else None,  # no day, no record (F-626)
            )
            if not saved:
                step = state.run.steps[-1].model_copy(
                    update={
                        "text": "The event changed while planning. Reload the latest event to continue.",
                        "state": StepState.FAILED,
                    }
                )
                run = state.run.model_copy(update={"status": RunStatus.FAILED, "steps": [*state.run.steps[:-1], step]})
                state = state.model_copy(update={"run": run})
                # The planner traced "done"; the saved final state is not, so say so (F-485).
                write_event(None, partial(run_line, state, reason="event-changed"))
        runs.save(state)
        api.record_usage(state.run.run_id, clock(), state.run.steps_used, state.run.cost_usd)
        record_run(config.data_dir, state.run.club_id, state.run, clock())
        return state

    @app.post("/api/events/plan", status_code=202)
    def plan_event(
        body: PlanBody,
        background: BackgroundTasks,
        member: Member = Depends(plan_events),  # noqa: B008
    ) -> dict[str, str]:
        """Starts the agent after answering; the UI polls GET /api/runs/{run_id}."""
        run_id = f"run-{uuid.uuid4().hex[:12]}"
        starting[run_id] = member.club_id
        background.add_task(run_plan, member.club_id, run_id, body.description, None)
        return {"run_id": run_id}

    @app.post("/api/events/{event_id}/rebuild", status_code=202)
    def rebuild(event_id: str, background: BackgroundTasks, member: Member = Depends(plan_events)) -> dict[str, str]:  # noqa: B008
        with club(member.club_id) as (_, _, runs, api):
            event = api.event(event_id)
            last = runs.get(event.run_id) if event is not None and event.run_id else None
        if event is None:
            raise HTTPException(404, "No such event.")
        run_id = f"run-{uuid.uuid4().hex[:12]}"
        starting[run_id] = member.club_id
        earlier = earlier_reading(last)  # the last plan's rule verdicts stand unless the edit changes them (F-598)
        background.add_task(
            run_plan,
            member.club_id,
            run_id,
            event.spec.description or "re-plan",
            event.spec,
            earlier,
            habits=earlier_habits(last),  # so is its habit choice, unless the facts that decide it changed (F-657)
        )
        return {"run_id": run_id}

    def load_run(member: Member, run_id: str) -> RunState:
        with club(member.club_id) as (_, _, runs, _):
            state = runs.get(run_id)
            if state is not None and state.run.status is RunStatus.RUNNING and run_id not in working:
                state = cut_off(state)  # an error or a server restart stopped it mid-step (F-697)
                runs.save(state)
        if state is None or state.run.club_id != member.club_id:
            raise HTTPException(404, "No such run.")
        return state

    def cut_off(state: RunState) -> RunState:
        """A run nothing is working on any more: failed, so the page stops waiting and offers a new run (F-697)."""
        note = "ClubOps stopped while planning (a server error or restart). Nothing was approved. Start the plan again."
        steps = state.run.steps
        if steps:
            steps = [*steps[:-1], steps[-1].model_copy(update={"text": note, "state": StepState.FAILED})]
        run = state.run.model_copy(update={"status": RunStatus.FAILED, "steps": steps})
        return state.model_copy(update={"run": run})

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str, member: Member = Depends(signed_in)) -> dict[str, Any]:  # noqa: B008
        """While the agent is still on its first step, the run shows as running with no steps."""
        if crashed.get(run_id) == member.club_id or starting.get(run_id) == member.club_id:
            with club(member.club_id) as (_, _, runs, _):
                saved = runs.get(run_id)
            if saved is None:
                settings = load_settings()
                return AgentRun(
                    run_id=run_id,
                    club_id=member.club_id,
                    status=RunStatus.FAILED if run_id in crashed else RunStatus.RUNNING,
                    steps=[],
                    steps_used=0,
                    step_limit=settings.max_steps_per_plan,
                    cost_usd=Decimal("0"),
                    cost_limit_usd=settings.budget_usd_per_packet,
                ).model_dump(mode="json")
        return load_run(member, run_id).run.model_dump(mode="json")

    def continue_run(member: Member, run_id: str, how: Callable[[Planner, RunState], RunState]) -> dict[str, Any]:
        state = load_run(member, run_id)
        with traced(member.club_id), club(member.club_id) as (store, directory, runs, api):

            def save(s: RunState) -> None:
                runs.save(s)
                api.record_usage(s.run.run_id, clock(), s.run.steps_used, s.run.cost_usd)
                record_run(config.data_dir, member.club_id, s.run, clock())

            planner = planner_factory(store, directory, save)
            working.add(run_id)  # while the answer is planned, the page's polling must not call the run cut off
            try:
                new = finish(how(planner, state), runs, api)
            finally:
                working.discard(run_id)
        return new.run.model_dump(mode="json")

    @app.post("/api/runs/{run_id}/answer")
    def answer_run(run_id: str, body: AnswerBody, member: Member = Depends(plan_events)) -> dict[str, Any]:  # noqa: B008
        return continue_run(member, run_id, lambda p, s: p.answer(s, body.text))

    @app.post("/api/runs/{run_id}/continue")
    def keep_going(run_id: str, member: Member = Depends(plan_events)) -> dict[str, Any]:  # noqa: B008
        return continue_run(member, run_id, lambda p, s: p.keep_going(s))

    event_edit_lock = threading.Lock()

    @app.patch("/api/events/{event_id}")
    def edit_event(
        event_id: str,
        body: FieldsBody,
        background: BackgroundTasks,
        member: Member = Depends(plan_events),  # noqa: B008
    ) -> dict[str, Any]:
        with event_edit_lock, club(member.club_id) as (store, directory, runs, api):
            event = api.event(event_id)
            if event is None:
                raise HTTPException(404, "No such event.")
            try:
                spec = apply_fields(event.spec, body.fields)
            except ValueError as err:
                raise HTTPException(422, f"Those details don't fit together: {explain(err)}") from None
            if spec != event.spec:
                record = directory.event(event_id)
                approved = approval_current(record, event)
                can_sync = approved and perms.APPROVE_PLANS in roles.features_for(member)
                previous = event.spec
                changed = changed_event_fields(previous, body.fields)
                local = changed <= {"title", "date", "time", "end_time"}
                if local and not event.plan_outdated and event.plan is not None:
                    last = runs.get(event.run_id) if event.run_id else None
                    habits = (
                        store.current(member.club_id, today(), kinds=[Kind.PROCEDURE]) if changed - {"title"} else []
                    )
                    event.plan, event.rules = reschedule_plan(event, spec, today(), habits, earlier_habits(last))
                    if can_sync:
                        event.approved_revision = spec.revision
                    elif approved and record:
                        record = record.model_copy(update={"status": EventStatus.PLANNED})
                event.spec = spec
                if record:
                    record = record.model_copy(
                        update={
                            "title": spec.title or suggested_title(spec),
                            "on": spec.start.date() if spec.start else record.on,
                            "spec_revision": spec.revision,
                        }
                    )
                if not api.save_event(event, expected_revision=previous.revision, record=record):
                    raise HTTPException(409, "The event changed. Reload it before saving details.")
                if can_sync and local and not event.plan_outdated:
                    put_on_calendar(member.club_id, event, api, background)
        return event_detail(member.club_id, event_id, member.member_id)

    def calendar_tasks(club_id: str, event: PlannedEvent, api: ApiStore) -> list[PlanTask]:
        """The tasks an approval puts on the calendar, each with the owner it gets there: every task of the plan and
        every member's task, without those marked not needed; a task whose owner was changed keeps that owner.
        The approver's ``plan_sha256`` covers exactly this list (D-234)."""
        event_id = event.spec.event_id
        owners, changes = owners_of(club_id, event), api.task_changes()
        statuses = api.approval_statuses(event_id)
        out = []
        for t in event.tasks:
            if statuses.get(views.dismiss_key(t)) == "not_needed":
                continue
            taken = changes.get(f"{event_id}/{t.task_id}", (None, None))[1]
            out.append(t.model_copy(update={"owner_role": owners[t.task_id] if taken is None else Role(taken)}))
        return out

    def plan_payload(club_id: str, event: PlannedEvent, api: ApiStore) -> ApprovePlanPayload | None:
        """What approving this plan now would put on the calendar, or None when it can't be approved as it is."""
        spec = event.spec
        if event.plan_outdated or not (spec.title and spec.start and spec.end):
            return None
        return ApprovePlanPayload(
            event_id=spec.event_id,
            spec_revision=spec.revision,
            title=spec.title,
            start=spec.start,
            end=spec.end,
            tasks=calendar_tasks(club_id, event, api),
        )

    def put_on_calendar(
        club_id: str,
        event: PlannedEvent,
        api: ApiStore,
        background: BackgroundTasks,
        tasks: list[PlanTask] | None = None,
    ) -> None:
        """The calendar items of an approved plan, without the tasks marked not needed; whatever the plan no longer
        has is removed. Run on approval and whenever a task of the approved plan is marked not needed or restored,
        so the calendar never reminds of a dismissed task (F-528, F-652). ``tasks``: the exact tasks an approver
        approved (D-234); by default the plan's current ones."""
        spec, plan, event_id = event.spec, event.plan, event.spec.event_id
        assert plan is not None and spec.start and spec.end  # noqa: S101 (checked by the caller)
        statuses = api.approval_statuses(event_id)
        owned = calendar_tasks(club_id, event, api) if tasks is None else tasks
        changes = api.task_changes()
        for t in owned:  # approval fixes the owners: a later change of cabinet does not move them
            if changes.get(f"{event_id}/{t.task_id}", (None, None))[1] is None:
                api.change_task(f"{event_id}/{t.task_id}", None, (t.owner_role or Role.PRESIDENT).value)
        # the impact report keeps its own calendar item, reminded until done; the plan's task only names its owner
        report = next((t.owner_role for t in owned if t.task_id == "impact-report" and t.owner_role), Role.PRESIDENT)
        calendar_plan = plan.model_copy(update={"tasks": [t for t in owned if t.task_id != "impact-report"]})
        items = event_items(spec, calendar_plan, approved=True, today=today())
        if statuses.get("impact-report") != "not_needed":  # marked not needed: no report reminders either (F-652)
            items.append(impact_form_item(spec.club_id, event_id, spec.end, report, event_title=spec.title))
        kept = {i.item_id for i in items}  # a re-approval removes what the new plan dropped (F-528)
        items += cancel_items(
            [
                i
                for i in api.calendar()
                if i.event_id == event_id and i.item_id not in kept and i.status is not CalendarStatus.CANCELLED
            ]
        )
        send_to_calendar(items, api, background)

    def send_to_calendar(items: list[CalendarItem], api: ApiStore, background: BackgroundTasks) -> None:
        changes = api.task_changes()
        updated = []
        for item in items:
            task_id = (
                item.item_id.removesuffix("impact-form") + "impact-report"
                if item.item_id.endswith("/impact-form")
                else item.item_id
            )
            state, owner = changes.get(task_id, (None, None))
            fields: dict[str, Any] = {}
            if item.status is not CalendarStatus.CANCELLED:
                if state is not None:
                    fields["status"] = CalendarStatus.DONE if state == "done" else CalendarStatus.OPEN
                if owner is not None and item.owner_role != "all_cabinet":
                    fields["owner_role"] = Role(owner)
            updated.append(item.model_copy(update=fields))
        items = updated
        api.put_calendar(items)
        if calendar_service.enqueue_approved(items):
            background.add_task(calendar_service.drain)  # after the reply; a failure leaves the items queued

    def approval_current(record: EventRecord | None, event: PlannedEvent) -> bool:
        """The plan on screen is the approved one: only then may a task change reach the calendar. A rebuilt or
        edited plan waits for its re-approval."""
        return (
            record is not None
            and record.status is EventStatus.APPROVED
            and not event.plan_outdated
            and event.approved_revision == event.spec.revision
        )

    def put_manual_task(event: PlannedEvent, task: PlanTask, api: ApiStore, background: BackgroundTasks) -> None:
        """One member-added task of an approved plan: put on the calendar, or removed once marked not needed. Only
        its own item is written, so nothing else on the calendar is moved or cancelled."""
        spec = event.spec
        owner = api.task_changes().get(f"{spec.event_id}/{task.task_id}", (None, None))[1]
        if owner is not None:
            task = task.model_copy(update={"owner_role": Role(owner)})
        only = Plan(event_id=spec.event_id, spec_revision=spec.revision, tasks=[task], feasible=True)
        items = event_items(spec, only, approved=True, today=today())[1:]  # without the event's own item
        if api.approval_statuses(spec.event_id).get(views.dismiss_key(task)) == "not_needed":
            items = cancel_items(items)
        send_to_calendar(items, api, background)

    def authorize_plan(member: Member, payload: ApprovePlanPayload, seen_sha256: str) -> Error | None:
        """The approval gate (ADR 0005) for a plan: an authenticated member of the club whose role may approve plans
        approved exactly this content (D-234). None when it may go on the calendar."""
        now = clock()
        digest = payload_sha256(payload)
        club_role = roles.role_of(member)
        approvers = frozenset(r.task_label for r in roles.of_club(member.club_id) if perms.APPROVE_PLANS in r.features)
        action = ProposedAction(
            action_id=f"plan-{digest[:32]}",
            club_id=member.club_id,
            payload=payload,
            payload_sha256=digest,
            preview=f"Put the plan for {payload.title} on the club calendar: {len(payload.tasks)} tasks.",
            risk=Risk.MEDIUM,
            proposed_by="plan-event",
            approver_roles=approvers or frozenset({Role.PRESIDENT}),
            idempotency_key=f"plan-{digest[:32]}",
            created_at=now,
            expires_at=now + timedelta(minutes=5),
        )
        actor = Actor(
            member_id=member.member_id,
            club_id=member.club_id,
            roles=frozenset({club_role.task_label}) if club_role is not None else frozenset(),
            verified=True,
        )
        decision = ApprovalDecision(
            action_id=action.action_id,
            payload_sha256=seen_sha256,
            decision=Decision.APPROVE,
            actor=actor,
            decided_at=now,
        )
        # Approving the same content twice is allowed: calendar items have stable ids, so it updates, never doubles
        return authorize_execution(action, decision, now, executed_keys=set())

    @app.post("/api/events/{event_id}/approve-plan")
    def approve_plan(
        event_id: str,
        body: ApproveBody,
        background: BackgroundTasks,
        member: Member = Depends(approve_plans),  # noqa: B008
    ) -> dict[str, Any]:
        with club(member.club_id) as (_, directory, _, api):
            event = api.event(event_id)
            if event is None:
                raise HTTPException(404, "No such event.")
            record = directory.event(event_id)
            if record is not None and record.status is EventStatus.CANCELLED:
                raise HTTPException(409, "This event was cancelled, so its plan can't be approved.")
            if event.plan_outdated or body.revision != event.spec.revision:
                raise HTTPException(409, "This plan changed. Reload it before approving.")
            spec, plan = event.spec, event.plan
            assert plan is not None  # noqa: S101 (plan_outdated is False)
            if not (spec.title and spec.start and spec.end):
                raise HTTPException(422, "Add the event's title, date and times before approving.")
            if missing := views.unfilled(spec):  # the proposal needs every detail (F-645)
                names = ", ".join(k.removeprefix("has_").replace("_", " ") for k in missing)
                raise HTTPException(422, f"Fill every event detail before approving. Still open: {names}.")
            payload = plan_payload(member.club_id, event, api)
            assert payload is not None  # noqa: S101 (title, start and end checked above)
            refused = authorize_plan(member, payload, body.plan_sha256)
            if refused is not None:
                logging.getLogger(__name__).warning(
                    "approve-plan refused: club=%s event=%s member=%s code=%s",
                    member.club_id,
                    event_id,
                    member.member_id,
                    refused.code.value,
                )
                if refused.code is ErrorCode.STALE_INPUT:
                    raise HTTPException(409, "This plan changed after you opened it. Reload it before approving.")
                raise HTTPException(403, "Your role can't approve this plan.")
            put_on_calendar(member.club_id, event, api, background, tasks=payload.tasks)
            event.approved_by, event.approved_at = member.member_id, clock().isoformat()
            event.approved_revision = spec.revision
            api.save_event(event)
            record = directory.event(event_id)
            if record is not None:
                directory.put_event(record.model_copy(update={"status": EventStatus.APPROVED}))
            for week in range(1, body.repeat_weeks + 1):  # a weekly run: each week is its own approved event (F-660)
                if api.event(repeat_id(event_id, week)) is not None:
                    continue  # approved twice: never a second copy
                later, later_record = week_later(event, week, today())
                api.save_event(later)
                directory.put_event(later_record)
                put_on_calendar(member.club_id, later, api, background)
        return event_detail(member.club_id, event_id, member.member_id)

    @app.post("/api/events/{event_id}/cancel")
    def cancel_event(
        event_id: str,
        background: BackgroundTasks,
        member: Member = Depends(approve_plans),  # noqa: B008
    ) -> dict[str, Any]:
        """Call the event off: its tasks stop counting and its calendar items are removed from Google."""
        with club(member.club_id) as (_, directory, _, api):
            event = api.event(event_id)
            record = directory.event(event_id)
            if event is None or record is None:
                raise HTTPException(404, "No such event.")
            if record.status in (EventStatus.DONE, EventStatus.CLOSED):
                raise HTTPException(409, "This event already happened, so it can't be cancelled.")
            if record.status is not EventStatus.CANCELLED:
                sent = [i for i in api.calendar() if i.event_id == event_id]
                if sent:
                    gone = cancel_items(sent)
                    api.put_calendar(gone)
                    if calendar_service.enqueue_approved(gone):
                        background.add_task(calendar_service.drain)
                directory.put_event(record.model_copy(update={"status": EventStatus.CANCELLED}))
        return event_detail(member.club_id, event_id, member.member_id)

    @app.delete("/api/events/{event_id}", status_code=204)
    def delete_event(event_id: str, member: Member = Depends(approve_plans)) -> None:  # noqa: B008
        """Remove an event that was never approved, or one that was cancelled. Finished events stay as history."""
        with club(member.club_id) as (_, directory, _, api):
            record = directory.event(event_id)
            if api.event(event_id) is None:
                raise HTTPException(404, "No such event.")
            if record is not None and record.status in (EventStatus.APPROVED, EventStatus.DONE, EventStatus.CLOSED):
                raise HTTPException(409, "Cancel this event first. Finished events are kept as history.")
            api.delete_event(event_id)
            if record is not None:  # an event saved without a day has no record yet (F-626)
                directory.delete_event(event_id)

    def check_task_role(club_id: str, owner: Role) -> None:
        if owner not in {r.task_label for r in roles.of_club(club_id)}:
            raise HTTPException(422, "Choose a role defined for this club.")

    @app.post("/api/events/{event_id}/tasks")
    def add_task(
        event_id: str,
        body: ManualTaskBody,
        background: BackgroundTasks,
        member: Member = Depends(tasks_feature),  # noqa: B008
    ) -> dict[str, Any]:
        """A member's own task on an event, before or after approval (J-32). ``request_id`` makes a repeated click
        or a retry after a lost reply the same task. No model call."""
        title = " ".join(body.title.split())
        if not title:
            raise HTTPException(422, "Give the task a title.")
        task_id = f"manual-{body.request_id}"
        with club(member.club_id) as (_, directory, _, api):
            event = api.event(event_id)
            if event is None:
                raise HTTPException(404, "No such event.")
            record = directory.event(event_id)
            if record is not None and record.status is EventStatus.CANCELLED:
                raise HTTPException(409, "This event was cancelled.")
            asked = PlanTask(
                task_id=task_id, title=title, due=body.due, owner_role=body.owner_role, state=TaskState.TODO
            )
            saved = next((t for t in event.manual_tasks if t.task_id == task_id), None)
            if saved is None:
                check_task_role(member.club_id, body.owner_role)
                if not today() - timedelta(days=366) <= body.due <= today() + timedelta(days=731):
                    raise HTTPException(422, "Choose a due date within two years from today.")
                saved = api.add_manual_task(event_id, asked, expected_revision=body.revision)
                if saved is None:
                    raise HTTPException(409, "The event changed. Reload it before adding a task.")
            if saved != asked:
                raise HTTPException(409, "This task was already saved with different details. Reload the event.")
            event = api.event(event_id)
            assert event is not None  # noqa: S101 (loaded above)
            if approval_current(directory.event(event_id), event):
                put_manual_task(event, saved, api, background)
        detail = event_detail(member.club_id, event_id, member.member_id)
        return next(t for t in detail["tasks"] + detail["dismissed_tasks"] if t["task_id"] == f"{event_id}/{task_id}")

    @app.patch("/api/tasks/{task_id:path}")
    def change_task(
        task_id: str,
        body: TaskBody,
        background: BackgroundTasks,
        member: Member = Depends(tasks_feature),  # noqa: B008
    ) -> dict[str, Any]:
        if task_id.endswith("/impact-form"):
            task_id = task_id.removesuffix("impact-form") + "impact-report"
        event_id = task_id.split("/", 1)[0]
        detail = event_detail(member.club_id, event_id, member.member_id)
        task = next((t for t in detail["tasks"] + detail["dismissed_tasks"] if t["task_id"] == task_id), None)
        if task is None:
            raise HTTPException(404, "No such task.")
        if body.owner_role is not None:
            check_task_role(member.club_id, body.owner_role)
        with club(member.club_id) as (_, directory, _, api):
            record, event = directory.event(event_id), api.event(event_id)
            completion_allowed = (
                record is not None
                and record.status in (EventStatus.APPROVED, EventStatus.DONE, EventStatus.CLOSED)
                and event is not None
                and not event.plan_outdated
                and event.approved_revision == event.spec.revision
            )
            if body.state is not None and not completion_allowed:
                raise HTTPException(409, "Approve the current plan before completing tasks.")
            if body.needed is not None:  # any task can be marked not needed, and restored (D-304, F-652)
                event = api.event(event_id)
                assert event is not None  # noqa: S101 (the task was found on it)
                planned = next(t for t in event.tasks if f"{event_id}/{t.task_id}" == task_id)
                api.set_approval(event_id, views.dismiss_key(planned), "needed" if body.needed else "not_needed")
                if approval_current(directory.event(event_id), event):
                    # the approved plan's calendar follows at once; an outdated plan waits for its re-approval
                    if task.get("manual"):
                        put_manual_task(event, planned, api, background)
                    else:
                        put_on_calendar(member.club_id, event, api, background)
            if body.state is not None or body.owner_role is not None:
                api.change_task(task_id, body.state, body.owner_role.value if body.owner_role else None)
                calendar_id = (
                    task_id.removesuffix("impact-report") + "impact-form"
                    if task_id.endswith("/impact-report")
                    else task_id
                )
                changed = [
                    item
                    for item in api.calendar()
                    if item.item_id == calendar_id and item.status is not CalendarStatus.CANCELLED
                ]
                if completion_allowed:
                    send_to_calendar(changed, api, background)
        after = event_detail(member.club_id, event_id, member.member_id)
        return next(t for t in after["tasks"] + after["dismissed_tasks"] if t["task_id"] == task_id)

    # ----------------------------------------------------------- calendar

    @app.get("/api/calendar/sync")
    def calendar_sync_status(member: Member = Depends(cabinet)) -> dict[str, Any]:  # noqa: B008
        """Own club only: is Google connected, how many items wait, and the last problem (T-46)."""
        return calendar_service.status(member.club_id)

    @app.post("/api/calendar/sync")
    def calendar_sync_now(member: Member = Depends(approve_plans)) -> dict[str, Any]:  # noqa: B008
        """Retry now, own club only. Sends only what an approved plan queued; it never creates anything."""
        calendar_service.drain(member.club_id)
        return calendar_service.status(member.club_id)

    @app.post("/api/calendar/clean-up")
    def calendar_clean_up(member: Member = Depends(president)) -> dict[str, int]:  # noqa: B008
        """Own club, president only: remove the "Reminder: ..." entries and orphaned entries ClubOps made on the
        Google calendar. Never touches an entry a person made (D-400)."""
        try:
            return calendar_service.remove_stale_entries(member.club_id)
        except CalendarKeyError as exc:
            raise HTTPException(409, str(exc)) from None
        except (OSError, httpx.HTTPError):
            raise HTTPException(502, "Google could not be reached. Try again in a minute.") from None

    @app.get("/api/calendar/connection")
    def calendar_connection(member: Member = Depends(calendar_reader)) -> dict[str, Any]:  # noqa: B008
        """Cabinet only, own club: ``{state, source, can_connect, access_changes_waiting}`` (T-46, D-155)."""
        return calendar_service.connection(member.club_id)

    @app.post("/api/calendar/connect")
    def calendar_connect(member: Member = Depends(president)) -> dict[str, str]:  # noqa: B008
        """President only: the Google address to open. Nothing is stored until Google sends the president back."""
        try:
            return {"url": calendar_service.start_connect(member.club_id, member.member_id, clock())}
        except ConnectError as err:
            raise HTTPException(501, str(err)) from None

    @app.get("/api/calendar/callback")
    def calendar_callback(
        background: BackgroundTasks,
        state: str = "",
        code: str = "",
        error: str = "",
        member: Member = Depends(president),  # noqa: B008
    ) -> RedirectResponse:
        """Where Google sends the president back. Only the president who pressed Connect, in the same browser
        session and within ten minutes, can finish it. Always ends on the Calendar screen with a short word."""
        if error or not code or not state:
            return RedirectResponse("/calendar?google=denied", status_code=303)
        try:
            calendar_service.finish_connect(member.club_id, member.member_id, state, code, clock())
        except ConnectError as err:
            logging.getLogger(__name__).warning("calendar connect failed: %s", err)  # fixed text, never a code or key
            return RedirectResponse("/calendar?google=failed", status_code=303)
        background.add_task(calendar_service.drain, member.club_id)  # send what was waiting for a key
        return RedirectResponse("/calendar?google=connected", status_code=303)

    @app.delete("/api/calendar/connect", status_code=204)
    def calendar_disconnect(member: Member = Depends(president)) -> None:  # noqa: B008
        calendar_service.disconnect(member.club_id)

    @app.post("/api/calendar/share-cabinet")
    def calendar_share_cabinet(background: BackgroundTasks, member: Member = Depends(president)) -> dict[str, int]:  # noqa: B008
        """President only: give read-only access to the club calendar to everyone whose role has calendar access."""
        cabinet_now = [m for m in members.of_club(member.club_id) if perms.CALENDAR_ACCESS in roles.features_for(m)]
        for person in cabinet_now:
            calendar_service.share_with(member.club_id, person.email, grant=True)
        background.add_task(calendar_service.drain, member.club_id)
        return {"queued": len(cabinet_now)}

    @app.get("/api/calendar")
    def calendar(month: str, member: Member = Depends(signed_in)) -> dict[str, Any]:  # noqa: B008
        if not re.fullmatch(r"\d{4}-\d{2}", month):
            raise HTTPException(422, "month looks like 2026-10")
        with club(member.club_id) as (_, _, _, api):
            items = [views.calendar_item(i) for i in api.calendar() if i.date.isoformat().startswith(month)]
        return {"items": items, "connected": False}

    # ---------------------------------------------------------- knowledge

    def visible(store: KnowHowStore, club_id: str) -> list[KnowHowItem]:
        return [
            i
            for i in store.visible(club_id)
            if i.status in (ItemStatus.VERIFIED, ItemStatus.DISPUTED, ItemStatus.RETIRED)
        ]

    def uploads(store: KnowHowStore, api: ApiStore, club_id: str) -> list[dict[str, Any]]:
        """The club's uploaded documents, each with the approved facts learned from it (F-606)."""
        known = visible(store, club_id)
        legacy = [
            {
                **views.document(
                    record,
                    [i for i in known if any(views.upload_source_id(s.source_id, record.name) for s in i.sources)],
                ),
                "file_status": "legacy",
                "note": "The original was not retained. Upload it again to keep a copy.",
            }
            for record in api.documents()
        ]
        originals = []
        for record in DocumentLibrary(config.data_dir, club_id).records():
            learned = [
                i for i in known if any(views.upload_source_id(source.source_id, record["id"]) for source in i.sources)
            ]
            row = views.document(
                UploadRecord(
                    record["id"],
                    record["name"],
                    record["uploaded_at"],
                    record["uploaded_by"],
                    record["facts"],
                    record["note"],
                ),
                learned,
            )
            row.update(
                {
                    "file_status": record["status"],
                    "note": record["note"],
                    "mime_type": record["mime"],
                    "size_bytes": record["size"],
                    "sha256": record["sha256"],
                    "origin": record["origin"],
                    "purpose": record["purpose"],
                    "download_url": f"/api/documents/{record['id']}/download"
                    if record["status"] != "unavailable"
                    else None,
                    "statement": row["statement"]
                    if record["status"] == "ready"
                    else record["note"] or "Original saved. Download it to inspect the source.",
                }
            )
            originals.append(row)
        return sorted([*originals, *legacy], key=lambda row: row["uploaded_at"], reverse=True)

    @app.get("/api/knowledge")
    def knowledge(tab: str = "", q: str = "", member: Member = Depends(signed_in)) -> list[dict[str, Any]]:  # noqa: B008
        tab = views.TAB_ALIASES.get(tab, tab)  # old Sponsors links open Contacts (F-605)
        with club(member.club_id) as (store, _, _, api):
            if tab == "documents":
                docs = uploads(store, api, member.club_id)
                return [d for d in docs if q.strip().casefold() in d["title"].casefold()]
            items = (
                store.search(member.club_id, q, limit=50, today=today())  # the app's clock, not the machine's
                if q.strip()
                else visible(store, member.club_id)
            )
            rows = [views.knowledge(i, store.history(i.item_id), today()) for i in items]
        return [r for r in rows if not tab or tab in r["tabs"]]

    @app.post("/api/knowledge/{item_id}/restore")
    def restore_fact(item_id: str, body: RestoreBody, member: Member = Depends(president)) -> dict[str, Any]:  # noqa: B008
        """Bring an expired fact back from the archive with a new end date, or none (D-115). President only."""
        with club(member.club_id) as (store, _, _, _):
            item = store.restore(item_id, member.actor(), clock(), body.valid_to)
            return views.knowledge(item, store.history(item.item_id), today())

    @app.get("/api/knowledge/{item_id}")
    def fact(item_id: str, member: Member = Depends(signed_in)) -> dict[str, Any]:  # noqa: B008
        with club(member.club_id) as (store, _, _, api):
            item = next((i for i in visible(store, member.club_id) if i.item_id == item_id), None)
            if item is None:
                doc = next((d for d in uploads(store, api, member.club_id) if d["item_id"] == item_id), None)
                if doc is not None:
                    return doc
                raise HTTPException(404, "No such item.")
            return views.knowledge(item, store.history(item_id), today())

    def _revise(member: Member, item_id: str, **change: Any) -> dict[str, Any]:
        """A cabinet member's change applies at once as a new version; the old one stays in history (D-138)."""
        with club(member.club_id) as (store, _, _, _):
            item = store.revise(item_id, member.actor(), clock(), **change)
            return views.knowledge(item, store.history(item.item_id), today())

    @app.post("/api/knowledge/{item_id}/edit")
    def edit_fact(item_id: str, body: EditBody, member: Member = Depends(knowledge_edit)) -> dict[str, Any]:  # noqa: B008
        return _revise(
            member, item_id, statement=body.text.strip(), lead_time_days=body.lead_time_days, applies_to=body.applies_to
        )

    @app.post("/api/knowledge/{item_id}/retire")
    def retire_fact(item_id: str, member: Member = Depends(knowledge_edit)) -> dict[str, Any]:  # noqa: B008
        return _revise(member, item_id, retire=True)

    @app.post("/api/knowledge/{item_id}/undo")
    def undo_fact(item_id: str, member: Member = Depends(knowledge_edit)) -> dict[str, Any]:  # noqa: B008
        """Go back to the version before the last change, for example after an automatic update (D-138)."""
        return _revise(member, item_id, undo=True)

    # ------------------------------------------------------------- review

    _FILTER = {  # the Review screen shows one list ("all"); the filters stay for older clients (F-589)
        "facts": {"fact", "rule", "merge"},
        "documents": {"document"},
        "plans": {"plan"},
    }

    @app.get("/api/review")
    def review(filter: str = "all", member: Member = Depends(signed_in)) -> list[dict[str, Any]]:  # noqa: B008
        with club(member.club_id) as (store, _, _, _):
            cards = [
                views.review_card(p, store.latest(p.target_item) if p.target_item else None)
                for p in store.pending.values()
            ]
        wanted = _FILTER.get(filter)
        return [c for c in cards if wanted is None or c["type"] in wanted]

    @app.post("/api/review/{proposal_id}")
    def decide(proposal_id: str, body: DecisionBody, member: Member = Depends(review_approve)) -> dict[str, Any]:  # noqa: B008
        with club(member.club_id) as (store, _, _, _):
            proposal = store.pending.get(proposal_id)
            if proposal is None:
                raise HTTPException(404, "Nothing to review with this id.")
            card = views.review_card(proposal)
            choice = {"keep_a": "approve", "merge": "approve", "keep_b": "reject"}.get(body.decision, body.decision)
            if body.edited_text and choice == "approve":
                choice = "edit"  # the Edit dialog sends its text with a plain approve; it must not be dropped (F-245)
            both = choice in {"both", "keep_both"}
            if choice == "both" and not (body.reason or "").strip():
                raise HTTPException(422, "Explain when both versions are true.")
            edited = None
            if choice == "edit":
                if not body.edited_text:
                    raise HTTPException(422, "Write the corrected fact first.")
                edited = proposal.candidate.model_copy(update={"statement": body.edited_text})
            keeps_layer = proposal.op in (ProposalOp.UPDATE, ProposalOp.MERGE)  # F-163: the known fact's layer wins
            if body.shared is not None and choice != "reject" and not keeps_layer:
                if proposal.candidate.kind is Kind.RULE and not body.shared:
                    raise HTTPException(422, "AUB rules are always shared with every club.")
                edited = rescoped(edited or proposal.candidate, member.club_id, shared=body.shared)
                if edited == proposal.candidate:
                    edited = None
            details = proposal.candidate.details
            if (
                choice != "reject"
                and proposal.op is not ProposalOp.RETIRE
                and isinstance(details, RuleDetails)
                and details.applies_to is None
                and body.applies_to is None
            ):  # F-522: a label nobody chose would drop the rule from plans or put general rules on events
                raise HTTPException(
                    422,
                    "ClubOps wasn't sure: is this rule about each event or about running the club? Pick one.",
                )
            if choice != "reject" and (
                body.lead_time_days is not None or body.valid_to is not None or body.applies_to is not None
            ):
                edited = _card_edits(edited or proposal.candidate, body)
                if edited == proposal.candidate:
                    edited = None
            if both:
                # Keep the known fact as it is and add this one next to it, with the context when one was given.
                note = (body.reason or "").strip()
                if note:
                    base = edited or proposal.candidate
                    edited = base.model_copy(update={"statement": f"{base.statement} Context: {note}"[:1500]})
                store.keep_both(proposal.proposal_id, edited, body.reason, member.actor(), clock())
                outcome = None
            else:
                decision = {
                    "approve": VerifyDecision.ACCEPT,
                    "reject": VerifyDecision.REJECT,
                    "edit": VerifyDecision.ACCEPT_EDITED,
                }[choice]
                if edited is not None and decision is VerifyDecision.ACCEPT:
                    decision = VerifyDecision.ACCEPT_EDITED  # only the sharing changed
                outcome = store.verify(
                    VerifyRequest(proposal=proposal, decision=decision, edited_candidate=edited, reason=body.reason),
                    member.actor(),
                    clock(),
                )
            if outcome is not None and outcome.data is None:
                raise HTTPException(409, "This needs another cabinet member's decision first.")
        card["status"] = "rejected" if choice == "reject" else "approved"
        card["decided_at"] = clock().isoformat()
        return card

    # Deadlines read from OSA mail wait here like facts (D-236): the mail's "From: OSA" line is typed text, so none
    # reaches the calendar until a person approves it. The id also binds the item and source shown.
    MAIL_DEADLINE_ID = re.compile(r"^dl-[0-9a-f]{8}-[a-z][a-z-]{1,40}-[0-9a-f]{64}$")

    def mail_deadline_view(item: CalendarItem, mail_id: str, mails: dict[str, CaptureRequest]) -> dict[str, Any]:
        mail = _summary(mail_id, mails[mail_id]) if mail_id in mails else {}
        return {
            "id": f"{item.item_id.removeprefix('club/')}-{proposal_version(item, mail_id)}",
            "title": item.title,
            "date": item.date.isoformat(),
            "owner_role": item.owner_role,
            "mail_id": mail_id,
            "mail_subject": mail.get("subject", ""),
            "forwarded_by": mail.get("forwarded_by", ""),
        }

    @app.get("/api/review/deadlines")
    def mail_deadlines(member: Member = Depends(signed_in)) -> list[dict[str, Any]]:  # noqa: B008
        """Own club: calendar tasks proposed from OSA mail, waiting for a person, soonest first (D-236)."""
        mails = dict(inbox.read(member.club_id))
        return [mail_deadline_view(i, key, mails) for i, key in calendar_service.mail_deadlines(member.club_id)]

    @app.post("/api/review/deadlines/{deadline_id}")
    def decide_mail_deadline(
        deadline_id: str,
        body: DeadlineDecisionBody,
        background: BackgroundTasks,
        member: Member = Depends(review_approve),  # noqa: B008
    ) -> dict[str, Any]:
        """Approve puts exactly the task shown on the club calendar and sends it to Google; reject drops it (D-236).
        404 when nothing with this id waits for your club; 409 when a person changed that calendar task since."""
        if not MAIL_DEADLINE_ID.fullmatch(deadline_id):
            raise HTTPException(404, "No deadline with this id waits for your club.")
        approve = body.decision == "approve"
        try:
            item_id, version = deadline_id.rsplit("-", 1)
            item = calendar_service.decide_mail_deadline(
                member.club_id, f"club/{item_id}", approve=approve, version=version
            )
        except KeyError:
            raise HTTPException(404, "No deadline with this id waits for your club.") from None
        except ValueError as err:
            raise HTTPException(409, str(err)) from None
        logging.getLogger(__name__).info(
            "mail deadline %s: club=%s item=%s member=%s",
            "approved" if approve else "rejected",
            member.club_id,
            item.item_id,
            member.member_id,
        )
        if approve:
            background.add_task(calendar_service.drain, member.club_id)  # after the reply; a failure stays queued
        return {"id": deadline_id, "status": "approved" if approve else "rejected"}

    # ------------------------------------------------------------- cabinet

    @app.get("/api/cabinet")
    def cabinet_list(member: Member = Depends(signed_in)) -> list[dict[str, str]]:  # noqa: B008
        return [{**m.view(), "role_name": roles.name_of(m)} for m in members.of_club(member.club_id)]

    def role_error(err: RoleError) -> HTTPException:
        return HTTPException(err.status, err.message)

    @app.post("/api/cabinet", status_code=201)
    def add_member(
        body: MemberBody,
        background: BackgroundTasks,
        member: Member = Depends(president),  # noqa: B008
    ) -> dict[str, str]:
        key = body.role_key or (legacy_key(body.role) if body.role is not None else None)
        if key is None:
            raise HTTPException(422, "Choose a role for the new member.")
        if key == Role.MEMBER.value:
            raise HTTPException(422, "only cabinet members and the adviser have accounts")
        if members.by_email(body.email) is not None:
            raise HTTPException(409, "This e-mail is already on a cabinet list.")
        with roles.lock:  # the role can't be deleted between checking it and adding the member (F-407)
            if key == perms.ADVISER_KEY:
                label, reader = Role.ADVISER, False
            else:
                try:
                    held = roles.resolve(member.club_id, key)
                except RoleError as err:
                    raise role_error(err) from None
                label, reader = held.task_label, perms.CALENDAR_ACCESS in held.features
            try:
                added = members.add(member.club_id, body.name, body.email, label, key)
            except ValueError as err:
                raise HTTPException(422, str(err)) from None
        if reader:  # read-only access to the club calendar; sent after the reply, retried on failure
            calendar_service.share_with(member.club_id, added.email, grant=True)
            background.add_task(calendar_service.drain, member.club_id)
        return {**added.view(), "role_name": roles.name_of(added)}

    @app.delete("/api/cabinet", status_code=204)
    def remove_member(
        background: BackgroundTasks,
        body: RemoveBody = Body(...),  # noqa: B008
        member: Member = Depends(president),  # noqa: B008
    ) -> None:
        if body.member_id == member.member_id:
            raise HTTPException(422, "You can't remove yourself; hand over the presidency first.")
        leaving = next((m for m in members.of_club(member.club_id) if m.member_id == body.member_id), None)
        reader = leaving is not None and perms.CALENDAR_ACCESS in roles.features_for(leaving)
        if not members.remove(member.club_id, body.member_id):
            raise HTTPException(404, "No such member in your club.")
        if leaving is not None and reader:  # features read before the removal
            calendar_service.share_with(member.club_id, leaving.email, grant=False)
            background.add_task(calendar_service.drain, member.club_id)

    # --------------------------------------------------------- roles (J-25)

    @app.get("/api/roles")
    def list_roles(member: Member = Depends(signed_in)) -> dict[str, Any]:  # noqa: B008
        """The club's roles with their features and how many people hold each; any signed-in member reads it."""
        held = members.of_club(member.club_id)
        return {
            "roles": [r.view(sum(m.role_key == r.key for m in held)) for r in roles.of_club(member.club_id)],
            "features": list(perms.FEATURES),
            "task_labels": sorted(label.value for label in perms.TASK_LABELS),
        }

    @app.post("/api/roles", status_code=201)
    def create_role(body: RoleBody, member: Member = Depends(president)) -> dict[str, Any]:  # noqa: B008
        try:
            return roles.create(member.club_id, body.name, body.features, body.task_label).view()
        except RoleError as err:
            raise role_error(err) from None

    @app.patch("/api/roles/{key}")
    def edit_role(
        key: str,
        body: RolePatch,
        background: BackgroundTasks,
        member: Member = Depends(president),  # noqa: B008
    ) -> dict[str, Any]:
        """Base roles answer 403. Turning calendar access on or off queues the reader change for every holder,
        through the same queue adding and removing a member uses (J-21)."""
        try:
            before, after = roles.update(
                member.club_id, key, name=body.name, features=body.features, task_label=body.task_label
            )
        except RoleError as err:
            raise role_error(err) from None
        holders = members.holding(member.club_id, key)
        if after.task_label is not before.task_label:
            members.relabel(member.club_id, key, after.task_label)
        grant = perms.CALENDAR_ACCESS in after.features
        if grant != (perms.CALENDAR_ACCESS in before.features) and holders:
            for person in holders:
                calendar_service.share_with(member.club_id, person.email, grant=grant)
            background.add_task(calendar_service.drain, member.club_id)
        return after.view(len(holders))

    @app.delete("/api/roles/{key}", status_code=204)
    def delete_role(key: str, member: Member = Depends(president)) -> None:  # noqa: B008
        try:
            roles.delete(member.club_id, key)
        except RoleError as err:
            raise role_error(err) from None

    # -------------------------------------------------- club sign-up (J-25)

    def requester_email(credential: str | None, typed: str | None) -> str:
        email: str | None = None
        if credential:
            email = verified_email(credential)
        elif config.dev_login and typed:
            email = typed.strip().lower()
        if not email:
            raise HTTPException(403, "Sign in with Google to ask for a club.")
        return email

    @app.post("/api/clubs/requests", status_code=201)
    def request_club(body: ClubRequestBody) -> dict[str, Any]:
        """Ask for a new club. The e-mail comes from a verified Google token (or the dev sign-in when it is on).
        No session is started and no club data is shown: the ClubOps admin must approve first (J-38)."""
        email = requester_email(body.credential, body.email)
        try:
            return club_requests.create(email, body.name, body.club_name, clock()).view()
        except RoleError as err:
            raise role_error(err) from None

    @app.post("/api/clubs/requests/mine")
    def my_club_request(body: MyRequestBody) -> dict[str, Any]:
        """Login fallback for club requests. An active handover takes priority over an earlier request."""
        email = requester_email(body.credential, body.email)
        if invites.open_for(email, clock()) is not None:
            raise HTTPException(404, "No club request applies to this sign-in.")
        found = club_requests.latest_for(email)
        if found is None:
            raise HTTPException(404, "No club request for this account.")
        return {"status": found.status, "club_name": found.club_name, "reason": found.reason}

    @app.get("/api/handover/{role}")
    def handover(role: Role, member: Member = Depends(signed_in)) -> dict[str, Any]:  # noqa: B008
        with club(member.club_id) as (store, _, _, _):
            request = HandoverRequest(club_id=member.club_id, role=role, outgoing=member.member_id, as_of=today())
            return dict(guide_view(build_handover(store, request), store.current(member.club_id, today())))

    @app.get("/api/handover-overview")
    def handover_summary(member: Member = Depends(signed_in)) -> dict[str, Any]:  # noqa: B008
        """Per cabinet role: open work that moves to the next officer, and how thin its knowledge is (read-only)."""
        events, tasks = event_rows(member.club_id)
        held: dict[Role, str] = {}
        for m in members.of_club(member.club_id):
            if m.is_cabinet:
                held.setdefault(m.role, roles.name_of(m))
        with club(member.club_id) as (store, _, _, _):
            items = store.visible(member.club_id)
        order = list(Role)
        return handover_overview(sorted(held.items(), key=lambda kv: order.index(kv[0])), events, tasks, items, today())

    # ------------------------------------------- handover interviews (C-55)

    def own_interview(member: Member, row: dict[str, Any] | None) -> dict[str, Any] | None:
        """The president sees every interview; an officer only the one addressed to them."""
        if row is None or (member.role is not Role.PRESIDENT and row["outgoing_id"] != member.member_id):
            return None
        return interviews.view(member.club_id, row)

    @app.get("/api/handover-interviews")
    def list_interviews(member: Member = Depends(signed_in)) -> list[dict[str, Any]]:  # noqa: B008
        with club(member.club_id) as (_, _, _, api):
            found = [own_interview(member, row) for row in api.interviews()]
        return [v for v in found if v is not None]

    @app.get("/api/handover-interviews/{role}")
    def get_interview(
        role: Role,
        member_id: str | None = None,
        member: Member = Depends(signed_in),  # noqa: B008
    ) -> dict[str, Any] | None:
        wanted = member_id if member.role is Role.PRESIDENT else member.member_id
        with club(member.club_id) as (_, _, _, api):
            return own_interview(member, api.interview(role.value, wanted))

    @app.post("/api/handover-interviews/start")
    def start_interview(
        body: StartInterviewBody,
        background: BackgroundTasks,
        member: Member = Depends(president),  # noqa: B008
    ) -> dict[str, Any]:
        """Prepare the outgoing officer's questions. Repeating it returns the same open interview (no new cost)."""
        officer = members.get(body.member_id)
        if (
            officer is None
            or officer.club_id != member.club_id
            or officer.role is not body.role
            or not officer.is_cabinet
        ):
            raise HTTPException(404, "No such officer holds that role in your club.")
        if body.due is not None and not today() <= body.due <= today() + timedelta(days=366):
            raise HTTPException(422, "Pick a due date from today to a year ahead.")
        with club(member.club_id) as (store, _, _, api):
            existing = api.interview(body.role.value, officer.member_id)
            if existing is not None and existing["status"] == "questions":
                return interviews.view(member.club_id, existing)
            gaps = deterministic_gaps(store, GapRequest(club_id=member.club_id, role=body.role, as_of=today())).gaps
            row: dict[str, Any] = {
                "interview_id": f"hi-{body.role.value}-{uuid.uuid4().hex[:10]}",
                "role": body.role.value,
                "outgoing_id": officer.member_id,
                "outgoing_name": officer.name,
                "started_by": member.member_id,
                "started_at": clock().isoformat(),
                "revision": 1,
                "status": "questions",
                "questions": interviews.build_questions(
                    gaps, {i.item_id for i in store.current(member.club_id, today()) if i.club_id == member.club_id}
                ),
                "answers": {},
                "skipped": 0,
                "last_sent": 0,
                "submissions": [],
                "review_ids": [],
            }
            api.save_interview(row)
            note = interviews.calendar_note(member.club_id, row, body.due or today() + timedelta(days=7))
            send_to_calendar([note], api, background)
            return interviews.view(member.club_id, row)

    @app.post("/api/handover-interviews/{role}/cancel", status_code=204)
    def cancel_interview(
        role: Role,
        body: CancelInterviewBody,
        background: BackgroundTasks,
        member: Member = Depends(president),  # noqa: B008
    ) -> None:
        """Take a handover back (Start over), answered or not, with its calendar note, until the role is handed over."""
        with club(member.club_id) as (_, _, _, api):
            row = next((r for r in api.interviews() if r["interview_id"] == body.interview_id), None)
            if row is None or row["role"] != role.value:
                raise HTTPException(404, "This handover has not started.")
            if row.get("successor"):
                raise HTTPException(409, "This role was already handed over, so it can't be cancelled.")
            api.delete_interview(row["interview_id"])
            note = interviews.calendar_note(member.club_id, row, today())
            sent = [i for i in api.calendar() if i.item_id == note.item_id]
            if sent:
                gone = cancel_items(sent)
                api.put_calendar(gone)
                if calendar_service.enqueue_approved(gone):
                    background.add_task(calendar_service.drain, member.club_id)

    # One server process is assumed, as for planner runs: which interview is being read is held in memory.
    reading: set[tuple[str, str]] = set()
    reading_lock = threading.Lock()

    @app.post("/api/handover-interviews/{role}/answers")
    def send_interview(
        role: Role,
        body: InterviewSubmission,
        background: BackgroundTasks,
        member: Member = Depends(chat),  # noqa: B008
    ) -> dict[str, Any]:
        """The assigned officer sends optional answers once; facts wait in Review. A repeated id changes nothing,
        and a second send while the first is still being read is refused before it can pay for the same answers."""
        key = (member.club_id, body.interview_id)
        with reading_lock:
            if key in reading:
                raise HTTPException(409, "Your answers are still being read. Check the saved status in a moment.")
            reading.add(key)
        try:
            return receive_answers(role, body, member, background)
        finally:
            with reading_lock:
                reading.discard(key)

    def receive_answers(
        role: Role, body: InterviewSubmission, member: Member, background: BackgroundTasks
    ) -> dict[str, Any]:
        with club(member.club_id) as (_, _, _, api):
            found = (r for r in api.interviews() if r["interview_id"] == body.interview_id and r["role"] == role.value)
            row = next(found, None)
        if row is None:
            raise HTTPException(404, "This handover has not started.")
        if row["outgoing_id"] != member.member_id:
            raise HTTPException(403, "Only the officer this handover is for can send answers.")
        if body.id in row["submissions"]:
            return interviews.view(member.club_id, row)
        if body.revision != row["revision"]:
            raise HTTPException(409, "The saved handover changed. Reload it before sending again.")
        # Questions skipped in an earlier send stay open: the officer can answer them later.
        asked = {q["id"] for q in row["questions"] if not row["answers"].get(q["id"])}
        if not asked:
            raise HTTPException(409, "Every question of this handover is already answered.")
        given = {a.question_id: a.text.strip() for a in body.answers if a.text.strip()}
        if not asked.issuperset(a.question_id for a in body.answers):
            raise HTTPException(422, "An answer does not match a question of this handover.")
        review_ids: list[str] = []
        if given:  # nothing typed means no paid call
            review_ids = learn(
                member,
                [
                    untrusted(
                        interviews.source_text(row, given), SourceKind.INTERVIEW, f"handover/{row['interview_id']}"
                    )
                ],
            )
        updated = {
            **row,
            "answers": {**row["answers"], **given},
            "skipped": len(asked) - len(given),
            "last_sent": len(given),
            "submissions": [*row["submissions"], body.id],
            "review_ids": [*row["review_ids"], *review_ids],
            "revision": row["revision"] + 1,
            "status": "done",
        }
        with club(member.club_id) as (_, _, _, api):
            if not api.save_interview(updated, expected_revision=row["revision"]):
                raise HTTPException(409, "The saved handover changed. Reload it before sending again.")
            note = interviews.calendar_note(member.club_id, row, today())
            notes = [
                item.model_copy(update={"status": CalendarStatus.DONE})
                for item in api.calendar()
                if item.item_id == note.item_id
            ]
            send_to_calendar(notes, api, background)
        return interviews.view(member.club_id, updated)

    # ------------------------------------------------- handover invitations

    def club_title(club_id: str) -> str:
        return club_id.replace("-", " ").title()

    def invite_failed(err: InviteError) -> HTTPException:
        return HTTPException(err.status, err.message)

    def invite_for(member: Member, invite_id: str) -> dict[str, Any]:
        """An invitation of this club that the president, or the officer being replaced, may act on."""
        try:
            found = invites.get(invite_id, clock())
        except InviteError as err:
            raise invite_failed(err) from None
        if found["club_id"] != member.club_id or (
            member.role is not Role.PRESIDENT and found["outgoing_id"] != member.member_id
        ):
            raise HTTPException(404, "No such invitation.")
        return found

    def invite_view(found: dict[str, Any]) -> dict[str, Any]:
        outgoing = members.get(found["outgoing_id"])
        return {**found, "outgoing_name": outgoing.name if outgoing else ""}

    @app.post("/api/handover-interviews/{role}/hand-over")
    def hand_over_interview(
        role: Role,
        body: HandOverBody,
        request: Request,
        member: Member = Depends(chat),  # noqa: B008
    ) -> dict[str, Any]:
        """The outgoing officer (or the president) invites the successor. Nothing changes hands yet: the role changes
        hands when the successor signs in with the invited Google account (D-227, see ``invites.py``)."""
        with club(member.club_id) as (_, _, _, api):
            row = next((r for r in api.interviews() if r["interview_id"] == body.interview_id), None)
        if row is None or row["role"] != role.value:
            raise HTTPException(404, "This handover has not started.")
        if row.get("successor"):
            raise HTTPException(409, "This role was already handed over.")
        outgoing = members.get(row["outgoing_id"])
        if outgoing is None or outgoing.club_id != member.club_id:
            raise HTTPException(404, "No such officer to hand over from.")
        if member.role is not Role.PRESIDENT and member.member_id != outgoing.member_id:
            raise HTTPException(403, "Only the president or the outgoing officer can hand over this role.")
        email = body.email.strip().lower()
        if config.beta_test_users and email not in config.beta_test_users:
            raise HTTPException(
                422,
                f"{email} is not a test user of the beta app. Ask the admin to add it in Google's test users first.",
            )
        try:
            turnover.check_successor(member.club_id, outgoing.member_id, email)
        except TurnoverError as err:
            raise HTTPException(err.status, err.message) from None
        role_name = roles.name_of(outgoing)
        try:
            invite, token = invites.create(
                club_id=member.club_id,
                interview_id=body.interview_id,
                role=role.value,
                role_name=role_name,
                outgoing_id=outgoing.member_id,
                invited_by=member.member_id,
                name=body.name,
                email=email,
                now=clock(),
            )
        except InviteError as err:
            raise invite_failed(err) from None
        link = f"{config.public_url or request.headers.get('origin', '')}/accept-invite?token={token}"
        sent, problem = False, ""
        subject, text = invite_mail(role_name, club_title(member.club_id), outgoing.name, link)
        try:
            gmail_service.send_notice(email, subject, text)
            sent = True
        except GmailConnectError as err:
            problem = str(err)  # the sender is shown the link and this reason instead
        return {
            "invited": True,
            "email_sent": sent,
            "email_problem": problem,
            "link": None if sent else link,
            "invite": invite_view(invite),
        }

    @app.get("/api/handover-invites")
    def invite_list(member: Member = Depends(signed_in)) -> list[dict[str, Any]]:  # noqa: B008
        """Own club: the president sees every invitation, an officer only those replacing them."""
        found = invites.listing(clock(), member.club_id)
        if member.role is not Role.PRESIDENT:
            found = [i for i in found if i["outgoing_id"] == member.member_id]
        return [invite_view(i) for i in found]

    @app.post("/api/handover-invites/{invite_id}/cancel", status_code=204)
    def invite_cancel(invite_id: str, member: Member = Depends(chat)) -> None:  # noqa: B008
        invite_for(member, invite_id)
        try:
            invites.set_status(invite_id, "cancelled", only_from=("pending", "accepted"))
        except InviteError as err:
            raise invite_failed(err) from None

    def record_successor(found: dict[str, Any]) -> None:
        """The handover interview names who took the role, for Review and the role reference."""
        with club(found["club_id"]) as (_, _, _, api):
            row = next((r for r in api.interviews() if r["interview_id"] == found["interview_id"]), None)
            if row is not None:
                api.save_interview(
                    {
                        **row,
                        "successor": {"name": found["name"], "email": found["email"]},
                        "revision": row["revision"] + 1,
                    },
                    expected_revision=row["revision"],
                )

    def hand_over_invite(actor: Member, found: dict[str, Any], background: BackgroundTasks) -> None:
        """Claim the invitation, then swap the role. A refused swap puts the invitation back as it was."""
        try:
            previous = invites.claim(found["invite_id"], clock())  # a double click or two sign-ins swap once
        except InviteError as err:
            raise invite_failed(err) from None
        try:
            change = turnover.hand_over(actor, found["outgoing_id"], found["name"], found["email"], clock())
        except TurnoverError as err:
            invites.set_status(found["invite_id"], previous, only_from=("done",))
            raise HTTPException(err.status, err.message) from None
        record_successor(found)
        if change.grant or change.revoke:
            turnover_access(found["club_id"], change, background)

    def complete_invite(found: dict[str, Any], response: Response, background: BackgroundTasks) -> dict[str, Any]:
        """The invited person proved the invited address (D-227): the role changes hands now, with no second
        confirmation, the outgoing officer's session ends, and the successor is signed in."""
        if found["status"] != "done":
            outgoing = members.get(found["outgoing_id"])
            if outgoing is None or outgoing.club_id != found["club_id"]:
                raise HTTPException(
                    409, "The officer this invitation replaces is no longer on the cabinet. Ask for a new invitation."
                )
            hand_over_invite(outgoing, found, background)
        member = members.by_email(found["email"])
        if member is None or member.club_id != found["club_id"]:
            raise HTTPException(409, "The cabinet changed since this invitation. Ask for a new one.")
        return start_session(response, member)

    @app.post("/api/handover-invites/{invite_id}/leave")
    def invite_leave(
        invite_id: str,
        background: BackgroundTasks,
        member: Member = Depends(chat),  # noqa: B008
    ) -> dict[str, Any]:
        """An invitation accepted before D-227 (still waiting for Leave): the role changes hands now and the
        outgoing officer's session ends. Newer invitations complete when the successor signs in."""
        found = invite_for(member, invite_id)
        if found["status"] != "accepted":
            raise HTTPException(409, "The successor has not accepted yet.")
        hand_over_invite(member, found, background)
        return {"left": True, "session_ended": member.member_id == found["outgoing_id"]}

    @app.get("/api/handover-invites/preview")
    def invite_preview(token: str) -> dict[str, Any]:
        """Public: what the link is for, shown before the invitee signs in. Needs the secret token."""
        try:
            found = invites.by_token(token, clock())
        except InviteError as err:
            raise invite_failed(err) from None
        return {
            "role_name": found["role_name"],
            "club_name": club_title(found["club_id"]),
            "name": found["name"],
            "status": found["status"],
        }

    @app.post("/api/handover-invites/accept")
    def invite_accept(body: AcceptInviteBody, response: Response, background: BackgroundTasks) -> dict[str, Any]:
        """Public: the invitee proves the invited address with Google. Only that account can accept, and accepting
        hands the role over at once and signs them in (D-227)."""
        try:
            dev = (
                body.credential.removeprefix("dev:")
                if config.dev_login and body.credential.startswith("dev:")
                else None
            )
            found = invites.accept(body.token, dev or verified_email(body.credential), clock())
        except InviteError as err:
            raise invite_failed(err) from None
        complete_invite(found, response, background)
        return {
            "role_name": found["role_name"],
            "club_name": club_title(found["club_id"]),
            "name": found["name"],
            "status": "done",
        }

    @app.get("/api/operator/handover-invites")
    def operator_invites(who: Admin = Depends(admin)) -> list[dict[str, Any]]:  # noqa: B008
        """The ClubOps admin (J-38; was the operator): every club's invitations, newest first."""
        return [invite_view(i) for i in invites.listing(clock())]

    @app.post("/api/operator/handover-invites/{invite_id}/cancel", status_code=204)
    def operator_invite_cancel(invite_id: str, who: Admin = Depends(admin)) -> None:  # noqa: B008
        try:
            invites.set_status(invite_id, "cancelled", only_from=("pending", "accepted"))
        except InviteError as err:
            raise invite_failed(err) from None
        audit.record(who, "cancel_invite", f"invite:{invite_id}", clock())

    @app.post("/api/operator/clubs/{club_id}/president")
    def operator_set_president(
        club_id: str,
        body: SetPresidentBody,
        who: Admin = Depends(admin),  # noqa: B008
    ) -> dict[str, Any]:
        """The ClubOps admin (J-38; was the operator): put a named person back as the club's president after a
        mistake."""
        try:
            found = turnover.set_president(club_id, body.name, body.email)
        except TurnoverError as err:
            raise HTTPException(err.status, err.message) from None
        audit.record(who, "set_president", f"club:{club_id}", clock())
        return found

    # --------------------------------------------------------------- usage

    @app.get("/api/usage")
    def usage(member: Member = Depends(signed_in)) -> dict[str, Any]:  # noqa: B008
        month = clock().strftime("%Y-%m")
        with club(member.club_id) as (_, _, _, api):
            used = api.usage(month)
        by_feature = [
            {"name": FEATURES.get(key, key), "calls": calls, "cost_usd": float(cost)}
            for key, (calls, cost) in sorted(used.items(), key=lambda kv: -kv[1][1])
            if calls
        ]
        return {
            "month": month,
            "cost_usd": float(sum((cost for _, cost in used.values()), Decimal("0"))),
            "calls": sum(calls for calls, _ in used.values()),
            "most_expensive_feature": by_feature[0]["name"] if by_feature else "",
            "by_feature": by_feature,
            **usage_details(config.data_dir, member.club_id, month),
        }

    # ---------------------------------------------------- learning (T-18)

    def learn(
        member: Member, sources: list[Untrusted], event_id: str | None = None, extra: list[Candidate] | None = None
    ) -> list[str]:
        """Proposed facts go to Review; nothing is saved as known until a person approves (D-41)."""
        with metered(member.club_id, "teach") as budget, club(member.club_id) as (store, _, _, _):
            # Every path that learns labels new rules, so a taught rule is not stuck unlabelled in Review (F-600).
            learner = Learner(new_client(), store, ScopeLabeller(new_client()))
            result = learner.learn(
                CaptureRequest(club_id=member.club_id, sources=sources, context_event=event_id),
                today(),
                budget,
                extra,
            )
        if result.sources_failed and not result.proposals:
            # The model did not answer: saying "no fact found" hid the failure and lost the teaching (F-555).
            raise HTTPException(502, "ClubOps could not read that this time, so nothing was learned. Try again.")
        return [p.proposal_id for p in result.proposals]

    def untrusted(text: str, kind: SourceKind, source_id: str, locator: str | None = None) -> Untrusted:
        return Untrusted(
            content=text,
            source=SourceRef(kind=kind, source_id=source_id[:200], locator=locator, observed_at=clock()),
        )

    chat_threads = ChatThreads(config.data_dir / "chat-threads.db")

    def chat_thread(member: Member, thread_id: str | None, event_id: str | None) -> tuple[str | None, str | None]:
        """The member's own thread (404 for an unknown or someone else's) and the event it belongs to.
        A new conversation (no thread yet) checks that the event is this club's. Nothing is created here."""
        if thread_id:
            thread = chat_threads.get(thread_id, member.club_id, member.member_id)
            if thread is None:
                raise HTTPException(404, "No such conversation.")
            return thread.id, thread.event_id
        if event_id:
            with club(member.club_id) as (_, _, _, api):
                event = api.event(event_id)
            if event is None or event.spec.club_id != member.club_id:
                raise HTTPException(404, "No such event.")
        return None, event_id or None

    def save_chat(member: Member, thread_id: str | None, event_id: str | None, text: str, reply: dict[str, Any]) -> str:
        """Keep the member's message and the reply in their thread, creating the thread on the first message."""
        now = clock()
        if thread_id is None:
            thread_id = chat_threads.create(member.club_id, member.member_id, event_id, text, now)
        chat_threads.append(thread_id, [("user", text, None), ("assistant", str(reply["text"]), reply)], now)
        return thread_id

    @app.post("/api/chat/teach")
    def teach(body: AnswerBody, member: Member = Depends(chat)) -> dict[str, Any]:  # noqa: B008
        thread_id, event_id = chat_thread(member, body.thread_id, body.event_id)
        ids = learn(
            member, [untrusted(body.text, SourceKind.USER_INPUT, f"chat/{member.member_id}/{clock():%Y%m%d%H%M%S}")]
        )
        if not ids:
            out: dict[str, Any] = {
                "kind": "learned",
                "text": "I didn't find a fact to keep in that message.",
                "review_id": "",
            }
        else:
            with club(member.club_id) as (store, _, _, _):
                first = store.pending[ids[0]].candidate.statement
            more = f" (+{len(ids) - 1} more)" if len(ids) > 1 else ""
            out = {"kind": "learned", "text": f"New fact sent for review: {first}{more}", "review_id": ids[0]}
        return out | {"thread_id": save_chat(member, thread_id, event_id, body.text, out)}

    @app.post("/api/events/{event_id}/after-event")
    def after_event(event_id: str, body: AfterEventBody, member: Member = Depends(upload_feature)) -> dict[str, Any]:  # noqa: B008
        with club(member.club_id) as (_, directory, _, api):
            event = api.event(event_id)
            if event is None:
                raise HTTPException(404, "No such event.")
            answers = {k.strip()[:200]: v.strip()[:2000] for k, v in body.answers.items() if v.strip()}
            if not answers:
                raise HTTPException(422, "Answer at least one question.")
            text = "\n".join(f"{q}: {a}" for q, a in answers.items())
        ids = learn(member, [untrusted(text, SourceKind.RETROSPECTIVE, f"after-event/{event_id}")], event_id)
        draft = Draft(
            event_id=event_id,
            draft_type=DraftType.IMPACT_REPORT,
            template_version="plain-v1",
            body=f"Impact report: {event.spec.title or event_id}\n\n{text}"[:5000],
        )
        with club(member.club_id) as (_, directory, _, api):
            api.put_draft(draft)  # kept, so the event's Drafts tab still shows it after a reload
            record = directory.event(event_id)
            if record is not None:
                directory.put_event(record.model_copy(update={"status": EventStatus.CLOSED, "outcome": text[:1000]}))
        return {"draft": views.draft(draft), "review_count": len(ids)}

    # ------------------------------------------------------------- drafts (J-07, D-279)

    drafts_member = Depends(drafts)

    def draft_kind(name: str) -> DraftType:
        for kind, web in views.WEB_DRAFT.items():
            if name in (web, kind.value):
                return kind
        raise HTTPException(404, "Unknown draft type.")

    @app.post("/api/events/{event_id}/drafts/{draft_type}")
    def write_draft(event_id: str, draft_type: str, body: DraftBody, member: Member = drafts_member) -> dict[str, Any]:
        """One click, one model call under the per-plan cap; the result stays a draft nobody sends (D-41)."""
        kind = draft_kind(draft_type)
        with club(member.club_id) as (_, _, _, api):
            event = api.event(event_id)
            statuses = api.approval_statuses(event_id)
        if event is None or event.spec.club_id != member.club_id:
            raise HTTPException(404, "No such event.")
        facts = views.draft_facts(event.spec)
        if event.spec.activities:  # what happens, from the current facts; never names a date (F-624, F-640)
            facts["what_happens"] = event.spec.activities
        habits = [  # a step marked not needed is not something people are told to do (F-652)
            t.title
            for t in (event.plan.tasks if event.plan else [])
            if t.from_item and statuses.get(views.dismiss_key(t)) != "not_needed"
        ]
        if habits:  # e.g. the reminder tells people to bring what the club always asks for (D-280)
            facts["club_habits"] = "; ".join(habits)[:1000]
        if not facts.get("title"):
            raise HTTPException(422, "Give the event a title before writing a draft.")
        instruction = (body.instruction or "").strip()
        request = DraftRequest(
            club_id=member.club_id,
            event_id=event_id,
            draft_type=kind,
            instruction=untrusted(instruction, SourceKind.USER_INPUT, f"draft/{event_id}") if instruction else None,
            tone=body.tone,
        )
        writer = draft_whatsapp if kind in WHATSAPP_DRAFTS else draft_template
        try:
            # One call, plus one retry of an unusable answer, inside the per-plan cap (D-305).
            with metered(member.club_id, "draft", Budget(max_usd=Decimal("0.05"), max_steps=2)) as budget:
                draft = writer(request, event_facts=facts, examples=[], model=new_client(), budget=budget)
        except CapabilityError as err:  # say what went wrong in plain words, never the provider's text (F-608)
            logging.getLogger(__name__).warning("draft %s failed: %s", kind.value, err.code)
            status, message = _DRAFT_ERRORS.get(err.code, _DRAFT_ERRORS[ErrorCode.UPSTREAM_ERROR])
            if err.code is ErrorCode.INTERNAL and ("not configured" in err.message or "prices not set" in err.message):
                status, message = 503, "AI drafting is not set up on this server yet. Ask the app's admin."
            raise HTTPException(status, message) from None
        except ValueError:
            raise HTTPException(422, "This draft needs the event's title. Add it, then write the draft.") from None
        with club(member.club_id) as (_, _, _, api):
            api.put_draft(draft)
        return draft.model_dump(mode="json")

    @app.get("/api/events/{event_id}/expense-form.xlsx")
    def expense_form_file(event_id: str, member: Member = drafts_member) -> Response:
        """AUB's own expense sheet with the event's header filled in; the cabinet adds items and prices (F-391)."""
        with club(member.club_id) as (_, _, _, api):
            event = api.event(event_id)
        if event is None or event.spec.club_id != member.club_id:
            raise HTTPException(404, "No such event.")
        data = expense_sheet(event.spec, registry.name(member.club_id))
        return Response(
            data,
            media_type=EXPENSE_MIME,
            headers={
                "Content-Disposition": 'attachment; filename="Expense Form.xlsx"',
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.put("/api/events/{event_id}/drafts/{draft_type}")
    def save_draft(
        event_id: str, draft_type: str, body: DraftTextBody, member: Member = drafts_member
    ) -> dict[str, Any]:
        """A person's own edit of a draft already written: no model call."""
        kind = draft_kind(draft_type)
        with club(member.club_id) as (_, _, _, api):
            old = next((d for d in api.drafts(event_id) if d.draft_type is kind), None)
            if old is None:
                raise HTTPException(404, "Write the draft first.")
            draft = old.model_copy(update={"body": body.text})
            api.put_draft(draft)
        return views.draft(draft)

    @app.put("/api/events/{event_id}/proposal/{field_id}")
    def save_proposal_answer(
        event_id: str,
        field_id: str,
        body: ProposalAnswerBody,
        member: Member = Depends(plan_events),  # noqa: B008
    ) -> dict[str, Any]:
        """A person's own answer on the Proposal tab (F-608). The live site had no route for it, so every save
        said "not available yet". Nothing is submitted to OSA."""
        problem = editable_field(field_id)
        if problem is not None:
            raise HTTPException(422 if "never stores" in problem else 404, problem)
        with club(member.club_id) as (_, _, _, api):
            event = api.event(event_id)
            if event is None or event.spec.club_id != member.club_id:
                raise HTTPException(404, "No such event.")
            api.put_proposal_answer(event_id, field_id, body.value.strip())
        rows = event_detail(member.club_id, event_id, member.member_id)["proposal"]
        row = next((r for r in rows if r["field_id"] == field_id), None)
        return row or {"field_id": field_id, "value": body.value.strip(), "origin": "stated"}

    def original_view(member: Member, doc_id: str) -> dict[str, Any]:
        with club(member.club_id) as (store, _, _, api):
            row = next((d for d in uploads(store, api, member.club_id) if d["item_id"] == doc_id), None)
        if row is None:
            raise HTTPException(404, "No such document.")
        return row

    def finish_original(member: Member, doc_id: str, count: int, note: str = "") -> dict[str, Any]:
        DocumentLibrary(config.data_dir, member.club_id).finish(doc_id, "ready", count, note)
        return original_view(member, doc_id)

    @app.get("/api/documents/{doc_id}/download")
    def download_original(doc_id: str, member: Member = Depends(signed_in)) -> Response:  # noqa: B008
        from urllib.parse import quote

        row = original_view(member, doc_id)
        if not row.get("download_url"):
            raise HTTPException(404, "This original was not retained. Upload it again.")
        saved = DocumentLibrary(config.data_dir, member.club_id).content(doc_id)
        if saved is None:
            raise HTTPException(404, "No such document.")
        data, mime, name = saved
        # Clicking a document opens it. Only types a browser shows without running anything open in the tab;
        # every other type downloads, so the page that serves the file never runs the file's own code.
        shown = (
            "inline"
            if mime in {"application/pdf", "text/plain", "text/csv", "image/png", "image/jpeg", "image/webp"}
            else "attachment"
        )
        return Response(
            data,
            media_type=mime,
            headers={
                "Content-Disposition": f"{shown}; filename*=UTF-8''" + quote(name, safe=""),
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.get("/api/documents/{doc_id}/image")
    def original_image(doc_id: str, member: Member = Depends(signed_in)) -> Response:  # noqa: B008
        saved = DocumentLibrary(config.data_dir, member.club_id).content(doc_id)
        if saved is None or (mime := image_type(saved[0])) is None:
            raise HTTPException(404, "No supported image.")
        return Response(
            saved[0],
            media_type=mime,
            headers={
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.post("/api/documents/{doc_id}/logo")
    def select_logo(doc_id: str, member: Member = Depends(president)) -> dict[str, Any]:  # noqa: B008
        """A retained image becomes the club's one shared logo (C-56): same store, checks and president rule."""
        library = DocumentLibrary(config.data_dir, member.club_id)
        saved = library.content(doc_id)
        if saved is None:
            raise HTTPException(404, "No such document.")
        if image_type(saved[0]) is None:
            raise HTTPException(422, "Select a PNG, JPEG or WebP image for the logo.")
        logo = logos.save(member.club_id, saved[0])
        library.set_logo(doc_id)
        return {"club_id": member.club_id, "logo": logo}

    @app.post("/api/documents")
    async def upload(file: UploadFile, member: Member = Depends(upload_feature)) -> dict[str, Any]:  # noqa: B008
        name = (file.filename or "document")[:120]
        data = await file.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            raise HTTPException(413, "The file is too big (10 MB at most).")
        doc_id = DocumentLibrary(config.data_dir, member.club_id).save(name, data, clock(), member.name)
        if image_type(data):
            return original_view(member, doc_id)
        return read_original(doc_id, member)

    @app.post("/api/documents/{doc_id}/extract")
    def read_original(doc_id: str, member: Member = Depends(upload_feature)) -> dict[str, Any]:  # noqa: B008
        library = DocumentLibrary(config.data_dir, member.club_id)
        saved = library.content(doc_id)
        row = original_view(member, doc_id)
        if saved is None or row["file_status"] == "unavailable":
            raise HTTPException(404, "This original was not retained.")
        if row["file_status"] == "ready":
            return row
        if row["file_status"] == "unsupported":
            raise HTTPException(422, row["note"])
        if not library.start_extraction(doc_id):
            raise HTTPException(409, "This document is already being read.")
        data, _, name = saved
        try:
            return extract_original(member, doc_id, name, data)
        except HTTPException as error:
            current = next(r for r in library.records() if r["id"] == doc_id)
            # a file ClubOps cannot read (422) stays unsupported; a model or server failure can be retried (F-421)
            status = "unsupported" if error.status_code == 422 else "failed"
            library.finish(doc_id, status, current["facts"], f"Original saved. {error.detail}")
            raise HTTPException(error.status_code, f"Original saved in Documents. {error.detail}") from None
        except Exception:
            current = next(r for r in library.records() if r["id"] == doc_id)
            library.finish(doc_id, "failed", current["facts"], "Original saved. Reading failed; you can retry.")
            raise

    def extract_original(member: Member, doc_id: str, name: str, data: bytes) -> dict[str, Any]:
        kind = name.lower().rsplit(".", 1)[-1]
        note = ""
        extra: list[Candidate] = []
        if kind == "xlsx":
            try:
                book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            except Exception:
                raise HTTPException(422, "This spreadsheet can't be opened.") from None
            rows: list[list[object]] = [list(r) for ws in book.worksheets[:3] for r in ws.iter_rows(values_only=True)]
            extra = price_list(rows, member.club_id, name, clock())
            for candidate in extra:
                candidate.item = candidate.item.model_copy(
                    update={
                        "sources": [
                            ref.model_copy(update={"source_id": f"upload/{doc_id}"}) for ref in candidate.item.sources
                        ]
                    }
                )
            text = "" if extra else rows_to_text(rows)
        elif kind == "pdf":
            try:
                pdf = read_pdf(data)
            except DocumentError as error:
                raise HTTPException(422, str(error)) from None
            text = pdf.text
            if pdf.images:
                note = f" Pictures in the file ({pdf.images}) are not read, only its text."
            if not text.strip():
                raise HTTPException(422, "This PDF has no text, only pictures. ClubOps does not read pictures yet.")
        elif kind in {"txt", "md", "csv", "eml"}:
            text = data.decode("utf-8", errors="replace")
        else:
            raise HTTPException(422, "Upload a .pdf, .txt, .md, .csv, .eml or .xlsx file (save Word files as PDF).")
        pieces = split_text(text) if text.strip() else []
        if len(pieces) > MAX_PIECES:
            pieces, note = pieces[:MAX_PIECES], note + f" Only the first {MAX_PIECES} pieces were read."
        sources = [
            untrusted(piece, SourceKind.DOCUMENT, f"upload/{doc_id}#{n}", f"{name} (part {n}/{len(pieces)})")
            for n, piece in enumerate(pieces, 1)
        ]
        if not sources and not extra:
            return finish_original(member, doc_id, 0)
        if not sources:
            with club(member.club_id) as (store, _, _, _):
                result = Learner(None, store).learn(
                    CaptureRequest(
                        club_id=member.club_id, sources=[untrusted(name, SourceKind.DOCUMENT, f"upload/{doc_id}")]
                    ),
                    today(),
                    None,
                    extra,
                )
            return finish_original(member, doc_id, len(result.proposals))
        library = DocumentLibrary(config.data_dir, member.club_id)
        saved = next(r for r in library.records() if r["id"] == doc_id)
        count = int(saved["facts"])
        for start in range(int(saved["processed"]), len(sources), 3):
            found = learn(member, sources[start : start + 3], extra=extra if start == 0 else None)
            count += len(found)
            library.progress(doc_id, start + 3, count)
        return finish_original(member, doc_id, count, note)

    # ------------------------------------------------------------- chatbot (J-15)

    _GREETINGS = {"hi", "hello", "hey", "hiya", "yo", "good morning", "good afternoon", "good evening"}
    _THANKS = {"thanks", "thank you", "thx", "ty", "thanks a lot", "thank you so much"}

    def free_reply(text: str, first_name: str) -> str | None:
        """A plain greeting or thanks is answered without a model call (F-335); anything else goes to the model."""
        said = re.sub(r"[^\w\s]", "", text).strip().casefold()
        if len(text.strip()) < 3 or said in _GREETINGS:
            return (
                f"Hi {first_name}! Ask me about your club's rules, rooms, sponsors or past events, "
                "or tell me what you're working on and I'll help."
            )
        if said in _THANKS:
            return f"You're welcome, {first_name}! Anything else I can help with?"
        return None

    def event_context(club_id: str, event_id: str) -> dict[str, Any] | None:
        """What the app itself knows about the open event: trusted, so the model may state it without a citation."""
        with club(club_id) as (_, _, _, api):
            event = api.event(event_id)
            changes = api.task_changes()
        if event is None:
            return None
        spec = event.spec
        tasks = [
            {"title": t.title, "due": t.due.isoformat()}
            for t in (event.plan.tasks if event.plan else [])
            if changes.get(t.task_id, (None, None))[0] not in ("done", "not_needed")
        ][:15]
        return {
            "title": spec.title,
            "start": spec.start.isoformat() if spec.start else None,
            "venue": spec.venue.name if spec.venue else None,
            "open_tasks": tasks,
        }

    def club_events(club_id: str) -> list[dict[str, Any]]:
        """A short list of the club's events for a General chat: trusted app data, nearest to today first (C-69)."""
        now = today()
        with club(club_id) as (_, directory, _, api):
            changes = api.task_changes()
            rows: list[dict[str, Any]] = []
            for event in api.events():
                record = directory.event(event.spec.event_id)
                if record is not None and record.status is EventStatus.CANCELLED:
                    continue
                spec = event.spec
                open_tasks = [
                    t.title
                    for t in (event.plan.tasks if event.plan else [])
                    if changes.get(t.task_id, (None, None))[0] not in ("done", "not_needed")
                ][:5]
                rows.append(
                    {
                        "id": spec.event_id,
                        "title": spec.title,
                        "start": spec.start.isoformat() if spec.start else None,
                        "venue": spec.venue.name if spec.venue else None,
                        "open_tasks": open_tasks,
                    }
                )

        def distance(row: dict[str, Any]) -> int:
            start = row["start"]
            return abs((date.fromisoformat(str(start)[:10]) - now).days) if start else 10**6

        rows.sort(key=distance)
        return rows[:40]

    @app.post("/api/chat/ask")
    def ask(body: ChatBody, member: Member = Depends(chat)) -> dict[str, Any]:  # noqa: B008
        """A cabinet click talks to the assistant; club facts come only from the signed-in club's approved knowledge."""
        thread_id, event_id = chat_thread(member, body.thread_id, body.event_id)
        first_name = (member.name.split() or ["there"])[0]
        quick = free_reply(body.text, first_name)
        if quick is not None:
            out = chat_turn(quick).reply()
            return out | {"thread_id": save_chat(member, thread_id, event_id, body.text, out)}
        history = (
            [(m.role, m.text) for m in chat_threads.messages(thread_id, limit=12)] if thread_id is not None else []
        )
        context = event_context(member.club_id, event_id) if event_id else None
        events = None if event_id else club_events(member.club_id)
        one_call = Budget(max_usd=Decimal("0.05"), max_steps=1)
        with metered(member.club_id, "ask", one_call) as budget, club(member.club_id) as (store, _, _, _):
            found = candidates_for(store, member.club_id, body.text, history, today())
            turn = converse(
                question=body.text,
                history=history,
                candidates=found,
                event=context,
                first_name=first_name,
                model=new_client(),
                budget=budget,
                events=events,
            )
        out = turn.reply()
        named = next((e for e in events or [] if e["id"] == turn.about_event), None)
        if named is not None:  # a General question about one event: offer to file the chat under it (C-69)
            out["suggested_event"] = {"event_id": named["id"], "title": named["title"]}
        with club(member.club_id) as (store, _, _, _):
            sources = []
            for item_id in turn.citations:
                item = store.latest(item_id)
                if item is not None:
                    source = views.source(item)
                    end = item.valid_to.isoformat() if item.valid_to else None
                    source["valid_to"] = end
                    source["label"] = f"{source['label'][:240]}; " + (f"Valid through {end}" if end else "No end date")
                    sources.append(source)
            out["citations"] = sources
        if out["kind"] == "answer" and not sources:
            # Every cited fact vanished between the search and now: never show (or save) an uncited answer (F-551).
            out = missing_fact().reply()
        return out | {"thread_id": save_chat(member, thread_id, event_id, body.text, out)}

    @app.get("/api/chat/threads")
    def list_chat_threads(
        event_id: str | None = None,
        member: Member = Depends(chat),  # noqa: B008
    ) -> list[dict[str, Any]]:
        found = chat_threads.listing(member.club_id, member.member_id, event_id or None)
        return [
            {"id": t.id, "title": t.title, "event_id": t.event_id, "updated_at": t.updated_at, "messages": t.messages}
            for t in found
        ]

    @app.get("/api/chat/threads/{thread_id}")
    def get_chat_thread(thread_id: str, member: Member = Depends(chat)) -> dict[str, Any]:  # noqa: B008
        thread = chat_threads.get(thread_id, member.club_id, member.member_id)
        if thread is None:
            raise HTTPException(404, "No such conversation.")
        messages: list[dict[str, Any]] = []
        for m in chat_threads.messages(thread.id):
            row: dict[str, Any] = {"id": m.id, "role": m.role, "text": m.text}
            if m.reply is not None:
                row["reply"] = m.reply
            messages.append(row)
        return {
            "id": thread.id,
            "title": thread.title,
            "event_id": thread.event_id,
            "updated_at": thread.updated_at,
            "messages": messages,
        }

    @app.patch("/api/chat/threads/{thread_id}")
    def move_chat_thread(
        thread_id: str,
        body: ChatMoveBody,
        member: Member = Depends(chat),  # noqa: B008
    ) -> dict[str, Any]:
        """File the member's own conversation under one of the club's events, or back under General."""
        if chat_threads.get(thread_id, member.club_id, member.member_id) is None:
            raise HTTPException(404, "No such conversation.")
        if body.event_id:
            with club(member.club_id) as (_, _, _, api):
                event = api.event(body.event_id)
            if event is None or event.spec.club_id != member.club_id:
                raise HTTPException(404, "No such event.")
        chat_threads.move(thread_id, member.club_id, member.member_id, body.event_id or None)
        thread = chat_threads.get(thread_id, member.club_id, member.member_id)
        assert thread is not None  # noqa: S101 (just checked above; nothing deletes between)
        return {
            "id": thread.id,
            "title": thread.title,
            "event_id": thread.event_id,
            "updated_at": thread.updated_at,
            "messages": thread.messages,
        }

    @app.delete("/api/chat/threads/{thread_id}", status_code=204)
    def delete_chat_thread(thread_id: str, member: Member = Depends(chat)) -> Response:  # noqa: B008
        if not chat_threads.delete(thread_id, member.club_id, member.member_id):
            raise HTTPException(404, "No such conversation.")
        return Response(status_code=204)

    # ------------------------------------------------------------- OSA inbox (T-47)

    inbox = PendingInbox(config.data_dir / "inbox.db")
    inbox_notes = InboxNotes(config.data_dir / "inbox-notes.db")
    inbox_ledger = InboxLedger(config.data_dir / "inbox-ledger.db")

    def _summary(message_id: str, request: CaptureRequest) -> dict[str, str]:
        """Metadata only: subject, date and who forwarded it. The body is shown nowhere before Review."""
        text = request.sources[0].content if request.sources else ""
        lines = {k: v.strip() for k, _, v in (line.partition(":") for line in text.splitlines()[:5])}
        return {
            "id": message_id,
            "subject": lines.get("Subject", "")[:200],
            "date": lines.get("Date", "")[:40],
            "forwarded_by": lines.get("Forwarded by", "")[:200],
        }

    @app.get("/api/inbox/gmail")
    def gmail_state(member: Member = Depends(inbox_reader)) -> dict[str, object]:  # noqa: B008
        """Cabinet only: ``{state, source, can_connect, can_manage, can_send, daily}``. ``can_manage`` is always
        false here: only the ClubOps admin manages the inbox, from Admin, Platform (J-38). ``daily`` is the last daily
        read (counts and plain problems, D-272) or ``None``."""
        return {
            **gmail_service.state(),
            "can_manage": False,
            "daily": daily.last() if config.daily_inbox else None,
        }

    @app.post("/api/inbox/gmail/connect")
    def gmail_connect(who: Admin = Depends(admin)) -> dict[str, str]:  # noqa: B008
        try:
            url = gmail_service.start_connect(who.member_id, clock())
        except GmailConnectError as err:
            raise HTTPException(501, str(err)) from None
        audit.record(who, "gmail_connect_started", "gmail", clock())
        return {"url": url}

    @app.get("/api/inbox/gmail/callback")
    def gmail_callback(
        state: str = "",
        code: str = "",
        error: str = "",
        who: Admin = Depends(admin),  # noqa: B008
    ) -> RedirectResponse:
        """Where Google sends the admin back; always ends on Admin, Platform with a short word."""
        if error or not code or not state:
            return RedirectResponse("/admin/platform?gmail=denied", status_code=303)
        try:
            gmail_service.finish_connect(who.member_id, state, code, clock())
        except GmailConnectError:
            return RedirectResponse("/admin/platform?gmail=failed", status_code=303)
        audit.record(who, "gmail_connected", "gmail", clock())
        return RedirectResponse("/admin/platform?gmail=connected", status_code=303)

    @app.delete("/api/inbox/gmail/connect", status_code=204)
    def gmail_disconnect(who: Admin = Depends(admin)) -> None:  # noqa: B008
        gmail_service.disconnect()
        audit.record(who, "gmail_disconnected", "gmail", clock())

    auto_fetch: dict[str, Any] = {"at": 0.0, "counts": None}
    auto_lock = threading.Lock()

    @app.post("/api/inbox/fetch")
    def inbox_fetch(auto: bool = False, member: Member = Depends(inbox_feature)) -> dict[str, int]:  # noqa: B008
        """Free (no model call): list the inbox and apply the free checks. Counts only, never mail text.
        ``auto=1`` is the Inbox page checking by itself every 30 s: several open pages share one Gmail check per
        20 s, so the automatic check stays cheap. A click on Refresh (no ``auto``) always checks."""
        try:
            if not auto:
                return gmail_service.fetch(clock())
            with auto_lock:
                if auto_fetch["counts"] is not None and time.monotonic() - auto_fetch["at"] < 20.0:
                    return dict(auto_fetch["counts"])
                counts = gmail_service.fetch(clock())
                auto_fetch.update(at=time.monotonic(), counts=counts)
                return counts
        except GmailConnectError as err:
            raise HTTPException(409, str(err)) from None

    @app.get("/api/inbox")
    def inbox_list(member: Member = Depends(inbox_feature)) -> list[dict[str, str]]:  # noqa: B008
        """Forwarded e-mails waiting for this club. Free: nothing has been read by a model yet."""
        return [_summary(mid, req) for mid, req in inbox.pending(member.club_id)]

    @app.get("/api/inbox/read")
    def inbox_read(member: Member = Depends(inbox_feature)) -> list[dict[str, str]]:  # noqa: B008
        """E-mails already read for this club: metadata only (subject, date, forwarder), newest first in the page."""
        return [_summary(mid, req) for mid, req in inbox.read(member.club_id)]

    @app.get("/api/inbox/skipped")
    def inbox_skipped(member: Member = Depends(inbox_feature)) -> list[dict[str, str]]:  # noqa: B008
        """Forwarded e-mails the free checks refused, with the reason in plain words. Never read."""
        return inbox_notes.skipped(member.club_id)

    @app.post("/api/inbox/{message_id}/allow")
    def inbox_allow(message_id: str, member: Member = Depends(inbox_feature)) -> dict[str, bool]:  # noqa: B008
        """Release an e-mail that was skipped only because its original sender is not on the OSA list. It joins
        the waiting list; nothing is read until someone confirms the paid read, and its cards say the sender is
        unlisted (D-136)."""
        taken = inbox_notes.take_held(message_id, member.club_id)
        if taken is None:
            raise HTTPException(404, "No e-mail with that id can be released for your club.")
        request, fingerprint, audience = taken
        if inbox.enqueue(message_id, request):
            inbox_notes.accept(message_id, member.club_id, fingerprint, audience, unlisted=True)
        return {"waiting": True}

    @app.post("/api/inbox/{message_id}/capture")
    def inbox_capture(message_id: str, member: Member = Depends(inbox_feature)) -> dict[str, Any]:  # noqa: B008
        """One paid model read, started by a person. The daily read (D-272) calls the same ``read_mail``."""
        return read_mail(member.club_id, message_id)

    def read_mail(club_id: str, message_id: str) -> dict[str, Any]:
        """One paid model read of one waiting e-mail. Proposals go to Review, all of them (D-235), and so do its dated
        deadlines (D-236); the e-mail leaves the queue only when the read worked, so a failed read can be retried
        (F-214). Nothing is approved here (D-41), and nothing reaches the calendar."""
        waiting = dict(inbox.pending(club_id))
        request = waiting.get(message_id)
        if request is None or request.club_id != club_id:
            raise HTTPException(404, "No waiting e-mail with that id for your club.")
        fingerprint = inbox_notes.fingerprint(message_id, club_id)
        if fingerprint is None:  # queued without J-22's checks: never paid for (D-114)
            raise HTTPException(409, "This e-mail has not passed the inbox checks. Fetch the inbox again.")
        token = inbox_ledger.claim_read(fingerprint)
        if token is None:
            raise HTTPException(409, "This e-mail is already being read, or was read for another club.")
        try:
            with metered(club_id, "mail") as budget, club(club_id) as (store, _, _, _):
                result = Learner(new_client(), store, ScopeLabeller(new_client())).learn(
                    request,
                    today(),
                    budget,
                    audience=inbox_notes.audience(message_id, club_id),
                    unlisted_sender=inbox_notes.is_unlisted(message_id, club_id),
                )
        except BaseException:
            inbox_ledger.release_read(fingerprint, token)
            raise
        if result.sources_failed:
            inbox_ledger.release_read(fingerprint, token)
            raise HTTPException(502, "The e-mail could not be read this time. It is still waiting; try again.")
        inbox_ledger.mark_read(fingerprint, token)
        inbox.mark_processed(message_id, club_id)
        # Dated deadlines in clean OSA mail wait in Review as calendar tasks per role (D-138, F-316); like facts, none
        # reaches the calendar until a person approves it, because a forged "From: OSA" forward passes the checks
        # (D-236, F-474)
        deadlines = calendar_service.propose_mail_deadlines(club_id, result.deadlines, today(), message_id)
        # Every fact from mail waits in Review (D-235, F-472): the forward's "From: OSA" line is text the forwarder can
        # type by hand, and nothing proves the original came from OSA, so code never applies it. `applied` stays in
        # the reply, always empty, for clients that read it.
        # `skipped` is a list of plain reasons, as docs/api.md says; the web screen rejects a number (F-239)
        return {
            "proposals": [p.proposal_id for p in result.proposals],
            "applied": [],
            "skipped": ["A fact in this content was set aside: a one-off, an opinion, or not quoted exactly."]
            * result.sources_skipped,  # counts facts, not sources (F-315)
            "deadlines": deadlines,  # calendar tasks now waiting in Review (D-236)
        }

    def daily_read(club_id: str, message_id: str) -> None:
        read_mail(club_id, message_id)  # its deadlines wait in Review like its facts (D-236): nothing to send

    daily = DailyInbox(
        config.data_dir / "inbox-daily.json",
        fetch=gmail_service.fetch,
        waiting=lambda: [(c, m) for c, m in inbox.waiting() if registry.is_active(c)],  # J-38: archived wait
        read=daily_read,
        max_reads=config.daily_inbox_max_reads,
    )
    app.state.daily_inbox = daily  # tests drive it with a fake clock

    # ----------------------------------------------------------- new-club setup (C-21)

    def setup_actor(member: Member = Depends(signed_in)) -> Actor:  # noqa: B008
        """The session's own actor. The club never comes from the body; the router checks president + CSRF."""
        return member.actor()

    def setup_capture(request: CaptureRequest) -> CaptureResult:
        """The public learner's capture: proposals only. Nothing is approved here (D-41)."""
        with metered(request.club_id, "setup") as budget, club(request.club_id) as (store, _, _, _):
            return Learner(new_client(), store, ScopeLabeller(new_client())).capture(request, today(), budget)

    def setup_submit(proposed: KnowHowProposal, club_id: str) -> None:
        """Queue one proposal for Review, idempotently by id, and never verify it.

        A retry after a partial queue failure must not duplicate a card, nor bring back one already
        approved. A proposal the president *rejected* leaves no record in the store, so that one case
        no longer reappears: a rejection is remembered (F-201, F-312).
        """
        with club(club_id) as (store, _, _, _):
            if proposed.proposal_id in store.pending:
                return  # already waiting for a decision
            if store.latest(proposed.candidate.item_id) is not None:
                return  # already approved into the club's knowledge
            store.submit(proposed)

    def setup_rules_count(club_id: str, on: date) -> int:
        """Approved AUB-wide rules the club already has: read, never copied into the club (C-21)."""
        with club(club_id) as (store, _, _, _):
            return sum(i.scope is Scope.AUB and i.kind is Kind.RULE for i in store.current(club_id, on))

    # Tests swap in synthetic callbacks here, never by deleting routes: in FastAPI 0.16x a route removed
    # from app.router.routes is no longer listed but is still served (D-112).
    overrides = dict(setup_overrides or {})
    unknown = set(overrides) - {"capture", "submit", "rules_count"}
    if unknown:
        raise ValueError(f"unknown setup overrides: {sorted(unknown)}")
    app.include_router(
        setup_router(
            setup_service,
            actor_dependency=setup_actor,
            capture=overrides.get("capture", setup_capture),
            submit=overrides.get("submit", setup_submit),
            rules_count=overrides.get("rules_count", setup_rules_count),
            clock=clock,
        )
    )

    return app


# ------------------------------------------------------------- event edits

_YES = {"yes": True, "no": False, "": None}
_AUD = {v: k for k, v in views.AUDIENCES.items()}
_PEOPLE = re.compile(r"^(\d+)(?:\s*[-–]\s*(\d+))?$")


def _choice(key: str, value: str) -> str:
    """A choice field takes one of its listed values or "" (not confirmed); anything else is refused, never
    silently cleared (F-643)."""
    if value and value not in views.CHOICES[key]:
        raise ValueError(f"{key} is one of: {', '.join(views.CHOICES[key])}")
    return value


def _club_ids(text: str) -> list[str]:
    if text.lower() in {"", "none", "no"}:  # the box shows "None" for no partner clubs (F-645)
        return []
    ids = [re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") for name in text.split(",") if name.strip()]
    if any(len(i) < 2 for i in ids):
        raise ValueError("partner clubs are names of two letters or more, separated by commas")
    return list(dict.fromkeys(i[:64] for i in ids))


def suggested_title(spec: EventSpec) -> str:
    if spec.event_type is EventType.OTHER:
        return spec.event_type_other or "New event"
    if spec.event_type:
        return spec.event_type.value.replace("_", " ").title()
    return "New event"


def changed_event_fields(spec: EventSpec, changes: dict[str, str]) -> set[str]:
    old = views.fields(spec)
    return {key for key, value in changes.items() if key in old and value.strip() != old[key]}


def apply_fields(spec: EventSpec, changes: dict[str, str]) -> EventSpec:  # noqa: PLR0915
    """Apply the event page's edits (text fields) to the event details; bumps the revision."""
    old = views.fields(spec)
    changed = changed_event_fields(spec, changes)
    if not changed:
        return spec
    values = old | {key: changes[key].strip() for key in changed}
    data = spec.model_dump()
    if "title" in changed:
        data["title"] = values["title"] or suggested_title(spec)
    if "description" in changed:
        data["description"] = values["description"] or None
    if "venue" in changed and values["venue"]:
        kind = (
            VenueKind.GREEN_FIELD
            if "green field" in values["venue"].lower()
            else (spec.venue.kind if spec.venue else VenueKind.OTHER_ON_CAMPUS)
        )
        data["venue"] = Venue(kind=kind, name=values["venue"][:120]).model_dump()
    if "audience" in changed:
        data["audience"] = _AUD.get(_choice("audience", values["audience"]))
    for key, field in (("has_prizes", "has_prizes"), ("catering", "has_catering")):
        if key in changed:
            data[field] = _YES[_choice(key, values[key].lower())]
    # Every field the box shows is read back: these four were shown but dropped, so "no sponsors" or a new head
    # count changed nothing (F-643). Each is applied only when the person changed it, so a value the box only
    # derived (sponsors from the funding) is never stored as something they said.
    if "sponsors" in changed:
        said = _YES[_choice("sponsors", values["sponsors"].lower())]
        funding: list[Funding] = [f for f in spec.funding if f != Funding.EXTERNAL_SPONSOR]
        if said:  # a sponsor is a funding source, so "no expenses" no longer holds
            funding = [*(f for f in funding if f != Funding.NO_EXPENSES), Funding.EXTERNAL_SPONSOR]
        data["funding"], data["has_sponsors"] = funding, said
    if "expected_attendance" in changed:
        people = _PEOPLE.match(values["expected_attendance"])
        if values["expected_attendance"] and people is None:
            raise ValueError("expected people is a number or a range such as 30-40")
        data["expected_attendance"] = (
            AttendanceRange(low=int(people[1]), high=int(people[2] or people[1])).model_dump() if people else None
        )
    if "budget" in changed:
        try:
            amount = Decimal(values["budget"]) if values["budget"] else None
        except ArithmeticError:
            raise ValueError("the budget is an amount such as 150 or 99.50") from None
        currency = spec.estimated_budget.currency if spec.estimated_budget else "USD"
        data["estimated_budget"] = None if amount is None else {"amount": amount, "currency": currency}
    if "organizer" in changed:  # the default "Our club" is stored only once the person picks a value (F-651)
        picked = _choice("organizer", values["organizer"])
        data["organizer"] = next((k for k, v in views.ORGANIZERS.items() if v == picked), None)
    if "partner_clubs" in changed:
        data["collaborating_clubs"] = _club_ids(values["partner_clubs"])
    if changed & {"date", "time", "end_time"} and values["date"] and values["time"]:
        day = date.fromisoformat(values["date"])
        start = datetime.fromisoformat(f"{day}T{values['time']}").replace(tzinfo=views.BEIRUT)
        end_time = values["end_time"] or values["time"]
        data["start"] = start
        data["end"] = datetime.fromisoformat(f"{day}T{end_time}").replace(tzinfo=views.BEIRUT)
    # A default the person changed is theirs now: it no longer shows as "Default · check this" (F-621).
    names = {k: views.FIELD_NAMES.get(k, k) for k in spec.assumed}
    data["assumed"] = {k: v for k, v in spec.assumed.items() if values.get(names[k]) == old.get(names[k])}
    # "What happens" may name the old place or plan: an edit clears it and the re-plan Approve requires rewrites it
    # from the current facts (F-624, D-323).
    if changed - {"title", "date", "time", "end_time"}:
        data["activities"] = None
    data["revision"] = spec.revision + 1
    return EventSpec.model_validate(data)


def build() -> FastAPI:
    """The app uvicorn serves: settings from the environment."""
    return create_app(load_api_config())
