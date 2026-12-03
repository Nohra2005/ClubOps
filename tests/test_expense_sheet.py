"""The expense form is AUB's own sheet with only recorded facts filled in (F-391)."""

from __future__ import annotations

from datetime import UTC, datetime
from io import BytesIO

import openpyxl

from clubops.api.expense_sheet import expense_sheet
from clubops.contracts.event import EventSpec


def test_header_is_filled_and_the_sample_row_cleared() -> None:
    spec = EventSpec(
        event_id="ev-test",
        club_id="running-club",
        revision=1,
        title="Charity Run",
        start=datetime(2026, 12, 8, 9, 0, tzinfo=UTC),
    )
    sheet = openpyxl.load_workbook(BytesIO(expense_sheet(spec, "Running Club"))).active
    assert sheet is not None
    assert (sheet["C2"].value, sheet["F2"].value) == ("Running Club", "Charity Run")
    assert "8 December 2026" in sheet["I2"].value
    assert all(sheet[c].value is None for c in ("A9", "B9", "C9", "D9", "H9"))
    assert sheet["E9"].value == "=D9*B9" and sheet["J8"].value == "=SUM(G8:G57)"  # AUB's formulas are kept
    assert sheet.data_validations.dataValidation  # the rank drop-down is kept


def test_an_event_without_a_date_leaves_it_blank() -> None:
    spec = EventSpec(event_id="ev-test", club_id="running-club", revision=1)
    sheet = openpyxl.load_workbook(BytesIO(expense_sheet(spec, "Running Club"))).active
    assert sheet is not None and sheet["I2"].value in (None, "")
