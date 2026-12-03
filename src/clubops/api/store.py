"""What the API keeps for each club, next to its know-how in the club's own file (D-23).

- planned events: the event details, the plan, the rule check, and who approved it;
- task changes made on the event page (done, new owner);
- calendar items sent after approval (Joey's sync reads these);
- the latest draft of each type per event (written only on a click);
- what each agent run cost, for the Usage screen;
- a record of each uploaded document (name, when, who, how many facts went to Review), never its contents (F-606).
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from clubops.agent.readiness import migrate_inline_answers
from clubops.contracts.calendar import CalendarItem
from clubops.contracts.drafts import Draft
from clubops.contracts.event import EventRecord, EventSpec
from clubops.contracts.planning import Plan, PlanTask
from clubops.contracts.rules import RuleApplication
from clubops.knowhow.directory import write_event

_SCHEMA = """
CREATE TABLE IF NOT EXISTS api_events (
    event_id TEXT PRIMARY KEY, spec TEXT NOT NULL, plan TEXT, rules TEXT, run_id TEXT,
    approved_by TEXT, approved_at TEXT, approved_revision INTEGER);
CREATE TABLE IF NOT EXISTS api_tasks (task_id TEXT PRIMARY KEY, state TEXT, owner_role TEXT);
CREATE TABLE IF NOT EXISTS api_manual_tasks (event_id TEXT NOT NULL, task_id TEXT NOT NULL, body TEXT NOT NULL,
    PRIMARY KEY (event_id, task_id));
CREATE TABLE IF NOT EXISTS api_approvals (event_id TEXT NOT NULL, approval_id TEXT NOT NULL, status TEXT NOT NULL,
    PRIMARY KEY (event_id, approval_id));
