"""Third code review (30.12.2026), L841 to L888: one short test per fix on synthetic boards."""

import json

import pytest
from conftest import _hq_board, card, german, saved_state, unit

from fof import combat, commands, contact, enemy, events, fire, grenades, helicopter, naming, options, phase
from fof import rules, state, vehicles

FT_SIDE = [rules.FIRE_TEAM_SIDE]


def leader(card_id):
    return unit(card_id, side="Enemy", vof=None, steps=1, type="HQ", type_name="Leader", leader=True)


def order(s, *args):
    commands.cmd_order(s, ["1st PLT HQ", *args])


# ---------------------------------------------------------------- state and markers


def test_l841_the_save_moves_the_activity_level(cli_game, board, fof_cli):
    board["units"]["1/1"] = unit("22", target="32")
    board["units"]["E1"] = german("32")
    game = cli_game(**{**board, "activity": "Contact"})
    s = saved_state() | {"activity": "No Contact"}
    (game / "game_state.json").write_text(json.dumps(s), encoding="utf-8")
    code, out = fof_cli("note", "x")
    assert code == 0 and saved_state()["activity"] == "Contact", out


def test_l842_more_than_eight_teams_on_a_card_get_names():
    names = [x for x, _ in zip(naming.SUFFIXES() if callable(naming.SUFFIXES) else naming.SUFFIXES, range(12))]
    assert len(set(names)) == 12


def test_l850_grenade_and_claymore_markers_count_as_vof_markers(board):
    s = board
    s["units"]["1/1"] = unit("12", target="22")
    s["units"]["E1"] = german("22", status=[rules.PINNED])
    s["units"]["2/1"] = unit("31", grenade=[-3])
    assert fire.expected_activity(s) == "Engaged"
    s["phase"] = "3.7.2"
    s["units"] = {"E1": german("32", status=[rules.PINNED], claymore=-4)}
    phase._enter_3_7_3(s, [])
    assert rules.PINNED in s["units"]["E1"]["status"]


def test_l879_mines_do_not_hide_the_vof_marker(board):
    s = board
    s["units"].update({"1/1": unit("22", target="32"), "E1": german("32")})
    s["cards"]["32"]["external"] = [{"type": "Mines", "value": -4, "source": "Mines", "active": False}]
    assert state.marker_summary(s)["32"][0] == ("S", 0)


def test_l880_the_snapshot_of_the_segment_start_survives(tmp_path):
    for n in range(1, 60):
        state.save_snapshot(n, "{}", keep=5)
    kept = {int(f.stem) for f in (tmp_path / "history").glob("*.json")}
    assert 5 in kept and 6 not in kept and 59 in kept


def test_l881_light_adjusts_the_fire_at_once(board):
    s = board
    s["units"].update({"1/1": unit("12", target="32"), "E1": german("32", target="12")})
    s.update(light=2, weather=0, sight="limited")
    fire.sight_changed(s, [])
    assert fire.effective_fire_target(s, "1/1") == fire.effective_fire_target(s, "E1") == "22"


# ---------------------------------------------------------------- combat


def test_l849_burst_not_for_an_air_strike(board):
    s = board
    s["cards"]["22"].update(cc=3, burst=-1)
    s["units"]["E1"] = german("22")
    s["cards"]["22"]["external"] = [{"type": "AirStrike", "value": -7, "source": "FAC", "side": "US"}]
    assert not any("Burst" in label for label, _ in combat.ncm_rows(s, "E1"))


def test_l852_crossfire_counts_the_pdfs_of_both_sides(board):
    """The end of the example of 6.3.5 p.44: friendly fire goes on, the enemy fires from another direction."""
    s = board
    s["units"]["1/1"] = unit("22", target="23")
    s["units"]["1/LMG"] = unit("21", vof="A", steps=1, target="22")
    s["units"]["E1"] = german("23", target="22")
    assert fire.crossfire(s, "22", "US")
    s["units"]["1/LMG"]["target"] = None
    assert not fire.crossfire(s, "22", "US")


def test_l853_every_opening_of_fire_removes_pc_markers_in_between(board):
    s = board
    s["units"].update({"1/1": unit("12"), "E1": german("32"), "M": german("32", mortar=True)})
    s["cards"]["22"]["pc"] = "C"
    s["units"]["M"]["target"] = "12"
    fire.clear_fired_over(s, s["units"]["M"], [])
    assert s["cards"]["22"]["pc"] == "C"  # a mortar fires over the card
    fire.open_fire(s, [], only=["E1"])
    assert not s["cards"]["22"].get("pc")


