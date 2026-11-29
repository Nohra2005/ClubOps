"""One-time labelling of the rules a club already has: event, club or both (F-342).

  # 1. count only, no model call, no cost
  python scripts/label_rules.py --club <club-id> --data-dir /var/data/clubops

  # 2. after Tatiana has said yes to the cost: ask the model and write the labels as new versions
  python scripts/label_rules.py --club <club-id> --data-dir /var/data/clubops --go

Back up the data folder first. Only rules without a label are touched, so rerunning is harmless. Every label is a
new version (the old one stays in history, so Undo works). "both" is the model's answer when it is unsure: the
president checks those in Knowledge. The script prints the real cost when it ends."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clubops.config import load_settings
from clubops.contracts.common import Actor, Role
from clubops.contracts.knowhow import ItemStatus, Kind, RuleDetails
from clubops.knowhow.backends import open_club_store_backend
from clubops.knowhow.store import KnowHowStore
from clubops.learning.scope_labeller import BATCH, ScopeLabeller
from clubops.model.client import ModelClient


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--club", required=True)
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--go", action="store_true", help="really call the model and write the labels")
    args = ap.parse_args(argv)

    store = KnowHowStore(open_club_store_backend(args.data_dir, args.club))
    try:
        rules = [
            r
            for r in store.visible(args.club)
            if r.kind is Kind.RULE
            and r.status is ItemStatus.VERIFIED
            and isinstance(r.details, RuleDetails)
            and r.details.applies_to is None
        ]
        calls = -(-len(rules) // BATCH)
        print(f"{len(rules)} verified rules without a label, {calls} model calls of up to {BATCH} rules.")
        if not args.go:
            print("Nothing was sent. Add --go to label them.")
            return 0
        settings = load_settings()
        budget = settings.new_budget()
        labels = ScopeLabeller(ModelClient(settings)).label(rules, budget)
        now = datetime.now(UTC)
        robot = Actor(member_id="m-label-rules", club_id=args.club, roles=frozenset({Role.PRESIDENT}), verified=True)
        counts = {"event": 0, "club": 0, "both": 0}
        for rule in rules:
            scope = labels.get(rule.item_id)
            if scope is None:
                continue
            store.revise(rule.item_id, robot, now, applies_to=scope)
            counts[scope] += 1
        print(f"Labelled {sum(counts.values())} of {len(rules)}: {counts}. Cost: ${budget.spent_usd:.4f}.")
        print(f"{len(rules) - sum(counts.values())} left without a label (the model skipped them or a call failed).")
        return 0
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
