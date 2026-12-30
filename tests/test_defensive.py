"""Defensive missions (L631): scheduled PC markers 8.2.2, MLR 2.4.1B, FPF 7.16.2D, FPL 7.2.4, objective and events."""

import pytest

from conftest import card, unit

from fof import campaign, combat, commands, defense, fire, rules


@pytest.fixture
def defend(board):
    board.update(type="defensive", mlr_row=1, campaign={"xp_table": {}}, co_hq="CO HQ")
    board["units"]["CO HQ"] = unit("11", type="HQ", level="CO", steps=1, vof=None)
    return board


def test_scheduled_pc_markers_on_the_rows_of_the_timing_table(defend):
    """8.2.2: in the Enemy Activity Check Segment PC markers go on all cards of the rows given for the turn."""
    defend["attack_timing"] = {"1": {"3": "B", "2": "C", "1": None}}
    prot = []
    defense.place_scheduled_pcs(defend, prot)
    assert [defend["cards"][k].get("pc") for k in ("31", "32", "33", "21", "11")] == ["B", "B", "B", "C", None]
    assert defend["pc_start"]["22"] == "C" and len(prot) == 2


def test_fpf_placed_in_observer_los_fires_each_turn_until_the_he_missions_end(defend):
    defend.update(cff_observers={"CO HQ": 2}, fpf_values={"105mm HE": -6}, fire_missions={"105mm HE": 2})
    with pytest.raises(rules.Violation, match="occupied"):
        defense.fpf_place(defend, "11", "105mm HE", [])
    defense.fpf_place(defend, "31", "105mm HE", [])
    prot = []
    defense.fpf_fire(defend, prot)
    assert defend["cards"]["31"]["external"][-1]["type"] == "Pending" and defend["fire_missions"]["105mm HE"] == 1
    assert not defense.fpf_renew(defend, prot) and defend["fpf"]["105mm HE"]["state"] == "firing"
    assert defense.fpf_renew(defend, prot) and defend["fire_missions"]["105mm HE"] == 0
    assert defend["cards"]["31"]["external"][-1] == {
        "type": "Incoming",
        "value": -6,
        "source": "FPF 105mm HE",
        "agency": "105mm HE",
        "side": "US",
    }
    defense.fpf_renew(defend, prot)
    assert "state" not in defend["fpf"]["105mm HE"] and "ends" in prot[-1]


def test_fpl_gun_waits_then_fires_heavy_weapons_along_the_diagonal_at_night(defend):
    """7.2.4: no reaction before the order; then H VOF on every card of the diagonal, no Limited Visibility limit."""
    defend.update(sight="limited", fpl_markers={"left": 0, "right": 1})
    mg = unit("11", vof="H", rng="V", type="Weapons Team", steps=1, tripod=True)
    defend["units"]["1/1 HMG"] = mg
    defend["units"]["NKPA 1"] = unit("22", side="Enemy")
    with pytest.raises(rules.Violation, match="left"):
        defense.fpl_set(defend, "1/1 HMG", mg, "left", [])
    defense.fpl_set(defend, "1/1 HMG", mg, "right", [])
    assert fire.fire_candidates(defend, "1/1 HMG") == []
    with pytest.raises(rules.Violation, match="FPL"):
        commands.check_move(defend, mg, "1/1 HMG", "12", "4.2.2a")
    defense.fpl_fire(defend, "1/1 HMG", [])
    assert mg["target"] == "22" and fire.grazing_cards(defend, "1/1 HMG") == ["22", "33"]
    assert fire.vof_against(defend, "33", "Enemy")[:2] == ("FPL", -3)
    mg["ammo"] = {"type": "MG", "points": 3}
    combat.ammo_3_7_4(defend, [])
    assert mg["ammo"]["points"] == 1


def test_cease_fire_lifts_the_fpl(defend):
    mg = unit(
        "11", vof="H", rng="V", type="Weapons Team", steps=1, tripod=True, fpl="right", fpl_firing=True, target="22"
    )
    defend["units"]["1/1 HMG"] = mg
    assert defense.fpl_lift(defend, "11", []) == ["1/1 HMG"] and "fpl" not in mg and mg["target"] is None


