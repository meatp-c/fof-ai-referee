"""L747, notes collected in Heartbreak Ridge Mission 5 (synthetic boards).
(a) Table convention U46: the Point Blank markers (upper right, lower left) stay beneath a whole-card VOF that is at
    least as good, where 6.2.1b needs no marker; their changes get a line and a row in the marker table (V58).
(b) A unit that enters a card under a Pending Fire Mission gets a WATCH line (7.16.3: active in 3.7.1 of this turn).
(c) [RULE 8.6.2 p.66] Enemy Concentrate Fire without the ammo for the turn (7.18.4) is drawn again when the row lists
    another result; without one the unit does nothing.
(d) [RULE 12.4 p.81] Veteran Replacement steps: reconstitute --veteran=<n>, one per four casualty steps."""

import copy

import pytest
from conftest import german, unit

from fof import briefing, campaign, commands, enemy, rules, state


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)


def _point_blank_under_outside_fire(board, keep):
    board["options"]["U46_weaker_vof_marker_stays"] = keep
    board["units"]["AT 21"] = unit("21", vof="A", rng="P", steps=1, type="Assault Team", status=["Pinned"])
    board["units"]["NKPA FT 21"] = unit("21", side="Enemy", vof="S", rng="C", steps=1, target="21")
    board["units"]["NKPA 1/1/2"] = unit("31", side="Enemy", target="21")
    new = copy.deepcopy(board)
    new["units"]["AT 21"]["target"] = "21"
    return board, new


def test_point_blank_marker_beneath_a_whole_card_vof_is_named(board):
    old, new = _point_blank_under_outside_fire(board, keep=True)
    lines = state.marker_changes(old, new)
    assert lines == [
        "21: VOF marker upper right (friendly Point Blank) All Pinned +2 [6.2.1b]; lies beneath Small Arms +0, "
        "which counts (marker kept for the overview)"
    ]
    table = state.marker_table(old, new, lines)[0]
    assert table.endswith(
        "lies: Small Arms +0, upper right All Pinned +2 (beneath), lower left Small Arms +0 (beneath)"
    )
    gone = state.marker_changes(new, old)
    assert gone == ["21: remove the VOF marker upper right (friendly Point Blank) (All Pinned +2)"]
    assert state.marker_table(new, old, gone)[0].startswith("Marker table, card | change (V58):\n  21 | remove")


def test_point_blank_marker_stays_when_a_stronger_whole_card_vof_arrives(board):
    old, new = _point_blank_under_outside_fire(board, keep=True)
    for s in (old, new):
        s["units"]["AT 21"]["target"], s["units"]["AT 21"]["status"] = "21", []
    old["units"]["NKPA 1/1/2"]["target"] = None
    new["units"]["NKPA 1/1/2"]["vof_rating"] = "H"
    lines = state.marker_changes(old, new)
    assert not any("upper right" in x or "lower left" in x for x in lines)  # both Point Blank markers stay
    assert state.marker_table(old, new, lines)[0].endswith(
        "lies: Heavy Weapons -3, upper right Automatic Weapons -1 (beneath), lower left Small Arms +0 (beneath)"
    )


def test_without_the_convention_the_rule_alone_decides(board):
    old, new = _point_blank_under_outside_fire(board, keep=False)
    assert state.marker_changes(old, new) == []  # 6.2.1b: only a marker better than the whole-card VOF is placed
    assert state.point_blank_vof(new)["21"] == (("Pinned", 2), ("S", 0))
    assert state.marker_summary(new)["21"][2:] == (None, None)


