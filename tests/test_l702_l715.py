"""Heartbreak Ridge building blocks (campaign special rules 3 to 5, the events and the experience table of the
campaign). Synthetic boards only (no game data).
L702 no diagonal movement; L703 the map grows only to the front, by a limited number of rows; L704 hand grenades
downhill at Close Range along a PDF; L705 Grenade Preference in the Activity Check; L707 PC markers return in Clean
Up; L708 enemy Grazing Fire through own units; L709 Booby Trap; L710 package table of a single row, edge rows, one
direction, placement by R#; L711 friendly events; L712 enemy events; L713 experience; L715 elevation per card."""

import pytest
from conftest import card, unit

from fof import (
    briefing,
    campaign,
    commands,
    contact,
    enemy,
    events,
    fire,
    geometry,
    grenades,
    phase,
    rules,
    setup,
    state,
)


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)


SQUAD = {
    "unit": "Squad X", "type": "Squad", "vof_rating": "S", "range": "L", "steps": 3, "fire_team_side": False,
    "last_step": "Fire Team", "experience": "Line",
}  # fmt: skip


def campaign_board(s):
    s.update(
        campaign={"attempt": 1, "xp_table": {}}, countermix={"Squad X": 9, "Sniper": 2, "Spotter X": 1},
        packages={}, event_units=[], enemy_tactic="Deliberate", activity="No Contact", max_turns=10,
        pc_start={}, direction_table={"column": 10, "1-10": "Front"},
    )  # fmt: skip
    for c in s["cards"].values():
        c.update(cc=0, assets=[], ammo={}, pc=None)
    s["cards"]["S1"] = card(0, 1, staging=True, cc=0, assets=[], ammo={}, pc=None)
    return s


# ---- L702
def test_no_diagonal_step(board):
    s = board
    assert geometry.step_ok(s, "11", "22")
    s["no_diagonal"] = True
    assert not geometry.step_ok(s, "11", "22")
    assert geometry.step_ok(s, "11", "21") and geometry.step_ok(s, "11", "12")
    assert not geometry.step_ok(s, "11", "31")  # still one card at a time


# ---- L703
def test_map_extension_only_to_the_front_and_limited(board, quiet):
    s = campaign_board(board)
    s.update(
        extend_front_rows=1, terrain_catalog={"Open": {"cc": 0, "cover_max": 1, "cover_draw": 2, "edges": "white"}}
    )
    with pytest.raises(rules.Violation, match="does not expand to the left or right"):
        setup.cmd_extend(s, ["2", "4", "Open"])
    with pytest.raises(rules.Violation, match="does not expand to the left or right"):
        setup.cmd_extend(s, ["2", "0", "Open"])
    setup.cmd_extend(s, ["4", "2", "Open"])
    assert s["cards"]["42"]["outside"] is True
    with pytest.raises(rules.Violation, match="adjacent|at most 1 row"):
        setup.cmd_extend(s, ["5", "2", "Open"])


def test_scan_direction_asks_for_no_card_beyond_the_limit(board):
    s = campaign_board(board)
    s["extend_front_rows"] = 0
    s["units"]["1/1"] = unit("31")
    u = dict(SQUAD, place="close")
    cands, missing, reasons = contact._scan_direction(s, u, "31", "Front", 2, {"place_vof": True})
    assert not cands and missing is None and any("no map extension there" in r for r in reasons)
    s["extend_front_rows"] = 1
    assert contact._scan_direction(s, u, "31", "Front", 2, {"place_vof": True})[1] == (4, 1)


# ---- L704
def _hill(s):
    s["grenade_downhill"] = True
    s["cards"]["21"]["elevation"] = 2
    s["units"]["1/1"] = unit("21", target="11")
    s["units"]["E1"] = unit("11", side="Enemy")
    return s


def test_downhill_hand_grenade_needs_height_and_a_pdf(board):
    s = _hill(board)
    e = s["units"]["1/1"]
    assert grenades.downhill_hand_grenade(s, e, "11")
    assert not grenades.is_ranged(s, e, {"--target": "11"})  # no Jam (rules forum)
    assert not grenades.downhill_hand_grenade(s, e, "31")  # not along the PDF
    e["target"] = None
    assert not grenades.downhill_hand_grenade(s, e, "11")
    e["target"] = "11"
    s["cards"]["21"]["elevation"] = 1
    assert not grenades.downhill_hand_grenade(s, e, "11")  # not downhill
    s["cards"]["21"]["elevation"] = 2
    s["grenade_downhill"] = False
    assert not grenades.downhill_hand_grenade(s, e, "11")


