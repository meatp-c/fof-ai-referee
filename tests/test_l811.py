"""L811 [5.1.4, 7.10.4]: a lone Grenade Miss marker is no VOF marker, it does not allow an Infiltration."""

from conftest import unit
from fof import commands


def test_lone_grenade_miss_allows_no_infiltration(board):
    s = board
    s["units"].clear()
    s["units"]["1/1"] = e = unit("22")
    s["cards"]["22"]["grenade_miss"] = True
    assert not commands.infiltrate_possible(s, e, "23")
    s["cards"]["22"]["external"] = [{"type": "Incoming", "value": -3, "side": "Enemy", "source": "x"}]
    assert commands.infiltrate_possible(s, e, "23")
