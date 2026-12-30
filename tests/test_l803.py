"""L803: a defensive position held as a box (perimeter), Claymores (7.9.2), Passive IR (9.3.1), strobe lights, the
Fixed Wing Gunship (10.8.7) and Attack Helicopters (10.8.5). Synthetic boards only."""

import pytest
from conftest import card, unit

from fof import combat, contact, defense, enemy, fire_support, geometry, phase, pyro, rules, setup


@pytest.fixture
def box(board):
    """5 x 5 map, the nine cards in the middle are the position (centre 33)."""
    s = board
    s["cards"] = {f"{r}{c}": card(r, c) for r in range(1, 6) for c in range(1, 6)}
    pos = {"BL": "22", "B": "23", "BR": "24", "L": "32", "R": "34", "FL": "42", "F": "43", "FR": "44"}
    s.update(type="defensive", no_staging=True, perimeter={"center": "33", "cards": pos, "rule": "test"}, turn=3)
    s["attack_timing"] = {"3": {"center": "C", "perimeter": "B"}}
    s["units"] = {}
    return s


def test_the_perimeter_is_the_friendly_side_and_gets_its_pc_markers_by_area(box):
    s = box
    assert defense.defensive(s) and defense.behind_mlr(s, "33") and defense.behind_mlr(s, "42")
    assert not defense.behind_mlr(s, "52")
    prot = []
    defense.place_scheduled_pcs(s, prot)
    assert s["cards"]["33"]["pc"] == "C" and s["cards"]["42"]["pc"] == "B" and not s["cards"]["52"].get("pc")
    assert len(prot) == 2


def test_no_unit_leaves_the_perimeter_and_a_retreat_heads_for_the_centre(box):
    s = box
    s["units"] = {"1/1": unit("42"), "P 1": unit("42", type="Paralyzed Team")}
    with pytest.raises(rules.Violation, match="outside the perimeter"):
        defense.mlr_move_check(s, s["units"]["1/1"], "1/1", "52", "4.2.2a")
    defense.mlr_move_check(s, s["units"]["1/1"], "1/1", "43", "4.2.2a")
    assert phase.retreat_cards(s, s["units"]["P 1"]) == ["33"]


def test_setup_rules_can_name_cards_instead_of_rows(box):
    spec = {"cards": ["22", "33"]}
    assert setup.spec_card(spec, "22", box["cards"]["22"]) and not setup.spec_card(spec, "11", box["cards"]["11"])
    assert setup.spec_card({"rows": [1]}, "11", box["cards"]["11"])
    assert setup.spec_where(spec) == "on 22, 33"


def test_the_direction_table_can_differ_per_card(box):
    s = box
    s["direction_table"] = {"column": 10, "by_card": {"42": {"1": "Front"}, "33": {"column": 8, "1": "Front"}}}
    assert contact.direction_table(s, "42") == {"column": 10, "1": "Front"}
    assert contact.direction_table(s, "33")["column"] == 8


def test_advance_heads_straight_for_the_perimeter_then_for_the_centre(box, monkeypatch):
    s = box
    moves = []
    monkeypatch.setattr(enemy, "move_enemy", lambda s, n, target, prot, **kw: moves.append(target))
    for start in ("52", "51", "42", "43"):
        s["units"] = {"E": unit(start, side="Enemy")}
        ctx = enemy.EnemyActionCtx(
            n="E", e=s["units"]["E"], a="advance straight ahead", action="Advance", o={}, prot=[]
        )
        enemy._enemy_advance(s, ctx)
    assert moves == ["42", "42", "33", "33"]  # along the column, diagonally from the corner, then to the centre
    s["units"] = {"E": unit("33", side="Enemy")}
    ctx = enemy.EnemyActionCtx(n="E", e=s["units"]["E"], a="advance straight ahead", action="Advance", o={}, prot=[])
    with pytest.raises(rules.Violation, match="draw the activity result again"):
        enemy._enemy_advance(s, ctx)


