"""L822: the Gunship stays on the perimeter cards. L823: MEDEVAC LZ by name and only on a helicopter icon.
L824: the flip text of Attack Helicopters claims no LOS loss."""

import pytest
from fof import fire_support, phase, rules, setup


def test_gunship_not_outside_the_perimeter(board, monkeypatch):
    s = board
    s.update(phase="3.6", gunship={"name": "AC-47"}, perimeter={"center": "22"})
    monkeypatch.setattr("fof.defense.behind_mlr", lambda s, k: k == "22")
    with pytest.raises(rules.Violation, match="stays on the cards of the perimeter"):
        fire_support.cmd_gunship(s, ["33"])


def test_medevac_lz_needs_a_helicopter_icon(board):
    s = board
    s["medevac"] = True
    with pytest.raises(rules.Violation, match="helicopter icon"):
        setup.objective_card(s, {}, "ccp", "22", [])
    s["cards"]["22"]["helicopter"] = True
    prot = []
    setup.objective_card(s, {}, "ccp", "22", prot)
    assert prot == ["MEDEVAC LZ on 22"] and s["ccp"] == "22"


def test_attack_helicopter_flip_keeps_los(board):
    s = board
    s["cards"]["22"]["external"].append({"type": "Pending", "value": -3, "vof_type": "H", "side": "US"})
    s["cards"]["23"]["external"].append({"type": "Pending", "value": -5, "side": "US"})
    prot = []
    phase._enter_3_7_1(s, prot)
    text = {p.split(":")[0]: p for p in prot if "flip Pending" in p}
    assert "LOS stays" in text["22"] and "lose LOS" in text["23"]
