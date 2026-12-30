"""Worked examples of the rulebook (Series Rules 3rd Ed.), part D: 2.8.2, 4.2, 5.1.6, 6.4.2, 6.5.2, 7.2.2, 7.3.2, 8.5,
8.14, 9.0, 9.3, 10.6, 10.7, 11.1.5 and 11.2.1. Each test rebuilds the situation of the example on the synthetic board and
checks the result of the tool against the example. "forward" is row +1; column +1 is to the right."""

import pytest
from conftest import _hq_board, card, german, unit

from fof import combat, commands, comms, enemy, fire, helicopter, rules, state, vehicles

SEDAN = {"Open Fields": {"vehicles": True}}


def rows(s, a, b):
    return [v for _label, v in vehicles.at_rows(s, a, b)]


def vehicle(card_id, chart, side="US", vof="H", **extra):
    return unit(card_id, side=side, vof=vof, rng="V", type="Vehicle", vehicle=chart, **{"steps": 2, **extra})


# ---------------------------------------------------------------- 10.6, 10.7 AT Combat


@pytest.fixture
def lane(b36):
    """b36 with four rows: Very Long Range fits on the board."""
    b36["cards"].update({f"4{c}": card(4, c) for c in (1, 2, 3)})
    b36["terrain_catalog"] = dict(SEDAN)
    return b36


def test_at_combat_example_1_88mm_brews_up_a_moving_sherman(lane):
    """[RULE 10.7 p.75, Example 1] 88mm at Long Range -3, Sherman +0, open +0, moving +1 = -2; AT number 1: -1."""
    s = lane
    s["units"]["M4"] = vehicle("12", "M4 Sherman 75mm", in_motion=True)
    s["units"]["88"] = german("32", steps=1, type="Weapons Team", at_weapon="88mm FLAK")
    assert rows(s, "88", "M4") == [-3, 0, 0, 1]
    vehicles.at36(s)
    prot = []
    vehicles.queue_at(s, "88", "M4", prot, "reaction", reaction=True)
    vehicles.cmd_at(s, ["1"])
    assert "M4" not in s["units"] and s["cards"]["12"]["casualties"] == 2
    assert any(x.get("wreck") for x in s["cards"]["12"]["external"])  # Burning Wreck


def test_at_combat_example_2_pershing_and_its_quick_shot(lane):
    """[RULE 10.7 p.75, 10.6.1, Example 2] M26 at Very Long Range -2, SU-76M +0, Rocky +1, Move and Fire +3 = +2; AT
    number 2: 4, Pinned and a Quick Shot; the second shot with -1 more (Pinned): 9 + 1 = 10, missed."""
    s = lane
    s["cards"]["42"].update(terrain="Rocky", cc=1)
    s["units"]["M26"] = vehicle("12", "M26 Pershing 90mm", in_motion=True, status=[rules.ACTIVATED])
    s["units"]["SU"] = vehicle("42", "SU-76M", side="Enemy", status=[rules.MOVED_FIRED])
    assert rows(s, "M26", "SU") == [-2, 0, 1, 3]
    vehicles.at36(s)
    vehicles.queue_at(s, "M26", "SU", [], "at")
    vehicles.cmd_at(s, ["2"])
    assert state.pinned(s["units"]["SU"])
    vehicles.cmd_at(s, ["again"])
    assert sum(rows(s, "M26", "SU")) == 1
    vehicles.cmd_at(s, ["9"])
    assert "SU" in s["units"] and vehicles.moved_fired(s["units"]["M26"]) and not vehicles.at36(s)["queue"]


def test_at_combat_example_3_hmg_against_a_landing_helicopter():
    """[RULE 10.7 p.75, Example 3] heavy MG at Long Range +1, moving +1, AT number 2: 4, the landing is aborted."""
    assert vehicles.gunnery(".50 Cal HMG", 2) + 0 + 0 + 1 + 2 == 4


def test_at_combat_example_3_the_undamaged_helicopter_loiters_with_its_troops(board):
    s = board
    s.update(phase="3.6", turn=2, activity="Contact", campaign={})
    for k, row in (("PZ", 91), ("IN", 93), ("LOITER", 96), ("OUT", 99)):
        s["cards"][k] = card(row, 1, staging=True, heli_area=k)
    s["helicopters"] = {"UH-1 1": {"type": "UH-1", "flight": 1, "capacity": 3, "area": "22", "holding": True}}
    s["units"]["1/1"] = unit("22", aboard="UH-1 1")
    helicopter._result(s, ["UH-1 1", "undamaged"], [])
    assert s["helicopters"]["UH-1 1"]["area"] == "LOITER" and s["units"]["1/1"]["card"] == "LOITER"


