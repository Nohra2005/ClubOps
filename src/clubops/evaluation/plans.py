"""Planning evaluation (T-06, T-26): which approvals does each system say a past event needed?

Four systems get the same event description (built from the frozen test row, never its notes or answers):
1. checklist  - plain code: keywords in the description tick boxes on the OSA checklist; no model.
2. plain      - one model call: the approval codes and what each means, but not when each is needed.
3. rulebook   - one model call with the 25 AUB rules pasted in.
4. clubops    - the planning agent with the rulebook and the club's memory, as in the app. A simulated user
                answers its questions (see below). Memory holds only facts learned from events *before* the
                one being planned (no leakage, eval/FROZEN.md).

Two settings:
- full start (default): every system gets the whole description; the simulated user repeats it.
- short start (``short_start=True``): every system gets only what a president types first (the event and
  its date). The agent may ask; the simulated user answers each question only from the matching fields of
  that event's row (place, people, guests, sponsors, money, partners), or "I don't know". It never uses the
  notes or the labels, and never says more than the row. One-call systems cannot ask, which is the point:
  it measures what asking adds.

Scoring compares the predicted codes with the president's labels (`approvals_real`), on the codes she labels
(SCORED). Codes outside that set (e.g. LOGO, RCPT) are ignored for every system alike.

A run that did not finish (an error, the cost cap, a question left open) is not scored: its partial codes count
for no system's recall or false alarms. It is counted as unfinished and is never a usable plan.

Usable plan (eval/final-thresholds.md section 4), computed by code for ClubOps: finished; every required approval
caught or raised as a question; at most one extra row; every row rests on a quote, a question or a rule that applies
to every event. Whether an extra row is blocking is a person's call, so the row sheet leaves it for the president.
"""

from __future__ import annotations

import csv
import json
import math
import re
import statistics
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from pydantic import Field

from clubops import debuglog
from clubops.agent.planner import Planner, RunState
from clubops.agent.readiness import _FACTS, BUDGET_QUESTION
from clubops.contracts.agent import PlanEventRequest
from clubops.contracts.common import Contract, SourceKind, SourceRef, Untrusted
from clubops.contracts.knowhow import ItemStatus, KnowHowItem, RuleDetails
from clubops.knowhow.directory import Directory
from clubops.knowhow.store import KnowHowStore
from clubops.model.budget import Budget
from clubops.model.client import ModelClient, ModelRequest

# The approval codes the president labels (approval-codes.md without OFF, LOGO and RCPT).
SCORED: dict[str, str] = {
    "PROP": "OSA event proposal",
    "ADV": "adviser approves the proposal",
    "EXP": "expense form",
    "SPON": "sponsorship document",
    "NOBAN": "check the sponsor is not a banned category",
    "PRIZE": "prize paperwork (winners e-mailed)",
    "POST": "OSA approval and stamp for posters and posts",
    "HOST": "Hostler / CHSC facility booking",
    "GUEST": "approval and name list for non-AUB guests",
    "TICK": "list of participants and payments",
    "COLLAB": "expense/revenue split with partner clubs",
    "EXT": "overview of an external organization",
    "SPEAK": "speaker details and CV",
    "SAFE": "safety (EHSRM) recommendation",
    "FILM": "filming authorization",
    "WAIVER": "liability waiver",
    "VOTE": "members' vote for spending over $200",
    "MAJOR": "6 weeks lead time for major events",
    "SEC": "security / roads / Red Cross coordination",
    "FOOD": "food items and suppliers",
    "ROOM": "room booking",
    "FUND": "proof of payment to the beneficiary",
    "IMPACT": "impact report after the event",
}
_CODE = re.compile(r"\b(no\s+)?([A-Z]{3,6})\b")


@dataclass(frozen=True)
class Case:
    case_id: str
    on: date
    description: str
    truth: frozenset[str]
    # The row's event fields (never notes or labels), for the simulated user's answers in short start.
    details: tuple[tuple[str, str], ...] = ()
    short_start: bool = False


def truth_codes(label: str) -> frozenset[str]:
    """Codes in the president's label, minus those written as 'no X'."""
    return frozenset(m.group(2) for m in _CODE.finditer(label) if m.group(2) in SCORED and not m.group(1))


