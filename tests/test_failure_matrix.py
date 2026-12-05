"""Keeps docs/failure-matrix.md honest: a row that claims coverage must point to a real test.

Every table row in the file is read. A row counts as claiming coverage unless its status starts
with one of NO_CLAIM, so a new wording of "covered" cannot slip past the check. Such a row needs
at least one of:

- a Python test, written ``tests/test_x.py::test_name`` (then ``::test_other`` or ``test_other``
  for more tests in the same file). The file alone is not enough;
- a web test file (``web/.../x.spec.ts`` or ``x.test.ts``), where a title in double quotes after
  it must appear in that file;
- a check script ``web/scripts/check-*.mjs`` that a workflow runs.

Every reference in any row, whatever its status, must also resolve.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import pytest

MATRIX = Path("docs/failure-matrix.md")
EVIDENCE_COLUMNS = ("Test", "Regression evidence", "Evidence")
NO_CLAIM = (
    "planned",
    "not covered",
    "open",
    "known limit",
    "accepted limitation",
    "superseded (accepted risk",
)
REFERENCE = re.compile(
    r"(?P<path>(?<![\w/.-])(?:tests|web|scripts|docs)/[\w./-]*\w\.(?:py|tsx|ts|mjs|json|md))"
    r"(?:::(?P<name>\w+(?:::\w+)*))?"
    r"""(?:`?\s+"(?P<title>[^"]+)")?"""
    r"|(?<![\w/.-])(?:::)?(?P<bare>test_\w+)(?![\w./-])"
)
WEB_TEST = re.compile(r"^web/.+\.(spec|test)\.(ts|tsx|mjs)$")
CHECK_SCRIPT = re.compile(r"^web/scripts/check-[\w-]+\.mjs$")


@dataclass(frozen=True)
class Row:
    line: int
    cells: Mapping[str, str]

    @property
    def label(self) -> str:
        return self.cells.get("ID") or f"line {self.line}"

    @property
    def status(self) -> str:
        return self.cells["Status"]

    @property
    def evidence(self) -> str:
        return next(self.cells[c] for c in EVIDENCE_COLUMNS if c in self.cells)

    @property
    def claims_coverage(self) -> bool:
        return not self.status.lower().startswith(NO_CLAIM)


def split(line: str) -> list[str]:
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def parse(text: str) -> tuple[list[Row], list[str]]:
    """Every data row of every table, and a message for each line that could not be read."""
    rows: list[Row] = []
    broken: list[str] = []
    header: list[str] | None = None
    lines = text.splitlines()
    for number, line in enumerate(lines, 1):
        if not line.lstrip().startswith("|"):
            header = None
            continue
        cells = split(line)
        if header is None:
            separator = number < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[number])
            if separator and "Status" in cells and any(c in cells for c in EVIDENCE_COLUMNS):
                header = cells
            else:
                broken.append(f"line {number}: not inside a table with evidence and Status columns")
        elif set("".join(cells)) <= set("-: "):
            continue
        elif len(cells) != len(header):
            broken.append(f"line {number}: {len(cells)} columns, the table has {len(header)}")
        else:
            rows.append(Row(number, dict(zip(header, cells, strict=True))))
    return rows, broken


@cache
def python_tests(path: str) -> frozenset[str]:
    """Test functions in a file, as ``test_name`` and as ``Class::test_name``."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            names |= {
                f"{node.name}::{f.name}"
                for f in node.body
                if isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef) and f.name.startswith("test_")
            }
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith("test_"):
            names.add(node.name)
    return frozenset(names)


@cache
def workflows() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(Path(".github/workflows").glob("*.yml")))


def resolve(evidence: str) -> tuple[int, list[str]]:
    """How many references prove something, and which references do not resolve."""
    proofs = 0
    dangling: list[str] = []
    current: str | None = None  # the Python file that a following ``::name`` belongs to
    for match in REFERENCE.finditer(evidence):
        path, name, title, bare = match.group("path", "name", "title", "bare")
        if bare:
            if current and bare in python_tests(current):
                proofs += 1
            else:
                dangling.append(f"{current or '(no file)'}::{bare}")
            continue
        current = None
        if not Path(path).is_file():
            dangling.append(path)
        elif path.startswith("tests/") and path.endswith(".py"):
            current = path
            if name and name in python_tests(path):
                proofs += 1
            elif name:
                dangling.append(f"{path}::{name}")
        elif WEB_TEST.match(path):
            source = Path(path).read_text(encoding="utf-8").replace("\\'", "'")
            if not re.search(r"\b(test|it)(\.\w+)?\(", source) or (title and title not in source):
                dangling.append(f'{path} "{title}"' if title else path)
            else:
                proofs += 1
        elif CHECK_SCRIPT.match(path) and Path(path).name in workflows():
            proofs += 1
    return proofs, dangling


def matrix() -> tuple[list[Row], list[str]]:
    return parse(MATRIX.read_text(encoding="utf-8"))


def test_every_table_row_is_read() -> None:
    """A blank line left by a merge, or a missing column, must fail rather than skip the row."""
    rows, broken = matrix()
    assert not broken, f"failure-matrix lines that cannot be read: {broken}"
    numbered = re.findall(r"^\s*\|\s*(F-\d+)\s*\|", MATRIX.read_text(encoding="utf-8"), re.MULTILINE)
    assert [r.cells["ID"] for r in rows if "ID" in r.cells] == numbered


def test_matrix_has_rows_with_unique_ids() -> None:
    ids = [r.cells["ID"] for r in matrix()[0] if "ID" in r.cells]
    assert len(ids) >= 600
    assert len(ids) == len(set(ids))


def test_every_reference_resolves() -> None:
    dangling = []
    for row in matrix()[0]:
        elsewhere = [v for column, v in row.cells.items() if v != row.evidence and "::test_" in v]
        for cell in (row.evidence, *elsewhere):  # a test named under "Detected by" must exist too
            dangling += [f"{row.label}: {ref}" for ref in resolve(cell)[1]]
    assert not dangling, f"failure-matrix references to tests that do not exist: {dangling}"


def test_rows_that_claim_coverage_name_a_real_test() -> None:
    unproven = [
        f"{row.label} [{row.status[:40]}]"
        for row in matrix()[0]
        if row.claims_coverage and not resolve(row.evidence)[0]
    ]
    assert not unproven, f"failure-matrix rows that claim coverage without a real test: {unproven}"


def table(evidence: str, status: str = "covered") -> str:
    return f"| ID | Test | Status |\n|---|---|---|\n| F-1 | {evidence} | {status} |"


REAL = "tests/test_failure_matrix.py::test_every_reference_resolves"


@pytest.mark.parametrize(
    "evidence",
    [
        "`tests/test_failure_matrix.py::test_no_such_test`",
        "`tests/test_no_such_file.py::test_every_reference_resolves`",
        f"`{REAL}`, `::test_no_such_test`",
        f"`{REAL}`, test_no_such_test",
        "tests/test_no_such_file.py",
        "`web/e2e/no-such.spec.ts`",
        '`web/e2e/chat.spec.ts` "no test has this title"',
    ],
)
def test_a_dangling_reference_is_reported(evidence: str) -> None:
    rows, broken = parse(table(evidence))
    assert not broken
    assert resolve(rows[0].evidence)[1]


@pytest.mark.parametrize("evidence", ["—", "`tests/test_failure_matrix.py`", "checked by hand"])
def test_a_claim_without_a_named_test_is_not_proof(evidence: str) -> None:
    row = parse(table(evidence, "fixed; checked live"))[0][0]
    assert row.claims_coverage
    assert resolve(row.evidence)[0] == 0


def test_a_row_with_a_missing_column_is_reported_not_skipped() -> None:
    rows, broken = parse("| ID | Test | Status |\n|---|---|---|\n| F-1 | covered |")
    assert not rows
    assert broken == ["line 3: 2 columns, the table has 3"]
