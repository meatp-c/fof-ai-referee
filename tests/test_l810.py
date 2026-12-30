"""L810 [6.1.1, 7.18.2]: an enemy team whose last shot turns it to its Fire Team side opens fire at once."""

from conftest import unit
from fof import enemy, rules, state


def test_enemy_team_opens_fire_after_its_last_shot(board, monkeypatch):
    s = board
    monkeypatch.setattr(state, "save_state", lambda *a, **k: None)
    monkeypatch.setattr(state, "is_campaign", lambda s: True)
    s["phase"] = enemy.enemy_segments(s)[1]
    s["units"].clear()
    s["units"]["1/1"] = unit("22")
    s["units"]["RCL"] = e = unit(
        "32",
        side="Enemy",
        type="Weapons Team",
        steps=1,
        vof_rating="G",
        ft_vof="S",
        fire_team_side=True,
        ammo={"type": "RCL", "points": 1},
    )
    enemy.cmd_enemy_action(s, ["RCL", "Grenade Attack", "--target=22", "--success=no", "--unit=1/1"])
    assert rules.FIRE_TEAM_SIDE in e["status"] and e["ooa_fallback"] and e["target"] == "22", e