def test_downhill_hand_grenade_of_a_weapon_team_only_on_request(board):
    s = _hill(board)
    e = s["units"]["1/1"]
    e.update(vof_rating="G", grenade_ranged=True)
    s["units"]["2/1"] = unit("21", target="11")  # the PDF of the card
    assert not grenades.downhill_hand_grenade(s, e, "11")
    assert grenades.downhill_hand_grenade(s, e, "11", {"--weapon": "hand"})


# ---- L705
def test_grenade_preference_row(board):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("21")
    s["units"]["E1"] = unit("21", side="Enemy", type_name="Squad X")
    s["units"]["E2"] = unit("31", side="Enemy", type_name="Squad X")
    assert "Grenade Preference" not in enemy.enemy_row(s, "E1")[0]
    s["grenade_preference"] = True
    row, column, result = enemy.enemy_row(s, "E1")
    assert "Grenade Preference" in row and column == "Auto"
    assert "Grenade Preference" not in enemy.enemy_row(s, "E2")[0]  # no US unit on its card
    s["units"]["E1"]["status"].append(rules.PINNED)
    assert "Grenade Preference" not in enemy.enemy_row(s, "E1")[0]


# ---- L707
def test_pc_markers_return_in_clean_up(board):
    s = campaign_board(board)
    s.update(pc_refill=True, pc_start={"21": "B", "22": "A", "23": "B"})
    s["units"]["1/1"] = unit("21")
    s["units"]["E1"] = unit("23", side="Enemy")
    prot = []
    phase.campaign_clean_up(s, prot)
    assert s["cards"]["21"]["pc"] is None  # US unit there
    assert s["cards"]["22"]["pc"] == "A" and s["cards"]["23"]["pc"] == "B"  # also with an enemy unit on it
    assert any("New PC markers" in p for p in prot)
    s["type"] = "defensive"
    s["cards"]["22"]["pc"] = None
    phase.campaign_clean_up(s, [])
    assert s["cards"]["22"]["pc"] is None


# ---- L708
def test_enemy_grazing_fire_through_own_units(board):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("11")
    s["units"]["E1"] = unit("21", side="Enemy")
    hmg = {"unit": "HMG", "type": "Weapons Team", "vof_rating": "A", "range": "V", "tripod": True, "place": "max"}
    assert "own enemy units between" in contact.check_placement(s, hmg, "31", "11", {"place_vof": True})
    s["enemy_grazing_through_own"] = True
    assert contact.check_placement(s, hmg, "31", "11", {"place_vof": True}) is None
    rifle = dict(SQUAD, place="max")
    assert "own enemy units between" in contact.check_placement(s, rifle, "31", "11", {"place_vof": True})


# ---- L709
def test_booby_trap_marks_one_unit(board):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("21")
    s["units"]["2/1"] = unit("21")
    pk = {"name": "Booby Trap", "marker": [{"type": "BoobyTrap", "value": -4, "place": "trigger"}]}
    with pytest.raises(rules.Violation, match="draw the attacked unit by R#"):
        contact.contact_place_markers(s, s["cards"]["21"], "21", {}, pk, [], None)
    prot = []
    contact.contact_place_markers(s, s["cards"]["21"], "21", {"--unit": "2/1"}, pk, prot, None)
    assert s["units"]["2/1"]["booby_trap"] == -4 and "booby_trap" not in s["units"]["1/1"]
    assert fire.expected_activity(s) == "Contact"  # L716: the marker is a VOF marker (8.1)
    phase.campaign_clean_up(s, prot)
    assert "booby_trap" not in s["units"]["2/1"] and fire.expected_activity(s) == "No Contact"


