"""L737: Tank Support Area beside the map (mission special rule, synthetic board): tanks fire only when Activated and
called by a colored smoke signal, along their own row into the support column, and cease fire in Clean Up."""

import pytest
from conftest import card, unit


def _board(board):
    from fof import rules

    s = board
    s.update(tank_support={"column": 1, "smoke_columns": [1, 2]}, turn=2)
    for r in (1, 2):
        s["cards"][f"T{r}"] = card(r, 0, staging=True, support=True, terrain="Tank Support Area")
    s["units"]["Tank 1"] = unit(
        "T1", vof="H", rng="V", steps=2, type="Vehicle", vehicle="M4 Sherman 76mm",
        status=[rules.ACTIVATED], ammo={"type": "Tank", "points": 5},
    )  # fmt: skip
    s["units"]["E1"] = unit("11", side="Enemy")
    s["units"]["HQ"] = unit("12", type="HQ", steps=1, vof=None, assets=["Red Smoke"])
    return s


def test_activated_tank_answers_the_smoke_signal(board):
    from fof import fire, pyro

    s, prot = _board(board), []
    pyro.execute_pyro(s, s["units"]["HQ"], "HQ", {"--asset": "Red Smoke", "--tank-target": "11"}, prot)
    e = s["units"]["Tank 1"]
    assert e["target"] == "11" and e["support_fire"] and any("Tank Support" in x for x in prot), prot
    assert fire.vof_against(s, "11", "Enemy")[0] == "H"
    assert fire.classify_los_loss(s, "Tank 1", e) is None  # stays until Clean Up


@pytest.mark.parametrize(
    "change, word",
    [
        (lambda s: s["units"]["Tank 1"].update(card="T2"), "beside row 2"),
        (lambda s: s["units"]["E1"].update(spotted=False), "Spotted enemy"),
        (lambda s: s.update(tank_support_blocked=2), "No tank support this turn"),
    ],
)
def test_signal_without_effect_is_refused(board, change, word):
    from fof import rules, vehicles

    s = _board(board)
    change(s)
    with pytest.raises(rules.Violation, match=word):
        vehicles.tank_support_fire(s, "12", "11", [])


def test_only_the_support_column_and_the_neighbourhood_of_the_smoke(board):
    from fof import rules, vehicles

    s = _board(board)
    s["units"]["E2"] = unit("22", side="Enemy")
    with pytest.raises(rules.Violation, match="column 1"):
        vehicles.tank_support_fire(s, "12", "22", [])
    s["units"]["E3"] = unit("31", side="Enemy")
    with pytest.raises(rules.Violation, match="adjacent"):
        vehicles.tank_support_fire(s, "12", "31", [])


def test_nothing_moves_between_the_map_and_the_support_area(board):
    from fof import geometry

    s = _board(board)
    assert not geometry.step_ok(s, "11", "T1") and not geometry.step_ok(s, "T1", "11")
    assert geometry.step_ok(s, "T1", "T2")


def test_event_blocks_several_firing_units(board):
    from fof import events

    s, prot = _board(board), []
    events._friendly_displacing(s, {"groups": ["A", "B"]}, {}, prot, "artillery_displacing")
    assert s["fm_blocked"] == {"turn": 2, "group": ["A", "B"]} and "A, B" in prot[0]
    events._friendly_no_tank_support(s, {}, {}, prot, "no_tank_support")
    assert s["tank_support_blocked"] == 2


def test_fall_back_only_near_us_cards(board):
    from fof import events

    s, prot = _board(board), []
    s["event_units"] = []
    s["units"]["E1"]["card"] = "22"  # adjacent to the HQ on 12
    s["units"]["E9"] = unit("31", side="Enemy")  # not adjacent to 12
    events._enemy_fall_back(s, {"near_us": True}, {}, prot, "fall_back", False)
    assert s["units"]["E1"]["card"] == "32" and s["units"]["E9"]["card"] == "31", prot


def test_smoke_behind_the_ridge_is_not_seen(board):
    from fof import rules, vehicles

    s = _board(board)
    s["tank_support"]["smoke_columns"] = [1]
    with pytest.raises(rules.Violation, match="cannot be seen"):
        vehicles.tank_support_fire(s, "12", "11", [])


def test_tank_activated_after_the_signal_joins(board):
    from fof import rules, vehicles

    s, prot = _board(board), []
    s["units"]["Tank 1"]["status"] = []
    vehicles.tank_support_fire(s, "12", "11", prot)
    assert not s["units"]["Tank 1"].get("target") and any("Not Activated yet" in x for x in prot), prot
    s["units"]["Tank 1"]["status"].append(rules.ACTIVATED)
    vehicles.tank_support_join(s, "Tank 1", prot)
    assert s["units"]["Tank 1"]["target"] == "11" and s["units"]["Tank 1"]["support_fire"]


def test_blocked_groups_refuse_the_call_for_fire(board):
    from fof import fire_support, rules

    s = _board(board)
    s.update(fm_values={"A HE": -5, "C HE": -3}, fm_group={"A HE": "A"}, fm_blocked={"turn": 2, "group": ["A", "B"]})
    with pytest.raises(rules.Violation, match="not available this turn"):
        fire_support._cff_agency(s, {"--agency": "A HE"}, {"A HE": 2})
    assert fire_support._cff_agency(s, {"--agency": "C HE"}, {"C HE": 2}) == "C HE"


def test_signal_is_recorded_and_the_smoke_lies_on_the_card(board):
    from fof import pyro

    s, prot = _board(board), []
    pyro.execute_pyro(s, s["units"]["HQ"], "HQ", {"--asset": "Red Smoke", "--tank-target": "11"}, prot)
    assert s["tank_signals"] == [{"turn": 2, "smoke": "12", "target": "11"}]
    assert s["cards"]["12"]["pyro"] == ["Red Smoke"]
