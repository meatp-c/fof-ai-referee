"""L813 [3.5.2, 8.6.3 note]: without an enemy side a VC team retreats away from the US units, at the edge off the map."""

from conftest import unit
from fof import phase


def _board(board):
    s = board
    s["no_enemy_side"] = True
    s["no_staging"] = True
    s["units"].clear()
    return s


def test_team_at_any_edge_retreats_off_the_map(board, monkeypatch):
    s = _board(board)
    row = min(c["row"] for c in s["cards"].values() if not c.get("staging"))
    edge = next(k for k, c in s["cards"].items() if c["row"] == row and not c.get("staging") and c["column"] == 2)
    inner = next(k for k, c in s["cards"].items() if c["row"] == row + 1 and c["column"] == 2)
    s["units"]["1/1"] = unit(inner, target=edge)
    s["units"]["VC P"] = e = unit(edge, side="Enemy", type="Paralyzed Team", steps=1, vof=None)
    assert phase.must_retreat(s, e)
    prot = []
    phase.check_retreat(s, prot)
    assert "VC P" not in s["units"], prot
