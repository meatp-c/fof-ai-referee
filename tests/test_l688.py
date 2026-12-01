"""L688 [RULE 7.18.1 p.60, 7.18.2 p.61, note to 10.5 'S-rated units are preserving ammunition by relying on small arms
fire'; rules forum 'you still track ammo when they are flipped - they are still an A VOF unit']: a weapons unit
on a Fire Team side rated S fires small arms and spends no weapon ammo; a Fire Team side rated A still does."""

import pytest
from conftest import unit


def _rcl(status, ft_vof):
    return unit(
        "11",
        vof="H",
        rng="V",
        type="Weapons Team",
        steps=1,
        target="22",
        status=status,
        ft_vof=ft_vof,
        ft_range="C",
        ammo={"type": "RCL", "points": 2},
    )


@pytest.mark.parametrize(
    "status, ft_vof, left",
    [
        (["fire_team_side"], "S", 2),  # Fire Team side S: small arms, no RCL ammo
        ([], "S", 1),  # front side H: one point per turn of VOF
        (["fire_team_side"], "A", 1),  # Fire Team side A: still an automatic weapon, ammo is tracked
    ],
)
def test_ammo_in_3_7_4_follows_the_side_that_fires(board, status, ft_vof, left):
    from fof import combat, rules

    e = _rcl([rules.FIRE_TEAM_SIDE if x == "fire_team_side" else x for x in status], ft_vof)
    board["units"]["1/75mm RCL"] = e
    board["units"]["NKPA 1"] = unit("22", side="Enemy")
    combat.ammo_3_7_4(board, [])
    assert e["ammo"]["points"] == left
