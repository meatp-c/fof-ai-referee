"""Fixes after Naktong Mission 5 (review against the official sources):
L689 [RULE 8.6.2 p.66]: an enemy result the unit cannot legally perform is drawn again (Shift PDF without a reachable card).
L690 [RULE 12.2 p.81]: HQs and Staff reconstituted in the between-mission sequence cannot be promoted.
L691 [RULE 6.3.3 p.43, 6.1.2 p.39]: a Shift Fire no firing unit of the card can follow is refused.
L692 [RULE 7.18.1 G p.60]: a tank of either side that fires its last ammo withdraws and is removed from play.
L693 [RULE 6.1.1 p.39]: a team flipped to its Fire Team side by Out of Ammo engages a valid target at once.
L694 [RULE 8.15 p.69]: the last step of an enemy guard unit becomes a Fire Team or Assault Team by random choice."""

import copy

import pytest
from conftest import german, unit

from fof import briefing, campaign, combat, commands, enemy, rules, state


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)


def plt_hq(board, card_id="22"):
    board["commands"]["1st PLT HQ"] = {"available": 6, "saved": 0, "activated": True, "done": False}
    board["units"]["1st PLT HQ"] = unit(card_id, vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    board["active_hq"] = "1st PLT HQ"


def test_shift_pdf_out_of_range_is_drawn_again(b342):
    s = b342
    s["units"]["US1"] = unit("12", target="32")
    s["units"]["US2"] = unit("11", vof="A", rng="V", target="32")  # fires from two cards away, off the enemy's line
    sq = s["units"]["Sq"] = german("32", vof="S", rng="C", target="22", check_open=True)
    with pytest.raises(rules.Violation, match="draw the activity R# again"):
        enemy.cmd_enemy_action(s, ["Sq", "Shift PDF", "--target=11"])
    assert sq["target"] == "22" and sq["check_open"]


def test_new_staff_of_the_sequence_is_not_promoted(board, quiet):
    s = board
    s.update(campaign={"attempt": 1, "xp": 10}, mission_end=True, removed_from_play=["CO XO"])
    s["setup_units"] = {"CO XO": unit("11", vof=None, type="Staff", steps=1)}
    s["units"]["LT1"] = unit("21", type="Litter Team", vof=None, steps=1)
    campaign.cmd_reconstitute(s, ["CO XO", "--from=LT1"])
    assert s["units"]["CO XO"]["experience"] == "Green" and s["new_hq"] == ["CO XO"]
    with pytest.raises(rules.Violation, match="newly reconstituted HQs and Staff cannot be promoted"):
        campaign.cmd_xp_promote(s, ["CO XO", "--from=Green"])


def test_shift_fire_nobody_can_follow_is_refused(board, quiet):
    s = board
    plt_hq(s)
    s["units"]["FT"] = unit("22", vof="S", rng="C", platoon="1", steps=1, type="Fire Team", target="23")
    s["units"]["Enemy 1"] = unit("23", side="Enemy", vof="A", target="22")
    s["cards"]["24"] = dict(s["cards"]["23"], column=4)
    s["units"]["Enemy 2"] = unit("24", side="Enemy", vof="A", target="22")
    with pytest.raises(rules.Violation, match="no firing unit on 22 has LOS and range"):
        commands.cmd_order(s, ["1st PLT HQ", "1st PLT HQ", "4.2.4l", "--target=24"])


@pytest.mark.parametrize("side", ["US", "Enemy"])
def test_tank_without_ammo_withdraws(board, side):
    s = board
    s["phase"] = "3.6"
    tank = s["units"]["Tank"] = unit(
        "22",
        side=side,
        vof="H",
        rng="V",
        steps=2,
        type="Vehicle",
        vehicle="M4 Sherman 76mm",
        ammo={"type": "Tank", "points": 1, "start": 6},
    )
    prot = []
    combat.ammo_use(s, "Tank", tank, 1, "AT Fire", prot)
    assert "Tank" not in s["units"] and any("withdraws" in x or "leaves" in x for x in prot)


def test_team_flipped_by_out_of_ammo_opens_fire_at_once(board):
    s = board
    s["phase"] = "3.3.1c"
    rcl = s["units"]["RCL"] = unit(
        "22",
        vof="G",
        rng="V",
        steps=1,
        type="Weapons Team",
        fire_team_side=True,
        ft_vof="S",
        ft_range="C",
        ammo={"type": "RCL", "points": 1, "start": 3},
    )
    s["units"]["Enemy 1"] = unit("23", side="Enemy", vof="S", target="22")
    combat.ammo_use(s, "RCL", rcl, 1, "ranged Grenade Attack", [])
    assert rules.FIRE_TEAM_SIDE in rcl["status"] and rcl["target"] == "23"


def test_last_step_of_an_enemy_guard_is_chosen_randomly(board, quiet):
    from test_review_combat import _lat

    s = board
    s.update(phase="3.5.1", prisoners=0, campaign={}, take_prisoners=True)
    s["units"]["Paralyzed Team 1"] = _lat("22", "Paralyzed Team", side="US")
    s["units"]["Sq"] = german("22", vof="S", steps=2, last_step="Fire Team")
    with pytest.raises(rules.Violation, match="chosen randomly"):
        combat.cmd_capture(copy.deepcopy(s), ["Paralyzed Team 1", "Sq"])  # a Violation is never saved
    combat.cmd_capture(s, ["Paralyzed Team 1", "Sq", "--team=assault"])
    assert "Sq" not in s["units"]
    assert [e["type"] for e in s["units"].values() if e["side"] == "Enemy"] == ["Assault Team"]
