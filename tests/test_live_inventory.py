"""Synthetic read-only inventory and dashboard regressions for C-72."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from clubops.reports import live_inventory
from clubops.reports.live_inventory import inventory_metrics

NOW = datetime(2026, 12, 4, 10, tzinfo=UTC)


def stores(root: Path) -> Path:
    with closing(sqlite3.connect(root / "general.db")) as db, db:
        db.execute("CREATE TABLE members (club_id TEXT, email TEXT)")
        db.executemany("INSERT INTO members VALUES (?, ?)", [("synthetic", "private@example.test")] * 2)
    (root / "clubs").mkdir()
    path = root / "clubs" / "synthetic.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE events (id TEXT, club_id TEXT, on_date TEXT, body TEXT)")
        db.execute("CREATE TABLE api_events (event_id TEXT, run_id TEXT)")
        db.execute("CREATE TABLE agent_runs (run_id TEXT, body TEXT)")
        for index, (status, day) in enumerate(
            [
                ("draft", "2026-12-04"),
                ("planned", "2026-12-11"),
                ("approved", "2026-12-12"),
                ("approved", "2026-12-03"),
                ("closed", "2026-12-02"),
                ("cancelled", "2026-12-05"),
            ]
        ):
            db.execute(
                "INSERT INTO events VALUES (?, ?, ?, ?)",
                (str(index), "synthetic", day, json.dumps({"status": status, "title": "Private event"})),
            )
        # A misfiled event from another club must not enter this club's inventory.
        db.execute("INSERT INTO events VALUES (?, ?, ?, ?)", ("other", "other", "2026-12-04", '{"status":"draft"}'))
        db.executemany("INSERT INTO api_events VALUES (?, ?)", [("0", "latest"), ("1", "completed")])
        db.executemany(
            "INSERT INTO agent_runs VALUES (?, ?)",
            [
                ("old", '{"run":{"status":"done"}}'),
                ("latest", '{"run":{"status":"failed"}}'),
                ("completed", '{"run":{"status":"done"}}'),
            ],
        )
    return path


def test_counts_are_unique_private_and_read_only(tmp_path: Path) -> None:
    path = stores(tmp_path)
    before = path.read_bytes()
    payload = inventory_metrics(tmp_path, NOW)
    assert "clubops_inventory_read_ok 1" in payload
    assert "clubops_registered_clubs 1" in payload
    assert "clubops_registered_members 2" in payload
    assert "clubops_clubs_with_open_events 1" in payload
    assert "clubops_events_total 6" in payload
    assert "clubops_events_next_7_days 2" in payload
    assert 'clubops_event_planning{outcome="failed"} 1' in payload
    assert 'clubops_event_planning{outcome="done"} 1' in payload
    assert 'clubops_event_planning{outcome="unrecorded"} 4' in payload
    for status in ("draft", "planned", "approved", "done", "closed", "cancelled"):
        assert f'clubops_events{{status="{status}"}} 1' in payload
    assert all(private not in payload for private in ("synthetic", "Private", "example", "other"))
    assert path.read_bytes() == before


@pytest.mark.parametrize("fault", ["missing", "corrupt", "schema", "status", "malformed", "unsafe_club", "limit"])
def test_partial_inventory_is_unavailable_never_zero(tmp_path: Path, fault: str) -> None:
    path = stores(tmp_path)
    if fault == "missing":
        path.unlink()
    elif fault == "corrupt":
        path.write_bytes(b"not a database")
    elif fault in {"schema", "status", "malformed"}:
        with closing(sqlite3.connect(path)) as db, db:
            if fault == "schema":
                db.execute("DROP TABLE events")
            else:
                db.execute("UPDATE events SET body = ?", ('{"status":"private-status"}' if fault == "status" else "{",))
    else:
        with closing(sqlite3.connect(tmp_path / "general.db")) as db, db:
            if fault == "unsafe_club":
                db.execute("UPDATE members SET club_id = '../private'")
            else:
                db.executemany("INSERT INTO members VALUES (?, '')", [(f"club-{n}",) for n in range(101)])
    assert inventory_metrics(tmp_path, NOW) == "clubops_inventory_read_ok 0\n"


def test_missing_registry_is_not_created(tmp_path: Path) -> None:
    assert inventory_metrics(tmp_path, NOW) == "clubops_inventory_read_ok 0\n"
    assert not (tmp_path / "general.db").exists()


def test_query_budget_suppresses_inventory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = stores(tmp_path)
    with closing(sqlite3.connect(path)) as db, db:
        db.executemany(
            "INSERT INTO events VALUES (?, 'synthetic', '2026-12-04', ?)",
            [(str(n), '{"status":"draft"}') for n in range(1000)],
        )
    monkeypatch.setattr(live_inventory, "MAX_QUERY_TICKS", 0)
    assert inventory_metrics(tmp_path, NOW) == "clubops_inventory_read_ok 0\n"


@pytest.mark.parametrize("target", ["root", "clubs", "registry", "club"])
def test_symlink_stores_are_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: str) -> None:
    club = stores(tmp_path)
    rejected = {"root": tmp_path, "clubs": tmp_path / "clubs", "registry": tmp_path / "general.db", "club": club}[
        target
    ]
    original = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda path: path == rejected or original(path))
    assert inventory_metrics(tmp_path, NOW) == "clubops_inventory_read_ok 0\n"


def test_empty_registry_is_measured_zero(tmp_path: Path) -> None:
    with closing(sqlite3.connect(tmp_path / "general.db")) as db, db:
        db.execute("CREATE TABLE members (club_id TEXT)")
    assert "clubops_registered_clubs 0" in inventory_metrics(tmp_path, NOW)


def test_dashboard_groups_queries_and_layout() -> None:
    dashboard = json.loads(Path("web/observability/live/grafana/dashboards/clubops.json").read_text(encoding="utf-8"))
    panels = dashboard["panels"]
    assert len({p["id"] for p in panels}) == len(panels)
    assert len([p for p in panels if p["type"] == "row"]) == 6
    expressions = " ".join(target["expr"] for p in panels for target in p.get("targets", []))
    for metric in (
        "registered_clubs",
        "events_total",
        "events_next_7_days",
        "month_failed_runs",
        "month_model_failures",
    ):
        assert f"clubops_{metric}" in expressions
    assert 'status="failed"' not in expressions  # failed planning is not an event lifecycle state
    for i, panel in enumerate(panels):
        box = panel["gridPos"]
        assert 0 <= box["x"] < box["x"] + box["w"] <= 24
        for other in panels[i + 1 :]:
            b = other["gridPos"]
            assert not (
                box["x"] < b["x"] + b["w"]
                and b["x"] < box["x"] + box["w"]
                and box["y"] < b["y"] + b["h"]
                and b["y"] < box["y"] + box["h"]
            )