def test_a_claymore_goes_off_against_one_enemy_unit_on_its_card(box):
    s = box
    s["cards"]["53"]["claymore"] = 1
    s["units"] = {"VC 1": unit("53", side="Enemy"), "VC 2": unit("53", side="Enemy"), "1/1": unit("43")}
    with pytest.raises(rules.Violation, match="column 2"):
        defense.claymore_trigger(s, [])
    prot = []
    defense.claymore_place(s, "53", "VC 2", prot)
    assert s["units"]["VC 2"]["claymore"] == -4 and "claymore" not in s["cards"]["53"]
    defense.claymore_trigger(s, prot)  # nothing left to place
    assert ("Claymore VOF", -4, "Mines") in combat._fire_effects(s, s["units"]["VC 2"], s["cards"]["53"], "VC 2")
    s["cards"]["52"]["claymore"] = 1
    s["units"]["VC 3"] = unit("52", side="Enemy")
    defense.claymore_trigger(s, prot)  # a single unit: no draw
    assert s["units"]["VC 3"]["claymore"] == -4


def test_passive_ir_fires_to_full_range_without_the_light_modifier(box):
    s = box
    s.update(sight="limited", light=2, weather=0)
    s["units"] = {
        "1/1": unit("33", assets=["Starlight Scope"], target="53"),
        "2/1": unit("33", target="53"),
        "VC 1": unit("53", side="Enemy", spotted=True),
    }
    assert geometry.night_sight(s, s["units"]["1/1"]) and not geometry.night_sight(s, s["units"]["2/1"])
    assert geometry.los(s, "33", "53", daylight=True)[0] and not geometry.los(s, "33", "53")[0]
    eff = combat._fire_effects(s, s["units"]["VC 1"], s["cards"]["53"], "VC 1")
    scoped = [x for x in eff if "scope" in x[3:]]
    assert scoped and all(
        r[0] != "Visibility (ch. 9)" for r in combat._rows_for(s, s["units"]["VC 1"], s["cards"]["53"], scoped[0])
    )
    s["weather"] = 2  # no help against weather
    assert not geometry.night_sight(s, s["units"]["1/1"])


def test_a_strobe_light_marks_the_observers_card_for_its_air_strike(box):
    s = box
    s.update(light=2, strobe_lights=True)
    s["units"] = {"CO HQ": unit("33", type="HQ", level="CO", vof=None), "1/1": unit("43")}
    with pytest.raises(rules.Violation, match="Strobe"):
        fire_support.air_strike_mark(s, "53", "CO HQ")
    with pytest.raises(rules.Violation, match="HQs and FOs"):
        pyro._strobe(s, s["units"]["1/1"], "1/1", [])
    pyro._strobe(s, s["units"]["CO HQ"], "CO HQ", [])
    assert fire_support.air_strike_mark(s, "53", "CO HQ") == "33"
    s["light"] = 0
    with pytest.raises(rules.Violation, match="night missions only"):
        pyro._strobe(s, s["units"]["CO HQ"], "CO HQ", [])


def test_the_gunship_places_three_vof_and_three_illumination_markers(box, monkeypatch):
    from fof import briefing, state

    s = box
    s.update(phase="3.6", gunship={"name": "AC-47"}, sight="limited", light=2, weather=0, activity="No Contact")
    monkeypatch.setattr(state, "save_state", lambda *a, **k: None)
    monkeypatch.setattr(briefing, "print_board", lambda *a, **k: None)
    with pytest.raises(rules.Violation, match="At most 3"):
        fire_support.cmd_gunship(s, ["43", "--vof=53,52,54,43"])
    with pytest.raises(rules.Violation, match="adjacent"):
        fire_support.cmd_gunship(s, ["43", "--vof=23"])
    with pytest.raises(rules.Violation, match="perimeter"):  # L822
        fire_support.cmd_gunship(s, ["53", "--vof=53"])
    fire_support.cmd_gunship(s, ["43", "--vof=53,52", "--illum=54"])
    assert [x["type"] for x in s["cards"]["52"]["external"]] == ["H"] and s["cards"]["54"]["illum"][0]["top"] == -3
    with pytest.raises(rules.Violation, match="already placed"):
        fire_support.cmd_gunship(s, ["53"])
    s["turn"] += 1
    fire_support.cmd_gunship(s, ["42", "--vof=43"])  # the old markers go, the new ones are placed
    assert not s["cards"]["52"]["external"] and s["gunship"]["at"] == "42"