def test_mlr_only_assault_teams_scout_one_row_ahead(defend):
    sq = unit("11")
    with pytest.raises(rules.Violation, match="MLR"):
        defense.mlr_move_check(defend, sq, "1/1", "21", "4.2.2a")
    defense.mlr_move_check(defend, unit("11", type="Assault Team", steps=1), "AT 11", "21", "4.2.2a")
    with pytest.raises(rules.Violation, match="MLR"):
        defense.mlr_move_check(defend, unit("21", type="Assault Team", steps=1), "AT 21", "31", "4.2.2a")


def test_flanks_open_moves_the_mlr_and_the_units_back(defend):
    """Naktong M3: MLR one row back; now between rows 1 and 2, so a new row below row 1 first; Pinned units stay."""
    defend["mlr_row"] = 2
    defend["units"]["1/1"] = unit("22")
    defend["units"]["2/1"] = unit("21", status=[rules.PINNED])
    with pytest.raises(rules.Violation, match="row 0"):
        defense.flanks_open(defend, [])
    defend["cards"].update({f"0{c}": card(0, c) for c in (1, 2, 3)})
    prot = []
    defense.flanks_open(defend, prot)
    assert defend["mlr_row"] == 1
    assert [defend["units"][n]["card"] for n in ("1/1", "2/1", "CO HQ")] == ["12", "21", "01"]
    assert any("Pinned" in p for p in prot)


def test_objective_counts_secured_cards_behind_the_mlr(defend):
    """Secured = Cleared (a scheduled PC marker counts) and friendly-occupied; Experience 1 per secured card and
    1 more per cleared card on rows 1 and 2."""
    defend.update(objective_rules={"defend_secure": 3}, pc_start={"11": "C", "12": "C", "21": "B"})
    defend["units"]["1/1"] = unit("12")
    defend["units"]["2/1"] = unit("21")
    ok, txt = defense.objective_status(defend)
    assert not ok and txt.startswith("2 of 3")  # 21 lies in front of the MLR
    defend["mlr_row"] = 2
    assert defense.objective_status(defend)[0]
    prot = []
    campaign.xp_mission_end(defend, prot)
    assert len(prot) == 6  # 11, 12, 21 secured; 11, 12, 21 cleared on rows 1-2


def test_setup_checks_of_a_defensive_mission(defend):
    """Before turn 1: every FPF agency needs its marker (7.16.2D), missing Foxholes are a note, a vehicle needs no
    cover area, the setup hint names the setup rows."""
    from fof import setup

    defend.update(
        fpf_values={"105mm HE": -6, "81mm HE": -4},
        fpf={"105mm HE": {"card": "31"}},
        setup_field={"rows": [1], "rule": "test"},
        foxhole_setup={"rows": [1], "total": 4, "per_card": 2, "rule": "test"},
    )
    defend["units"]["Jeep"] = unit(None, type="Vehicle", vehicle="Jeep", steps=0, vof=None)
    errors = setup.check_campaign_setup(defend)
    assert any("objective fpf <card> 81mm HE" in f for f in errors)
    assert not any("105mm HE" in f for f in errors)
    assert any("Jeep" in f and "card in row 1" in f for f in errors)
    assert any("Foxholes 0 of 4" in h for h in setup.campaign_setup_notes(defend))
    defend["cards"]["12"]["cover"] = [{"id": "C1", "type": "Foxholes", "value": 1}]
    setup.check_field_setup(defend, "Jeep", defend["units"]["Jeep"], "12", {})


def test_enemy_casualties_in_front_of_the_mlr_need_a_friendly_unit(defend):
    """3.5.1: enemy casualties are captured automatically, except in front of the MLR on unoccupied cards (L632)."""
    from fof import phase

    defend["cards"]["12"]["casualties_enemy"] = 1  # behind the MLR (row 1), unoccupied
    defend["cards"]["22"]["casualties_enemy"] = 2  # in front of the MLR, unoccupied
    defend["cards"]["23"]["casualties_enemy"] = 1  # in front of the MLR, friendly-occupied
    defend["units"]["1/1"] = unit("23")
    phase.check_capture(defend, [])
    assert [defend["cards"][k]["casualties_enemy"] for k in ("12", "22", "23")] == [0, 2, 0]
    assert defend["prisoners"] == 2