_DAY = re.compile(r"(\d{4})-(\d{2})(?:-(\d{2}))?")
PLANNING_LEAD = timedelta(days=30)  # the club starts planning about a month before (deadlines are then reachable)
UNKNOWN_DATE = date(2026, 3, 16)  # mid-semester stand-in when a past event's date was never recorded


def event_date(text: str) -> date:
    """First date in the cell: '2026-10-07', '2025-11-06 to 2025-11-07' -> that day; '2025-12 (day not given)'
    -> the 15th; 'not given' -> UNKNOWN_DATE. Only used as the planner's 'today' and for the no-leakage filter."""
    m = _DAY.search(text or "")
    if not m:
        return UNKNOWN_DATE
    return date(int(m.group(1)), int(m.group(2)), int(m.group(3) or 15))


def describe(row: dict[str, str]) -> str:
    """The event as a cabinet member would type it. Never uses the notes or the labels."""
    when = row["date"] if _DAY.search(row["date"] or "") else "a date not given"
    parts = [
        f"{row['event']} on {when}",
        f"Place: {row['place']}",
        f"People: {row['people']}",
        f"Outside guests: {row['outside_guests']}",
        f"Sponsors or prizes: {row['sponsors_prizes']}",
        f"Money: {row['money']}",
        f"Partners: {row['partners']}",
    ]
    return ". ".join(p for p in parts if p and not p.endswith(": ")) + "."


DETAIL_FIELDS = {
    "place": "Place",
    "people": "People",
    "outside_guests": "Outside guests",
    "sponsors_prizes": "Sponsors or prizes",
    "money": "Money",
    "partners": "Partners",
}
# Which row field answers a question, by its words. Food has no column, so food questions get "I don't know".
_ASKS: list[tuple[str, str]] = [
    ("place", r"venue|where|place|location|room|field|hall|indoor|outdoor"),
    ("people", r"how many|number of|participants|attend|size|expect"),
    ("outside_guests", r"guest|outside|non-aub|external|public|open to|who can|audience|families"),
    ("sponsors_prizes", r"sponsor|prize|award|gift|giveaway"),
    ("money", r"money|cost|budget|fee|ticket|pay|price|fund|sell|sale|charge|spend|donat"),
    ("partners", r"partner|collab|other club|societ|co-host|together with"),
]


def opening(row: dict[str, str]) -> str:
    """What a president types first: the event and its date."""
    when = row["date"] if _DAY.search(row["date"] or "") else "a date not given"
    return f"{row['event']} on {when}."


def simulated_answer(case: Case, question: str) -> str:
    """The simulated president's reply: only the row fields the question is about, or "I don't know"."""
    if not case.short_start:
        return f"That's all I know: {case.description}"
    known = dict(case.details)
    q = question.lower()
    parts = [
        f"{DETAIL_FIELDS[name]}: {known[name]}"
        for name, words in _ASKS
        if re.search(words, q) and known.get(name, "").strip()
    ]
    return ". ".join(parts) + "." if parts else "I don't know."


MAX_ANSWERS = 12  # a safety stop only: the planner asks each point once, so a real run asks far fewer


class NeedsAnswer(Exception):
    """The president's answer to this point is not in the bank yet: the run stops so a person can give it."""


@dataclass
class AnswerBank:
    """The president's answers, per event and per point the planner asks about (a fact such as "venue", or an
    approval's requirement id). The planner's questions come from a fixed list of points, so one answer per point
    serves every run. A point with no answer stops that run and is listed under "_pending" for a person to answer
    before the run is repeated. Private: it holds event facts (keep it under data/private/)."""

    path: Path
    answers: dict[str, dict[str, str]] = field(default_factory=dict)
    pending: dict[str, dict[str, str]] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> AnswerBank:
        if not path.exists():
            return cls(path)
        raw = json.loads(path.read_text(encoding="utf-8"))
        pending = raw.pop("_pending", {})
        return cls(path, raw, pending)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data: dict[str, Any] = {**self.answers, "_pending": self.pending}
        self.path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")

    @staticmethod
    def point(question: str, keys: list[str]) -> list[str]:
        """The points a question is about: its keys, or the question itself when it names none."""
        return keys or ["q: " + " ".join(question.lower().split())[:200]]

    def __call__(self, case: Case, question: str, keys: list[str]) -> str:
        known = self.answers.get(case.case_id, {})
        points = self.point(question, keys)
        missing = [k for k in points if not known.get(k, "").strip()]  # blank = not answered yet
        if missing:
            todo = self.pending.setdefault(case.case_id, {})
            for k in missing:
                todo.setdefault(k, question)
            raise NeedsAnswer(", ".join(missing))
        return " ".join(known[k].strip() for k in dict.fromkeys(points))

    def template(self, cases: list[Case], points: list[tuple[str, str]]) -> None:
        """Blank answers for every event and every point the planner can ask about, for a person to fill."""
        for c in cases:
            mine = self.answers.setdefault(c.case_id, {})
            for key, _ in points:
                mine.setdefault(key, "")