def test_grenade_attempt_example_the_m5_fails_and_is_moved_fired(lane):
    """[RULE 10.6.2 p.74] The 37mm of the M5 needs a Grenade attempt with two cards; it fails: no AT Combat draw, but
    Moved/Fired. The H-rated tank opposite needs no attempt."""
    s = lane
    s["units"]["M5"] = vehicle("12", "M5 Light Tank 37mm", vof="A", steps=1, status=[rules.ACTIVATED])
    s["units"]["Pz"] = vehicle("22", "T-34/85", side="Enemy", status=[rules.ACTIVATED])
    vehicles.at36(s)
    assert vehicles.grenade_cards(s, "M5", "Pz") == 2
    vehicles.queue_at(s, "M5", "Pz", [], "at")
    with pytest.raises(rules.Violation):
        vehicles.cmd_at(s, ["5"])  # first the Grenade attempt
    vehicles.cmd_at(s, ["grenade", "no"])
    assert vehicles.moved_fired(s["units"]["M5"]) and not state.pinned(s["units"]["Pz"])
    s["units"]["M5"]["status"] = []
    vehicles.at36(s)["queue"] = []
    vehicles.queue_at(s, "Pz", "M5", [], "reaction", reaction=True)
    assert not vehicles.at36(s)["queue"][0].get("g_cards")


# ---------------------------------------------------------------- 7.2.2, 7.3.2


def test_grazing_fire_example_hmg_covers_every_card_of_its_lane(board):
    """[RULE 7.2.2 p.51, Grazing Fire Example] A tripod HMG opens fire at an Assault Team; its Automatic VOF lies on all
    cards up to its range."""
    s = board
    s["cards"]["42"] = card(4, 2)
    s["units"]["HMG"] = german("42", rng="V", steps=1, type="Weapons Team", tripod=True)
    s["units"]["AT"] = unit("32", vof="A", rng="P", type="Assault Team", steps=1)
    fire.open_fire(s, [], only=["HMG"])
    assert s["units"]["HMG"]["target"] == "32"
    assert all(fire.vof_against(s, k, "US")[:2] == ("A", -1) for k in ("32", "22", "12"))


def test_indirect_lay_example_replaces_the_direct_lay(board, monkeypatch):
    """[RULE 7.3.4 p.53, Indirect Lay Example] The section fires Direct Lay at a Litter Team in its LOS; its PLT HQ sees a
    squad two cards away off the straight lines and orders Indirect Lay: PDF and Direct Lay VOF go, the VOF lies on the
    squad's card for the rest of the turn."""
    s = _hq_board(board, monkeypatch)
    s["units"]["1st PLT HQ"]["card"] = "13"
    monkeypatch.setattr(comms, "communication", lambda *a, **k: "radio")  # the example only states that they talk
    s["units"]["Mtr"] = unit(
        "12", vof="H", rng="C-L", steps=2, type="Weapons Team", platoon="1", mortar=True, target="32"
    )
    s["units"]["L"] = german("32", vof=None, type="Litter Team", steps=1)
    s["units"]["E1"] = german("33", target=None)
    commands.cmd_order(s, ["1st PLT HQ", "Mtr", "4.2.4j", "--target=33"])
    assert s["units"]["Mtr"].get("target") is None and fire.vof_against(s, "32", "Enemy", ignore_mines=True) is None
    assert fire.vof_against(s, "33", "Enemy")[1] == rules.VOF_VALUE["H"]


# ---------------------------------------------------------------- 6.4, 6.5


def test_a_paralyzed_team_can_convert_to_any_other_team(b342):
    """[RULE 6.4.3 p.47, note] A Paralyzed Team may convert to an Assault Team, a Litter or Fire Team, or remain."""
    for letter, type_ in (("A", "Assault Team"), ("L", "Litter Team"), ("F", "Fire Team"), ("P", "Paralyzed Team")):
        b342["phase"] = "3.7.4"
        b342["units"] = {"P": unit("22", vof=None, type="Paralyzed Team", steps=1), "E1": german("12", target="22")}
        combat.cmd_hit(b342, ["P", "HIT", letter])
        assert [e["type"] for e in b342["units"].values() if e["side"] == "US"] == [type_]


