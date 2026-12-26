"""L751: no free response throw (7.10.5) for a unit without a printed VOF rating (7.10.1 p.54), e.g. an HQ or Staff.
Synthetic boards."""

from conftest import unit
from test_l702_l715 import campaign_board

from fof import grenades


def test_staff_without_vof_makes_no_response(board):
    s = campaign_board(board)
    s["units"]["SGT"] = unit("21", type="Staff", vof=None, steps=1)
    s["units"]["SQ"] = unit("21")
    s["units"]["E1"] = unit("21", side="Enemy", type="Assault Team", steps=1)
    prot = []
    grenades.grenade_back_notes(s, s["units"]["E1"], ["SGT", "SQ"], False, prot, "E1")
    assert "no printed VOF" in prot[0]
    assert "free response throw" in prot[1]
    assert [r["launcher"] for r in s.get("grenade_responses", [])] == ["SQ"]
