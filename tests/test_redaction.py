"""Redaction hides AUB IDs only; links, phones, e-mails and names pass (D-174, D-270); ordinary numbers are left alone.

All numbers, addresses and IDs here are made up.
"""

from __future__ import annotations

import pytest

from clubops.redaction import redact


@pytest.mark.parametrize(
    "phone",
    [
        "+961 3 123 456",
        "+961 70 123 456",
        "\u202a+961 71 234 567\u202c",  # how WhatsApp exports wrap numbers
        "76 123456",
        "70123456",
        "81 234567",
        "03 123 456",
        "3 123 456",
        "01 234 567",
        "70 12 34 56",
        "+33 6 12 34 56 78",
        "+1 (555) 010\u20110199",
        "+961-76-123-456",
    ],
)
def test_phone_numbers_are_kept(phone: str) -> None:
    out = redact(f"Call {phone} to register")
    assert phone.strip("\u202a\u202c") in out.text  # the invisible marks go, the number stays
    assert not out.counts


def test_aub_id_is_hidden_but_the_email_and_link_stay() -> None:
    out = redact("ID 202312345, mail abc12@mail.aub.edu, form https://forms.example.test/r/XyZ123?embed=1 ok")
    assert out.text == "ID [AUB_ID], mail abc12@mail.aub.edu, form https://forms.example.test/r/XyZ123?embed=1 ok"
    assert out.kinds == ["aub_id"]


def test_a_full_link_is_kept_so_the_planner_and_chat_can_give_it() -> None:
    """F-523: links became "[LINK site]" before learning, so nobody could get the form link back."""
    link = "https://forms.example.test/r/AbC123?embed=1#top"
    out = redact(f"Register here: {link}.")
    assert out.text == f"Register here: {link}." and not out.counts


@pytest.mark.parametrize(
    "ordinary",
    [
        "Whish budget 1500-3000",
        "Event on 9/28/2026 at 17:00",
        "Fall 2025-2026 term",
        "Students $30 / $45 relay",
        "100,000 LL per lap",
        "CRN 5153",
        "10 km run, 750 m swim, 20 km bike",
        "Red Cross hotline 1760",
        "Meet at 5:30, leave at 5:35",
        "Laps 3, 5 and 7",
        "Room 410 and 407",
        "50-70 people expected",
    ],
)
def test_ordinary_numbers_are_left_alone(ordinary: str) -> None:
    out = redact(ordinary)
    assert out.text == ordinary
    assert not out.counts


def test_several_items_are_counted() -> None:
    out = redact("Ask 76 123456 or 81 234567, or write to a@b.com; IDs 202312345 and 202412345")
    assert out.counts["aub_id"] == 2
    assert out.text.startswith("Ask 76 123456 or 81 234567, or write to a@b.com")
    assert out.kinds == ["aub_id"]


def test_names_are_kept() -> None:
    out = redact("Tala at OSA approved it")
    assert out.text == "Tala at OSA approved it"


def test_office_contacts_always_pass_and_student_ids_are_hidden() -> None:
    text = "Form: https://forms.example.test/a?id=1 call 01 234 567 or sao@example.test, ID 202412345"
    kept = redact(text).text
    assert "https://forms.example.test/a?id=1" in kept and "01 234 567" in kept and "sao@example.test" in kept
    assert "[AUB_ID]" in kept and "202412345" not in kept