def askable_points(rules: list[KnowHowItem]) -> list[tuple[str, str]]:
    """Every point the planner can ask about: the proposal's facts, then each rule's requirement (its id is the key
    of an open-rule question). The rule questions themselves are written by the model, so only the point is fixed."""
    points = [("start", "What day and time does it start?")]
    points += [(k, q) for k, _, q in _FACTS]
    points += [
        ("estimated_budget", BUDGET_QUESTION),
        ("ticket_price", "How much is a ticket?"),
        ("catering_items", "Which food and drinks will be served?"),
        ("has_prizes", "Will there be prizes?"),
    ]
    for r in rules:
        if isinstance(r.details, RuleDetails):
            points += [(req.requirement_id, f"{r.title}: does it apply?") for req in r.details.requirements]
    return list(dict(points).items())


def load_cases(path: Path, label_column: str = "approvals_real (you fill)", *, short_start: bool = False) -> list[Case]:
    cases = []
    for row in csv.DictReader(path.open(encoding="utf-8")):
        label = row.get(label_column, "") or ""
        if not label.strip() or label.strip().upper().startswith("DROP"):
            continue
        details = tuple((k, (row.get(k) or "").strip()) for k in DETAIL_FIELDS)
        text = opening(row) if short_start else describe(row)
        cases.append(Case(row["id"], event_date(row["date"]), text, truth_codes(label), details, short_start))
    return cases


# --------------------------------------------------------------------- systems

Predict = Callable[[Case], "Prediction"]


@dataclass
class Prediction:
    codes: frozenset[str]
    uncertain: frozenset[str] = frozenset()
    cost_usd: Decimal = Decimal("0")
    calls: int = 0
    error: str | None = None
    model_ms: int = 0  # time in model calls and in tools, from the agent's steps (ClubOps only)
    tool_ms: int = 0
    unsourced: int | None = None  # plan rows with no quote, question or every-event rule; None: not a plan

    @property
    def finished(self) -> bool:
        return self.error is None


_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    (r"sponsor", ("SPON", "NOBAN")),
    (r"prize", ("PRIZE",)),
    (r"poster|flyer|instagram|post\b", ("POST",)),
    (r"green field|hostler|chsc|track|pool|court", ("HOST",)),
    (r"outside guest|non-aub|families|public|faculty|yes", ("GUEST",)),
    (r"ticket|fee|registration|\$\s?\d", ("TICK",)),
    (r"societ|clubs?\b", ("COLLAB",)),
    (r"ngo|external|company|office of|foundation", ("EXT",)),
    (r"speaker|talk|panel|lecture", ("SPEAK",)),
    (r"swim|beach|road|race|triathlon", ("SAFE",)),
    (r"film|video|drone|screening", ("FILM",)),
    (r"food|snack|coffee|catering|drinks|cookie", ("FOOD",)),
    (r"room|hall|auditorium", ("ROOM",)),
    (r"fundrais|donation|charity|for a cause", ("FUND",)),
    (r"\$|budget|buy|print|sticker", ("EXP",)),
]


_LABELS = re.compile(r"(?:^|\.\s+)(" + "|".join(re.escape(v) for v in DETAIL_FIELDS.values()) + r"):\s*", re.I)
_NOTHING = re.compile(r"^\s*(no|none|n/a|not given|\?)\b", re.I)


