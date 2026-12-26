"""L750: CSR 4 Grenade Preference only for units with a printed VOF rating (7.10.1 p.54), not for a Spotter.
Synthetic boards."""

from conftest import unit
from test_l702_l715 import campaign_board

from fof import enemy


def test_spotter_on_us_card_has_no_grenade_preference(board):
    s = campaign_board(board)
    s["grenade_preference"] = True
    s["units"]["1/1"] = unit("21")
    s["units"]["SP"] = unit("21", side="Enemy", type="Spotter", type_name="Mortar Spotter", spotter=True, vof=None)
    s["units"]["SP"]["vof_rating"] = None
    s["units"]["E1"] = unit("21", side="Enemy", type_name="Squad X")
    assert "Grenade Preference" not in enemy.enemy_row(s, "SP")[0]
    assert "Grenade Preference" in enemy.enemy_row(s, "E1")[0]
