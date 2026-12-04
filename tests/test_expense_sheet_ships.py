"""F-699: the live site said "Site wasn't available" for the expense sheet: the template was left out of the image."""

from pathlib import Path

from clubops.api import expense_sheet as module

ROOT = Path(__file__).resolve().parents[1]


def test_the_expense_template_is_found_from_the_app_folder_and_shipped_in_the_image() -> None:
    assert not module.TEMPLATE.is_absolute()  # the image installs the package into .venv, so no path from __file__
    assert (ROOT / module.TEMPLATE).is_file()
    ignore = (ROOT / ".dockerignore").read_text().splitlines()
    assert f"!{module.TEMPLATE.as_posix()}" in ignore  # otherwise `COPY data/forms/` copies nothing