def test_l854_ranged_grenade_across_a_dark_edge_takes_the_higher_value(board):
    s = board
    s["cards"]["22"].update(cc=3, cc2=1, edges={"top": "green", "bottom": "green", "left": "white", "right": "white"})
    for origin, value in (("32", 3), ("21", 1)):
        s["units"]["1/1"] = unit("22")
        grenades.apply_grenade(s, "1/1", -3, False, [], "7.10", origin)
        assert combat.cc_row(s, s["units"]["1/1"])[1] == value


def test_l855_a_fire_team_side_answers_only_a_successful_attack(board):
    s = board
    s["units"]["E1"] = german("22")
    s["units"]["HQ"] = unit("22", vof=None, steps=1, type="HQ", level="PLT", ft_vof="A/S", status=FT_SIDE)
    miss, hit = [], []
    miss.append(grenades.grenade_back_note(s, s["units"]["E1"], s["units"]["HQ"], False))
    hit.append(grenades.grenade_back_note(s, s["units"]["E1"], s["units"]["HQ"], True))
    assert "no response" in str(miss) and "free response" in str(hit)


@pytest.mark.parametrize("result, casualties, teams", [("Brewed Up", 3, 0), ("Knocked Out", 0, 3), ("Retreat", 0, 0)])
def test_l856_passengers_share_the_fate_of_the_vehicle(b36, result, casualties, teams):
    s = b36
    s["units"]["T"] = unit("22", side="Enemy", vof=None, steps=1, type="Vehicle", vehicle="Truck")
    s["units"]["E1"] = german("22", on_board="T", assets=["HC Smoke"])
    vehicles.at36(s)
    vehicles.apply_result(s, "T", result, [])
    crew = 1 if result != "Retreat" else 0
    assert "E1" not in s["units"]
    assert bool(s["cards"]["22"].get("assets_ground")) == (result == "Knocked Out")  # assets lie on the card then
    assert s["cards"]["22"].get("casualties_enemy", 0) in (casualties, casualties + crew)
    riders = [n for n, e in s["units"].items() if e["type"] == "Fire Team"]
    assert len(riders) in (teams, teams + crew) and all(s["units"][n]["crew_hit_open"] for n in riders)


def test_l864_sniper_ranks_the_vof_that_is_projected(board):
    s = board
    s["units"]["Sn"] = unit("22", side="Enemy", vof="S!", steps=1, spotted=False)
    s["units"]["MG"] = unit("21", vof="A", steps=1)
    s["units"]["1/1"] = unit("23", target="33")
    assert fire._narrow_targets(s, "Sn", s["units"]["Sn"], ["21", "23"]) == ["23"]


# ---------------------------------------------------------------- enemy, contact, events


def test_l857_spotter_prefers_a_card_with_a_vehicle(b342):
    s = b342
    s["units"]["Sp"] = unit("31", side="Enemy", vof=None, steps=1, type="Spotter", spotter=True)
    s["units"]["1/1"] = unit("11")
    s["units"]["Tank"] = unit("13", steps=1, type="Vehicle", vehicle="M4A3E8")
    assert enemy.spotter_targets(s, "Sp") == ["13"]


def test_l888_leader_card_for_a_call_for_fire_and_a_reconstitution(b342):
    s = b342
    s["units"]["Sp"] = unit(
        "31", side="Enemy", vof=None, steps=1, type="Spotter", spotter=True, missions=2, card_sequence=3, fm_value=-3
    )
    s["units"]["1/1"] = unit("11")
    s["activity"] = fire.expected_activity(s)
    for cards in ("3 cards", "4 cards"):
        with pytest.raises(rules.Violation, match=cards):
            enemy.cmd_enemy_action(s, ["Sp", "Call for Fire", "--target=11"])
        s["units"]["Ld"] = leader("31")


def test_l858_a_leader_throws_no_grenade(b342):
    s = b342
    s["units"].update({"1/1": unit("22"), "E1": german("22"), "Ld": leader("22")})
    fire.open_fire(s, [])
    s["activity"] = fire.expected_activity(s)
    with pytest.raises(rules.Violation, match="no printed VOF rating"):
        enemy.cmd_enemy_action(s, ["Ld", "Grenade Attack", "--success=yes", "--unit=1/1"])


def test_l859_event_rally_touches_only_units_that_act(b342):
    s = b342
    s["phase"] = "3.4.1"
    s["units"]["1/1"] = unit("11", target="21")
    s["units"]["AT"] = german("33", type="Assault Team", steps=1)
    s["units"]["Mtr"] = german("31", steps=1, status=list(FT_SIDE), ooa_flip=True)
    s["units"]["E1"] = german("21", status=[rules.PINNED])
    s["units"]["Ld"] = leader("21")
    prot = []
    events.enemy_event(s, {"id": "rally", "text": "Rally"}, {}, prot)
    assert s["event_units"] == ["E1"] and s["units"]["Mtr"]["status"] == FT_SIDE
    assert any("3 cards" in x and "Leader +1" in x for x in prot)