# ---- L710
def test_package_table_of_a_single_row(board):
    s = campaign_board(board)
    s.update(package_table={"PC A": {"1": "1-10/10"}}, package_table_rows={"3": {"PC A": {"2": "1-10/10"}}})
    s["cards"]["21"]["pc"] = s["cards"]["31"]["pc"] = "A"
    assert contact._pc_table(s, s["cards"]["21"])[0] == {"1": "1-10/10"}
    assert contact._pc_table(s, s["cards"]["31"])[0] == {"2": "1-10/10"}


def _contact(s, card_id, pk, **o):
    s["packages"]["1"] = pk
    contact.pc_contact_campaign(s, card_id, "1", pk, {"--" + k: v for k, v in o.items()})


def test_one_direction_needs_no_draw_and_edge_rows_go_point_blank(board, quiet):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("21")
    s["cards"]["21"]["pc"] = "A"
    pk = {"name": "Squad", "place_vof": True, "spotted": True, "units": [dict(SQUAD, place="close")]}
    _contact(s, "21", pk)
    assert [e["card"] for e in s["units"].values() if e["side"] == "Enemy"] == ["31"]
    s["edge_rows"] = [1]
    s["units"]["2/1"] = unit("11")
    s["cards"]["11"]["pc"] = "A"
    _contact(s, "11", pk)
    assert sorted(e["card"] for e in s["units"].values() if e["side"] == "Enemy") == ["11", "31"]


def test_placement_by_r_number(board, quiet):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("21")
    s["cards"]["21"]["pc"] = "A"
    pk = {
        "name": "Assault", "place_vof": True, "spotted": True, "r_place": {"1": "pb", "2": "close", "column": 2},
        "units": [dict(SQUAD, place="r")],
    }  # fmt: skip
    with pytest.raises(rules.Violation, match="placement by R# column 2"):
        _contact(s, "21", pk)
    _contact(s, "21", pk, r="1")
    assert [e["card"] for e in s["units"].values() if e["side"] == "Enemy"] == ["21"]


def test_human_wave_takes_the_squads_the_counter_mix_has(board, quiet):
    s = campaign_board(board)
    s["countermix"]["Squad X"] = 2
    s["units"]["1/1"] = unit("21")
    s["cards"]["21"]["pc"] = "A"
    wave = dict(SQUAD, place="close", exposed=True, no_cover=True)
    pk = {
        "name": "Wave", "place_vof": True, "spotted": True, "human_wave": True,
        "units": [dict(wave), dict(wave, only_if_available=True), dict(wave, only_if_available=True)],
    }  # fmt: skip
    _contact(s, "21", pk)
    foes = [e for e in s["units"].values() if e["side"] == "Enemy"]
    assert len(foes) == 2 and all(e["card"] == "31" and e.get("human_wave") for e in foes)


# ---- L711
def _friendly(s, ev, **o):
    prot = []
    events.friendly_event(s, ev, {"--" + k: v for k, v in o.items()}, prot)
    return prot


def test_ammo_drop_goes_to_staging_cards(board):
    s = campaign_board(board)
    ev = {"id": "ammo_x", "drop": {"RCL": 2, "RKT": 2}, "text": "Ammo: dropped"}
    with pytest.raises(rules.Violation, match="--place=<Staging Area card>"):
        _friendly(s, ev, place="11")
    _friendly(s, ev, place="S1")
    assert s["cards"]["S1"]["ammo"] == {"RCL": 2, "RKT": 2}


def test_hot_coffee_reforms_a_squad_in_the_staging_area(board):
    s = campaign_board(board)
    ev = {"id": "hot_coffee", "text": "Hot Coffee"}
    assert "no effect" in _friendly(s, ev)[0]
    s.update(removed_from_play=["3/1"], setup_units={"3/1": unit(None, experience="Veteran", last_step="Fire Team")})
    for n in ("FT a", "FT b", "AT c"):
        s["units"][n] = unit("S1", type="Assault Team" if n == "AT c" else "Fire Team", steps=1, experience="Green")
    s["units"]["FT d"] = unit("11", type="Fire Team", steps=1)  # not in the Staging Area
    with pytest.raises(rules.Violation, match="--squad=<3/1> --from="):
        _friendly(s, ev, squad="3/1", **{"from": "FT a,FT d"})
    _friendly(s, ev, squad="3/1", **{"from": "FT a,FT b,AT c"})
    sq = s["units"]["3/1"]
    assert (sq["steps"], sq["card"], sq["type"]) == (3, "S1", "Squad") and "3/1" not in s["removed_from_play"]
    assert not {"FT a", "FT b", "AT c"} & set(s["units"]) and "FT d" in s["units"]


