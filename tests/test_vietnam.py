"""Vietnam building blocks. Synthetic boards only (no game data)."""

import copy

from conftest import card, unit


def _cleared_board(board, n):
    s = board
    s["cards"] = {f"{r}{c}": card(r, c) for r in range(1, 4) for c in range(1, 6)}
    s["pc_start"] = dict.fromkeys(s["cards"], "?")
    for i, k in enumerate(sorted(s["cards"])):
        s["cards"][k]["pc"] = None if i < n else "?"
    s["units"] = {"1/1": unit("11")}
    return s


def test_clear_min_counts_cleared_cards_anywhere(board):
    from fof import campaign

    s = _cleared_board(board, 11)
    s["objective_rules"] = {"clear_min": 12}
    ok, text = campaign.campaign_objective_status(s)
    assert not ok and "11 of 12 cards cleared" in text
    s["cards"]["35"]["pc"] = None
    assert campaign.campaign_objective_status(s)[0]


def test_clear_min_ignores_a_card_that_never_had_a_pc_marker(board):
    from fof import campaign

    s = _cleared_board(board, 12)
    del s["pc_start"]["11"]  # the Landing Zone starts without a PC marker (12.1)
    s["objective_rules"] = {"clear_min": 12}
    assert not campaign.campaign_objective_status(s)[0]


def test_cleared_cards_score_by_count_with_a_higher_rate_over_ten(board):
    from fof import campaign

    s = _cleared_board(board, 12)
    s["type"] = "offensive"
    s["objectives"] = {}
    s["campaign"] = {"xp_table": {"cleared_card": 1, "cleared_card_over": {"over": 10, "points": 2}}, "xp": 0}
    booked = []
    orig = campaign.book_xp
    campaign.book_xp = lambda s, points, text, prot: booked.append(points)
    try:
        campaign.xp_mission_end(s, [])
        campaign.xp_mission_end(s, [])  # a second attempt books no card twice
    finally:
        campaign.book_xp = orig
    assert booked == [1] * 10 + [2, 2]


