"""L462: HC/WP smoke deployed on the firing unit's card: VOF stays on the own card (6.1.2 example 1), not Cease Fire."""

from conftest import unit
from fof import pyro  # L556: split from commands


def test_pyro_smoke_keeps_vof_on_own_card(board):

    s = board
    s["units"]["HMG"] = unit("22", target="23")
    s["units"]["German"] = unit("23", side="Enemy")
    prot = []
    pyro._pyro_smoke(s, "HC Smoke", "22", {"--value": "2"}, prot)
    e = s["units"]["HMG"]
    assert e["target"] == "22" and e.get("_smoke_target") == "23", (e, prot)
    assert any("its VOF stays on 22" in p for p in prot), prot


def test_smoke_lifted_the_unit_fires_on_until_an_order(board):
    """L889 (replaces L807): the unit of the player goes on firing on its own card; the enemy gets its Cease Fire by
    8.6.4 and opens fire anew by 6.1.1."""
    from fof import fire

    s = board
    s["units"]["HMG"] = e = unit("22", target="22", _smoke_target="33")
    s["units"]["G1"] = unit("33", side="Enemy", vof_rating=None)
    s["units"]["G2"] = unit("32", side="Enemy", vof_rating=None)
    prot = []
    fire.cease_fire_on_los_loss(s, prot)
    fire.open_fire(s, prot)
    assert e["target"] == "22" and "_smoke_target" not in e
    s["units"]["G2"].update(target="32", _smoke_target="22", vof_rating="S")
    fire.cease_fire_on_los_loss(s, prot)
    fire.enemy_cease_fire(s, prot)
    assert s["units"]["G2"]["target"] == "22"


def test_lone_grenade_miss_takes_visibility(board):
    """L809 [7.10.4]: a lone Grenade Miss counts like Automatic Weapons -1: Light Level applies, no stacking penalty."""
    from fof import combat

    s = board
    s["light"] = 2
    s["units"]["1/1"] = unit("22")
    s["cards"]["22"]["grenade_miss"] = True
    rows = dict(combat.ncm_rows(s, "1/1"))
    assert rows["Grenade Miss as VOF"] == -1 and any(k.startswith("Visibility") and v == 2 for k, v in rows.items()), (
        rows
    )
