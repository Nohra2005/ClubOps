"""Who owns each task of a plan (D-176).

The planner leaves ``PlanTask.owner_role`` empty, so every task used to fall to the president. Here each task
goes to the role that normally does that kind of work, as long as that role is not carrying clearly more than
the others; everything else goes to whichever general role (not treasurer, sponsorship or communications) has the
fewest tasks. The roster is the roles the club's cabinet
members actually hold, so a club without a treasurer never gives a task to a treasurer.

Deterministic and pure: the same plan and roster always give the same owners. The event page computes it live
before approval; approval stores the result, so a later change of cabinet does not move approved tasks.
"""

from __future__ import annotations

from collections.abc import Iterable

from clubops.contracts.common import CABINET_ROLES, Role
from clubops.contracts.planning import PlanTask

P, VP, SEC, TRE, EVT, SPO, COM = (
    Role.PRESIDENT,
    Role.VICE_PRESIDENT,
    Role.SECRETARY,
    Role.TREASURER,
    Role.EVENTS,
    Role.SPONSORSHIP,
    Role.COMMUNICATIONS,
)

# requirement id -> roles that usually do it, best first. Unknown (learned) requirements have no entry and go
# to the least-loaded role. shortcut: ids are the rulebook's; a learned rule is balanced only, add its id here.
PREFERRED: dict[str, tuple[Role, ...]] = {
    "osa-proposal": (SEC,),
    "majority-vote": (SEC,),
    "records-to-osa": (SEC,),
    "impact-report": (SEC,),
    "adviser-approval": (P,),
    "major-lead-time": (P,),
    "guest-approval": (P,),
    "external-overview": (P,),
    "collab-split": (P, TRE),
    "hostler-booking": (EVT, VP),
    "room-booking": (EVT, VP),
    "food-list": (EVT, VP),
    "safety-recommendation": (EVT, VP),
    "speaker-details": (VP,),
    "ticket-list": (VP, SEC),
    "expense-form": (TRE,),
    "receipts": (TRE,),
    "prize-winners": (TRE,),
    "fund-proof": (TRE,),
    "usfc-limits": (TRE,),
    "sponsor-document": (SPO, P),
    "sponsor-check": (SPO, P),
    "poster-approval": (COM, VP),
    "publicity-owner": (COM, VP),
    "logo-check": (COM, VP),
    "no-mass-email": (COM, VP),
    "filming-approval": (COM, VP),
    "announcement": (COM, VP, SEC),  # standard steps (D-280)
    "day-before-reminder": (COM, VP, SEC),
}

ORDER = (P, VP, SEC, TRE, EVT, SPO, COM)
# Roles with a narrow job get only the tasks preferred for them: the treasurer was given the EHSRM safety
# recommendation only because nobody held the events role (F-543). Everything else goes to the general roles.
SPECIALISTS = frozenset({TRE, SPO, COM})


def cabinet_roster(held: Iterable[Role]) -> list[Role]:
    """The distinct cabinet roles members hold, president first; the president alone when nobody is known."""
    present = {r for r in held if r in CABINET_ROLES}
    return [r for r in ORDER if r in present] or [P]


def assign_owners(tasks: list[PlanTask], roster: list[Role]) -> dict[str, Role]:
    """``task_id -> role``. A preferred role wins unless it holds more than one task above the least-loaded."""
    roster = roster or [P]
    load = {r: 0 for r in roster}
    owners: dict[str, Role] = {}
    for task in sorted(tasks, key=lambda t: (t.due, t.task_id)):
        if task.owner_role in load:  # the planner already chose
            pick = task.owner_role
        else:
            least = min(load.values())
            preferred = PREFERRED.get(task.requirement_id or task.task_id, ())
            fit = [r for r in preferred if r in load and load[r] <= least + 1]
            general = [r for r in roster if r not in SPECIALISTS] or roster
            pick = fit[0] if fit else min(general, key=lambda r: (load[r], roster.index(r)))
        owners[task.task_id] = pick
        load[pick] += 1
    return owners