def test_reconstitution_example_the_mix_of_the_teams_decides_the_squad(b342):
    """[RULE 6.5.2 p.49] An A-rated and an S-rated Fire Team make an A or S squad, two S-rated ones only an S squad."""
    s = b342
    squad = {"type": "Squad", "steps": 3, "range": "L", "place": "close"}
    s["packages"] = {
        "1": {"units": [{"unit": "German Squad A", "vof_rating": "A", **squad}]},
        "2": {"units": [{"unit": "German Squad S", "vof_rating": "S", **squad}]},
    }
    s.update(countermix={"German Squad A": 2, "German Squad S": 2}, removed_from_play=[], campaign={"name": "x"})
    s["units"]["Ld"] = unit("33", side="Enemy", vof=None, steps=1, type="HQ", type_name="Leader", leader=True)
    s["units"]["1/1"] = unit("11")
    for vof, expected in (("A", {"German Squad A", "German Squad S"}), ("S", {"German Squad S"})):
        s["units"]["F1"] = german("33", vof=vof, rng="C", type="Fire Team", type_name="Fire Team", steps=1)
        s["units"]["F2"] = german("33", vof="S", rng="C", type="Fire Team", type_name="Fire Team", steps=1)
        assert set(enemy.reconstitute_choices(s, s["units"]["F1"])) == expected


def test_reconstitution_and_rallying_example(board, monkeypatch):
    """[RULE 6.5.1, 6.5.2 p.50] Without fire the 1st Sgt turns two Paralyzed/Litter Teams into Fire Teams (3 Commands),
    reconstitutes 2/1 from three Fire Teams (attempt), then the 1st PLT HQ from a step of 2/1; later a Rally flips
    1/1/MG back to its one-step Good Order side."""
    s = _hq_board(board, monkeypatch, "3.3.1c")
    del s["units"]["1st PLT HQ"], s["commands"]["1st PLT HQ"]
    s["commands"]["1st Sgt"] = {"available": 6, "saved": 0, "activated": True, "done": False}
    s["active_hq"] = "1st Sgt"
    s["units"]["1st Sgt"] = unit("22", vof=None, type="Staff", steps=1)
    s["units"]["1/1/MG"] = unit("22", vof="A", type="Weapons Team", steps=1, platoon="1", ft_vof="S")
    s["units"]["1/1/MG"]["status"] = [rules.FIRE_TEAM_SIDE]
    s["units"]["P"] = unit("22", vof=None, type="Paralyzed Team", steps=1)
    s["units"]["L"] = unit("22", vof=None, type="Litter Team", steps=1)
    s["units"]["FT"] = unit("22", rng="C", type="Fire Team", steps=1, experience="Green")
    s["removed_from_play"] = ["1st PLT HQ", "2/1"]
    s["setup_units"] = {"2/1": unit("22", steps=4, platoon="1")}
    s["rfp_data"] = {
        "1st PLT HQ": {"side": "US", "type": "HQ", "level": "PLT", "platoon": "1", "ft_vof": "S"},
        "2/1": {"side": "US", "type": "Squad", "platoon": "1", "vof_rating": "S", "range": "L"},
    }
    commands.cmd_order(s, ["1st Sgt", "P", "4.2.3b"])
    first = next(n for n, e in s["units"].items() if e["type"] == "Litter Team" and n != "L")
    commands.cmd_order(s, ["1st Sgt", first, "4.2.3c"])
    commands.cmd_order(s, ["1st Sgt", "L", "4.2.3c"])
    teams = [n for n, e in s["units"].items() if e["type"] == "Fire Team"]
    assert len(teams) == 3 and s["commands"]["1st Sgt"]["available"] == 3
    commands.cmd_order(
        s, ["1st Sgt", teams[0], "4.2.3i", "--squad=2/1", f"--with={teams[1]},{teams[2]}", "--success=yes"]
    )
    assert s["units"]["2/1"]["steps"] == 3 and s["units"]["2/1"]["experience"] == "Green"
    commands.cmd_order(s, ["1st Sgt", "2/1", "4.2.1d", "--hq=1st PLT HQ"])
    assert s["units"]["2/1"]["steps"] == 2 and s["units"]["1st PLT HQ"]["experience"] == "Green"
    commands.cmd_order(s, ["1st Sgt", "1/1/MG", "4.2.3f"])
    assert state.good_order(s["units"]["1/1/MG"]) and s["units"]["1/1/MG"]["steps"] == 1