def _stated(description: str) -> str:
    """The description's values only: field labels ("Sponsors or prizes:") and empty answers ("none", "no") are
    dropped, so a keyword never matches a label or a "no" (F-735)."""
    parts = _LABELS.split(description)
    kept = [parts[0]]
    for value in parts[2::2]:
        if not _NOTHING.match(value):
            kept.append(value)
    return " ".join(kept)


def checklist(case: Case) -> Prediction:
    """Baseline 1: a plain OSA checklist ticked by keywords on what the description states. No model, no cost."""
    text = _stated(case.description).lower()
    codes = {"PROP", "ADV", "IMPACT"}
    for pattern, ticks in _KEYWORDS:
        if re.search(pattern, text):
            codes.update(ticks)
    return Prediction(frozenset(codes))


class CodesAnswer(Contract):
    codes: list[str] = Field(max_length=30)
    reasons: str = Field(default="", max_length=1500)


PLAIN_VERSION = "eval-plain-v1"
RULEBOOK_VERSION = "eval-rulebook-v1"

_ASK = (
    "You help an AUB (American University of Beirut) student club. For the event below, list which of these "
    'approvals and documents the club needs. Answer JSON only: {"codes": [...], "reasons": "..."}.\n'
    "Codes:\n" + "\n".join(f"- {c}: {m}" for c, m in SCORED.items())
)


def model_baseline(client: ModelClient, rulebook_text: str | None, run: int = 1) -> Predict:
    """Baselines 2 and 3: one model call, without or with the AUB rules pasted in.

    Same settings as the app (temperature 0); each run has its own recordings, so repeated runs show how much
    the provider's answers vary."""

    def predict(case: Case) -> Prediction:
        system = _ASK + (f"\n\nAUB rules:\n{rulebook_text}" if rulebook_text else "")
        version = (RULEBOOK_VERSION if rulebook_text else PLAIN_VERSION) + (f"#r{run}" if run > 1 else "")
        budget = Budget(max_usd=Decimal("0.05"), max_steps=1)
        try:
            answer, usage = client.complete(
                ModelRequest(
                    version,
                    system,
                    f"<event>\n{case.description}\n</event>",
                    max_tokens=1200,
                    capability="eval-baseline",
                ),
                CodesAnswer,
                budget,
            )
        except Exception as err:
            return Prediction(frozenset(), error=type(err).__name__, cost_usd=budget.spent_usd, calls=budget.steps)
        codes = frozenset(c.strip().upper() for c in answer.codes) & frozenset(SCORED)
        return Prediction(codes, cost_usd=usage.cost_usd, calls=1)

    return predict


def rulebook_text(rules: list[KnowHowItem]) -> str:
    return "\n".join(f"- [{r.tags[-1].upper()}] {r.title}: {r.statement}" for r in rules)