def test_working_party_steps_return_like_guard_steps(board):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("S1", experience="Veteran", last_step="Fire Team")
    s["units"]["PT"] = unit("S1", type="Paralyzed Team", steps=1)
    ev = {"id": "working_party", "steps": 2, "text": "Working Party"}
    with pytest.raises(rules.Violation, match="--who=<unit>,<unit>"):
        _friendly(s, ev, who="1/1,PT")
    _friendly(s, ev, who="1/1,1/1")
    assert [(g["unit"], g["experience"], g["reason"]) for g in s["guards"]] == [("1/1", "Veteran", "Working Party")] * 2
    left = [e for e in s["units"].values() if e.get("origin") == "1/1"]
    assert "1/1" not in s["units"] and len(left) == 1 and left[0]["type"] == "Fire Team"
    prot = []
    campaign.guards_returning(s, prot)
    assert "Working Party since turn 1" in prot[0]


def test_keep_pushing_adds_a_row_once(board):
    s = campaign_board(board)
    s.update(extend_front_rows=1, objectives={"primary": "32"}, card_elevation={"42": 3})
    s["cards"]["32"]["elevation"] = 2
    ev = {"id": "keep_pushing", "text": "Keep Pushing", "secondary_column": 2}
    prot = _friendly(s, ev)
    assert {k: (s["cards"][k]["pc"], s["cards"][k]["elevation"]) for k in ("41", "42", "43")} == {
        "41": ("A", 1), "42": ("A", 3), "43": ("A", 1),
    }  # fmt: skip
    assert s["objectives"]["secondary"] == "42" and s["extend_front_rows"] == 0 and s["pc_start"]["41"] == "A"
    assert any("terrain 41" in p for p in prot)
    with pytest.raises(rules.Violation, match="already occurred"):
        _friendly(s, ev)


def test_comm_failure_takes_the_commands_of_the_event(board):
    s = campaign_board(board)
    s["co_hq"] = "CO HQ"
    _friendly(s, {"id": "comm_trouble", "commands": 3, "text": "Comm Failure"})
    assert s["event_task"]["commands"] == 3 and s["bn_unavailable"] == 1
    _friendly(s, {"id": "comm_trouble", "text": "Comm Trouble"})
    assert s["event_task"]["commands"] == 2


def _spotter(card_id, type_name, **kw):
    return unit(card_id, side="Enemy", vof=None, type="Spotter", type_name=type_name, steps=1, spotter=True, **kw)


def test_counter_battery_removes_artillery_spotters_the_marker_stays(board):
    s = campaign_board(board)
    s["units"]["A"] = _spotter("31", "Arty Spotter")
    s["units"]["M"] = _spotter("32", "Mortar Spotter")
    s["enemy_target"] = {"Arty Spotter": "11", "Mortar Spotter": "12"}
    _friendly(s, {"id": "counter_battery", "text": "Counter Battery Fire"})
    assert "A" not in s["units"] and "M" in s["units"] and len(s["enemy_target"]) == 2  # L868, K50


# ---- L712
def _enemy(s, ev, **o):
    prot = []
    events.enemy_event(s, ev, {"--" + k: v for k, v in o.items()}, prot)
    return prot


def test_occupation_keeps_the_three_kinds_apart(board):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("11")
    s["units"]["2/1"] = unit("21")
    s["units"]["3/1"] = unit("S1")
    s["units"]["E1"] = unit("21", side="Enemy")
    s["units"]["E2"] = unit("31", side="Enemy")
    assert events.occupation(s) == (["11"], ["31"], ["21"])


def test_evacuate_also_from_jointly_occupied_cards(board):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("11")
    s["units"]["2/1"] = unit("21")
    s["units"]["E1"] = unit("21", side="Enemy")
    for k in ("11", "21", "31"):
        s["cards"][k]["casualties_enemy"] = 1
    _enemy(s, {"id": "evacuate", "text": "Evacuate"})
    assert [s["cards"][k]["casualties_enemy"] for k in ("11", "21", "31")] == [1, 1, 0]
    s["cards"]["31"]["casualties_enemy"] = 1
    _enemy(s, {"id": "evacuate", "joint": True, "text": "Evacuate"})
    assert [s["cards"][k]["casualties_enemy"] for k in ("11", "21", "31")] == [1, 0, 0]