def test_human_wave_example_every_letter_is_a_casualty(b342):
    """[RULE 8.14 p.69] A result of 'PL' on a Human Wave squad is read as 'CC'."""
    s = b342
    s["phase"] = "3.7.4"
    s["units"].update({"E1": german("22", human_wave=True), "1/1": unit("12", target="22")})
    combat.cmd_hit(s, ["E1", "HIT", "PL"])
    assert s["cards"]["22"]["casualties_enemy"] == 2 and sum(state.steps(e) for e in s["units"].values()) == 1 + 3


# ---------------------------------------------------------------- 4.2, 5.1.6, 8.5


def test_an_action_only_once_in_an_impulse(board, monkeypatch):
    """[RULE 4.2 p.21] Different actions of one unit in one impulse are fine, the same action a second time is not."""
    s = _hq_board(board, monkeypatch)
    s["cards"]["22"].update(cover_draw=3, cover_max=2)
    s["units"].update({"1/1": unit("22", platoon="1"), "E1": german("12", spotted=False)})
    commands.cmd_order(s, ["1st PLT HQ", "1/1", "4.2.4a", "--target=12", "--success=no"])
    commands.cmd_order(s, ["1st PLT HQ", "1/1", "4.2.2e", "--success=no"])
    with pytest.raises(rules.Violation):
        commands.cmd_order(s, ["1st PLT HQ", "1/1", "4.2.4a", "--target=12", "--success=no"])


def test_a_spotted_unit_reveals_the_unspotted_ones_on_its_new_card(b342):
    """[RULE 8.5 p.65] A Spotted unit moves onto a card with an Unspotted one: both are Spotted."""
    s = b342
    s["units"].update({"1/1": unit("12"), "E1": german("22"), "E2": german("33", spotted=False)})
    fire.open_fire(s, [])
    s["activity"] = fire.expected_activity(s)
    enemy.cmd_enemy_action(s, ["E1", "Fall Back", "--target=33"])
    assert s["units"]["E1"]["spotted"] and s["units"]["E2"]["spotted"]


# ---------------------------------------------------------------- 9.0, 9.3 light


def night(board, light):
    board.update(light=light, weather=0, sight="limited" if light >= 2 else "day")
    return board


def test_light_example_a_grenade_beats_a_heavy_weapon_at_night(board):
    """[RULE 9.0 p.69] At Night +1 a -3 Grenade VOF is stronger than a -3 Heavy Weapons VOF."""
    s = night(board, 1)
    s["units"]["1/1"] = unit("22", grenade=[-3])
    s["units"]["E1"] = german("12", vof="H", target="22")
    ncm = combat.ncm_rows(s, "1/1")
    assert ncm[0][0].startswith("Grenade") and sum(v for _x, v in ncm) == -3


def test_starlight_scope_example_small_arms_beat_the_modified_automatic_vof(board):
    """[RULE 9.3 p.70, note] Night +2: a squad with a Starlight Scope keeps +0, an LMG without one has -1 +2 = +1."""
    s = night(board, 2)
    s["units"]["E1"] = german("22")
    s["units"]["1/1"] = unit("21", target="22", assets=["Starlight Scope"])
    s["units"]["LMG"] = unit("21", vof="A", steps=1, target="22")
    ncm = combat.ncm_rows(s, "E1")
    assert "1/1" in ncm[0][0] and sum(v for _x, v in ncm) == 0


# ---------------------------------------------------------------- 11.2.1 landing plan


def test_landing_plan_example_loads(board):
    """[RULE 11.2.1 p.79] Stick 1 of the plan (PLT HQ and a squad on its two-step side) fills a UH-1; a full squad with
    the PLT HQ does not fit."""
    s = board
    for k, row in (("PZ", 91), ("IN", 93), ("LOITER", 96), ("OUT", 99)):
        s["cards"][k] = card(row, 1, staging=True, heli_area=k)
    s["helicopters"] = {"UH-1 1": {"type": "UH-1", "flight": 1, "capacity": 3, "area": "PZ"}}
    s["units"]["1st PLT HQ"] = unit("PZ", vof=None, type="HQ", level="PLT", steps=1, platoon="1")
    s["units"]["1/1"] = unit("PZ", steps=2)
    s["units"]["2/1"] = unit("PZ", steps=3)
    helicopter._load(s, ["1st PLT HQ", "UH-1 1"], [])
    with pytest.raises(rules.Violation, match="carries 3 steps"):
        helicopter._load(s, ["2/1", "UH-1 1"], [])
    helicopter._load(s, ["1/1", "UH-1 1"], [])
    assert set(helicopter.passengers(s, "UH-1 1")) == {"1st PLT HQ", "1/1"}
