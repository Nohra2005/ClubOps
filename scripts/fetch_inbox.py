"""Fetch forwarded OSA e-mails from the ClubOps Gmail inbox into each club's waiting queue.

Free: no model call. Reading an e-mail is a separate, paid step: a cabinet member's click (T-47)
or the app's daily read (D-272). Prints counts only, never e-mail content.

    uv run python scripts/fetch_inbox.py --data-dir data/private/app

Use the app's data directory, session secret and Google settings. An in-app connection
takes precedence over the legacy host refresh token, including when it needs reconnection.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from clubops.config import _read_dotenv
from clubops.gmail_access import cabinet_senders
from clubops.gmail_connect import GmailConnectError, GmailService, gmail_settings_from_env
from clubops.inbox.capture import PendingInbox
from clubops.inbox_intake import InboxNotes


def main() -> int:
    values = {**_read_dotenv(Path(".env")), **os.environ}
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, default=Path(values.get("CLUBOPS_DATA_DIR") or "data/app"))
    args = parser.parse_args()

    settings = gmail_settings_from_env(values)
    service = GmailService(args.data_dir, settings, session_secret=values.get("CLUBOPS_SESSION_SECRET", ""))
    try:
        counts = service.fetch(datetime.now(UTC))
    except GmailConnectError as error:
        print(f"Gmail: {error}", file=sys.stderr)
        return 2

    senders = cabinet_senders(args.data_dir, settings.extra_senders)
    queue = PendingInbox(args.data_dir / "inbox.db")
    notes = InboxNotes(args.data_dir / "inbox-notes.db")
    print(
        f"Gmail: {counts['queued']} new e-mails queued, {counts['skipped']} skipped with a reason, "
        f"{counts['not_for_a_club']} not forwarded by a known cabinet address to a club. "
        f"{counts['refreshed']} waiting e-mails got their recipient count."
    )
    for club_id in sorted(senders):
        waiting, skipped = len(queue.pending(club_id)), notes.skipped(club_id)
        if waiting or skipped:
            print(f"  {club_id}: {waiting} waiting to be read, {len(skipped)} skipped")
            for row in skipped:
                print(f"    skipped: {row['why']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
