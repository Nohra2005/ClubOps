"""Grant cabinet members read access to a club's shared Google calendar."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from urllib.parse import quote

import httpx


class SharingError(Exception):
    """Google could not apply a calendar access change; retry after reconnecting."""


class GoogleCalendarSharing:
    """Only manage individual reader rules; never change public or owner access."""

    def __init__(self, access_token: str, *, transport: httpx.BaseTransport | None = None) -> None:
        self.access_token = access_token
        self.transport = transport

    def _url(self, calendar_id: str, email: str | None = None) -> str:
        base = f"https://www.googleapis.com/calendar/v3/calendars/{quote(calendar_id, safe='')}/acl"
        return base if email is None else f"{base}/{quote('user:' + email.lower(), safe='')}"

    def grant_reader(self, calendar_id: str, email: str) -> None:
        """Give a cabinet member read access; a repeated call is safe."""
        address = email.strip().lower()
        if not calendar_id or not address or "@" not in address:
            raise ValueError("calendar ID and member email are required")
        headers = {"Authorization": f"Bearer {self.access_token}"}
        body = {"role": "reader", "scope": {"type": "user", "value": address}}
        try:
            with httpx.Client(transport=self.transport, timeout=15) as client:
                existing = client.get(self._url(calendar_id, address), headers=headers)
                if existing.status_code == 404:
                    response = client.post(self._url(calendar_id), headers=headers, json=body)
                    if response.status_code == 409:
                        response = client.get(self._url(calendar_id, address), headers=headers)
                else:
                    response = existing
                response.raise_for_status()
                if response.json().get("role") != "reader":
                    raise SharingError("existing calendar access is not reader; review it manually")
        except (OSError, httpx.HTTPError, ValueError) as exc:
            raise SharingError("calendar sharing failed; retry after checking authorization") from exc

    def _rules(self, calendar_id: str) -> Iterator[dict[str, Any]]:
        headers = {"Authorization": f"Bearer {self.access_token}"}
        params: dict[str, str] = {"maxResults": "250"}
        try:
            with httpx.Client(transport=self.transport, timeout=15) as client:
                for _ in range(20):  # a club calendar has a few dozen rules at most
                    response = client.get(self._url(calendar_id), headers=headers, params=params)
                    response.raise_for_status()
                    page = response.json()
                    yield from page.get("items", [])
                    if not page.get("nextPageToken"):
                        return
                    params["pageToken"] = str(page["nextPageToken"])
        except (OSError, httpx.HTTPError, ValueError, AttributeError) as exc:
            raise SharingError("could not read who sees the calendar") from exc
        raise SharingError("could not verify every calendar access rule")

    def readers(self, calendar_id: str) -> set[str]:
        """Everyone who already sees the calendar's events: its owner, writers and readers (F-527)."""
        return {
            str(rule["scope"].get("value", "")).strip().lower()
            for rule in self._rules(calendar_id)
            if rule.get("role") in {"owner", "writer", "reader"} and rule.get("scope", {}).get("type") == "user"
        }

    def verify_private(self, calendar_id: str) -> None:
        """A task organizer calendar must have exactly one owner and no other access grants."""
        grants = [rule for rule in self._rules(calendar_id) if rule.get("role") != "none"]
        if len(grants) != 1 or grants[0].get("role") != "owner" or grants[0].get("scope", {}).get("type") != "user":
            raise SharingError("the Google task calendar needs one owner and no shared access")

    def revoke_reader(self, calendar_id: str, email: str) -> None:
        """Remove only a member's individual reader rule, if present."""
        address = email.strip().lower()
        if not calendar_id or not address or "@" not in address:
            raise ValueError("calendar ID and member email are required")
        headers = {"Authorization": f"Bearer {self.access_token}"}
        try:
            with httpx.Client(transport=self.transport, timeout=15) as client:
                existing = client.get(self._url(calendar_id, address), headers=headers)
                if existing.status_code == 404:
                    return
                existing.raise_for_status()
                if existing.json().get("role") != "reader":
                    raise SharingError("existing calendar access is not reader; review it manually")
                response = client.delete(self._url(calendar_id, address), headers=headers)
                if response.status_code not in (204, 404):
                    response.raise_for_status()
        except (OSError, httpx.HTTPError, ValueError) as exc:
            raise SharingError("calendar sharing failed; retry after checking authorization") from exc