# ---- helicopters: the planned assault (11.1, 11.2)
def _assault(board, steps_on_lz=0):
    s = board
    s["phase"] = "3.6"
    s["objectives"] = {"lz": "22"}
    for area, (row, col) in {"PZ": (91, 10), "IN": (93, 25), "LOITER": (96, 47), "OUT": (99, 81)}.items():
        s["cards"][area] = card(row, col, staging=True, heli_area=area)
    s["helicopters"] = {
        f"UH-1 {i}": {"type": "UH-1", "flight": (i - 1) // 4 + 1, "capacity": 3, "area": "IN" if i <= 4 else "PZ"}
        for i in range(1, 9)
    }
    s["units"] = {f"{i}/1": unit("IN" if i <= 4 else "PZ", aboard=f"UH-1 {i}") for i in range(1, 9)}
    for i in range(steps_on_lz // 3):
        s["units"][f"G{i}"] = unit("22")
    return s


def test_control_card_areas_have_no_line_to_the_map_or_to_each_other(board):
    from fof import geometry

    s = _assault(board)
    areas = ["PZ", "IN", "LOITER", "OUT"]
    for a in areas:
        for b in [k for k in s["cards"] if k != a]:
            assert not geometry.los(s, a, b)[0] and not geometry.adjacent(s, a, b)


def test_first_wave_lands_exposed_and_the_second_leaves_the_pick_up_zone(board):
    from fof import helicopter, rules

    s = _assault(board)
    prot = []
    helicopter.advance(s, prot)
    assert all(
        s["units"][f"{i}/1"]["card"] == "22" and rules.EXPOSED in s["units"][f"{i}/1"]["status"] for i in range(1, 5)
    )
    assert all("aboard" not in s["units"][f"{i}/1"] for i in range(1, 5))
    assert all(s["helicopters"][f"UH-1 {i}"]["area"] == "22" for i in range(1, 5))
    assert all(
        s["helicopters"][f"UH-1 {i}"]["area"] == "IN" and s["units"][f"{i}/1"]["card"] == "IN" for i in range(5, 9)
    )


def test_a_wave_circles_back_by_itself_until_its_troops_are_down(board):
    from fof import helicopter

    s = _assault(board, steps_on_lz=15)  # room for nobody: 15 + 3 > 16
    for turn, area in ((1, "22"), (2, "OUT"), (3, "PZ"), (4, "IN")):
        s["turn"] = turn
        if turn == 2:
            for g in [n for n in s["units"] if n.startswith("G")]:
                s["units"][g]["card"] = "11"  # the Landing Zone is free again, too late for this landing
            s["units"]["block"] = unit("22", steps=16)
        helicopter.advance(s, [])
        assert s["helicopters"]["UH-1 1"]["area"] == area and s["units"]["1/1"]["aboard"] == "UH-1 1"
        assert s["units"]["1/1"]["card"] == ("22" if area == "22" else area) or area == "22"


def test_troops_kept_on_board_disembark_in_the_next_phase_when_there_is_room(board):
    from fof import helicopter

    s = _assault(board, steps_on_lz=15)
    helicopter.advance(s, [])
    assert s["units"]["1/1"].get("aboard") == "UH-1 1"
    for g in [n for n in s["units"] if n.startswith("G")]:
        s["units"][g]["card"] = "11"
    s["turn"] = 2
    helicopter.advance(s, [])
    assert s["units"]["1/1"]["card"] == "22" and "aboard" not in s["units"]["1/1"]
    assert s["helicopters"]["UH-1 1"]["area"] == "OUT"


def test_loiter_then_land_or_abort(board):
    from fof import helicopter

    s = _assault(board)
    for n in helicopter.flight(s, 1):
        s["helicopters"][n]["order"] = "loiter"
    helicopter.advance(s, [])
    assert s["helicopters"]["UH-1 1"]["area"] == "LOITER" and s["units"]["1/1"]["card"] == "LOITER"
    s["helicopters"]["UH-1 1"]["order"] = "abort"
    s["turn"] = 2
    helicopter.advance(s, [])
    assert s["helicopters"]["UH-1 1"]["area"] == "OUT" and s["helicopters"]["UH-1 2"]["area"] == "22"


def test_passengers_are_out_of_communication(board):
    import pytest

    from fof import helicopter, rules

    s = _assault(board)
    s["units"]["HQ"] = unit("22", type="HQ")
    with pytest.raises(rules.Violation, match="out of communication"):
        helicopter.check_communication(s, "HQ", "1/1")
    helicopter.check_communication(s, "1/1", "1/1")


def test_load_respects_the_capacity_of_the_helicopter(board, monkeypatch):
    import pytest

    from fof import helicopter, rules

    s = _assault(board)
    s["units"]["9/1"] = unit(None)
    with pytest.raises(rules.Violation, match="carries 3 steps, 0 free"):
        helicopter._load(s, ["9/1", "UH-1 1"], [])
    s["units"]["1/1"].pop("aboard")
    helicopter._load(s, ["9/1", "UH-1 1"], [])
    assert s["units"]["9/1"]["aboard"] == "UH-1 1" and s["units"]["9/1"]["card"] == "IN"


def test_l777_a_step_detached_for_the_load_plan_has_the_level_of_its_team_type(board):
    from fof import helicopter, setup

    s = _assault(board)
    s["mortar_choice"] = "section"
    s["experience_pool"] = {"pools": {"section": {"Green": 4, "Line": 0, "Veteran": 2}}, "fixed": []}
    s["units"] = {"8/1": unit(None), "9/1": unit(None)}
    for n in s["units"]:
        setup.setup_levels(s, n, s["units"][n], {"--levels": "V,G,G"}, [])
    helicopter._detach(s, ["8/1", "--team=assault"], [])
    helicopter._detach(s, ["9/1", "--team=fire"], [])
    teams = {e["type"]: e for e in s["units"].values() if e["type"].endswith("Team")}
    assert teams["Assault Team"]["experience"] == "Line" and teams["Fire Team"]["experience"] == "Green"
    assert s["units"]["8/1"]["experience"] == "Line" and s["units"]["8/1"]["steps"] == 2
    assert not setup.pool_status(s)[0]  # the pool still adds up


# ---- contact: eight directions, Tunnels (CSR 5), events
def test_side_and_rear_directions_step_along_the_row_and_down(board):
    from fof import contact

    assert contact.DIRECTION["Right Side"] == (0, 1) and contact.DIRECTION["Left Side"] == (0, -1)
    assert contact.DIRECTION["Rear"] == (-1, 0) and contact.DIRECTION["Left Rear"] == (-1, -1)
    assert contact.DIRECTION["Right Rear"] == (-1, 1) and contact.DIRECTION["Front"] == (1, 0)


def test_tunnels_allow_a_card_with_other_player_units_and_the_unit_fires_there(board):
    from fof import contact

    s = board
    s["units"] = {"1/1": unit("22"), "2/1": unit("23")}
    u = {"place": "max", "vof_rating": "S", "range": "L", "type": "Squad"}
    pk = {"place_vof": True}
    assert "friendly units there" in contact.check_placement(s, u, "23", "22", pk)
    s["tunnels"] = True
    assert contact.check_placement(s, u, "23", "22", pk) is None
    e = {"vof_rating": "S"}
    assert contact.tunnel_target(s, e, "23", "22") == "23"  # Point Blank at the units on its own card
    assert contact.tunnel_target(s, e, "13", "22") == "22"  # nobody there: the triggering card as usual
    assert contact.tunnel_target(s, {"vof_rating": "A", "no_point_blank": True}, "23", "22") == "22"  # in a Bunker


def test_tunnels_event_puts_new_markers_on_cleared_cards_only(board):
    from fof import campaign, events

    s = _cleared_board(board, 3)
    prot = []
    events._enemy_tunnels(s, {"id": "tunnels", "except_cards": ["12"]}, {}, prot, "tunnels", [])
    assert s["cards"]["11"]["pc"] == "?" and s["cards"]["13"]["pc"] == "?" and s["cards"]["12"]["pc"] is None
    assert not campaign.is_cleared(s, "11") and campaign.is_cleared(s, "12")


def test_battalion_wants_progress_scores_only_with_new_cleared_cards(board):
    from fof import events

    s = _cleared_board(board, 2)
    s["campaign"] = {"xp_table": {"hq_event_star": 1}}
    events._friendly_wants_progress(s, {"clear_cards": 2, "star": True}, {}, [], "wants_progress")
    s["cards"]["13"]["pc"] = None
    prot = []
    events.progress_end(s, prot)
    assert "not met (1 of 2" in prot[0] and not s.get("xp")
    events._friendly_wants_progress(s, {"clear_cards": 1, "star": True}, {}, [], "wants_progress")
    s["cards"]["14"]["pc"] = None
    events.progress_end(s, [])
    assert [x["points"] for x in s["xp"]] == [1]


# ---- own units: grenade launchers (7.7), breakdown chart (p.56), the squad cup
def test_grenade_launcher_squad_attacks_the_adjacent_card_only(board):
    import pytest

    from fof import grenades, rules

    s = board
    s["campaign"] = {}
    s["units"] = {
        "1/1": unit("11", vof="A/S", grenade_launcher=True),
        "E1": unit("21", side="Enemy", spotted=True),
        "E2": unit("31", side="Enemy", spotted=True),
    }
    assert grenades.check_grenade(s, s["units"]["1/1"], "1/1", {"--target": "21"}) == "21"
    with pytest.raises(rules.Violation, match="limited to Close Range"):
        grenades.check_grenade(s, s["units"]["1/1"], "1/1", {"--target": "31"})
    s["units"]["1/1"]["grenade_launcher"] = False
    with pytest.raises(rules.Violation, match="only Point Blank"):
        grenades.check_grenade(s, s["units"]["1/1"], "1/1", {"--target": "21"})
    assert not grenades.jam_prone(s["units"]["1/1"])  # no Jam for grenade launchers (7.7)


def test_l779_a_launcher_squad_placed_at_close_range_also_attempts_a_grenade_attack(board):
    import pytest

    from fof import contact, rules

    s = board
    s["campaign"] = {}
    s["units"] = {"1/1": unit("11"), "E1": unit("21", side="Enemy", grenade_ranged=True, experience="Veteran")}
    e, c = s["units"]["E1"], s["cards"]["11"]
    with pytest.raises(rules.Violation, match="draw 3 cards"):
        contact._launcher_opening_attack(s, e, "E1", "11", {}, c, ["1/1"], [])
    prot = []
    contact._launcher_opening_attack(s, e, "E1", "11", {"--grenade": "no"}, c, ["1/1"], prot)
    assert c.get("grenade_miss") and "Grenade Miss" in prot[0]
    contact._launcher_opening_attack(s, e, "E1", "11", {"--grenade": "yes"}, c, ["1/1"], prot)
    assert s["units"]["1/1"].get("grenade")


def _mission_setup():
    """The setup of the mission the game was played with; mission data are not part of every copy."""
    import json
    import pathlib

    import pytest

    f = pathlib.Path(__file__).resolve().parents[1] / "vietnam" / "setup_vietnam_m1.json"
    if not f.exists():
        pytest.skip("mission setup vietnam/setup_vietnam_m1.json not in this copy")
    return json.loads(f.read_text(encoding="utf-8"))


def test_l781_launcher_squads_of_the_cup_carry_no_b40():
    from fof import vehicles

    m = _mission_setup()
    cup = m["squad_cup"]["counters"]
    squad = next(
        u
        for p in m["packages"].values()
        for q in (p if isinstance(p, list) else [p])
        for u in q.get("units", [])
        if u["unit"] == "VC Squad"
    )
    for no, shots in (("3", 1), ("6", 1), ("8", 0), ("9", 0)):
        e = dict(squad, **{k: v for k, v in cup[no].items() if k != "name"})
        assert vehicles.asset_shots(e) == shots


def test_l782_a_launcher_squad_is_at_capable_out_to_close_range(board):
    from fof import helicopter, vehicles

    s = board
    e = unit("12", side="Enemy", grenade_launcher=True, experience="Veteran")
    s["units"] = {"E1": e}
    assert vehicles.weapon(e) == "40mm Grenade Launcher" and vehicles.at_capable(e)
    assert vehicles.gunnery("40mm Grenade Launcher", 0) == 0 and vehicles.gunnery("40mm Grenade Launcher", 1) == 1
    assert vehicles.gunnery("40mm Grenade Launcher", 2) is None
    assert helicopter.under_fire(s, "11")[1] == ["E1"]
    assert "E1: 40mm Grenade Launcher +1" == helicopter._shooter_text(s, "E1", "11")
    prot = []
    vehicles.use_shot(s, "E1", e, prot)
    assert "not tracked" in prot[0]
    e["card"] = "13"
    assert helicopter.under_fire(s, "11")[1] == []  # in LOS, but two cards away: no gunnery value
    plain = unit("12", side="Enemy")
    assert not vehicles.at_capable(plain)


def test_generic_teams_take_the_vof_of_the_campaign_chart(board):
    from fof import combat

    parent = unit("11", vof="A/S", lat_vof={"Fire Team": "A/S"})
    assert combat.new_lat(parent, "Fire Team", "1/1")["vof_rating"] == "A/S"
    assert combat.new_lat(parent, "Assault Team", "1/1")["vof_rating"] == "A"
    assert combat.new_lat(unit("11"), "Fire Team", "1/1")["vof_rating"] == "S"
    # L785: a team keeps the chart of its squad, so a Litter Team rallied to a Fire Team is A/S as well
    litter = combat.new_lat(parent, "Litter Team", "1/1")
    assert litter["vof_rating"] is None and litter["lat_vof"] == {"Fire Team": "A/S"}
    combat.set_lat_values(litter, "Fire Team")
    assert litter["vof_rating"] == "A/S"
    assert "lat_vof" not in combat.new_lat(unit("11"), "Litter Team", "1/1")


def test_cup_draw_asks_for_the_drawn_counters_and_refuses_one_in_play(board):
    import pytest

    from fof import contact, rules

    s = board
    s["squad_cup"] = {
        "type": "VC Squad",
        "counters": {"1": {"name": "VC 1/VC", "vof_rating": "S"}, "5": {"name": "VC 5/VC", "vof_rating": "A/S"}},
    }
    units = [{"type_name": "VC Squad"}, {"type_name": "VC RPG Team"}, {"type_name": "VC Squad"}]
    with pytest.raises(rules.Violation, match="Draw 2 VC Squad counters"):
        contact.cup_draw(s, units, {})
    got = contact.cup_draw(s, units, {"--cup": "5,1"})
    assert got[0]["name"] == "VC 5/VC" and got[2]["name"] == "VC 1/VC" and 1 not in got
    s["units"]["VC 5/VC"] = unit("21", side="Enemy")
    with pytest.raises(rules.Violation, match="from the cup"):
        contact.cup_draw(s, units[:1], {"--cup": "5"})


def test_81mm_section_breaks_into_two_mortar_teams_after_a_generic_team(board):
    from fof import combat, rules

    s = board
    s["campaign"] = {}
    team = {"type": "Weapons Team", "vof_rating": "G!", "range": "C-V", "mortar": True, "fire_team_side": True}
    s["reserve_units"] = {"1/81mm TM": dict(team), "2/81mm TM": dict(team)}
    s["units"] = {
        "81mm Sec": unit(
            "11", vof="H", rng="C-V", type="Weapons Team", breakdown="mtr_sec_vn", ammo={"type": "MTR", "points": 3}
        )
    }
    sec = s["units"]["81mm Sec"]
    assert not combat.breakdown_step(s, "81mm Sec", "F", [])  # first step hit: a generic Fire Team (p.56)
    sec["steps"] = 2
    assert combat.breakdown_step(s, "81mm Sec", "F", [])
    first = s["units"]["1/81mm TM"]
    assert rules.FIRE_TEAM_SIDE in first["status"] and first["ammo"]["points"] == 3
    sec["steps"] = 1
    assert combat.breakdown_step(s, "81mm Sec", None, [])
    assert "81mm Sec" not in s["units"] and s["units"]["2/81mm TM"]["ammo"]["points"] == 3


def test_l806_last_step_of_the_81mm_section_takes_the_lowest_free_team_counter(board):
    from fof import combat

    s = board
    s["campaign"] = {}
    team = {"type": "Weapons Team", "vof_rating": "G!", "range": "C-V", "mortar": True, "fire_team_side": True}
    s["reserve_units"] = {"1/81mm TM": dict(team), "2/81mm TM": dict(team)}
    s["units"] = {
        "81mm Sec": unit(
            "11", vof="H", rng="C-V", type="Weapons Team", breakdown="mtr_sec_vn", ammo={"type": "MTR", "points": 3}
        )
    }
    s["units"]["81mm Sec"]["steps"] = 1  # the other two steps became a Casualty and a Paralyzed Team
    assert combat.breakdown_step(s, "81mm Sec", None, [])
    assert "1/81mm TM" in s["units"] and "2/81mm TM" not in s["units"]


# ---- MEDEVAC LZ (5.1.7) and the Vietnam casualty points (p.13)
def test_captured_casualties_score_their_own_line_and_uncaptured_ones_theirs(board):
    from fof import campaign

    s = board
    s["campaign"] = {"xp_table": {"captured_casualty_step": 2, "uncaptured_casualty_step": 1}}
    assert campaign.captured_points(s) == 2
    campaign.xp_uncaptured(s, 3, "21", [])
    assert [x["points"] for x in s["xp"]] == [3]
    s["campaign"] = {"xp_table": {"enemy_casualty_step": 1}}
    assert campaign.captured_points(s) == 1
    campaign.xp_uncaptured(s, 3, "21", [])  # other campaigns have no such line
    assert len(s["xp"]) == 1


def test_medevac_lz_needs_a_command_side_hq_or_staff_unit(board):
    from fof import phase, rules

    s = board
    s["units"] = {"1/1": unit("22"), "CO XO": unit("22", type="Staff", rank=2, vof=None)}
    assert phase.medevac_staff(s, "22") == ["CO XO"]
    s["units"]["CO XO"]["status"].append(rules.FIRE_TEAM_SIDE)
    assert phase.medevac_staff(s, "22") == []


def test_experience_pool_counts_the_steps_of_the_chosen_option(board):
    import pytest

    from fof import rules, setup

    s = board
    s["mortar_choice"] = "section"
    s["experience_pool"] = {"pools": {"section": {"Green": 1, "Line": 1, "Veteran": 2}}, "fixed": ["CO HQ"]}
    s["units"] = {"1/1": unit(None), "1/W/1": unit(None, steps=1), "CO HQ": unit(None, steps=1, type="HQ")}
    assert setup.pool_status(s)[0]  # nothing distributed yet
    prot = []
    setup.setup_levels(s, "1/1", s["units"]["1/1"], {"--levels": "V,V,L"}, prot)
    assert s["units"]["1/1"]["experience"] == "Veteran" and "Veteran 2/2" in prot[0]
    setup.setup_levels(s, "1/W/1", s["units"]["1/W/1"], {"--levels": "g"}, prot)
    assert not setup.pool_status(s)[0]
    with pytest.raises(rules.Violation, match="fixed experience"):
        setup.setup_levels(s, "CO HQ", s["units"]["CO HQ"], {"--levels": "V"}, prot)
    with pytest.raises(rules.Violation, match="3 level"):
        setup.setup_levels(s, "1/1", s["units"]["1/1"], {"--levels": "V,V"}, prot)


# ---- B40/RPG as an asset weapon of the enemy
def _rpg_board(board):
    s = board
    s["campaign"] = {}
    s["units"] = {
        "1/1": unit("11"),
        "VC 1/VC": unit("21", side="Enemy", target="11", asset_weapon={"type": "B40/RPG", "shots": 1}),
        "VC 1/RPG": unit(
            "21", side="Enemy", vof="S", rng="C", steps=1, type="Weapons Team", target="11", fire_team_side=True,
            asset_weapon={"type": "B40/RPG", "shots": 1},
        ),
    }  # fmt: skip
    return s


def test_asset_weapon_is_fired_along_the_own_pdf_at_close_range_only(board):
    from fof import enemy

    s = _rpg_board(board)
    assert enemy.asset_weapon_target(s, "VC 1/VC") == "11"
    s["units"]["VC 1/VC"]["card"] = "31"  # two cards away: out of the B40's range
    assert enemy.asset_weapon_target(s, "VC 1/VC") is None
    s["units"]["VC 1/RPG"]["asset_weapon"]["shots"] = 0
    assert enemy.asset_weapon_target(s, "VC 1/RPG") is None


def test_rpg_team_flips_to_its_fire_team_side_after_the_last_shot(board):
    from fof import enemy, rules

    s = _rpg_board(board)
    e = s["units"]["VC 1/RPG"]
    ctx = enemy.EnemyActionCtx(n="VC 1/RPG", e=e, a="grenade attack", action="Grenade Attack", o={}, prot=[])
    ctx.asset_shot = "11"
    assert enemy._grenade_target_card(s, ctx, False, False, "11") == "11"
    assert e["asset_weapon"]["shots"] == 0 and rules.FIRE_TEAM_SIDE in e["status"]
    squad = s["units"]["VC 1/VC"]
    ctx = enemy.EnemyActionCtx(n="VC 1/VC", e=squad, a="grenade attack", action="Grenade Attack", o={}, prot=[])
    ctx.asset_shot = "11"
    enemy._grenade_target_card(s, ctx, False, False, "11")
    assert squad["asset_weapon"]["shots"] == 0 and rules.FIRE_TEAM_SIDE not in squad["status"]


def test_advance_heads_for_the_landing_zone_and_asks_on_a_tie(board, monkeypatch):
    import pytest

    from fof import enemy, rules

    s = board
    s["no_staging"] = True
    s["objectives"] = {"lz": "22"}
    s["units"] = {"E": unit("32", side="Enemy")}
    moves = []
    monkeypatch.setattr(enemy, "move_enemy", lambda s, n, target, prot, **kw: moves.append(target))
    ctx = enemy.EnemyActionCtx(n="E", e=s["units"]["E"], a="advance straight ahead", action="Advance", o={}, prot=[])
    enemy._enemy_advance(s, ctx)
    assert moves == ["22"]
    s["units"]["E"]["card"] = "22"
    with pytest.raises(rules.Violation, match="draw the activity result again"):
        enemy._enemy_advance(s, ctx)


def test_mortars_do_not_fire_from_terrain_the_campaign_bans(board):
    from fof import fire

    s = board
    s["units"] = {"60mm TM": unit("11", vof="G", rng="C-L", steps=1, type="Weapons Team", mortar=True)}
    s["cards"]["11"]["terrain"] = "Jungle"
    assert fire.fire_position_forbidden(s, s["units"]["60mm TM"]) is None
    s["no_mortar_fire_from"] = ["Jungle"]
    assert "Jungle" in fire.fire_position_forbidden(s, s["units"]["60mm TM"])
    s["cards"]["11"]["terrain"] = "Rice Paddy"
    assert fire.fire_position_forbidden(s, s["units"]["60mm TM"]) is None


# ---- helicopter in direct support (11.1.1): the Ammo Resupply event
def test_resupply_helicopter_flies_only_on_activate_orders_and_lands_on_smoke(board, monkeypatch):
    import pytest

    from fof import commands, helicopter, rules

    s = _assault(board)
    s["co_hq"], s["active_hq"] = "CO HQ", "CO HQ"
    s["units"]["CO HQ"] = unit("22", type="HQ", steps=1)
    s["units"]["MG"] = unit("22", type="Weapons Team", steps=1, ammo={"type": "MG", "points": 1})
    s["helicopters"] = {}
    monkeypatch.setattr(commands, "pay_commands", lambda s, hq, cost, rule: None)
    with pytest.raises(rules.Violation, match="--ammo=MG"):
        helicopter.resupply(s, {"ammo": 4}, {}, [])
    helicopter.resupply(s, {"ammo": 4}, {"--ammo": "MG"}, [])
    h = s["helicopters"]["UH-1 R1"]
    helicopter.advance(s, [])
    assert h["area"] == "PZ"  # on the ground it waits for the order
    helicopter._activate(s, ["UH-1 R1"], [])
    helicopter.advance(s, [])
    assert h["area"] == "IN"
    s["turn"] = 2
    with pytest.raises(rules.Violation, match="coloured smoke"):
        helicopter._activate(s, ["UH-1 R1", "--lz=22"], [])
    s["cards"]["22"].update(helicopter=True, pyro=["Yellow Smoke"])
    helicopter._activate(s, ["UH-1 R1", "--lz=22"], [])
    helicopter.advance(s, [])
    assert h["area"] == "22" and s["cards"]["22"]["ammo"] == {"MG": 4} and "cargo" not in h
    s["turn"] = 3
    s["cards"]["22"]["casualties"] = 2
    helicopter.advance(s, [])  # fuel: it leaves with the casualties of its card, activated or not
    assert h["area"] == "OUT" and s["cards"]["22"]["casualties"] == 0 and s["evacuated"] == 2


def test_resupply_helicopter_without_a_marked_lz_goes_to_loiter_then_outbound(board):
    from fof import helicopter

    s = _assault(board)
    s["helicopters"] = {"UH-1 R1": {"type": "UH-1", "flight": 0, "capacity": 3, "area": "IN", "direct": True}}
    helicopter.advance(s, [])
    assert s["helicopters"]["UH-1 R1"]["area"] == "LOITER"
    helicopter.advance(s, [])
    assert s["helicopters"]["UH-1 R1"]["area"] == "OUT"
    helicopter.advance(s, [])
    assert s["helicopters"]["UH-1 R1"]["area"] == "PZ"


def test_replacement_text_names_the_veteran_steps_that_leave_first():
    from fof import campaign

    k = {"replacement_green": 6, "veteran_per_casualties": 4, "veteran_steps_removed": 2, "replacement_note": "CSR 3"}
    text = campaign.replacement_text(k, 8)
    assert text.startswith("first remove 2 Veteran steps") and "at most 6 Green plus 2 Veteran" in text
    assert "first remove" not in campaign.replacement_text({"replacement_green": 2}, 0)


def test_b40_makes_a_squad_at_capable_until_the_shot_is_gone(board):
    from fof import rules, vehicles

    e = unit("21", side="Enemy", asset_weapon={"type": "B40/RPG", "shots": 1, "chart": "RPG2 / B40"})
    assert vehicles.weapon(e) == "RPG2 / B40" and vehicles.at_capable(e)
    prot = []
    vehicles.use_shot(board, "VC 1/VC", e, prot)
    assert not vehicles.at_capable(e) and vehicles.weapon(e) is None
    team = unit("21", side="Enemy", steps=1, type="Weapons Team", fire_team_side=True,
                asset_weapon={"type": "B40/RPG", "shots": 1, "chart": "RPG2 / B40"})  # fmt: skip
    vehicles.use_shot(board, "VC 1/RPG", team, prot)
    assert rules.FIRE_TEAM_SIDE in team["status"]


# ---- landing under fire (11.1.5) and the results for aircraft (10.7)
def _hot_lz(board):
    s = _assault(board)
    s["units"]["VC 1/VC"] = unit(
        "32", side="Enemy", asset_weapon={"type": "B40/RPG", "shots": 1, "chart": "RPG2 / B40"}
    )
    return s


def test_landing_under_fire_holds_the_troops_until_the_result_is_booked(board):
    import pytest

    from fof import helicopter, rules

    s = _hot_lz(board)
    prot = []
    helicopter.advance(s, prot)
    assert s["helicopters"]["UH-1 1"]["holding"] and s["units"]["1/1"]["aboard"] == "UH-1 1"
    assert any(line.startswith("WATCH helicopters under fire on 22") and "VC 1/VC" in line for line in prot)
    with pytest.raises(rules.Violation, match="First book the fire"):
        helicopter.advance(s, [])
    helicopter._result(s, ["UH-1 1", "ok"], [])
    assert s["units"]["1/1"]["card"] == "22" and "aboard" not in s["units"]["1/1"]


def test_aircraft_results_abort_damage_and_crash(board):
    from fof import helicopter

    s = _hot_lz(board)
    s["campaign"] = {}
    helicopter.advance(s, [])
    helicopter._result(s, ["UH-1 1", "undamaged"], [])
    assert s["helicopters"]["UH-1 1"]["area"] == "LOITER" and s["units"]["1/1"]["card"] == "LOITER"
    helicopter._result(s, ["UH-1 2", "damaged"], [])
    assert s["helicopters"]["UH-1 2"]["area"] == "OUT" and s["units"]["2/1"]["aboard"] == "UH-1 2"
    helicopter._result(s, ["UH-1 3", "crashed"], [])
    assert "UH-1 3" not in s["helicopters"] and "3/1" not in s["units"]
    assert s["cards"]["22"]["casualties"] == 4 and s["cards"]["22"]["heli_wrecks"] == 1  # with the crew step
    helicopter._result(s, ["UH-1 4", "autorotate"], [])
    teams = [n for n, e in s["units"].items() if e.get("crew_hit_open")]
    assert "4/1" not in s["units"] and len(teams) == 4  # three passenger steps and the crew step
    assert all(s["units"][n]["card"] == "22" and s["units"][n]["area"] != "open" for n in teams)
    assert s["cards"]["22"]["heli_wrecks"] == 2
    for n in teams:
        s["units"][n].pop("crew_hit_open")
    s["turn"] = 2
    s["units"].pop("VC 1/VC")
    helicopter.advance(s, [])  # the damaged helicopter lands in the Pick-Up Zone for good, its squad gets off
    assert s["helicopters"]["UH-1 2"]["area"] == "PZ" and s["helicopters"]["UH-1 2"]["capacity"] == 0
    assert s["units"]["2/1"]["card"] == "PZ" and "aboard" not in s["units"]["2/1"]


# ---- Secondary LZ (11.1.3, 4.2.1l): a flight is sent to another card under coloured smoke
def test_a_flight_lands_on_a_secondary_lz_under_coloured_smoke(board):
    import pytest

    from fof import helicopter, rules

    s = _assault(board)
    with pytest.raises(rules.Violation, match="coloured smoke"):
        helicopter._order(s, ["1", "--lz=23"], [], "land")
    s["cards"]["23"].update(helicopter=True, pyro=["Green Smoke"])
    prot = []
    helicopter._order(s, ["1", "--lz=23"], prot, "land")
    assert "Secondary LZ 23" in prot[0]
    helicopter.advance(s, [])
    assert {s["units"][f"{i}/1"]["card"] for i in range(1, 5)} == {"23"}
    assert any("Landing Zone 23" in line for line in helicopter.status_lines(s))
    s["turn"] = 2
    helicopter.advance(s, [])  # they take off from the Secondary LZ like from the planned one
    assert {s["helicopters"][f"UH-1 {i}"]["area"] for i in range(1, 5)} == {"OUT"}


# ---- Fall Back event of mission 1: to the nearest map edge, away from the US units
def test_fall_back_event_moves_towards_the_closest_edge_away_from_the_us_units(board):
    import pytest

    from fof import events, rules

    s = board
    s["cards"] = {f"{r}{c}": card(r, c) for r in range(1, 6) for c in range(1, 6)}
    s["event_units"] = []
    s["units"] = {"1/1": unit("33")}
    for n, k in {"VC 1/VC": "34", "VC 2/VC": "44", "VC 3/VC": "35", "VC 4/VC": "32"}.items():
        s["units"][n] = unit(k, side="Enemy")
    s["units"]["VC 4/VC"]["status"] = ["Pinned"]
    ev = {"id": "fall_back", "edge": True}
    with pytest.raises(rules.Violation, match="Fall Back of VC 2/VC: 45, 54 are equally close"):
        events._enemy_fall_back(copy.deepcopy(s), ev, {}, [], "fall_back", False)
    prot = []
    events._enemy_fall_back(s, ev, {"--to": "VC 2/VC:54"}, prot, "fall_back", False)
    where = {n: e["card"] for n, e in s["units"].items()}
    assert where == {"1/1": "33", "VC 1/VC": "35", "VC 2/VC": "54", "VC 3/VC": "35", "VC 4/VC": "32"}
    assert any(line.startswith("VC 3/VC is at the map edge, stays") for line in prot)


def test_take_off_under_vof_holds_the_arrivals_until_the_result_is_booked(board):
    import pytest

    from fof import helicopter, rules

    s = _assault(board)
    helicopter.advance(s, [])  # flight 1 lands on 22, flight 2 leaves the Pick-Up Zone
    s["turn"] = 2
    s["units"]["VC 1/VC"] = unit("21", side="Enemy", target="22", vof_rating="S", range="L")
    prot = []
    helicopter.advance(s, prot)
    assert any(line.startswith("WATCH UH-1 1, UH-1 2, UH-1 3, UH-1 4 take off from 22 under VOF") for line in prot)
    assert s["helicopters"]["UH-1 1"]["area"] == "22" and s["helicopters"]["UH-1 5"]["area"] == "IN"
    with pytest.raises(rules.Violation, match="First book the fire"):
        helicopter.check_held(s)
    for i in (1, 2, 3):
        helicopter._result(s, [f"UH-1 {i}", "ok"], [])
    assert s["helicopters"]["UH-1 5"]["area"] == "IN"  # still waiting for the last take-off
    helicopter._result(s, ["UH-1 4", "crashed"], [])
    assert s["helicopters"]["UH-1 1"]["area"] == "OUT" and "UH-1 4" not in s["helicopters"]
    areas = [s["helicopters"][f"UH-1 {i}"]["area"] for i in (5, 6, 7, 8)]
    assert areas == ["22", "22", "22", "LOITER"]  # the wreck takes one of the four places on the Landing Zone
    helicopter._result(s, ["UH-1 5", "ok"], [])  # the landing under fire: Missed, the squad gets off
    assert s["units"]["5/1"]["card"] == "22"
    with pytest.raises(rules.Violation, match="no fire to book"):
        helicopter._result(s, ["UH-1 5", "ok"], [])


def test_retreat_without_a_staging_area_goes_to_any_adjacent_card(board):
    from fof import phase

    s = board
    s["units"] = {"P 1": unit("12", type="Paralyzed Team"), "VC 1/VC": unit("22", side="Enemy", target="12")}
    assert phase.retreat_cards(s, s["units"]["P 1"]) == []  # row 1: no card towards the own edge
    s["no_staging"] = True
    assert phase.retreat_cards(s, s["units"]["P 1"]) == ["11", "13", "21", "23"]  # not 22 (enemy), not 12 itself
    # L801 [RULE 3.5.2 p.16]: with a Landing Zone the retreat heads for it
    s["air_assault"] = {"lz": "32"}
    assert phase.retreat_cards(s, s["units"]["P 1"]) == ["21", "23"]  # only the cards closer to the Landing Zone
    s["units"]["P 1"]["card"] = "32"  # on the Landing Zone itself: any adjacent card as before
    assert "22" not in phase.retreat_cards(s, s["units"]["P 1"]) and len(phase.retreat_cards(s, s["units"]["P 1"])) > 2


def test_the_briefing_names_the_cleared_cards_of_a_clear_min_objective(board):
    from fof import briefing

    s = board
    s["objective_rules"] = {"clear_min": 12}
    s["campaign"] = {"attempt": 1, "attempts_max": 2}
    s["max_turns"] = 10
    text = briefing.objective_status(s)
    assert "of 12 cards cleared" in text and "objective open" in text and "eliminate" not in text


def _no_side_board(board, enemy_card, us_cards):
    s = board
    s["phase"] = "3.4.2"
    s["no_enemy_side"] = True
    s["units"] = {"E1": unit(enemy_card, side="Enemy", spotted=True)}
    for i, k in enumerate(us_cards):
        s["units"][f"{i + 1}/1"] = unit(k)
    return s


def test_l783_without_an_enemy_side_a_fall_back_leads_away_from_the_closest_us_units(board):
    import pytest

    from fof import enemy, rules

    # the unit on the left edge, US units to its right and diagonally below: every side away from them is off the map
    s = _no_side_board(board, "21", ["22", "12"])
    sides = enemy.fall_back_sides(s, s["units"]["E1"])
    assert {k: sorted(v) for k, v in sides.items()} == {"12, 22": [(2, 0), (3, 0), (3, 1)]}  # L786: both together
    with pytest.raises(rules.Violation, match="off-map has priority 1"):
        enemy.cmd_enemy_action(s, ["E1", "Fall Back", "--target=31"])
    import types

    ctx = types.SimpleNamespace(n="E1", e=s["units"]["E1"], o={"--target": "off-map"}, prot=[], a="fall back")
    enemy._enemy_fall_back(s, ctx)
    assert "E1" not in s["units"] or s["units"]["E1"].get("card") not in s["cards"]
    assert any("K120" in line for line in ctx.prot)


def test_l783_in_the_middle_of_the_map_the_far_side_cards_are_the_candidates(board):
    import pytest

    from fof import enemy, rules

    s = _no_side_board(board, "22", ["12"])  # US straight below: the three cards of the row above
    e = s["units"]["E1"]
    positions = enemy.fall_back_sides(s, e)["12"]
    assert sorted(positions) == [(3, 1), (3, 2), (3, 3)]
    assert enemy.fall_back_offmap(s, e, positions) is None
    best = enemy.fall_back_candidates(s, e, positions)  # priorities 2 and 3 choose among the three
    assert best and set(best) <= {"31", "32", "33"}
    with pytest.raises(rules.Violation, match="away from the US units"):
        enemy.cmd_enemy_action(s, ["E1", "Fall Back", "--target=21"])


def test_l783_equally_close_us_cards_with_different_results_leave_the_direction_to_a_draw(board):
    import pytest

    from fof import enemy, rules

    s = _no_side_board(board, "22", ["12", "32"])  # below and above: one side each
    with pytest.raises(rules.Violation, match="--away=<US card>"):
        enemy.cmd_enemy_action(s, ["E1", "Fall Back"])
    with pytest.raises(rules.Violation, match="away from the US units"):
        enemy.cmd_enemy_action(s, ["E1", "Fall Back", "--away=12", "--target=11"])


def test_l783_a_mission_with_an_enemy_side_keeps_the_row_towards_the_enemy_edge(board):
    from fof import enemy

    s = _no_side_board(board, "21", ["22", "12"])
    del s["no_enemy_side"]
    e = s["units"]["E1"]
    assert enemy.fall_back_sides(s, e) is None
    assert sorted(enemy.fall_back_candidates(s, e)) == ["31", "32"]


def test_l784_mortar_teams_carry_the_g_rating_the_tool_reads(board):
    from fof import grenades

    setup = _mission_setup()

    def ratings(x):
        if isinstance(x, dict):
            if "vof_rating" in x:
                yield x["vof_rating"]
            for v in x.values():
                yield from ratings(v)
        elif isinstance(x, list):
            for v in x:
                yield from ratings(v)

    assert "G!" not in set(ratings(setup))
    assert setup["units"]["60mm TM"]["vof_rating"] == "G"
    s = board
    s["campaign"] = {}
    s["units"] = {"60mm TM": dict(setup["units"]["60mm TM"], card="11", area="open", status=[], target=None)}
    s["units"]["E1"] = unit("22", side="Enemy", spotted=True)
    assert grenades.check_grenade(s, s["units"]["60mm TM"], "60mm TM", {"--target": "22"}) == "22"


def test_l786_several_equally_close_us_cards_set_one_direction_away_from_all_of_them(board):
    import pytest

    from fof import enemy, rules

    # US units below left, below, below right and to the right: together that leads straight up
    s = _no_side_board(board, "22", ["11", "12", "13", "23"])
    sides = enemy.fall_back_sides(s, s["units"]["E1"])
    assert {k: sorted(v) for k, v in sides.items()} == {"11, 12, 13, 23": [(3, 1), (3, 2), (3, 3)]}
    with pytest.raises(rules.Violation, match="away from the US units"):
        enemy.cmd_enemy_action(s, ["E1", "Fall Back", "--target=21"])


def test_l788_an_enemy_launcher_squad_makes_its_grenade_attack_along_the_pdf_at_close_range(board):
    import pytest

    from fof import enemy, rules

    s = board
    s["campaign"] = {}
    s["units"] = {
        "1/1": unit("12"),
        "2/1": unit("13"),
        "E1": unit("11", side="Enemy", spotted=True, grenade_launcher=True, grenade_ranged=True, target="12"),
    }
    e = s["units"]["E1"]
    ctx = enemy.EnemyActionCtx(a="grenade attack", action="Grenade Attack", e=e, n="E1", o={})
    mode, grenade_pb, g_without_pdf, rg = enemy._grenade_mode(s, ctx)
    assert (mode, grenade_pb, bool(rg), ctx.launcher) == ("grenade", False, False, True)
    one = s["units"].pop("1/1")  # nobody on the card in between any more
    e["target"] = "13"  # two cards away: launchers reach Close Range only (7.7)
    ctx = enemy.EnemyActionCtx(a="grenade attack", action="Grenade Attack", e=e, n="E1", o={})
    with pytest.raises(rules.Violation, match="chart alternative is 'Concentrate Fire'"):
        enemy._grenade_mode(s, ctx)
    s["units"]["1/1"] = one
    e["target"], e["grenade_launcher"] = "12", False  # an ordinary squad at range has no Grenade Attack
    ctx = enemy.EnemyActionCtx(a="grenade attack", action="Grenade Attack", e=e, n="E1", o={})
    with pytest.raises(rules.Violation, match="chart alternative is 'Concentrate Fire'"):
        enemy._grenade_mode(s, ctx)


def test_l789_heli_result_books_the_shot_of_the_reaction_fire_drawn_by_hand(board):
    from fof import helicopter, rules, vehicles

    s = _assault(board)
    name = next(iter(s["helicopters"]))
    h = s["helicopters"][name]
    h.update(area="22", holding=True)  # landed on the LZ under fire, troops still on board
    s["units"]["E1"] = unit(
        "11", side="Enemy", spotted=True, asset_weapon={"type": "B40/RPG", "shots": 1, "chart": "RPG2 / B40"}
    )
    prot = []
    helicopter._result(s, [name, "ok", "--shooter=E1"], prot)
    assert s["units"]["E1"]["asset_weapon"]["shots"] == 0 and vehicles.moved_fired(s["units"]["E1"])
    assert rules.MOVED_FIRED in s["units"]["E1"]["status"]


def test_l793_steps_converted_by_captors_without_prisoners_are_captured_in_the_same_segment(board):
    from fof import phase

    s = board
    s["take_prisoners"] = {"US": False, "Enemy": False}
    s["campaign"] = {"xp_table": {"captured_casualty_step": 2, "uncaptured_casualty_step": 1}}
    s["units"]["E P"] = unit("22", side="Enemy", type="Paralyzed Team", steps=1, vof=None)
    s["units"]["1/1"] = unit("22")
    prot = []
    phase.check_capture(s, prot)
    assert "E P" not in s["units"] and not s["cards"]["22"].get("casualties_enemy")
    assert sum(x["points"] for x in s["xp"]) == 2 and any("captured" in p for p in prot)


def test_l794_a_rallied_team_is_the_generic_fire_team_without_grenade_launcher():
    from fof import combat, grenades

    e = unit("22", type="Litter Team", steps=1, vof=None)
    e.update(grenade_launcher=True, lat_vof={"Fire Team": "A/S"})
    e["type"] = "Fire Team"
    combat.set_lat_values(e, "Fire Team")
    assert (e["vof_rating"], e["range"]) == ("A/S", "C") and not grenades.grenade_launcher(e)


def test_l795_set_gives_a_unit_the_vof_of_its_generic_fire_team(board, monkeypatch):
    from fof import combat, setup, state

    s = board
    s["units"]["W"] = unit("22", type="Litter Team", steps=1, vof=None)
    monkeypatch.setattr(state, "save_state", lambda *a, **k: None)
    setup.cmd_values(s, ["W", "lat_vof=A/S", "--reason=breakdown chart"])
    combat.set_lat_values(s["units"]["W"], "Fire Team")
    assert (s["units"]["W"]["vof_rating"], s["units"]["W"]["range"]) == ("A/S", "C")
