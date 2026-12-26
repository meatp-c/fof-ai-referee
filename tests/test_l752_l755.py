"""L752 to L755, fixes collected in play: FPL against a Bunker arrow (5.3.2, 7.2.4), the number of cards in the
Infiltrate hints (5.1.4), Hit Effects letters given as two words (6.4.3), the segment snapshot in the probe of step.py.
Synthetic boards."""

import json

import pytest
from conftest import unit
from test_l702_l715 import campaign_board
from test_step import step

from fof import briefing, combat, commands, defense, rules, state


def _gun(board, direction):
    board.update(type="defensive", mlr_row=1, co_hq="CO HQ", fpl_markers={"left": 2, "right": 2})
    board["cards"]["12"]["cover"] = [{"id": "C1", "type": "Bunker", "value": 3, "direction": direction}]
    mg = unit("12", vof="H", rng="V", type="Weapons Team", steps=1, tripod=True, area="C1")
    board["units"]["1/1 HMG"] = mg
    return mg


def test_l752_fpl_only_along_the_bunker_arrow(board):
    mg = _gun(board, [1, 0])
    with pytest.raises(rules.Violation, match="5.3.2"):
        defense.fpl_set(board, "1/1 HMG", mg, "right", [])
    assert "fpl" not in mg
    mg["fpl"] = "right"
    with pytest.raises(rules.Violation, match="5.3.2"):
        defense.fpl_fire(board, "1/1 HMG", [])
    mg.pop("fpl")
    board["cards"]["12"]["cover"][0]["direction"] = [1, 1]
    defense.fpl_set(board, "1/1 HMG", mg, "right", [])
    assert mg["fpl"] == "right"


def test_l752_gun_outside_the_bunker_is_free_and_an_empty_diagonal_is_named(board):
    mg = _gun(board, [1, 0])
    mg["area"] = "open"
    prot = []
    defense.fpl_set(board, "1/1 HMG", mg, "left", prot)
    assert mg["fpl"] == "left" and not any("WATCH" in x for x in prot)
    mg["card"] = "11"
    prot = []
    defense.fpl_set(board, "1/1 HMG", mg, "left", prot)
    assert any(x.startswith("WATCH: no map card front left of 11") for x in prot)


@pytest.mark.parametrize(("level", "cards"), [("Green", "1 card,"), ("Line", "2 cards,"), ("Veteran", "3 cards,")])
def test_l753_infiltrate_hints_name_the_modified_draw(board, level, cards):
    s = campaign_board(board)
    e = s["units"]["1/1"] = unit("21", experience=level)
    assert f"{commands.infiltrate_cards(s, e, '4.2.2c')}," == cards
    assert f"{commands.infiltrate_cards(s, e, '4.2.2g')}," == cards


def test_l754_two_words_are_two_letters_and_three_letters_are_refused(board, monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: None)
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)
    s = campaign_board(board)
    s["units"]["1/1"] = unit("21", steps=3)
    with pytest.raises(rules.Violation, match="one or two letters"):
        combat.cmd_hit(s, ["1/1", "HIT", "P", "L", "C"])
    combat.cmd_hit(s, ["1/1", "HIT", "P", "L"])
    kinds = sorted(u["type"] for n, u in s["units"].items() if u["card"] == "21" and n != "1/1")
    assert "Litter Team" in kinds and "Paralyzed Team" in kinds


def test_l755_probe_takes_the_snapshot_of_the_segment_start(tmp_path):
    real, probe = tmp_path / "real", tmp_path / "probe"
    for d in (real, probe):
        (d / "history").mkdir(parents=True)
    (real / "history" / "7.json").write_text('{"n": 7}', encoding="utf-8")
    (real / "history" / "8.json").write_text('{"n": 8}', encoding="utf-8")
    (real / "game_state.json").write_text(json.dumps({"_ce_start": 7}), encoding="utf-8")
    step.copy_segment_snapshot(real, probe)
    assert [f.name for f in (probe / "history").iterdir()] == ["7.json"]
    (real / "game_state.json").write_text("{}", encoding="utf-8")
    step.copy_segment_snapshot(real, probe)  # outside the segment: nothing to copy, no error
