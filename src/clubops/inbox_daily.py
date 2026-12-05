"""The daily OSA inbox read (D-272, carries out D-138): fetch, then read each waiting e-mail once, without a click.

Once a day, from ``HOUR`` (Beirut) on, the app fetches the Gmail inbox (free) and then does the one paid model read
of every e-mail waiting for a club, through the same function a person's click uses: every fact it finds waits
in Review for a person (D-235), and dated deadlines of a mail that passed every check go to the calendar (D-138).

Cost: each read has the normal per-read cap (``CLUBOPS_BUDGET_USD_PER_PACKET``), and at most ``max_reads`` e-mails
are read per day; the rest wait for the next day or a click. A day is marked done even when something failed, so
a broken key or model never turns into a paid retry loop; every failure is logged as an ERROR and kept in the
last-run report the Inbox state shows. Logs carry counts and fixed words, never e-mail text.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable, Iterable
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from clubops.gmail_connect import GmailConnectError

LOG = logging.getLogger(__name__)
BEIRUT = ZoneInfo("Asia/Beirut")
HOUR = 7  # 07:00 Beirut: OSA mail of the day before is in, before the cabinet's day starts
CHECK_EVERY_S = 600  # the thread wakes every 10 minutes; a restart after 07:00 catches up the same day
MAX_READS = 10  # per day: with the $0.05 per-read cap, at most $0.50 a day


class DailyInbox:
    def __init__(
        self,
        state_path: Path,
        *,
        fetch: Callable[[datetime], dict[str, int]],
        waiting: Callable[[], Iterable[tuple[str, str]]],
        read: Callable[[str, str], object],
        max_reads: int = MAX_READS,
        hour: int = HOUR,
    ) -> None:
        self.state_path = state_path
        self.fetch, self.waiting, self.read = fetch, waiting, read
        self.max_reads, self.hour = max_reads, hour
        self._lock = threading.Lock()

    def last(self) -> dict[str, Any] | None:
        """The last run's report: day, counts and problems in plain words. ``None`` before the first run."""
        try:
            report: dict[str, Any] = json.loads(self.state_path.read_text(encoding="utf-8"))
            return report
        except FileNotFoundError:
            return None
        except (OSError, ValueError):
            LOG.error("daily inbox: the last-run file %s cannot be read; it will be rewritten", self.state_path)
            return None

    def due(self, now: datetime) -> bool:
        local = now.astimezone(BEIRUT)
        last = self.last()
        return local.hour >= self.hour and (last is None or date.fromisoformat(last["day"]) < local.date())

    def tick(self, now: datetime) -> dict[str, Any] | None:
        """Run once if today's read is due; otherwise do nothing. Safe to call as often as you like."""
        with self._lock:
            return self._run(now) if self.due(now) else None

    def _run(self, now: datetime) -> dict[str, Any]:
        report: dict[str, Any] = {"day": now.astimezone(BEIRUT).date().isoformat(), "at": now.isoformat()}
        problems: list[str] = []
        try:
            report["fetched"] = self.fetch(now)["queued"]
        except Exception as err:
            problems.append(f"Fetching the inbox failed: {_plain(err)}")
            LOG.error("daily inbox: fetch failed: %s", _plain(err))
        read = failed = left = 0
        try:
            waiting = list(self.waiting())
        except Exception as err:
            waiting = []
            problems.append(f"The waiting list could not be opened: {_plain(err)}")
            LOG.error("daily inbox: waiting list failed: %s", _plain(err))
        for club_id, message_id in waiting:
            if read + failed >= self.max_reads:
                left += 1
                continue
            try:
                self.read(club_id, message_id)
                read += 1
            except Exception as err:
                failed += 1
                LOG.error("daily inbox: reading e-mail %s for %s failed: %s", message_id, club_id, _plain(err))
        if failed:
            problems.append(f"{failed} e-mail(s) could not be read; they still wait for a click or tomorrow.")
        if left:
            problems.append(f"{left} e-mail(s) left for tomorrow: the daily limit is {self.max_reads} reads.")
            LOG.error("daily inbox: %d e-mail(s) over the daily limit of %d", left, self.max_reads)
        report |= {"read": read, "failed": failed, "left": left, "problems": problems}
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps(report), encoding="utf-8")
        except OSError as err:
            LOG.error("daily inbox: could not save the last-run report: %s", err)
        LOG.info("daily inbox: fetched %s, read %d, failed %d, left %d", report.get("fetched"), read, failed, left)
        return report

    def loop(self, clock: Callable[[], datetime], stop: threading.Event) -> None:
        """The background thread: check every ``CHECK_EVERY_S`` until ``stop`` is set. Never dies on an error."""
        LOG.info("daily inbox: on, reads at %02d:00 Beirut, at most %d e-mails a day", self.hour, self.max_reads)
        while not stop.is_set():
            try:
                self.tick(clock())
            except Exception:
                LOG.exception("daily inbox: unexpected error; trying again in %d s", CHECK_EVERY_S)
            stop.wait(CHECK_EVERY_S)


def _plain(err: BaseException) -> str:
    """The short reason an error carries (our own fixed words), else its type. Never a traceback or mail text."""
    if isinstance(err, GmailConnectError):
        return str(err)[:200]
    detail = getattr(err, "detail", None) or getattr(err, "message", None)
    return str(detail)[:200] if isinstance(detail, str) else type(err).__name__
