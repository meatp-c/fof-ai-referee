"""L834 [RULE 8.10 p.68]: an enemy Call for Fire is booked only on the card the priorities name."""

import pytest
from conftest import unit
from fof import enemy, rules


def test_spotter_cannot_be_booked_on_another_card(board):
    board["campaign"] = {}
    board["phase"] = "3.4.2"
    board["units"]["US1"] = unit("21")
    board["units"]["SP"] = unit("31", side="Enemy", vof=None, type="Spotter", spotter=True, missions=1)
    assert enemy.spotter_targets(board, "SP") == ["21"]
    with pytest.raises(rules.Violation, match="the target is 21, not 31"):
        enemy.cmd_enemy_action(board, ["SP", "Call for Fire", "--target=31", "--success=yes"])
