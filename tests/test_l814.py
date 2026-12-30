"""L814 [6.5.1, 4.2.3f]: an enemy unit on its Fire Team side is Green, its own Rally under VOF draws one card."""

import pytest
from conftest import unit
from fof import comms, enemy, rules


def test_enemy_on_its_fire_team_side_rallies_as_green(board):
    s = board
    s["units"].clear()
    s["units"]["E1"] = e = unit("22", side="Enemy", spotted=True, experience="Line")
    assert comms.enemy_rally_cards(e) == (2, "Line")
    e["status"] = [rules.FIRE_TEAM_SIDE]
    assert comms.enemy_rally_cards(e) == (1, "Green")
    s["cards"]["22"]["external"] = [{"type": "Incoming", "value": -3, "side": "Enemy", "source": "x"}]
    ctx = enemy.EnemyActionCtx(a="rally", action="Rally", e=e, n="E1", o={}, under_vof=True)
    with pytest.raises(rules.Violation, match="Flip to Front under VOF: 1 cards .*Green"):
        enemy._enemy_rally(s, ctx)
