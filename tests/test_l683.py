"""L683: an enemy tank priority list that names 'any visible US Tank' (special_rules.tank_targets = 'tanks',
Naktong M5 MSR 1) does not take a Jeep as its priority 1 target.
L684: a vehicle of a vehicle platoon is not attached to a rifle platoon in setup (10.1.2)."""

import pytest
from conftest import unit
from test_korea_naktong import _tank_board


@pytest.fixture
def quiet(monkeypatch):
    from fof import briefing, state

    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)


def _vehicle(card, kind, **kw):
    return unit(card, type="Vehicle", vehicle=kind, vof=kw.pop("vof", None), rng="V", **kw)


def test_jeep_is_no_priority_1_target_when_the_list_names_tanks(board, quiet):
    from fof import vehicles

    s = _tank_board(board)
    s["units"]["Jeep"] = _vehicle("21", "Jeep", steps=0)
    assert vehicles.priority_targets(s, "T-34/85 1") == ["Jeep"]
    s["special_rules"]["tank_targets"] = "tanks"
    assert vehicles.priority_targets(s, "T-34/85 1") == []
    prot = vehicles.enemy_tank_action(s, vehicles.at36(s), "T-34/85 1", {})
    assert "priority 1" not in prot[0]


def test_sherman_stays_a_priority_1_target(board, quiet):
    from fof import vehicles

    s = _tank_board(board)
    s["special_rules"]["tank_targets"] = "tanks"
    s["units"]["Jeep"] = _vehicle("21", "Jeep", steps=0)
    s["units"]["M4A3E8 12"] = _vehicle(
        "21", "M4 Sherman 76mm", vof="H", steps=2, ammo={"type": "Tank", "points": 6, "start": 6}
    )
    assert vehicles.priority_targets(s, "T-34/85 1") == ["M4A3E8 12"]
    prot = vehicles.enemy_tank_action(s, vehicles.at36(s), "T-34/85 1", {})
    assert "priority 1, AT Fire at M4A3E8 12" in prot[0]


def test_tank_of_a_tank_platoon_is_not_attached_to_a_rifle_platoon(board):
    """L684 [RULE 10.1.2 p.71]: a vehicle of a vehicle platoon takes orders from its Vehicle PLT HQ and the CO HQ."""
    from fof import rules, setup

    s = board
    s["units"]["1st PLT HQ"] = unit("11", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    s["units"]["Tank HQ"] = _vehicle("11", "M4 Sherman 76mm", vof="H", steps=2, level="PLT", platoon="Tank")
    s["units"]["Tank HQ"]["type"] = "HQ"
    s["units"]["Tank 12"] = _vehicle("11", "M4 Sherman 76mm", vof="H", steps=2, platoon="Tank", attachment=True)
    with pytest.raises(rules.Violation, match="10.1.2"):
        setup.assign_platoon(s, "Tank 12", s["units"]["Tank 12"], "1", [])
    s["units"]["1/1 HMG"] = unit("11", type="Weapons Team", steps=1, platoon="HMG", attachment=True)
    s["units"]["HMG PLT HQ"] = unit("11", vof=None, type="HQ", level="PLT", platoon="HMG", steps=1)
    prot = []
    setup.assign_platoon(s, "1/1 HMG", s["units"]["1/1 HMG"], "1", prot)  # the HMG Platoon stays as it was
    assert "keeps command as well" in prot[0]


def test_unit_shifts_to_point_blank_when_the_enemy_on_its_card_is_spotted(board):
    """L685 [RULE 6.1.2 p.40]: opposing units on the same card that become targetable draw the fire of the units
    there that fire at another card."""
    from fof import fire

    s = board
    s["units"]["Tank"] = _vehicle("22", "M4 Sherman 76mm", vof="H", steps=2, target="33")
    s["units"]["E far"] = unit("33", side="Enemy")
    s["units"]["E near"] = unit("22", side="Enemy", spotted=False)
    prot = []
    fire.shift_on_spotted(s, "22", prot)
    assert s["units"]["Tank"]["target"] == "33" and not prot  # still Unspotted: nothing to shift to
    s["units"]["E near"]["spotted"] = True
    fire.shift_on_spotted(s, "22", prot)
    assert s["units"]["Tank"]["target"] == "22" and "Point Blank" in prot[0]
