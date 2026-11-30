"""Onboarding asks for names and e-mails, never forbids them (F-358, D-174)."""

from __future__ import annotations

from clubops.api.setup import QUESTIONS


def test_setup_questions_do_not_forbid_names_and_emails() -> None:
    text = " ".join(QUESTIONS).lower()
    assert "omit personal contact" not in text and "credentials or contact details" not in text
    assert any("adviser" in q.lower() and "e-mail" in q.lower() for q in QUESTIONS)
