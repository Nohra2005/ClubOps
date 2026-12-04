"""Handover interview: a few questions for the outgoing officer, whose answers go to Review.

No model call to ask: the questions are three standard ones plus the deterministic gaps of the role in the club's own
knowledge (stale facts, unowned duties, contacts without a channel), never the shared AUB rules. One paid call reads
the answers, through the same learner as chat teaching, so every fact is quote-checked and waits in Review. A repeated
submission id changes nothing.
"""

from __future__ import annotations

import json
from collections.abc import Collection, Mapping, Sequence
from datetime import date, time
from typing import Any

from clubops.contracts.calendar import CalendarItem, ItemKind, Reminder
from clubops.contracts.common import Role
from clubops.contracts.knowhow import Gap

MAX_QUESTIONS = 12
STANDARD: tuple[tuple[str, str, str], ...] = (
    (
        "std-contacts",
        "Who do you rely on for this role, and how do you reach them?",
        "Names and channels are lost first.",
    ),
    (
        "std-went-wrong",
        "What went wrong this year, and what would you do differently?",
        "Lessons only the officer has.",
    ),
    ("std-in-flight", "What is half-done or promised that the next officer must follow up?", "So nothing is dropped."),
)


def build_questions(gaps: Sequence[Gap], own: Collection[str]) -> list[dict[str, str]]:
    """Standard questions first, then role gaps about ``own``, the club's own items: a shared AUB rule is not the
    officer's to confirm (F-571). Gaps that are really Review work for the president are left out."""
    questions = [{"id": i, "text": t, "why": w} for i, t, w in STANDARD]
    for gap in gaps:
        if gap.gap_id.startswith("pending-") or gap.about not in own or len(questions) >= MAX_QUESTIONS:
            continue
        questions.append({"id": gap.gap_id, "text": gap.question[:400], "why": f"Open gap: {gap.topic}"[:300]})
    return questions


def view(club_id: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """The wire shape the web page's interview view model reads (web/src/handover/interview.ts)."""
    done = row["status"] == "done"
    left = [q for q in row["questions"] if not row["answers"].get(q["id"])]
    open_questions = [{"id": q["id"], "text": q["text"], "officer": row["outgoing_name"]} for q in left if done]
    return {
        "id": row["interview_id"],
        "club_id": club_id,
        "term_id": "current",
        "role": row["role"],
        "outgoing": {"member_id": row["outgoing_id"], "name": row["outgoing_name"]},
        "round": 1,
        "revision": row["revision"],
        "status": row["status"],
        "preparation": "full",  # the fixed list is the whole interview; "fallback" tells the officer it failed
        # Skipped questions stay answerable after a send: only the unanswered ones are listed.
        "questions": [{**q, "sources": []} for q in left],
        "open_questions": open_questions,
        "sent_answers": [
            {"question": q["text"], "answer": row["answers"][q["id"]]}
            for q in row["questions"]
            if done and row["answers"].get(q["id"])
        ],
        "successor": row.get("successor"),
        "answered_count": sum(bool(v) for v in row["answers"].values()),
        "skipped_count": row["skipped"],
        "last_sent_count": row["last_sent"],
        "last_submission_id": row["submissions"][-1] if row["submissions"] else None,
        "received_submissions": row["submissions"],
    }


def source_text(row: Mapping[str, Any], answers: Mapping[str, str]) -> str:
    asked = {q["id"]: q["text"] for q in row["questions"]}
    return "\n\n".join(f"{asked[qid]}\n{text}" for qid, text in answers.items())


def dump(row: Mapping[str, Any]) -> str:
    return json.dumps(row, sort_keys=True)


def calendar_note(club_id: str, row: Mapping[str, Any], due: date) -> CalendarItem:
    """An all-day note on the outgoing officer's calendar, on the day the answers are due. The id is the
    interview's, so the same interview never makes two notes."""
    return CalendarItem(
        item_id=f"club/{row['interview_id'].replace('_', '-')}",
        club_id=club_id,
        event_id=None,
        kind=ItemKind.TASK,
        title=f"Answer your handover questions ({row['role'].replace('_', ' ')})",
        date=due,
        owner_role=Role(row["role"]),
        reminders=[Reminder(on_day_at=time(9))],
        link=f"/handover/interview/{row['role']}?member={row['outgoing_id']}",
    )
