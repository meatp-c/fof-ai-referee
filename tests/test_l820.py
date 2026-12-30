"""L820 [5.1.6E]: a unit that becomes a Paralyzed Team keeps its Assets; a forced retreat leaves them on the card."""

from conftest import unit
from fof import briefing, combat, phase, state


def test_paralyzed_team_keeps_the_assets_of_the_unit(board):
    s = board
    s["units"]["HQ"] = e = unit("22", steps=1, assets=["HC Smoke"])
    s["units"]["PT"] = unit("22", type="Paralyzed Team", steps=1, vof=None)
    combat.drop_assets(s, e, "HQ", [], successor="PT")
    assert s["units"]["PT"]["assets"] == ["HC Smoke"] and not s["cards"]["22"].get("assets_ground")


def test_retreat_leaves_assets_and_radio_behind(board, monkeypatch):
    s = board
    monkeypatch.setattr(state, "save_state", lambda *a, **k: None)
    monkeypatch.setattr(briefing, "print_board", lambda *a, **k: None)
    s["phase"] = "3.5.2"
    s["units"]["E1"] = unit("33", side="Enemy", target="22")
    radio = [{"type": "PRC25", "net": "CO TAC"}]
    s["units"]["PT"] = unit("22", type="Paralyzed Team", steps=1, vof=None, assets=["HC Smoke"], radio=radio)
    phase.cmd_retreat(s, ["PT", "12"])
    pt = next(e for e in s["units"].values() if e["type"] == "Paralyzed Team")
    assert pt["card"] == "12" and not pt["assets"] and not pt["radio"]
    assert s["cards"]["22"]["assets_ground"] == ["HC Smoke"] and s["cards"]["22"]["assets"][0]["type"] == "PRC25"
