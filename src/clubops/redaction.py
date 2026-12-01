"""Hide secrets before any text reaches a model (D-09, D-36, D-174).

Replaced with placeholders: links (keeping only the website name) and AUB ID numbers.
Names, e-mail addresses and phone numbers are never hidden: who to write to and call
is the know-how itself (D-174, D-267).

Plain code, no model, so it is cheap, predictable and fully tested. It is deliberately careful
not to touch ordinary numbers: money ranges ("1500-3000"), dates, times, years, prices,
distances and the club's CRN stay as they are.

Known limit: AUB usernames written alone ("abc12") and spelled-out numbers are not caught.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

Kind = Literal["phone", "aub_id", "email", "other_pii"]

# WhatsApp exports wrap phone numbers in invisible direction marks; remove them first.
_INVISIBLE = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")

_URL = re.compile(r"https?://([^/\s?#]+)[^\s]*", re.IGNORECASE)
# AUB ID numbers are 9 digits starting with the enrolment year, e.g. 2024xxxxx.
_AUB_ID = re.compile(r"(?<!\d)20\d{7}(?!\d)")


@dataclass(frozen=True)
class Redacted:
    text: str
    counts: Counter[Kind] = field(default_factory=Counter)
    found: list[tuple[str, str]] = field(default_factory=list)  # (placeholder, original), in order of appearance

    @property
    def kinds(self) -> list[Kind]:
        """Distinct kinds hidden, in a stable order (for ``KnowHowProposal.redactions``)."""
        order: list[Kind] = ["phone", "aub_id", "email", "other_pii"]
        return [k for k in order if self.counts[k]]


def redact(text: str, keep_office_contacts: bool = False) -> Redacted:
    """``keep_office_contacts``: leave links as written. Only for e-mails forwarded from verified OSA senders:
    office forms are the know-how itself (F-241). E-mail addresses and phone numbers always pass (D-174)."""
    counts: Counter[Kind] = Counter()
    found: list[tuple[str, str]] = []

    def sub(pattern: re.Pattern[str], kind: Kind, replacement: str, value: str) -> str:
        def replace(match: re.Match[str]) -> str:
            counts[kind] += 1
            placeholder = match.expand(replacement)
            found.append((placeholder, match.group(0)))
            return placeholder

        return pattern.sub(replace, value)

    out = _INVISIBLE.sub("", text)
    if not keep_office_contacts:
        out = sub(_URL, "other_pii", r"[LINK \1]", out)
    out = sub(_AUB_ID, "aub_id", "[AUB_ID]", out)
    return Redacted(text=out, counts=counts, found=found)