def test_flanks_open_new_row_goes_between_the_map_and_the_staging_area(defend, monkeypatch):
    """Naktong M3 'add a new row below Row 1': extend 0 <col> is allowed in a defensive mission; the Staging Area
    moves one row down and stays below the map; units in the Staging Area do not fall back (L633)."""
    from fof import briefing, geometry, setup, state

    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: None)
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)
    defend["terrain_catalog"] = {"Open": {"cc": 0, "cover_max": 1, "cover_draw": 2, "edges": "white", "vehicles": True}}
    defend["mlr_row"] = 2
    defend["cards"]["S1"] = {
        "terrain": "Staging Area",
        "row": 0,
        "column": 1,
        "staging": True,
        "cover": [],
        "external": [],
    }
    defend["units"]["CO HQ"]["card"] = "S1"
    for col in {c["column"] for c in defend["cards"].values() if not c.get("staging")}:
        setup.cmd_extend(defend, ["0", str(col), "Open"])
    assert defend["cards"]["01"]["row"] == 0 and defend["cards"]["S1"]["row"] == -1
    assert geometry.first_card_row(defend) == 0 and not defend["cards"]["01"].get("outside")
    defense.flanks_open(defend, [])
    assert defend["mlr_row"] == 1 and defend["units"]["CO HQ"]["card"] == "S1"


def test_phone_lines_go_on_the_map_behind_the_mlr_before_the_mission(defend, monkeypatch):
    """2.4.1B: phone lines can be set up behind the MLR before the mission begins, from the CSR 1 pool (L634)."""
    from fof import briefing, comms, state

    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: None)
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)
    monkeypatch.setattr(state, "in_setup", lambda s: True)
    defend.update(co_tac_medium="phone", lines_pool=1, mlr_row=1)
    with pytest.raises(rules.Violation, match="behind the MLR"):
        comms.cmd_line(defend, ["lay", "21"])
    comms.cmd_line(defend, ["lay", "12"])
    assert defend["cards"]["12"]["lines"] == [{"cut": False}] and defend["lines_pool"] == 0
    with pytest.raises(rules.Violation, match="pool"):
        comms.cmd_line(defend, ["lay", "13"])


def test_l639_no_map_extension_beyond_one_card_at_limited_visibility(board):
    """L639: the extension check of 8.4.5 skips a missing card at distance 2+ while visibility is limited; L827:
    unless illumination lets the trigger card or the new card be seen [9.2.1]."""
    from conftest import unit

    from fof import contact

    s = board
    s.update(sight="limited", light=2, weather=0)
    s["units"].clear()
    top = max(c["row"] for c in s["cards"].values())
    trig = f"{top - 1}2"
    s["units"]["US1"] = unit(trig)
    mg = {"unit": "MG", "type": "Weapons Team", "vof_rating": "A", "range": "V", "place": "max", "type_name": "MG"}
    assert contact._scan_direction(s, mg, trig, "Front", 3, {"place_vof": True})[1] is None
    s["cards"][trig]["illum"] = [{"top": -3, "bottom": -1}]
    assert contact._scan_direction(s, mg, trig, "Front", 3, {"place_vof": True})[1] == (top + 1, 2)
    patrol = dict(mg, place="max_los")  # without PDF: the new card itself would have to be lit, two cards out it is not
    assert contact._scan_direction(s, patrol, trig, "Front", 3, {"place_vof": False})[1] is None


def test_l640_staging_is_behind_the_mlr_and_no_call_for_fire_from_it():
    """L640: a move inside the Staging Area is no move in front of the MLR; Call for Fire is refused there [2.5]."""
    import inspect

    from fof import commands, defense

    s = {"type": "defensive", "mlr_row": 2, "cards": {"S4": {"row": 0, "column": 4, "staging": True}}}
    defense.mlr_move_check(s, {"side": "US", "type": "HQ"}, "CO HQ", "S4", "4.2.2a")
    assert "No Call for Fire from the Staging Area" in inspect.getsource(commands)


def test_l641_cease_fire_keeps_a_waiting_fpl_marker():
    """L641: Cease Fire lifts only an FPL that already fires; a waiting gun keeps its marker [7.2.4]."""
    from fof import defense

    s = {
        "units": {
            "G1": {"side": "US", "card": "13", "fpl": "left"},
            "G2": {"side": "US", "card": "13", "fpl": "right", "fpl_firing": True, "target": "24"},
        }
    }
    assert defense.fpl_lift(s, "13", [], firing_only=True) == ["G2"]
    assert s["units"]["G1"]["fpl"] == "left" and "fpl" not in s["units"]["G2"]
    assert defense.fpl_lift(s, "13", []) == ["G1"]