def test_reinforcements_into_a_trench_or_by_infiltration(board):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("11")
    s["units"]["E1"] = unit("21", side="Enemy", type_name="Squad X", area="C1")
    s["cards"]["21"]["cover"] = [{"id": "C1", "type": "Trench", "value": 2}]
    s["units"]["E2"] = unit("12", side="Enemy", type_name="Squad X")
    s["units"]["E3"] = unit("33", side="Enemy", type_name="Squad X")  # not adjacent to a US-occupied card
    ev = {"id": "reinforcements", "unit": dict(SQUAD), "text": "Reinforcements"}
    with pytest.raises(rules.Violation, match="Infiltration Attempt on 12 in this order: 2 cards"):
        _enemy(s, ev)
    _enemy(s, ev, success="no")
    new = {n: e for n, e in s["units"].items() if e["side"] == "Enemy" and n not in ("E1", "E2", "E3")}
    assert sorted((e["card"], e["area"], rules.EXPOSED in e["status"]) for e in new.values()) == [
        ("12", "open", True), ("21", "C1", False),
    ]  # fmt: skip
    assert sorted(s["event_units"]) == sorted(new)


def test_counter_attack_on_us_cards_next_to_enemy_cards(board):
    s = campaign_board(board)
    s["special_rules"] = {"counterattack": {"turns": 3, "tactic": "Offensive Assault"}}
    s["units"]["1/1"] = unit("11")
    s["units"]["2/1"] = unit("13")
    s["units"]["3/1"] = unit("22")
    s["units"]["E1"] = unit("21", side="Enemy")
    s["units"]["E2"] = unit("22", side="Enemy")
    _enemy(s, {"id": "counter_attack", "mode": "adjacent", "text": "Counter Attack"})
    assert {k: c["pc"] for k, c in s["cards"].items() if c.get("pc")} == {"11": "A"}
    assert s["enemy_tactic"] == "Offensive Assault" and s["counterattack"]["until_turn"] == 3


def test_charge_moves_squads_into_the_us_card_of_their_column(board):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("11")
    s["units"]["E1"] = unit("21", side="Enemy", type_name="Squad X", area="C1")
    s["cards"]["21"]["cover"] = [{"id": "C1", "type": "Trench", "value": 2}]
    s["units"]["E2"] = unit("12", side="Enemy", type_name="Squad X")  # next to 11, but not in its column
    s["units"]["E3"] = unit("21", side="Enemy", vof=None, type="HQ", steps=1, leader=True)
    _enemy(s, {"id": "charge", "text": "Charge!"})
    e1 = s["units"]["E1"]
    assert (e1["card"], e1["area"]) == ("11", "open") and rules.EXPOSED in e1["status"]
    assert s["units"]["E2"]["card"] == "12" and s["units"]["E3"]["card"] == "21" and s["event_units"] == ["E1"]


def test_enemy_comm_failure_and_ammo_resupply(board):
    s = campaign_board(board)
    s["units"]["M"] = _spotter("32", "Mortar Spotter")
    s["enemy_target"] = {"Mortar Spotter": "12"}
    _enemy(s, {"id": "comm_failure", "text": "Comm Failure"})
    assert "M" not in s["units"] and s["enemy_target"] == {"Mortar Spotter": "12"}  # L868, K50
    ammo = {"type": "MG", "points": 0, "start": 6}
    s["units"]["H"] = unit(
        "31", side="Enemy", vof="A", type="Weapons Team", type_name="HMG", steps=1, tripod=True, ammo=ammo
    )
    s["units"]["H"].update(status=[rules.FIRE_TEAM_SIDE], ooa_flip=True, ooa_fallback=True)
    _enemy(s, {"id": "ammo_resupply", "ammo": 4, "text": "Ammo Resupply"})
    h = s["units"]["H"]
    assert h["ammo"]["points"] == 4 and h["status"] == [] and "ooa_flip" not in h and "ooa_fallback" not in h