@dataclass
class ClubOpsSystem:
    """Baseline 4: the planning agent as in the app, with memory limited to earlier events."""

    make_planner: Callable[[KnowHowStore, Directory, Budget | None], Planner]
    store_for: Callable[[Case], KnowHowStore]
    directory_for: Callable[[Case], Directory]
    rule_codes: dict[str, str] = field(default_factory=dict)  # rule item id -> approval code
    every_event: frozenset[str] = frozenset()  # rule item ids whose trigger is 'always' (their source is the rule)
    # Who answers the planner's questions: (case, question, keys) -> reply. Default: the old row-based script.
    answer: Callable[[Case, str, list[str]], str] | None = None
    last_state: RunState | None = None  # the last run's final state, for reading the plan afterwards

    def __call__(self, case: Case) -> Prediction:
        store, directory = self.store_for(case), self.directory_for(case)
        planner = self.make_planner(store, directory, None)
        words = Untrusted(
            content=case.description,
            source=SourceRef(
                kind=SourceKind.USER_INPUT, source_id=f"eval/{case.case_id}", observed_at=datetime.now(UTC)
            ),
        )
        try:
            state = planner.start(
                PlanEventRequest(club_id="eval-club", description=words, today=case.on - PLANNING_LEAD),
                f"run-{case.case_id.lower()}",
            )
            answers, continued = 0, False
            limit = MAX_ANSWERS if self.answer else (5 if case.short_start else 3)
            while True:  # the president answers the questions and clicks "continue" once, as in the app
                status = state.run.status.value
                if status == "waiting_for_user" and answers < limit:
                    answers += 1
                    question = state.run.steps[-1].text
                    reply = (
                        self.answer(case, question, list(state.question_keys))
                        if self.answer
                        else simulated_answer(case, question)
                    )
                    state = planner.answer(state, reply)
                elif status == "at_limit" and case.short_start and not continued:
                    continued = True
                    state = planner.keep_going(state)
                else:
                    break
        except NeedsAnswer as missing:
            debuglog.log("case", case=case.case_id, status="needs_answer", points=str(missing))
            return Prediction(frozenset(), error="needs_answer", cost_usd=state.run.cost_usd, unsourced=0)
        except Exception as err:
            debuglog.log(
                "case",
                case=case.case_id,
                status="exception",
                error=repr(err)[:300],
                trace=traceback.format_exc()[-1500:],
            )
            return Prediction(frozenset(), error=type(err).__name__, unsourced=0)
        finally:
            store.close()
            directory.close()
        debuglog.log(
            "case",
            case=case.case_id,
            status=str(state.run.status),
            steps=[
                f"{s.n} {s.tool} [{s.state}] model={s.model_ms}ms tool={s.tool_ms}ms: {s.text}" for s in state.run.steps
            ],
        )
        self.last_state = state
        return self._codes(state)

    def _codes(self, state: RunState) -> Prediction:
        sure: set[str] = set()
        unsure: set[str] = set()
        unsourced = 0
        if state.rules is not None:
            verdicts = {v.item_id: v for v in state.rules.verdicts}
            for d in state.rules.requirements:
                for item_id in d.from_items:
                    code = self.rule_codes.get(item_id)
                    if code in SCORED:
                        (unsure if d.uncertain else sure).add(code)
                backed = any(
                    i in self.every_event or ((v := verdicts.get(i)) is not None and bool(v.quote or v.question))
                    for i in d.from_items
                )
                unsourced += not backed
        return Prediction(
            frozenset(sure),
            frozenset(unsure - sure),
            cost_usd=state.run.cost_usd,
            calls=state.run.steps_used,
            error=None if state.run.status.value == "done" else state.run.status.value,
            model_ms=sum(st.model_ms or 0 for st in state.run.steps),
            tool_ms=sum(st.tool_ms or 0 for st in state.run.steps),
            unsourced=unsourced,
        )


def every_event_rules(rules: list[KnowHowItem]) -> frozenset[str]:
    """Rules triggered by every event: their row rests on the rule itself, not on a quote."""
    return frozenset(
        r.item_id
        for r in rules
        if isinstance(r.details, RuleDetails) and {t.strip().lower() for t in r.details.triggers} == {"always"}
    )


def codes_by_rule(rules: list[KnowHowItem]) -> dict[str, str]:
    """The rulebook tags each rule with its approval code (last tag, e.g. 'prop')."""
    return {r.item_id: r.tags[-1].upper() for r in rules if r.tags}


def facts_before(path: Path, cases: list[Case], before: date, club_id: str) -> list[KnowHowItem]:
    """The president's facts learned from events before ``before`` (or from no event), as approved know-how."""
    when = {c.case_id: c.on for c in cases}
    out = []
    for row in csv.DictReader(path.open(encoding="utf-8")):
        source_event = (row.get("learned_from_event") or "").strip()
        learned_on = when.get(source_event)
        if source_event and (learned_on is None or learned_on >= before):
            continue
        scope_aub = (row.get("scope") or "").startswith("aub")
        out.append(
            KnowHowItem.model_validate(
                {
                    "item_id": f"kh-fact-{row['fact_id'].lower()}",
                    "scope": "club",  # stated by one president: kept club-level, never as an AUB rule
                    "club_id": club_id,
                    "title": row["statement"][:80],
                    "statement": row["statement"],
                    "details": {
                        "kind": "decision",
                        "decision": row["statement"][:300],
                        "rationale": "stated by the club president" + (" (AUB-wide practice)" if scope_aub else ""),
                    },
                    "sources": [
                        {
                            "kind": "user_input",
                            "source_id": f"facts/{row['fact_id']}",
                            "quote": row["statement"][:500],
                            "observed_at": datetime(2026, 10, 22, tzinfo=UTC),
                        }
                    ],
                    "support": {"events": [], "source_count": 1},
                    "status": ItemStatus.VERIFIED,
                    "verified_by": "m-tatiana-nohra",
                    "verified_at": datetime(2026, 10, 22, tzinfo=UTC),
                    "version": 1,
                }
            )
        )
    return out


