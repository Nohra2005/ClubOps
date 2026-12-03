"""The live-round script never cuts a reply (F-634): the 3 Dec batch cut T03's at 1000 characters and lost
"Posters: none" and "Filming: none", then blamed the app for leaving them open."""

import pytest
from scripts import live_round
from scripts.live_round_events import EVENTS


def test_every_scripted_reply_fits_the_answer_limit_whole() -> None:
    for event in EVENTS:
        assert len(live_round.full_answer(event)) <= live_round.ANSWER_LIMIT


def test_t03_reply_still_says_none_to_posters_and_filming() -> None:
    reply = live_round.full_answer(next(e for e in EVENTS if e["id"] == "T03"))
    assert "Posters or flyers: none" in reply
    assert "Filming or photos: none" in reply


def test_an_over_long_reply_stops_the_script_instead_of_being_cut(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(live_round, "ANSWER_LIMIT", 50)
    with pytest.raises(SystemExit, match="T03: the reply is"):
        live_round.full_answer(next(e for e in EVENTS if e["id"] == "T03"))