SNIPER = {"unit": "Sniper", "type": "Sniper", "vof_rating": "S!", "range": "L", "steps": 1, "experience": "Line"}


def test_sniper_event_at_the_farthest_card_or_point_blank(board):
    s = campaign_board(board)
    s["extend_front_rows"] = 0
    s["units"]["1/1"] = unit("11")
    s["units"]["2/1"] = unit("32")
    ev = {"id": "sniper", "unit": dict(SNIPER), "text": "Sniper"}
    with pytest.raises(rules.Violation, match="R# column 2: 1 = 11, 2 = 32"):
        _enemy(s, ev)
    _enemy(s, ev, card="11")
    name = s["event_units"][0]
    sn = s["units"][name]
    assert (sn["card"], sn["target"], sn["spotted"]) == ("31", "11", False)
    assert s["cards"]["31"]["cover"][0]["type"] == "Basic Cover" and sn["area"] == s["cards"]["31"]["cover"][0]["id"]
    _enemy(s, ev, card="32")  # no card ahead: Point Blank
    assert s["units"][s["event_units"][0]]["card"] == "32"


HEAVY = {
    "id": "heavy", "column": 2, "fire": {"value": -6, "missions": 2, "card_sequence": 2}, "text": "Heavy (-6 VOF): fire",
    "unit": {
        "unit": "Spotter X", "type": "Spotter", "vof_rating": None, "range": "V", "steps": 1, "spotter": True,
        "cover": "Basic Cover", "cover_value": 1, "target_key": "Heavy X", "experience": "Line",
    },
}  # fmt: skip


def test_heavy_fire_event_places_a_spotter_and_its_marker(board):
    s = campaign_board(board)
    s.update(extend_front_rows=0, edge_rows=[3])
    s["units"]["1/1"] = unit("12")
    s["units"]["2/1"] = unit("11")
    _enemy(s, HEAVY)
    sp = next(e for e in s["units"].values() if e.get("spotter"))
    assert (sp["card"], sp["missions"], sp["card_sequence"], sp["fm_value"], sp["spotted"]) == ("32", 1, 2, -6, False)
    assert s["enemy_target"] == {"Heavy X": "12"}
    assert [(x["type"], x["value"]) for x in s["cards"]["12"]["external"]] == [("Pending", -6)]


def test_heavy_fire_event_on_an_edge_row_has_no_spotter(board):
    s = campaign_board(board)
    s.update(extend_front_rows=0, edge_rows=[3])
    s["units"]["1/1"] = unit("32")
    _enemy(s, HEAVY)
    assert not any(e.get("spotter") for e in s["units"].values()) and "enemy_target" not in s
    assert [(x["type"], x["value"]) for x in s["cards"]["32"]["external"]] == [("Pending", -6)]


# ---- L713
def test_experience_for_a_cleared_bunker_and_the_mission(board):
    s = campaign_board(board)
    s["campaign"]["xp_table"] = {"bunker_cleared": 3, "mission_success": 5, "primary": 0}
    s.update(objectives={"primary": "31"}, objective_rules={"secure": ["primary"]}, pc_start={"31": "A"})
    s["cards"]["21"]["cover"] = [
        {"id": "C1", "type": "Bunker", "value": 3, "enemy_held": True},
        {"id": "C2", "type": "Bunker", "value": 3},
    ]
    s["cards"]["22"]["cover"] = [{"id": "C1", "type": "Bunker", "value": 3, "enemy_held": True}]
    s["units"]["E1"] = unit("22", side="Enemy", area="C1")
    s["units"]["1/1"] = unit("31")
    prot = []
    campaign.campaign_mission_end(s, prot)
    assert [(x["points"], x["reason"]) for x in s["xp"]] == [
        (3, "Bunker C1 on 21 cleared"), (5, "Mission successfully completed"),
    ]  # fmt: skip
    campaign.xp_bunkers(s, prot)
    assert len(s["xp"]) == 2  # no double points