def test_l865_no_g_package_against_a_lone_vehicle(b342):
    s = b342
    s["units"]["Tank"] = unit("12", steps=1, type="Vehicle", vehicle="M4A3E8")
    mortar = {"unit": "Mtr", "type": "Weapons Team", "steps": 1, "vof_rating": "G", "range": "L", "mortar": True}
    assert "vehicle alone" in contact.check_placement(s, mortar, "22", "12", {})
    s["units"]["1/1"] = unit("12")
    assert "vehicle alone" not in (contact.check_placement(s, mortar, "22", "12", {}) or "")


def test_l866_l867_one_activity_check_and_a_marker_without_origin(b342):
    s = b342
    s["options"]["U1_remove_pc_no_action"] = False
    s["units"].update({"1/1": unit("11"), "E1": german("32", pc_origin=None, check_open=False)})
    s["activity"] = fire.expected_activity(s)
    with pytest.raises(rules.Violation, match="already made"):
        enemy.cmd_enemy_action(s, ["E1", "Remove unit; place PC marker"])
    s["units"]["E1"]["check_open"] = True
    enemy.cmd_enemy_action(s, ["E1", "Remove unit; place PC marker"])
    assert s["cards"]["32"]["pc"] == "A"


def test_l870_the_front_ignores_off_map_boxes(board):
    s = board
    s["cards"]["PATROL"] = card(80, 1, staging=True)
    s["units"].update({"1/1": unit("21"), "3/2": unit("PATROL")})
    assert state.us_front(s) == 2


# ---------------------------------------------------------------- orders


def test_l844_grenade_marker_on_the_hq_counts_for_its_draw(board, monkeypatch):
    s = _hq_board(board, monkeypatch)
    s["phase"], s["activity"] = "3.3.1c", "Contact"
    s["commands"]["1st PLT HQ"]["available"] = 0
    s["units"]["1st PLT HQ"]["grenade"] = [-3]
    commands.cmd_card(s, ["?", "5"])
    assert s["commands"]["1st PLT HQ"]["available"] == 2


def test_l845_platoon_fire_takes_good_order_units_of_the_platoon(board, monkeypatch):
    s = _hq_board(board, monkeypatch)
    s["units"]["1/1"] = unit("22", platoon="1", target="12")
    s["units"]["FT"] = unit("22", type="Fire Team", steps=1, target="12")
    s["units"]["2/W/2"] = unit("22", platoon="2", steps=1, target="12", ft_vof="S", status=FT_SIDE)
    s["units"]["E1"] = german("12", target="22")
    with pytest.raises(rules.Violation) as v:
        order(s, "1st PLT HQ", "4.2.4c")
    assert "1/1" in str(v.value) and "FT" not in str(v.value).replace("LEFT", "") and "2/W/2" not in str(v.value)


def test_l846_mortars_stay_behind_on_a_platoon_infiltrate(board, monkeypatch):
    s = _hq_board(board, monkeypatch)
    s["units"].update({"1/1": unit("22", platoon="1"), "TM": unit("22", platoon="1", vof="G", mortar=True)})
    assert "TM" not in commands.platoon_move_members(s, "1st PLT HQ", s["units"]["1st PLT HQ"], "4.2.2d")


def test_l847_no_fourth_step_for_a_three_step_squad(board, monkeypatch):
    s = _hq_board(board, monkeypatch)
    s["units"].update({"1/1": unit("22", platoon="1"), "FT": unit("22", type="Fire Team", steps=1)})
    s["setup_units"] = {"1/1": {"steps": 3}}
    with pytest.raises(rules.Violation):
        order(s, "FT", "4.2.3h", "--squad=1/1")


def test_l848_no_casualty_on_top_of_ammunition(board, monkeypatch):
    s = _hq_board(board, monkeypatch)
    s["units"]["1/1"] = unit("22", platoon="1", steps=1, carries_ammo={"type": "MG", "points": 2})
    s["cards"]["22"]["casualties"] = 1
    with pytest.raises(rules.Violation):
        order(s, "1/1", "4.2.2h", "--what=Casualty")


