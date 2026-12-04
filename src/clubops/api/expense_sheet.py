"""The AUB Clubs and Societies Expense Form, filled by code (F-391).

The original .xlsx is the template, so AUB's layout, formulas and the retailer-rank drop-down stay as they are. Code
writes only the three header cells the event records (club, title, date) and clears the sample row. Items, prices and
retailers are not recorded anywhere, so those rows stay blank for the cabinet to fill; nothing is guessed.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import openpyxl

from clubops.api.views import _day, _local
from clubops.contracts.event import EventSpec

# Relative to the working directory like the proposal template: the image runs from /app (F-699).
TEMPLATE = Path("data/forms/expense-form-2026-2027.xlsx")
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
SAMPLE_CELLS = ("A9", "B9", "C9", "D9", "H9")  # the template's example item (A4 stickers); the formulas stay


def expense_sheet(spec: EventSpec, club_name: str) -> bytes:
    book = openpyxl.load_workbook(TEMPLATE)
    sheet = book[book.sheetnames[0]]
    start = _local(spec.start)
    sheet["C2"] = club_name
    sheet["F2"] = spec.title or ""
    sheet["I2"] = _day(start) if start else ""
    for cell in SAMPLE_CELLS:
        sheet[cell] = None
    out = BytesIO()
    book.save(out)
    return out.getvalue()
