"""L687 [RULE 8.15 p.69]: a US unit that details a guard and is left with one step that has no one-step side becomes
a Fire Team or an Assault Team, 'as the player desires'; the capture asks for --team."""

import pytest
from conftest import unit
from test_review_combat import _capture_board


@pytest.fixture
def quiet(monkeypatch):
    from fof import briefing, state

    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)


def _board(board):
    s = _capture_board(board)
    s["campaign"] = {}
    s["units"]["1/1"] = unit("22", steps=2, last_step="Fire Team")
    return s


def test_capture_asks_which_team_the_last_step_becomes(board, quiet):
    from fof import combat, rules

    with pytest.raises(rules.Violation, match="--team=fire\\|assault"):
        combat.cmd_capture(_board(board), ["Paralyzed Team 1", "1/1"])


@pytest.mark.parametrize("word, team, level", [("assault", "Assault Team", "Line"), ("fire", "Fire Team", "Green")])
def test_last_step_becomes_the_chosen_team(board, quiet, word, team, level):
    from fof import combat

    s = _board(board)
    combat.cmd_capture(s, ["Paralyzed Team 1", "1/1", f"--team={word}"])
    new = [e for e in s["units"].values() if e.get("origin") == "1/1"]
    assert "1/1" not in s["units"] and len(new) == 1
    assert new[0]["type"] == team and new[0]["experience"] == level and new[0]["status"] == []


def test_a_three_step_guard_unit_needs_no_choice(board, quiet):
    from fof import combat

    s = _capture_board(board)
    s["campaign"] = {}
    combat.cmd_capture(s, ["Paralyzed Team 1", "1/1"])
    assert s["units"]["1/1"]["steps"] == 2