def _mover(board, side="US"):
    s = board
    s["commands"]["1st PLT HQ"] = {"available": 6, "saved": 0, "activated": True, "done": False}
    s["units"]["1st PLT HQ"] = unit("11", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    s["units"]["1/1"] = unit("11", platoon="1")
    s["active_hq"] = "1st PLT HQ"
    s["cards"]["21"]["external"] = [
        {"type": "Pending", "value": -6, "source": "Arty FO", "agency": "155mm", "side": side}
    ]
    return s


def test_move_under_an_own_pending_fire_mission_warns(board, quiet):
    s = _mover(board)
    commands.cmd_order(s, ["1st PLT HQ", "1/1", "4.2.2a", "--target=21"])
    text = s["protocol"][-1]["text"]
    assert "WATCH friendly fire: 21 carries a Pending Fire Mission (155mm -6)" in text
    assert "hits 1/1 in the Combat Effects [3.7.1, 7.16.3 p.59]" in text


def test_move_under_an_enemy_pending_fire_mission_warns_without_friendly_fire(board, quiet):
    s = _mover(board, side="Enemy")
    commands.cmd_order(s, ["1st PLT HQ", "1/1", "4.2.2a", "--target=21"])
    text = s["protocol"][-1]["text"]
    assert "WATCH: 21 carries a Pending Fire Mission" in text and "friendly fire" not in text
    s2 = _mover(copy.deepcopy(board))
    s2["cards"]["21"]["external"] = []
    s2["units"]["1/1"]["card"], s2["units"]["1/1"]["status"] = "11", []
    s2["impulse_actions"] = {}
    commands.cmd_order(s2, ["1st PLT HQ", "1/1", "4.2.2a", "--target=12"])
    assert "Pending Fire Mission" not in s2["protocol"][-1]["text"]


def _hmg(b342, points):
    s = b342
    s["campaign"] = {"attempt": 1}
    s["units"]["US1"] = unit("22", target="32")
    s["units"]["HMG"] = german(
        "32", rng="L", steps=1, type="Weapons Team", target="22", check_open=True, ammo={"type": "MG", "points": points}
    )
    return s


def test_enemy_concentrate_fire_without_ammo_is_drawn_again(b342):
    s = _hmg(b342, 1)
    assert len(set(enemy.enemy_row(s, "HMG")[2].values())) > 1  # the row lists other results
    with pytest.raises(rules.Violation, match=r"1 ammo is not enough for the turn .*draw the activity R# again"):
        enemy.cmd_enemy_action(s, ["HMG", "Attempt to Concentrate Fire", "--success=no"])
    assert s["units"]["HMG"]["check_open"] and s["units"]["HMG"]["ammo"]["points"] == 1


def test_enemy_concentrate_fire_without_ammo_and_no_other_result_does_nothing(b342, monkeypatch):
    s = _hmg(b342, 1)
    monkeypatch.setattr(enemy, "enemy_row", lambda s, n: ("row", "Auto", {"Auto": enemy.ACF}))
    enemy.cmd_enemy_action(s, ["HMG", "Attempt to Concentrate Fire", "--success=no"])
    assert "no other result in its row, no action" in s["protocol"][-1]["text"]
    assert s["units"]["HMG"]["ammo"]["points"] == 1


def _between(board):
    s = board
    s.update(campaign={"attempt": 1, "veteran_per_casualties": 4}, mission_end=True, us_casualties_total=6)
    s["setup_units"] = {"2/2": unit("S1", steps=3), "3/2": unit("S1", steps=3)}
    s["units"]["2/2"] = unit("S1", steps=2, experience="Veteran")
    s["units"]["3/2"] = unit("S1", steps=2, experience="Veteran")
    return s


def test_veteran_replacement_step_keeps_the_squad_veteran(board, quiet):
    s = _between(board)
    campaign.cmd_reconstitute(s, ["2/2", "--veteran=1"])
    e = s["units"]["2/2"]
    assert e["steps"] == 3 and e["experience"] == "Veteran" and e["step_levels"] == ["Veteran"] * 3
    assert "replacement_steps" not in e and s["veteran_replacements_used"] == 1
    assert "1 Veteran Replacement step(s)" in s["protocol"][-1]["text"]


def test_veteran_replacements_are_limited_to_one_per_four_casualty_steps(board, quiet):
    s = _between(board)
    with pytest.raises(rules.Violation, match="2 Veteran Replacement step.s. asked, 1 left: 1 for 6 casualty steps"):
        campaign.cmd_reconstitute(s, ["2/2", "--veteran=2"])
    campaign.cmd_reconstitute(s, ["2/2", "--veteran=1"])
    with pytest.raises(rules.Violation, match="0 left"):
        campaign.cmd_reconstitute(s, ["3/2", "--veteran=1"])
    s["campaign"]["veteran_per_casualties"] = 0  # a campaign without returning veterans
    s["veteran_replacements_used"] = 0
    with pytest.raises(rules.Violation, match="0 left"):
        campaign.cmd_reconstitute(s, ["3/2", "--veteran=1"])


def test_green_and_veteran_replacements_mix_by_table_12_6(board, quiet):
    s = _between(board)
    s["units"]["2/2"]["steps"] = 1
    campaign.cmd_reconstitute(s, ["2/2", "--replacement=1", "--veteran=1"])
    e = s["units"]["2/2"]
    assert e["step_levels"] == ["Veteran", "Green", "Veteran"] and e["replacement_steps"] == 1
    assert e["experience"] == campaign.experience_from_steps(["Veteran", "Green", "Veteran"])
