"""The knowledge base, with the verified-write rule built in.

Proposals wait in ``pending`` until a cabinet member verifies them. Nothing else writes items.
History is kept: an updated item keeps its old versions, marked superseded.
Where the data lives is a backend's job (memory, or SQLite files: ``backends.py``, ADR 0004);
every rule is here, so all backends behave the same.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime
from typing import Any

from clubops.capabilities.runner import CapabilityError, Outcome
from clubops.contracts.common import Actor, ClubId, ErrorCode, ItemId, MemberId, Role
from clubops.contracts.knowhow import (
    ItemStatus,
    Kind,
    KnowHowItem,
    KnowHowProposal,
    ProposalOp,
    RuleDetails,
    Scope,
    Support,
    VerifyDecision,
    VerifyRequest,
    VerifyResult,
)
from clubops.knowhow.backends import Backend, MemoryBackend


def _rebuild(item: KnowHowItem, **changes: Any) -> KnowHowItem:
    """Copy with changes, re-running every invariant (model_copy would skip them)."""
    return KnowHowItem.model_validate({**item.model_dump(), **changes})


def with_lead_time(item: KnowHowItem, days: int) -> KnowHowItem:
    """A rule with its notice period changed: the requirement(s) that carry the longest one, the number the
    Knowledge page shows, get ``days``. Editing the words alone left the planner on the old number (F-309)."""
    details = item.details
    if not isinstance(details, RuleDetails):
        raise CapabilityError(ErrorCode.INVALID_INPUT, "only a rule has a notice period")
    longest = max((r.lead_time_days for r in details.requirements if r.lead_time_days is not None), default=None)
    if longest is None:
        raise CapabilityError(ErrorCode.INVALID_INPUT, "this rule has no notice period to change")
    changed = [
        r.model_copy(update={"lead_time_days": days}) if r.lead_time_days == longest else r
        for r in details.requirements
    ]
    return item.model_copy(update={"details": details.model_copy(update={"requirements": changed})})


def with_applies_to(item: KnowHowItem, scope: str) -> KnowHowItem:
    """A rule labelled as asked of each event, about running the club, or both (F-342)."""
    details = item.details
    if not isinstance(details, RuleDetails):
        raise CapabilityError(ErrorCode.INVALID_INPUT, "only a rule has an applies-to label")
    return item.model_copy(update={"details": details.model_copy(update={"applies_to": scope})})


def rescoped(item: KnowHowItem, club_id: ClubId, *, shared: bool) -> KnowHowItem:
    """The same fact for every AUB club (``shared``) or for ``club_id`` only. A president decides (D-91)."""
    if shared:
        return _rebuild(item, scope=Scope.AUB, club_id=None)
    return _rebuild(item, scope=Scope.CLUB, club_id=club_id)


AUTO_MEMBER: MemberId = "m-clubops-auto"  # `verified_by` of a fact added by code from trusted OSA mail (D-138)
_NEEDS_A_PERSON = ("may be outdated", "sender is not on the OSA list")


def same_layer(new: KnowHowItem, known: KnowHowItem) -> bool:
    """A rule (what OSA asks of events, read by the rules judge) and a club fact (a habit the planner turns into
    tasks, a contact, a lesson) are different things: one never becomes a new version of the other (F-628)."""
    return (new.kind is Kind.RULE) == (known.kind is Kind.RULE)


def auto_applicable(proposal: KnowHowProposal) -> bool:
    """Only a plain new fact, with nothing odd about its source, applies without a person (D-138, D-151).

    A change to a fact the club already has (update or merge), a contradiction, a retirement, hidden
    instructions, an unlisted sender or an outdated source all wait for the person who read the mail."""
    return (
        proposal.op is ProposalOp.CREATE
        and not proposal.injection_flags
        and not proposal.conflicts_with
        and not any(note in proposal.rationale for note in _NEEDS_A_PERSON)
    )


class KnowHowStore:
    def __init__(self, backend: Backend | None = None) -> None:
        self.backend: Backend = backend if backend is not None else MemoryBackend()

    def close(self) -> None:
        self.backend.close()

    # ------------------------------------------------------------------ reads

    @property
    def pending(self) -> dict[str, KnowHowProposal]:
        """Proposals waiting for a cabinet member's decision (a snapshot; change it through submit/verify)."""
        return self.backend.pending_all()

    def latest(self, item_id: ItemId) -> KnowHowItem | None:
        versions = self.backend.versions(item_id)
        return versions[-1] if versions else None

    def history(self, item_id: ItemId) -> list[KnowHowItem]:
        return self.backend.versions(item_id)

    def added_by_code(self, item_id: ItemId) -> bool:
        """True when the fact was first added by code from trusted OSA mail (D-138).

        This is the fact's stable origin, read from its first version. Later automatic updates or a person's edits
        never change it, so a person-approved shared fact stays president-only and an automatic one stays
        correctable by any cabinet member, through every edit, retirement and undo (F-265)."""
        versions = self.backend.versions(item_id)
        return bool(versions) and versions[0].verified_by == AUTO_MEMBER

    def visible(self, club_id: ClubId) -> list[KnowHowItem]:
        return [i for i in self.backend.latest_all() if i.scope is Scope.AUB or i.club_id == club_id]

    def search(
        self, club_id: ClubId, text: str, limit: int = 10, *, include_expired: bool = False, today: date | None = None
    ) -> list[KnowHowItem]:
        """Approved items this club may see, best match first (plain full-text search, no model).

        Items past their end date are left out, so the planner never plans from an expired fact (F-304);
        learning passes ``include_expired`` to still match new mail against them.
        """
        day = today or date.today()
        found: list[KnowHowItem] = []
        for item_id, _score in self.backend.search(text, limit * 3):
            item = self.latest(item_id)
            if (
                item is not None
                and item.status in (ItemStatus.VERIFIED, ItemStatus.DISPUTED)
                and (item.scope is Scope.AUB or item.club_id == club_id)
                and (include_expired or item.valid_to is None or item.valid_to >= day)
            ):
                found.append(item)
            if len(found) == limit:
                break
        return found

    def current(self, club_id: ClubId, on: date, kinds: Iterable[Kind] | None = None) -> list[KnowHowItem]:
        wanted = set(kinds) if kinds is not None else None
        return sorted(
            (i for i in self.visible(club_id) if i.is_current(on) and (wanted is None or i.kind in wanted)),
            key=lambda i: i.item_id,
        )

    # ----------------------------------------------------------------- writes

    def submit(self, proposal: KnowHowProposal, *, override_rejection: bool = False) -> bool:
        """Queue a proposal for Review. A proposal a person already rejected is not queued again (F-312), unless a
        person taught it again on purpose (``override_rejection``). Returns whether it was queued."""
        if proposal.proposal_id in self.backend.rejected_all():
            if not override_rejection:
                return False
            self.backend.rejected_delete(proposal.proposal_id)
        self.backend.pending_put(proposal)
        return True

    def verify(self, request: VerifyRequest, actor: Actor, now: datetime) -> Outcome[VerifyResult]:
        """Apply a cabinet member's decision to a queued proposal.

        The queued copy is the only one trusted: a request carrying different content under the
        same id (a stale screen, or a tampered request that drops injection flags) is refused.
        Every check runs before anything changes, so a refused decision leaves the proposal queued.
        Changing the content is only possible through ``accept_edited``, which is explicit.
        """
        proposal, candidate = self._checked(request, actor)
        if request.decision is VerifyDecision.REJECT:
            with self.backend.transaction():
                self.backend.pending_delete(proposal.proposal_id)
                self.backend.rejected_add(proposal.proposal_id)  # a rejection is remembered (F-312)
            return Outcome(data=VerifyResult(committed=None))

        committed, to_supersede = self._next_version(proposal, candidate, actor, now)
        with self.backend.transaction():
            for item_id in to_supersede:
                self._mark_superseded(item_id)
            self.backend.append(committed)
            self.backend.pending_delete(proposal.proposal_id)
        return Outcome(data=VerifyResult(committed=committed, superseded=to_supersede))

    def auto_apply(self, proposal_id: str, club_id: ClubId, now: datetime) -> KnowHowItem | None:
        """Apply one queued proposal from trusted OSA mail without a click (D-138), or leave it for a person.

        No route calls this since D-235: a forward's OSA sender is typed text nothing can verify, so every mail fact
        waits in Review (F-472). It stays for a future source whose origin is proven, and its tests keep the rules
        for facts code already added (F-265).

        Returns the committed fact, or ``None`` when the proposal is not eligible or no longer fits the store
        (it then stays in Review). The old version stays in history, so Undo can bring it back."""
        queued = self.backend.pending_all().get(proposal_id)
        if queued is None or not auto_applicable(queued):
            return None
        robot = Actor(member_id=AUTO_MEMBER, club_id=club_id, roles=frozenset({Role.PRESIDENT}), verified=True)
        try:
            committed, to_supersede = self._next_version(queued, queued.candidate, robot, now)
        except CapabilityError:
            return None
        with self.backend.transaction():
            for item_id in to_supersede:
                self._mark_superseded(item_id)
            self.backend.append(committed)
            self.backend.pending_delete(queued.proposal_id)
        return committed

    def revise(
        self,
        item_id: ItemId,
        actor: Actor,
        now: datetime,
        *,
        statement: str | None = None,
        retire: bool = False,
        undo: bool = False,
        lead_time_days: int | None = None,
        applies_to: str | None = None,
    ) -> KnowHowItem:
        """A cabinet member changes, retires or undoes a fact directly; no second person (D-138).

        Every change is a new version and the old ones stay in history. A shared fact needs a president, except one
        that code first added from trusted mail (its origin, which no later change alters): any cabinet member
        may correct or undo that."""
        if not actor.is_cabinet:
            raise CapabilityError(ErrorCode.NOT_AUTHORIZED, "only verified cabinet members change know-how")
        item = self.latest(item_id)
        if item is None or (item.scope is Scope.CLUB and item.club_id != actor.club_id):
            raise CapabilityError(ErrorCode.NOT_FOUND, "no such item for this club")
        if item.scope is Scope.AUB and Role.PRESIDENT not in actor.roles and not self.added_by_code(item_id):
            raise CapabilityError(ErrorCode.NOT_AUTHORIZED, "AUB-wide facts are changed by a club president")
        stamp = {"verified_by": actor.member_id, "verified_at": now, "last_confirmed_at": now}
        if undo:
            versions = self.history(item_id)
            if len(versions) < 2:
                raise CapabilityError(ErrorCode.CONFLICT, "there is no earlier version to go back to")
            before = versions[-2]  # Undo returns to how it was: a retired fact goes back to retired (F-302)
            status = ItemStatus.RETIRED if before.status is ItemStatus.RETIRED else ItemStatus.VERIFIED
            changed = _rebuild(before, version=item.version + 1, status=status, supersedes=None, **stamp)
        elif retire:
            changed = _rebuild(item, status=ItemStatus.RETIRED, version=item.version + 1, valid_to=now.date(), **stamp)
        elif statement is not None or lead_time_days is not None or applies_to is not None:
            base = with_lead_time(item, lead_time_days) if lead_time_days is not None else item
            base = with_applies_to(base, applies_to) if applies_to is not None else base
            changed = _rebuild(base, statement=statement or item.statement, version=item.version + 1, **stamp)
        else:
            raise CapabilityError(ErrorCode.INVALID_INPUT, "nothing to change")
        with self.backend.transaction():
            if item.status is ItemStatus.VERIFIED:
                self._mark_superseded(item_id)
            self.backend.append(changed)
        return changed

    def keep_both(
        self, proposal_id: str, edited: KnowHowItem | None, reason: str | None, actor: Actor, now: datetime
    ) -> KnowHowItem:
        """Approve a proposal as a new fact next to the known one, which stays as it is. Same checks as ``verify``."""
        queued = self.backend.pending_all().get(proposal_id)
        if queued is None:
            raise CapabilityError(ErrorCode.NOT_FOUND, "no pending proposal with this id")
        proposal, candidate = self._checked(
            VerifyRequest(
                proposal=queued,
                decision=VerifyDecision.ACCEPT_EDITED if edited is not None else VerifyDecision.ACCEPT,
                edited_candidate=edited,
                reason=reason,
            ),
            actor,
        )
        if self.backend.has(candidate.item_id):
            # A suggested edit carries the old fact's id: the new fact next to it gets its own (F-260).
            candidate = _rebuild(candidate, item_id=f"{candidate.item_id[:50]}-{proposal.proposal_id[-8:].lower()}")
            if self.backend.has(candidate.item_id):
                raise CapabilityError(ErrorCode.CONFLICT, "an item with this id already exists")
        committed = _rebuild(
            candidate,
            version=1,
            status=ItemStatus.VERIFIED,
            verified_by=actor.member_id,
            verified_at=now,
            last_confirmed_at=now,
        )
        with self.backend.transaction():
            self.backend.append(committed)
            self.backend.pending_delete(proposal.proposal_id)
        return committed

    def _checked(self, request: VerifyRequest, actor: Actor) -> tuple[KnowHowProposal, KnowHowItem]:
        """Every refusal happens here, before the store changes."""
        proposal = self.backend.pending_all().get(request.proposal.proposal_id)
        if proposal is None:
            raise CapabilityError(ErrorCode.NOT_FOUND, "no pending proposal with this id")
        if request.proposal != proposal:
            raise CapabilityError(
                ErrorCode.STALE_INPUT, "the proposal differs from the queued one; reload it and decide again"
            )
        if not actor.is_cabinet:
            raise CapabilityError(ErrorCode.NOT_AUTHORIZED, "only verified cabinet members verify know-how")
        candidate = request.edited_candidate or proposal.candidate
        if candidate.scope is Scope.CLUB and candidate.club_id != actor.club_id:
            raise CapabilityError(ErrorCode.NOT_AUTHORIZED, "cannot verify another club's know-how")
        target = self.latest(proposal.target_item) if proposal.target_item else None
        shared = candidate.scope is Scope.AUB or (target is not None and target.scope is Scope.AUB)
        if shared and Role.PRESIDENT not in actor.roles:
            raise CapabilityError(ErrorCode.NOT_AUTHORIZED, "AUB-wide facts are verified by a club president")
        if proposal.injection_flags and request.decision is not VerifyDecision.REJECT and not request.reason:
            raise CapabilityError(
                ErrorCode.INJECTION_SUSPECTED, "accepting a flagged proposal requires a written reason"
            )
        return proposal, candidate

    def _next_version(
        self, proposal: KnowHowProposal, candidate: KnowHowItem, actor: Actor, now: datetime
    ) -> tuple[KnowHowItem, list[ItemId]]:
        """The item to commit and the items it supersedes. Reads only; the caller writes."""
        stamp = {
            "status": ItemStatus.VERIFIED,
            "verified_by": actor.member_id,
            "verified_at": now,
            "last_confirmed_at": now,
        }
        target = self.latest(proposal.target_item) if proposal.target_item else None
        if proposal.op is not ProposalOp.CREATE and target is None:
            raise CapabilityError(ErrorCode.NOT_FOUND, "the proposal's target item does not exist")
        if proposal.op in (ProposalOp.UPDATE, ProposalOp.MERGE) and target and not same_layer(candidate, target):
            # F-628: a taught club habit approved as an "update" of an AUB rule turned the rule into a procedure,
            # so plans lost the rule and never got the habit. A rule and a club fact never replace each other.
            raise CapabilityError(
                ErrorCode.CONFLICT,
                "a rule and a club fact can't replace each other: reject this card and teach it again",
            )

        match proposal.op:
            case ProposalOp.CREATE:
                existing = self.latest(candidate.item_id)
                if existing is None:
                    return _rebuild(candidate, version=1, **stamp), []
                if existing.status is not ItemStatus.RETIRED:
                    raise CapabilityError(ErrorCode.CONFLICT, "an item with this id already exists")
                # A retired fact told again comes back as the next version of the same fact, in its old layer (F-302).
                revived = _rebuild(
                    candidate, version=existing.version + 1, scope=existing.scope, club_id=existing.club_id, **stamp
                )
                return revived, []
            case ProposalOp.UPDATE if target is not None:
                # A new version stays in its fact's layer: a club can't pull an AUB fact into its own (F-163).
                committed = _rebuild(
                    candidate,
                    item_id=target.item_id,
                    version=target.version + 1,
                    scope=target.scope,
                    club_id=target.club_id,
                    **stamp,
                )
                return committed, [target.item_id]
            case ProposalOp.MERGE if target is not None:
                sources = list(
                    {(s.kind, s.source_id, s.locator): s for s in [*target.sources, *candidate.sources]}.values()
                )
                support = Support(
                    events=sorted({*target.support.events, *candidate.support.events}),
                    source_count=max(len(sources), target.support.source_count),
                )
                # Edit-then-approve on a "same as" card corrects the known wording; a plain approve keeps it (F-301).
                words = candidate.statement if candidate.statement != proposal.candidate.statement else target.statement
                # An end date a person typed on the card is kept; otherwise the known one stays (F-306).
                end = candidate.valid_to if candidate.valid_to != proposal.candidate.valid_to else target.valid_to
                committed = _rebuild(
                    target,
                    statement=words,
                    sources=sources,
                    support=support,
                    valid_to=end,
                    version=target.version + 1,
                    **stamp,
                )
                return committed, [target.item_id]
            case ProposalOp.RETIRE if target is not None:
                committed = _rebuild(
                    target,
                    status=ItemStatus.RETIRED,
                    version=target.version + 1,
                    valid_to=now.date(),
                    verified_by=actor.member_id,
                    verified_at=now,
                )
                return committed, [target.item_id]
            case ProposalOp.CONTRADICTION:
                # Accepting a contradiction means the candidate wins over the items it conflicts with.
                losers = [loser for loser in proposal.conflicts_with if self.latest(loser) is not None]
                existing = self.latest(candidate.item_id)
                if existing is None:
                    return _rebuild(candidate, version=1, supersedes=proposal.target_item, **stamp), losers
                if candidate.item_id in losers:
                    # The winner keeps the loser's id: it is that item's next version, not a second version 1.
                    return _rebuild(candidate, version=existing.version + 1, supersedes=None, **stamp), losers
                raise CapabilityError(
                    ErrorCode.CONFLICT, "the winning item reuses the id of an item it does not conflict with"
                )
            case _:
                raise CapabilityError(ErrorCode.INTERNAL, f"unhandled proposal op {proposal.op}")

    def restore(self, item_id: ItemId, actor: Actor, now: datetime, valid_to: date | None) -> KnowHowItem:
        """Bring an expired item back from the archive with a new end date (or none) as its next version.

        Expiry is a plain date rule: once ``valid_to`` has passed, the planner no longer uses the item
        (``current``), and it stays stored as history. A person restores it when the guessed date was
        wrong (D-115). Nothing else about the item changes."""
        item = self.latest(item_id)
        if item is None or (item.scope is Scope.CLUB and item.club_id != actor.club_id):
            raise CapabilityError(ErrorCode.NOT_FOUND, "no such item for this club")
        if item.scope is not Scope.CLUB:
            # An AUB-wide fact is shared by every club: one club's president may not republish it (D-115).
            raise CapabilityError(ErrorCode.NOT_AUTHORIZED, "AUB-wide facts are restored by the ClubOps operator")
        if item.status is not ItemStatus.VERIFIED or item.valid_to is None or item.valid_to >= now.date():
            raise CapabilityError(ErrorCode.CONFLICT, "only an approved item whose end date has passed can be restored")
        if valid_to is not None and valid_to < now.date():
            raise CapabilityError(ErrorCode.INVALID_INPUT, "the new end date is already in the past")
        restored = _rebuild(
            item,
            version=item.version + 1,
            valid_to=valid_to,
            verified_by=actor.member_id,
            verified_at=now,
        )
        with self.backend.transaction():
            self._mark_superseded(item_id)
            self.backend.append(restored)
        return restored

    def _mark_superseded(self, item_id: ItemId) -> None:
        latest = self.latest(item_id)
        if latest is not None and latest.status is ItemStatus.VERIFIED:
            self.backend.replace_latest(_rebuild(latest, status=ItemStatus.SUPERSEDED))