def test_casualties_on_a_staging_card_are_evacuated(board):
    s = campaign_board(board)
    s["campaign"]["xp_table"] = {"evacuated": 2}
    s["cards"]["S1"]["casualties"] = 2
    s["cards"]["11"]["casualties"] = 1
    phase.clean_up_cards(s, [])
    assert s.get("evacuated", 0) == 0
    s["evacuate_staging"] = True
    prot = []
    phase.clean_up_cards(s, prot)
    assert s["evacuated"] == 2 and s["cards"]["S1"]["casualties"] == 0 and s["cards"]["11"]["casualties"] == 1
    assert s["xp"][0]["points"] == 4


# ---- L715
def test_card_elevation_from_the_setup(board, quiet):
    s = campaign_board(board)
    s.update(card_elevation={"22": 3}, terrain_catalog={"Open": {"cc": 0, "cover_max": 1, "cover_draw": 2}})
    s["cards"]["22"]["terrain"] = s["cards"]["21"]["terrain"] = None
    setup.set_terrain(s, "22", "Open", {})
    setup.set_terrain(s, "21", "Open", {})
    assert s["cards"]["22"]["elevation"] == 3 and s["cards"]["22"]["terrain"] == "Open on 2 Hill"
    assert s["cards"]["21"]["elevation"] == 1 and s["cards"]["21"]["terrain"] == "Open"


def test_experience_for_a_litter_team_rallied_to_a_fire_team(board):
    import types

    s = campaign_board(board)
    s["campaign"]["xp_table"] = {"lat_rallied": 1}
    for n, type_, action in (("LT", "Litter Team", "4.2.3c"), ("PT", "Paralyzed Team", "4.2.3b")):
        s["units"][n] = unit("11", type=type_, steps=1)
        ctx = types.SimpleNamespace(
            action_id=action, recipient=s["units"][n], target_name=n, success=None, prot=[], rule=action, o={}
        )
        commands._order_convert_team(s, ctx)
    assert s["units"]["LT"]["type"] == "Fire Team" and s["units"]["PT"]["type"] == "Litter Team"
    assert [(x["points"], x["reason"]) for x in s["xp"]] == [(1, "LT rallied to a Fire Team")]


def test_enemy_short_round_lands_one_card_closer_to_the_spotter(board, quiet):
    """L717: the mission is used up, the Target marker does not move (7.16.4, rules forum)."""
    s = campaign_board(board)
    s.update(phase="3.4.2", enemy_target={"Mortar Spotter": "11"})
    s["units"]["1/1"] = unit("11")
    s["units"]["M"] = _spotter("31", "Mortar Spotter", missions=2, card_sequence=3, fm_value=-3, check_open=True)
    enemy.cmd_enemy_action(s, ["M", "Call for Fire", "--target=11", "--short=yes"])
    assert [(x["type"], x["value"]) for x in s["cards"]["21"]["external"]] == [("Pending", -3)]
    assert s["cards"]["11"]["external"] == [] and s["enemy_target"] == {"Mortar Spotter": "11"}
    assert s["units"]["M"]["missions"] == 1


# ---- L787
def test_map_extension_reaches_a_second_ring_to_the_left(board, quiet):
    s = campaign_board(board)
    s["terrain_catalog"] = {"Open": {"cc": 0, "cover_max": 1, "cover_draw": 2, "edges": "white"}}
    setup.cmd_extend(s, ["3", "0", "Open"])
    setup.cmd_extend(s, ["4", "-1", "Open"])  # the chain of 8.4.5 out to maximum range
    assert s["cards"]["4m1"]["column"] == -1 and s["cards"]["4m1"]["outside"] is True
    with pytest.raises(rules.Violation, match="not supported"):
        setup.cmd_extend(s, ["3", "-4", "Open"])
    with pytest.raises(rules.Violation, match="not supported"):
        setup.cmd_extend(s, ["-1", "1", "Open"])  # a map with a Staging Area does not grow below row 0
    s["no_staging"] = True  # L796: Vietnam Mission 1, the chain of 8.4.5 downwards
    for k in [k for k, v in s["cards"].items() if v.get("staging")]:
        del s["cards"][k]
    setup.cmd_extend(s, ["0", "1", "Open"])
    setup.cmd_extend(s, ["-1", "1", "Open"])
    assert s["cards"]["m11"]["row"] == -1 and s["cards"]["m11"]["outside"] is True
