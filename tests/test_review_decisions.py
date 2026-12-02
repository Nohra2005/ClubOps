"""Every button on a merge or update card works through the real API (F-245, F-589).

The Review screen sends keep_a, keep_b, merge, both and keep_both, and sends the Edit dialog's text with a plain
approve. The server used to accept only approve, reject and edit, so all of those answered 422 or lost the text.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.test_learning import BLK, HEADERS, LESSON, Provider, app_client  # noqa: F401 (fixture)

NEWER = {**LESSON, "statement": "Tell Cafe B two days before a run.", "quote": "two days before"}


def _known(c: TestClient, provider: Provider) -> str:
    provider.answers.append({"facts": [LESSON]})
    review_id = c.post("/api/chat/teach", json={"text": BLK}, headers=HEADERS).json()["review_id"]
    assert c.post(f"/api/review/{review_id}", json={"decision": "approve"}, headers=HEADERS).status_code == 200
    [known] = c.get("/api/knowledge?tab=tips").json()
    return str(known["item_id"])


def _card(c: TestClient, provider: Provider, target: str, op: str) -> dict[str, object]:
    provider.answers.append({"facts": [NEWER]})
    provider.answers.append({"matches": [{"fact": 0, "op": op, "target": target, "why": "x"}]})
    c.post("/api/chat/teach", json={"text": "Now it is enough to tell Cafe B two days before a run."}, headers=HEADERS)
    [card] = c.get("/api/review").json()
    return dict(card)


def _statements(c: TestClient) -> list[str]:
    return sorted(k["statement"] for k in c.get("/api/knowledge?tab=tips").json())


@pytest.mark.parametrize("op", ["contradiction", "update"])
def test_an_update_card_is_marked_and_merge_makes_the_new_version_win(app_client, op: str) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    """F-589: a real contradiction is an update in the one Review list, marked updated with the old fact beside it."""
    c, provider = app_client
    card = _card(c, provider, _known(c, provider), op)
    assert (card["type"], card["op"], card["updated"]) == ("merge", "update", True)
    assert card["alternative"]["statement"] == LESSON["statement"]  # type: ignore[index]
    assert c.post(f"/api/review/{card['id']}", json={"decision": "merge"}, headers=HEADERS).status_code == 200
    assert _statements(c) == [NEWER["statement"]]


def test_review_has_no_disagreement_list(app_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    """F-589: one list; a "disagreements" filter from an older client no longer hides the update cards."""
    c, provider = app_client
    card = _card(c, provider, _known(c, provider), "contradiction")
    assert [x["id"] for x in c.get("/api/review?filter=disagreements").json()] == [card["id"]]
    assert all(x["type"] != "disagreement" for x in c.get("/api/review").json())


def test_a_plain_new_fact_is_not_marked_updated(app_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    c, provider = app_client
    provider.answers.append({"facts": [LESSON]})
    c.post("/api/chat/teach", json={"text": BLK}, headers=HEADERS)
    [card] = c.get("/api/review").json()
    assert card["updated"] is False and card["type"] == "fact"


def test_keep_b_leaves_the_known_fact_and_drops_the_proposal(app_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    c, provider = app_client
    card = _card(c, provider, _known(c, provider), "update")
    assert c.post(f"/api/review/{card['id']}", json={"decision": "keep_b"}, headers=HEADERS).status_code == 200
    assert _statements(c) == [LESSON["statement"]] and c.get("/api/review").json() == []


def test_both_are_true_needs_the_context_and_keeps_both(app_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    c, provider = app_client
    card = _card(c, provider, _known(c, provider), "update")
    assert c.post(f"/api/review/{card['id']}", json={"decision": "both"}, headers=HEADERS).status_code == 422
    done = c.post(f"/api/review/{card['id']}", json={"decision": "both", "reason": "Cafe B in summer"}, headers=HEADERS)
    assert done.status_code == 200 and done.json()["status"] == "approved"
    statements = _statements(c)
    assert LESSON["statement"] in statements
    assert any(s.startswith(NEWER["statement"]) and s.endswith("Context: Cafe B in summer") for s in statements)
    assert c.get("/api/review").json() == []


def test_keep_both_on_an_update_card_adds_it_as_a_new_fact(app_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    c, provider = app_client
    card = _card(c, provider, _known(c, provider), "update")
    assert c.post(f"/api/review/{card['id']}", json={"decision": "keep_both"}, headers=HEADERS).status_code == 200
    assert _statements(c) == sorted([LESSON["statement"], NEWER["statement"]])


def test_the_edit_dialog_text_is_not_dropped_when_sent_with_approve(app_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    c, provider = app_client
    provider.answers.append({"facts": [LESSON]})
    review_id = c.post("/api/chat/teach", json={"text": BLK}, headers=HEADERS).json()["review_id"]
    body = {"decision": "approve", "edited_text": "Tell Cafe B ten days before, at https://example.test/cafe."}
    assert c.post(f"/api/review/{review_id}", json=body, headers=HEADERS).status_code == 200
    assert _statements(c) == [body["edited_text"]]


def test_a_cabinet_member_edits_a_fact_at_once_and_the_old_version_stays_in_history(app_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    """D-138: Edit applies directly, with no second person; Undo brings the previous version back."""
    c, provider = app_client
    known = _known(c, provider)
    text = "Tell Cafe B ten days before a run: https://example.test/cafe"
    assert c.post(f"/api/knowledge/{known}/edit", json={"text": text}, headers=HEADERS).status_code == 200
    assert _statements(c) == [text] and c.get("/api/review").json() == []
    assert len(c.get(f"/api/knowledge/{known}").json()["history"]) == 2
    assert c.post(f"/api/knowledge/{known}/undo", headers=HEADERS).status_code == 200
    assert _statements(c) == [LESSON["statement"]]


def test_a_cabinet_member_retires_a_fact_at_once_and_undo_brings_it_back(app_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    c, provider = app_client
    known = _known(c, provider)
    assert c.post(f"/api/knowledge/{known}/retire", headers=HEADERS).status_code == 200
    assert c.get(f"/api/knowledge/{known}").json()["status"] == "retired"  # kept as history, no longer used
    assert c.post(f"/api/knowledge/{known}/undo", headers=HEADERS).status_code == 200
    assert c.get(f"/api/knowledge/{known}").json()["status"] != "retired"


def test_undo_with_no_earlier_version_is_refused_and_a_missing_fact_answers_404(app_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    c, provider = app_client
    known = _known(c, provider)
    assert c.post(f"/api/knowledge/{known}/undo", headers=HEADERS).status_code == 409
    assert (
        c.post("/api/knowledge/kh-nope-nope/edit", json={"text": "Whatever it says."}, headers=HEADERS).status_code
        == 404
    )