# --------------------------------------------------------------------- scoring


@dataclass
class Score:
    caught: int = 0
    missed: int = 0
    false_alarms: int = 0
    unsure_caught: int = 0
    cost_usd: Decimal = Decimal("0")
    calls: int = 0
    errors: int = 0  # runs that did not finish: not scored
    usable: int | None = None  # None when the system makes no plan rows (one-call baselines, checklist)
    seconds: float = 0.0
    model_seconds: float = 0.0
    tool_seconds: float = 0.0
    rows: list[dict[str, Any]] = field(default_factory=list)

    @property
    def unfinished(self) -> int:
        return self.errors

    @property
    def scored(self) -> int:
        return len(self.rows) - self.errors

    @property
    def silent_misses(self) -> int:
        """Required approvals missed and not raised as a question."""
        return self.missed - self.unsure_caught

    @property
    def recall(self) -> float:
        return self.caught / (self.caught + self.missed) if self.caught + self.missed else 0.0

    @property
    def found_or_flagged(self) -> float:
        """Approvals caught, or missed but flagged "not sure" (a person is told to check). Read with false alarms."""
        total = self.caught + self.missed
        return (self.caught + self.unsure_caught) / total if total else 0.0

    @property
    def precision(self) -> float:
        return self.caught / (self.caught + self.false_alarms) if self.caught + self.false_alarms else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0


def usable(pred: Prediction, missed: frozenset[str], alarms: frozenset[str]) -> bool | None:
    """The four checks of final-thresholds.md section 4 that code can make (blocking is left to a person)."""
    if pred.unsourced is None:
        return None
    return pred.finished and missed <= pred.uncertain and len(alarms) <= 1 and pred.unsourced == 0


def score(cases: list[Case], predict: Predict) -> Score:
    s = Score()
    for case in cases:
        started = time.monotonic()
        pred = predict(case)
        took = time.monotonic() - started
        s.seconds += took
        s.cost_usd += pred.cost_usd  # failed runs are paid for too
        s.calls += pred.calls
        s.model_seconds += pred.model_ms / 1000
        s.tool_seconds += pred.tool_ms / 1000
        row: dict[str, Any] = {
            "case": case.case_id,
            "finished": pred.finished,
            "error": pred.error,
            "cost_usd": str(pred.cost_usd),
            "seconds": round(took, 1),
        }
        if not pred.finished:
            s.errors += 1
            row.update(missed=[], false_alarms=[], unsure=[], usable=False if pred.unsourced is not None else None)
            if pred.unsourced is not None:
                s.usable = s.usable or 0
            s.rows.append(row)
            continue
        caught = pred.codes & case.truth
        missed = case.truth - pred.codes
        alarms = pred.codes - case.truth
        s.caught += len(caught)
        s.missed += len(missed)
        s.false_alarms += len(alarms)
        s.unsure_caught += len(pred.uncertain & missed)
        ok = usable(pred, missed, alarms)
        if ok is not None:
            s.usable = (s.usable or 0) + ok
        row.update(
            missed=sorted(missed),
            false_alarms=sorted(alarms),
            unsure=sorted(pred.uncertain),
            unsourced_rows=pred.unsourced,
            usable=ok,
            blocking="",  # the president marks an extra row that sends the club to do something it need not
        )
        s.rows.append(row)
    return s


