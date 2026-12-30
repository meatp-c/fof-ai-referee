"""L817 [6.1.1]: Sniper and spotter VOF count for the card that projects it. L818 [6.2.2]: All Pinned only when every
unit firing at the card from outside is Pinned."""

import pytest
from conftest import unit
from fof import fire, state


@pytest.mark.parametrize("kind", ["sniper", "spotter"])
def test_sniper_and_spotter_project_minus_three(board, kind):
    s = board
    s["units"].clear()
    s["units"]["1/1"] = us = unit("22")
    s["units"]["US2"] = unit("33")
    s["units"]["E1"] = unit("21", side="Enemy", spotted=True, vof_rating="A", target="22")
    s["units"]["E2"] = e2 = unit("23", side="Enemy", spotted=True, vof_rating="S!" if kind == "sniper" else None)
    if kind == "sniper":
        e2["target"] = "33"
    else:
        s["cards"]["33"]["external"].append({"type": "Incoming", "value": -3, "source": "E2", "side": "Enemy"})
    assert fire._narrow_targets(s, "1/1", us, ["21", "23"]) == ["23"]


def test_no_all_pinned_marker_beside_an_unpinned_shooter(board):
    s = board
    s["units"].clear()
    s["units"]["US1"] = unit("22")
    s["units"]["E1"] = e1 = unit("32", side="Enemy", target="22")
    s["units"]["E2"] = unit("21", side="Enemy", target="22", status=["Pinned"])
    assert "22" not in state.underlying_vof(s)
    e1["target"] = None
    s["cards"]["22"]["external"].append({"type": "Incoming", "value": -3, "source": "Mtr", "side": "Enemy"})
    assert state.underlying_vof(s)["22"] == {("Pinned", 2): ["E2"]}  # all shooters Pinned: the marker stays (V49)
