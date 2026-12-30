"""L815 [6.1.1]: a US unit between two equally close cards takes the one projecting the strongest VOF, at whatever target."""

from conftest import unit
from fof import fire


def test_tie_goes_to_the_card_that_projects_a_vof_elsewhere(board):
    s = board
    s["units"].clear()
    s["units"]["1/1"] = us = unit("22")
    s["units"]["US2"] = unit("33")
    s["units"]["E1"] = unit("21", side="Enemy", spotted=True, vof_rating="S")
    s["units"]["E2"] = e2 = unit("23", side="Enemy", spotted=True, vof_rating="S")
    assert fire._narrow_targets(s, "1/1", us, ["21", "23"]) == ["21", "23"]  # nobody fires: random
    e2["target"] = "33"
    assert fire._narrow_targets(s, "1/1", us, ["21", "23"]) == ["23"]
