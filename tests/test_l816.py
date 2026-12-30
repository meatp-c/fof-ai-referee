"""L816 [3.5.2 p.16]: the automatic retreat overrides the movement limits, also onto a card that enemy units hold."""

from conftest import unit
from fof import phase


def test_us_team_retreats_to_an_enemy_held_landing_zone(board):
    s = board
    s["units"].clear()
    s["no_staging"] = True
    s["air_assault"] = {"lz": "22"}
    s["units"]["P 11"] = us = unit("11", type="Paralyzed Team")
    s["units"]["E1"] = unit("22", side="Enemy", spotted=True)
    assert phase.retreat_cards(s, us) == ["22"]