def table(results: dict[str, Score], n: int) -> str:
    lines = [
        "| System | Recall | Found or flagged | Precision | F1 | Missed | False alarms | Missed but flagged 'not sure' "
        "| Model calls | Cost (USD) | Cost per event | Errors |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, s in results.items():
        per = s.cost_usd / n if n else Decimal("0")
        lines.append(
            f"| {name} | {s.recall:.2f} | {s.found_or_flagged:.2f} | {s.precision:.2f} | {s.f1:.2f} | "
            f"{s.missed} | {s.false_alarms} | "
            f"{s.unsure_caught} | {s.calls} | {s.cost_usd:.4f} | {per:.4f} | {s.errors} |"
        )
    return "\n".join(lines)


# --------------------------------------------------------------------- summary over repeated runs


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson interval for k of n. Runs of one event are not independent: read it as a rough guide."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def _pct(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1)]


def summary(name: str, runs: list[Score], n: int) -> dict[str, Any]:
    """One system over its repeated runs: the measures of final-thresholds.md, as numbers, with no verdict."""
    caught = sum(r.caught for r in runs)
    missed = sum(r.missed for r in runs)
    flagged = sum(r.unsure_caught for r in runs)
    scored = sum(r.scored for r in runs)
    plans = len(runs) * n
    cost = sum((r.cost_usd for r in runs), Decimal("0"))
    seconds = [row["seconds"] for r in runs for row in r.rows]
    out: dict[str, Any] = {
        "system": name,
        "runs": len(runs),
        "plans": plans,
        "unfinished": sum(r.unfinished for r in runs),
        "recall_strict": caught / (caught + missed) if caught + missed else 0.0,
        "recall_strict_ci": wilson(caught, caught + missed),
        "found_or_flagged": (caught + flagged) / (caught + missed) if caught + missed else 0.0,
        "silent_misses": missed - flagged,
        "silent_misses_per_run": [r.silent_misses for r in runs],
        "extra_rows_per_plan": sum(r.false_alarms for r in runs) / scored if scored else 0.0,
        "cost_usd": cost,
        "cost_per_plan_usd": cost / plans if plans else Decimal("0"),
        "max_plan_cost_usd": max((Decimal(row["cost_usd"]) for r in runs for row in r.rows), default=Decimal("0")),
        "p50_seconds": statistics.median(seconds) if seconds else 0.0,
        "p95_seconds": _pct(seconds, 0.95),
    }
    if all(r.usable is not None for r in runs):
        per_run = [r.usable or 0 for r in runs]
        total = sum(per_run)
        out.update(
            usable_per_run=per_run,
            usable_mean=total / len(runs),
            usable_ci=wilson(total, plans),
            cost_per_usable_usd=cost / total if total else None,
        )
    return out


def summary_table(rows: list[dict[str, Any]], n: int) -> str:
    """Measured values only. Read them against eval/final-thresholds.md; this table gives no verdict."""

    def pct(x: float) -> str:
        return f"{100 * x:.1f}%"

    def ci(lo_hi: tuple[float, float]) -> str:
        return f"{pct(lo_hi[0])} to {pct(lo_hi[1])}"

    lines = [
        f"Events: {n}. Unfinished runs are not scored for recall or extra rows; they count as not usable.",
        "",
        "| System | Runs | Unfinished | Usable plans per run (mean; each run) | Usable, 95% CI | Recall, strict "
        "| Recall 95% CI | Caught or asked | Silent misses (total; per run) | Extra rows per plan | Cost per plan "
        "| Max plan cost | Cost per usable plan | Seconds p50 / p95 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        has = "usable_mean" in r
        usable = f"{r['usable_mean']:.1f} of {n}; {', '.join(map(str, r['usable_per_run']))}" if has else "n/a"
        per_usable = r.get("cost_per_usable_usd")
        lines.append(
            f"| {r['system']} | {r['runs']} | {r['unfinished']} | {usable} | {ci(r['usable_ci']) if has else 'n/a'} "
            f"| {pct(r['recall_strict'])} | {ci(r['recall_strict_ci'])} | {pct(r['found_or_flagged'])} "
            f"| {r['silent_misses']}; {', '.join(map(str, r['silent_misses_per_run']))} "
            f"| {r['extra_rows_per_plan']:.2f} | ${r['cost_per_plan_usd']:.4f} | ${r['max_plan_cost_usd']:.4f} "
            f"| {'$' + format(per_usable, '.4f') if per_usable is not None else 'n/a'} "
            f"| {r['p50_seconds']:.0f} / {r['p95_seconds']:.0f} |"
        )
    return "\n".join(lines)