def test_l861_a_signal_moves_no_vehicle_and_keeps_the_stacking_limit(board, monkeypatch):
    s = _hq_board(board, monkeypatch)
    s.update(campaign={}, pyro_codes={"GSC": "M2S"}, terrain_catalog={"Open Fields": {"vehicles": True}})
    s["units"]["1st PLT HQ"]["assets"] = ["GSC"]
    s["units"].update({f"{i}/1": unit("21", platoon="1", steps=4) for i in range(1, 6)})
    s["units"]["Tank"] = unit("12", type="Vehicle", vehicle="M4 Sherman 75mm", steps=1)
    order(s, "1st PLT HQ", "4.2.1c", "--asset=GSC", "--target=22")
    assert s["units"]["Tank"]["card"] == "12"
    assert sum(state.steps(s["units"][n]) for n in state.units_on(s, "22", "US")) == 13


def test_l869_bare_flags_mean_yes_and_the_two_new_options():
    o = options.parse_opts(["--critical", "--jam", "--rotated", "--column=2", "--free=no"])
    assert (o["--critical"], o["--jam"], o["--rotated"], o["--column"], o["--free"]) == ("yes", "yes", "yes", "2", "no")


def test_l873_impulse_bookkeeping(board, monkeypatch):
    s = _hq_board(board, monkeypatch, "3.3.1c")
    s["commands"]["2nd PLT HQ"] = {"available": 0, "saved": 0, "activated": True, "done": False}
    s["units"]["2nd PLT HQ"] = unit("22", vof=None, type="HQ", level="PLT", platoon="2", steps=1)
    s["impulse_actions"] = {"1/1": ["4.2.2a"]}
    commands.cmd_hq(s, ["1st PLT HQ"])
    assert s["impulse_actions"] == {"1/1": ["4.2.2a"]}
    with pytest.raises(rules.Violation, match="end it first"):
        commands.cmd_hq(s, ["2nd PLT HQ"])


def test_l875_no_skill_for_a_limited_action_team(board, monkeypatch):
    s = _hq_board(board, monkeypatch)
    s["units"].update({"FT": unit("22", type="Fire Team", steps=1, platoon="1"), "E1": german("12", spotted=False)})
    with pytest.raises(rules.Violation, match="Limited Action Team"):
        order(s, "FT", "4.2.4a", "--target=12", "--skill=Extra Draw", "--success=yes")


def test_l876_exhort_after_a_failed_infiltration_takes_exposed_off(board, monkeypatch):
    s = _hq_board(board, monkeypatch)
    s["units"].update({"1/1": unit("22", platoon="1"), "E1": german("12", target="22")})
    order(s, "1/1", "4.2.2g", "--area=open", "--success=no")
    assert rules.EXPOSED in s["units"]["1/1"]["status"]
    order(s, "1/1", "4.2.1b", "--success=yes")
    assert rules.EXPOSED not in s["units"]["1/1"]["status"] and not s.get("exhort_free")


def test_l877_a_removed_staff_does_not_hold_the_segment(board):
    board["commands"]["CO 1 Sgt"] = {"available": 0, "saved": 0, "activated": True, "done": False}
    phase._leave_3_3_1c(board, [])


# ---------------------------------------------------------------- helicopters


def _resupply(board, **heli):
    s = board
    s.update(phase="3.6", turn=3, activity="Contact", campaign={})
    for k, row in (("PZ", 91), ("IN", 93), ("LOITER", 96), ("OUT", 99)):
        s["cards"][k] = card(row, 1, staging=True, heli_area=k)
    s["helicopters"] = {"R1": {"type": "UH-1", "flight": 0, "capacity": 3, "direct": True, **heli}}
    s["units"].update({"1/1": unit("22"), "E1": german("32", target="22")})
    return s, s["helicopters"]["R1"]


def test_l884_direct_support_under_fire_unloads_only_after_its_result(board):
    s, h = _resupply(board, area="IN", cargo={"MG": 4}, activated=3, lz="22")
    helicopter._advance_direct(s, "R1", h, [])
    assert h["holding"] and not s["cards"]["22"].get("ammo")
    helicopter._result(s, ["R1", "ok"], [])
    assert s["cards"]["22"]["ammo"] == {"MG": 4} and "holding" not in h


def test_l884_the_take_off_under_vof_waits_too(board):
    s, h = _resupply(board, area="22")
    helicopter._advance_direct(s, "R1", h, [])
    assert h["leaving"] and h["area"] == "22"
    helicopter._result(s, ["R1", "ok"], [])
    assert h["area"] == "OUT"


def test_l878_crash_teams_hold_the_phase_after_the_last_helicopter(board):
    s, _h = _resupply(board, area="22")
    s["helicopters"] = {}
    s["units"]["FT"] = unit("22", type="Fire Team", steps=1, crew_hit_open=True)
    with pytest.raises(rules.Violation, match="still need their HIT"):
        phase._leave_3_6(s, [])
