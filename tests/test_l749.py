"""L749: a defensive mission whose instructions give one Foxholes marker per US-occupied card, one Bunker with a
fire direction, one FPF marker per kind (Artillery, Mortar) and a heavy fire mission event on a random US-occupied
card without a Spotter. Synthetic boards."""

import pytest
from conftest import card, unit

from fof import briefing, defense, events, geometry, rules, setup, state


@pytest.fixture
def defend(board, monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)
    board.update(
        type="defensive", mlr_row=2, campaign={"attempt": 1, "xp_table": {}}, co_hq="CO HQ", phase="3.1",
        cover_values={"Bunker": 3}, cff_observers={"CO HQ": 2}, objectives={},
    )  # fmt: skip
    board["units"]["CO HQ"] = unit("21", type="HQ", level="CO", steps=1, vof=None)
    board["units"]["1/1"] = unit("22")
    return board


def test_foxholes_only_on_us_occupied_cards_one_each(defend):
    defend["foxhole_setup"] = {"rows": [1, 2], "occupied": True, "per_card": 1, "total": 6, "rule": "test"}
    with pytest.raises(rules.Violation, match="only on US-occupied cards; 11 holds no unit yet"):
        setup.cmd_objective(defend, ["foxholes", "11", "1"])
    with pytest.raises(rules.Violation, match="At most 1 Foxholes per card"):
        setup.cmd_objective(defend, ["foxholes", "21", "2"])
    assert any("Foxholes missing on 21, 22" in h for h in setup.campaign_setup_notes(defend))
    setup.cmd_objective(defend, ["foxholes", "21", "1"])
    assert [cv["type"] for cv in defend["cards"]["21"]["cover"]] == ["Foxholes"]
    assert any("Foxholes missing on 22:" in h for h in setup.campaign_setup_notes(defend))
    setup.cmd_objective(defend, ["foxholes", "22", "1"])
    assert not any("Foxholes" in h for h in setup.campaign_setup_notes(defend))


def test_bunker_behind_the_mlr_with_arrow_and_capacity(defend):
    defend["bunker_setup"] = {"rows": [1, 2], "total": 1, "value": 3, "capacity": 4, "rule": "test"}
    assert any("objective bunker" in h for h in setup.campaign_setup_notes(defend))
    with pytest.raises(rules.Violation, match="Bunker only on rows 1, 2"):
        setup.cmd_objective(defend, ["bunker", "31", "32"])
    with pytest.raises(rules.Violation, match="arrow points to another card"):
        setup.cmd_objective(defend, ["bunker", "22", "22"])
    setup.cmd_objective(defend, ["bunker", "22", "32"])
    cv = defend["cards"]["22"]["cover"][0]
    assert (cv["type"], cv["value"], cv["capacity"], cv["direction"]) == ("Bunker", 3, 4, [1, 0])
    with pytest.raises(rules.Violation, match="Bunker already placed on 22"):
        setup.cmd_objective(defend, ["bunker", "21", "31"])
    assert not any("objective bunker" in h for h in setup.campaign_setup_notes(defend))
    defend["units"]["1/1"]["area"] = cv["id"]
    assert geometry.arc_direction(defend, defend["units"]["1/1"]) == (1, 0)
    assert geometry.no_point_blank(defend, defend["units"]["1/1"])  # 5.3.2: no Point Blank fire from a Bunker


def test_one_fpf_marker_per_kind(defend):
    defend.update(
        fpf_values={"105mm HE": -5, "155mm HE": -6, "4.2in HE": -4, "81mm HE": -3},
        fpf_groups={"Artillery": ["105mm HE", "155mm HE"], "Mortar": ["4.2in HE", "81mm HE"]},
    )
    errors = setup.check_campaign_setup(defend)
    assert any("Artillery FPF: objective fpf <card> <105mm HE|155mm HE>" in f for f in errors)
    assert not any(f.startswith("FPF: objective fpf") for f in errors)  # no marker per single agency
    defense.fpf_place(defend, "31", "155mm HE", [])
    with pytest.raises(rules.Violation, match="The Artillery FPF marker already stands for 155mm HE"):
        defense.fpf_place(defend, "32", "105mm HE", [])
    defense.fpf_place(defend, "32", "155mm HE", [])  # the same agency may still move its marker before turn 1
    defense.fpf_place(defend, "31", "81mm HE", [])
    errors = setup.check_campaign_setup(defend)
    assert not any("FPF" in f for f in errors) and set(defend["fpf"]) == {"155mm HE", "81mm HE"}


def test_fpf_without_groups_still_needs_every_agency(defend):
    defend.update(fpf_values={"105mm HE": -6, "81mm HE": -4}, fpf={"105mm HE": {"card": "31"}})
    errors = setup.check_campaign_setup(defend)
    assert any("FPF: objective fpf <card> 81mm HE" in f for f in errors)


def _event_board(s):
    s.update(event_units=[], packages={}, countermix={}, pc_start={}, activity="No Contact", max_turns=12)
    s["cards"]["S1"] = card(0, 1, staging=True)
    s["units"]["2/1"] = unit("S1")
    return s


HEAVY = {"id": "mortar_120", "random_card": True, "fire": {"value": -4}, "text": "120mm Mortar (-4 VOF): single"}


def test_heavy_fire_on_a_random_us_card_without_spotter(defend):
    s = _event_board(defend)
    with pytest.raises(rules.Violation, match=r"R# column 2: 1 = 21, 2 = 22; --card=<card>"):
        events.enemy_event(s, HEAVY, {}, [])
    with pytest.raises(rules.Violation, match="--card=<card>"):
        events.enemy_event(s, HEAVY, {"--card": "S1"}, [])  # the Staging Area is no US-occupied card of the map
    prot = []
    events.enemy_event(s, HEAVY, {"--card": "22"}, prot)
    assert s["cards"]["22"]["external"] == [
        {"type": "Pending", "value": -4, "source": "120mm Mortar (-4 VOF)", "side": "Enemy"}
    ]
    assert not [e for e in s["units"].values() if e["side"] == "Enemy"] and "without Spotter" in prot[-1]


def test_heavy_fire_single_us_card_needs_no_draw(defend):
    s = _event_board(defend)
    del s["units"]["1/1"]
    events.enemy_event(s, HEAVY, {}, [])
    assert s["cards"]["21"]["external"][0]["value"] == -4


def test_defensive_experience_without_the_rows_one_and_two_line(defend, monkeypatch):
    from fof import campaign

    monkeypatch.setattr(campaign, "is_cleared", lambda s, k: k in ("21", "22"))
    monkeypatch.setattr(campaign, "is_secured", lambda s, k: k == "21")
    defend["campaign"]["xp_table"] = {"def_secured": 1, "def_cleared_row12": 0}
    prot = []
    defense.xp_mission_end(defend, prot)
    assert sum(x["points"] for x in defend.get("xp", [])) == 1 and not any("rows 1-2" in x for x in prot)
