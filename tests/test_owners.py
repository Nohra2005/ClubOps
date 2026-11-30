"""Task owners are shared across the cabinet (F-356, D-176). Synthetic data only."""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from clubops.api.owners import PREFERRED, assign_owners, cabinet_roster
from clubops.contracts.common import Role
from clubops.contracts.planning import PlanTask, TaskState


def task(req: str, day: int = 0) -> PlanTask:
    return PlanTask(
        task_id=req, title=req, due=date(2026, 12, 1) + timedelta(days=day), requirement_id=req, state=TaskState.TODO
    )


ALL_IDS = list(PREFERRED)
CORE = [Role.PRESIDENT, Role.VICE_PRESIDENT, Role.SECRETARY]


def test_every_task_goes_to_a_role_the_club_has_and_nobody_is_left_out() -> None:
    owners = assign_owners([task(r, i) for i, r in enumerate(ALL_IDS)], CORE)
    assert set(owners.values()) <= set(CORE)
    assert set(owners.values()) == set(CORE)  # president, vice president and secretary each carry some
    counts = Counter(owners.values())
    assert max(counts.values()) - min(counts.values()) <= 2


def test_the_usual_role_gets_the_task_when_the_club_has_it() -> None:
    roster = [*CORE, Role.TREASURER, Role.COMMUNICATIONS]
    owners = assign_owners([task("expense-form"), task("poster-approval"), task("osa-proposal")], roster)
    assert owners == {
        "expense-form": Role.TREASURER,
        "poster-approval": Role.COMMUNICATIONS,
        "osa-proposal": Role.SECRETARY,
    }


def test_a_role_the_club_lacks_is_never_assigned() -> None:
    owners = assign_owners([task("expense-form"), task("poster-approval")], [Role.PRESIDENT, Role.SECRETARY])
    assert set(owners.values()) <= {Role.PRESIDENT, Role.SECRETARY}


def test_a_task_the_rulebook_does_not_know_goes_to_the_least_loaded_role() -> None:
    owners = assign_owners([task("osa-proposal"), task("majority-vote"), task("learned-thing")], CORE)
    assert owners["learned-thing"] != Role.SECRETARY  # the secretary already carries two


def test_a_busy_role_hands_over_instead_of_taking_everything() -> None:
    four_for_secretary = [
        task(r, i) for i, r in enumerate(["osa-proposal", "majority-vote", "records-to-osa", "impact-report"])
    ]
    owners = assign_owners(four_for_secretary, CORE)
    assert Counter(owners.values())[Role.SECRETARY] <= 2


def test_nobody_known_falls_back_to_the_president_and_the_result_is_stable() -> None:
    tasks = [task("osa-proposal"), task("receipts")]
    assert set(assign_owners(tasks, cabinet_roster([])).values()) == {Role.PRESIDENT}
    assert assign_owners(tasks, CORE) == assign_owners(list(reversed(tasks)), CORE)


def test_the_roster_ignores_the_adviser_and_plain_members() -> None:
    held = [Role.ADVISER, Role.MEMBER, Role.SECRETARY, Role.PRESIDENT, Role.SECRETARY]
    assert cabinet_roster(held) == [Role.PRESIDENT, Role.SECRETARY]