CREATE TABLE IF NOT EXISTS api_calendar (item_id TEXT PRIMARY KEY, event_id TEXT, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS api_drafts (event_id TEXT NOT NULL, draft_type TEXT NOT NULL, body TEXT NOT NULL,
    PRIMARY KEY (event_id, draft_type));
CREATE TABLE IF NOT EXISTS api_proposal (event_id TEXT NOT NULL, field_id TEXT NOT NULL, value TEXT NOT NULL,
    PRIMARY KEY (event_id, field_id));
CREATE TABLE IF NOT EXISTS api_usage (run_id TEXT PRIMARY KEY, month TEXT NOT NULL, steps INTEGER NOT NULL,
    cost TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS api_handover_interviews (interview_id TEXT PRIMARY KEY, role TEXT NOT NULL,
    status TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS api_documents (doc_id TEXT PRIMARY KEY, name TEXT NOT NULL, uploaded_at TEXT NOT NULL,
    uploaded_by TEXT NOT NULL, facts INTEGER NOT NULL, note TEXT NOT NULL);
"""


@dataclass(frozen=True)
class UploadRecord:
    """One uploaded document: what the Documents tab lists. The file itself is not kept (F-606)."""

    doc_id: str
    name: str
    uploaded_at: str
    uploaded_by: str
    facts: int
    note: str = ""


@dataclass
class PlannedEvent:
    spec: EventSpec
    plan: Plan | None
    rules: RuleApplication | None
    run_id: str | None
    approved_by: str | None = None
    approved_at: str | None = None
    approved_revision: int | None = None
    # added by members (J-32): stored apart from the plan, so a rebuild or a retry never drops them
    manual_tasks: list[PlanTask] = field(default_factory=list)

    @property
    def tasks(self) -> list[PlanTask]:
        """Everything the cabinet has to do: the planner's tasks, then the members' own."""
        return [*(self.plan.tasks if self.plan else []), *self.manual_tasks]

    @property
    def plan_outdated(self) -> bool:
        return self.plan is None or self.plan.spec_revision != self.spec.revision


class ApiStore:
    def __init__(self, data_dir: Path, club_id: str) -> None:
        path = data_dir / "clubs" / f"{club_id}.db"
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.executescript(_SCHEMA)

    def close(self) -> None:
        self._db.close()

    # ---------------------------------------------------------------- events

    def save_event(
        self, event: PlannedEvent, *, expected_revision: int | None = None, record: EventRecord | None = None
    ) -> bool:
        with self._db:
            if expected_revision is not None:
                self._db.execute("BEGIN IMMEDIATE")
                current = self._db.execute(
                    "SELECT json_extract(spec, '$.revision') FROM api_events WHERE event_id = ?", (event.spec.event_id,)
                ).fetchone()
                if current is None or current[0] != expected_revision:
                    return False
            self._db.execute(
                "INSERT OR REPLACE INTO api_events VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    event.spec.event_id,
                    event.spec.model_dump_json(),
                    event.plan.model_dump_json() if event.plan else None,
                    event.rules.model_dump_json() if event.rules else None,
                    event.run_id,
                    event.approved_by,
                    event.approved_at,
                    event.approved_revision,
                ),
            )
            if record is not None:
                write_event(self._db, record)
        return True

    def event(self, event_id: str) -> PlannedEvent | None:
        row = self._db.execute("SELECT * FROM api_events WHERE event_id = ?", (event_id,)).fetchone()
        if row is None:
            return None
        rules = RuleApplication.model_validate_json(row[3]) if row[3] else None
        manual = [
            PlanTask.model_validate_json(r[0])
            for r in self._db.execute(
                "SELECT body FROM api_manual_tasks WHERE event_id=? ORDER BY task_id", (event_id,)
            )
        ]
        return PlannedEvent(
            spec=migrate_inline_answers(EventSpec.model_validate_json(row[1]), rules),
            plan=Plan.model_validate_json(row[2]) if row[2] else None,
            rules=rules,
            run_id=row[4],
            approved_by=row[5],
            approved_at=row[6],
            approved_revision=row[7],
            manual_tasks=manual,
        )

    def delete_event(self, event_id: str) -> None:
        with self._db:
            self._db.execute("DELETE FROM api_events WHERE event_id = ?", (event_id,))
            self._db.execute("DELETE FROM api_manual_tasks WHERE event_id = ?", (event_id,))
            self._db.execute("DELETE FROM api_calendar WHERE event_id = ?", (event_id,))
            self._db.execute("DELETE FROM api_drafts WHERE event_id = ?", (event_id,))
            self._db.execute("DELETE FROM api_proposal WHERE event_id = ?", (event_id,))
            self._db.execute("DELETE FROM api_tasks WHERE task_id LIKE ?", (event_id + "/%",))

    def events(self) -> list[PlannedEvent]:
        ids = [r[0] for r in self._db.execute("SELECT event_id FROM api_events").fetchall()]
        return [e for e in (self.event(i) for i in ids) if e is not None]

    # ----------------------------------------------------------------- tasks

    def add_manual_task(self, event_id: str, task: PlanTask, *, expected_revision: int) -> PlanTask | None:
        """Save a member's task once per task id and return it as stored: a repeated request returns the first
        copy. None when the task is new and the event is no longer at ``expected_revision``."""
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            row = self._db.execute(
                "SELECT body FROM api_manual_tasks WHERE event_id=? AND task_id=?", (event_id, task.task_id)
            ).fetchone()
            if row is not None:
                return PlanTask.model_validate_json(row[0])
            current = self._db.execute(
                "SELECT json_extract(spec, '$.revision') FROM api_events WHERE event_id = ?", (event_id,)
            ).fetchone()
            if current is None or current[0] != expected_revision:
                return None
            self._db.execute(
                "INSERT INTO api_manual_tasks VALUES (?, ?, ?)", (event_id, task.task_id, task.model_dump_json())
            )
        return task

    def task_changes(self) -> dict[str, tuple[str | None, str | None]]:
        rows = self._db.execute("SELECT task_id, state, owner_role FROM api_tasks").fetchall()
        return {r[0]: (r[1], r[2]) for r in rows}

    def approval_statuses(self, event_id: str) -> dict[str, str]:
        rows = self._db.execute("SELECT approval_id, status FROM api_approvals WHERE event_id = ?", (event_id,))
        return {r[0]: r[1] for r in rows.fetchall()}

    def set_approval(self, event_id: str, approval_id: str, status: str) -> None:
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO api_approvals VALUES (?, ?, ?)", (event_id, approval_id, status))

    def change_task(self, task_id: str, state: str | None, owner_role: str | None) -> None:
        old_state, old_owner = self.task_changes().get(task_id, (None, None))
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO api_tasks VALUES (?, ?, ?)",
                (task_id, state or old_state, owner_role or old_owner),
            )

    # -------------------------------------------------------------- calendar

    def put_calendar(self, items: list[CalendarItem]) -> None:
        with self._db:
            for item in items:
                self._db.execute(
                    "INSERT OR REPLACE INTO api_calendar VALUES (?, ?, ?)",
                    (item.item_id, item.event_id, item.model_dump_json()),
                )

    def calendar(self) -> list[CalendarItem]:
        rows = self._db.execute("SELECT body FROM api_calendar ORDER BY item_id").fetchall()
        return [CalendarItem.model_validate_json(r[0]) for r in rows]

    # ---------------------------------------------------------------- drafts

    def put_draft(self, draft: Draft) -> None:
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO api_drafts VALUES (?, ?, ?)",
                (draft.event_id, draft.draft_type.value, draft.model_dump_json()),
            )

    def drafts(self, event_id: str) -> list[Draft]:
        rows = self._db.execute("SELECT body FROM api_drafts WHERE event_id = ? ORDER BY draft_type", (event_id,))
        return [Draft.model_validate_json(r[0]) for r in rows.fetchall()]

    # -------------------------------------------------------------- proposal

    def put_proposal_answer(self, event_id: str, field_id: str, value: str) -> None:
        """A person's own answer on the Proposal tab (F-608); it wins over the filled-in one."""
        with self._db:
            self._db.execute("INSERT OR REPLACE INTO api_proposal VALUES (?, ?, ?)", (event_id, field_id, value))

    def proposal_answers(self, event_id: str) -> dict[str, str]:
        rows = self._db.execute("SELECT field_id, value FROM api_proposal WHERE event_id = ?", (event_id,))
        return dict(rows.fetchall())

    # ------------------------------------------------------ handover interviews

    def interview(self, role: str, member_id: str | None = None) -> dict[str, Any] | None:
        """The role's open interview, else its latest finished one (a done one is read-only history). Two officers
        can share a task role, so ``member_id`` picks the one addressed to that person."""
        rows = self._db.execute(
            "SELECT body FROM api_handover_interviews WHERE role = ?1 "
            "AND (?2 IS NULL OR json_extract(body, '$.outgoing_id') = ?2) "
            "ORDER BY status = 'questions' DESC, rowid DESC",
            (role, member_id),
        ).fetchall()
        return json.loads(rows[0][0]) if rows else None

    def interviews(self) -> list[dict[str, Any]]:
        rows = self._db.execute("SELECT body FROM api_handover_interviews ORDER BY rowid").fetchall()
        return [json.loads(r[0]) for r in rows]

    def delete_interview(self, interview_id: str) -> None:
        with self._db:
            self._db.execute("DELETE FROM api_handover_interviews WHERE interview_id = ?", (interview_id,))

    def save_interview(self, row: dict[str, Any], *, expected_revision: int | None = None) -> bool:
        """Insert (``expected_revision`` None) or replace one interview, only if its revision is still the one read."""
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            current = self._db.execute(
                "SELECT json_extract(body, '$.revision') FROM api_handover_interviews WHERE interview_id = ?",
                (row["interview_id"],),
            ).fetchone()
            if (current is None) != (expected_revision is None) or (current and current[0] != expected_revision):
                return False
            self._db.execute(
                "INSERT OR REPLACE INTO api_handover_interviews VALUES (?, ?, ?, ?)",
                (row["interview_id"], row["role"], row["status"], json.dumps(row, sort_keys=True)),
            )
        return True

    # ----------------------------------------------------------------- usage

    def record_usage(self, run_id: str, when: datetime, steps: int, cost: Decimal) -> None:
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO api_usage VALUES (?, ?, ?, ?)",
                (run_id, when.strftime("%Y-%m"), steps, str(cost)),
            )

    def usage(self, month: str) -> dict[str, tuple[int, Decimal]]:
        """Calls and cost per feature; the feature is the record id's prefix (run-, draft-, teach-...)."""
        rows = self._db.execute("SELECT run_id, steps, cost FROM api_usage WHERE month = ?", (month,)).fetchall()
        out: dict[str, tuple[int, Decimal]] = {}
        for run_id, steps, cost in rows:
            feature = run_id.split("-", 1)[0]
            calls, spent = out.get(feature, (0, Decimal("0")))
            out[feature] = (calls + steps, spent + Decimal(cost))
        return out

    # ------------------------------------------------------------- documents

    def add_document(self, record: UploadRecord) -> None:
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO api_documents VALUES (?, ?, ?, ?, ?, ?)",
                (record.doc_id, record.name, record.uploaded_at, record.uploaded_by, record.facts, record.note),
            )

    def documents(self) -> list[UploadRecord]:
        """Every upload of this club, newest first."""
        rows = self._db.execute("SELECT * FROM api_documents ORDER BY uploaded_at DESC, doc_id").fetchall()
        return [UploadRecord(*r) for r in rows]
