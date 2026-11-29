"""L660: breakdown of the NKPA 82mm Mortar Section (Naktong p.44 Unit Breakdown): a first-step hit gives a generic
team, the last two steps become 1/x Mtr on its Fire Team side and 2/x Mtr (G! • C-V), each with the section's ammo."""

from conftest import unit


def section(board, steps=3):
    board["enemy_prefix"] = "NKPA"
    board["units"]["NKPA 1/82mm Mtr"] = unit(
        "33",
        side="Enemy",
        steps=steps,
        vof="H",
        rng="C-V",
        type_name="82mm Mtr Sec",
        mortar=True,
        ammo={"type": "MTR", "points": 2, "start": 4},
        breakdown_note="UNVERIFIED: old note",
    )
    return board["units"]["NKPA 1/82mm Mtr"]


def test_first_step_hit_is_a_generic_team(board):
    from fof import combat

    section(board)
    assert not combat.breakdown_step(board, "NKPA 1/82mm Mtr", "F", [])


def test_last_two_steps_become_the_mortar_teams(board):
    from fof import combat

    section(board, steps=2)
    prot = []
    assert combat.breakdown_step(board, "NKPA 1/82mm Mtr", "F", prot)
    ft = board["units"]["NKPA 1/1 Mtr"]
    assert ft["status"] == ["Fire Team side", "Pinned"] and ft["ft_vof"] == "S" and ft["ammo"]["points"] == 2
    board["units"]["NKPA 1/82mm Mtr"]["steps"] = 1
    assert combat.breakdown_step(board, "NKPA 1/82mm Mtr", None, prot)
    last = board["units"]["NKPA 2/1 Mtr"]
    assert (last["vof_rating"], last["range"], last["steps"]) == ("G", "C-V", 1)
    assert last["ammo"]["points"] == 2 and last["side"] == "Enemy"
    assert "NKPA 1/82mm Mtr" not in board["units"]
    assert any("Naktong p.44" in p for p in prot)


def test_hit_pf_on_the_full_section(board):
    """3 steps, hit PF: P is a generic Paralyzed Team, F on the remaining two steps gives 1/1 Mtr (Fire Team side),
    the last step becomes 2/1 Mtr; the old UNVERIFIED note is no longer printed."""
    from fof import combat

    section(board)
    board["units"]["NKPA 1/82mm Mtr"]["status"] = []
    prot = []
    combat._apply_hit(board, "NKPA 1/82mm Mtr", board["units"]["NKPA 1/82mm Mtr"], "PF", prot)
    names = set(board["units"])
    assert {"NKPA 1/1 Mtr", "NKPA 2/1 Mtr"} <= names and "NKPA 1/82mm Mtr" not in names
    assert any(e.get("type") == "Paralyzed Team" for e in board["units"].values())
    assert not any("UNVERIFIED" in p for p in prot)


def test_teams_count_against_the_countermix(board):
    """Counter check: the teams are the x/y Mtr counters of the countermix (type NKPA Mtr Team), so a
    Mortar Team package sees them in play; a counter in use gives the next free one."""
    from fof import combat, contact

    section(board, steps=2)
    board["countermix"] = {"NKPA Mtr Team": 6}
    board["counter_names"] = {"NKPA Mtr Team": ["NKPA 1/1 Mtr", "NKPA 1/2 Mtr", "NKPA 1/3 Mtr", "NKPA 2/1 Mtr"]}
    board["units"]["NKPA 1/1 Mtr"] = unit("11", side="Enemy", type_name="NKPA Mtr Team")  # placed by a package
    combat.breakdown_step(board, "NKPA 1/82mm Mtr", "F", [])
    assert board["units"]["NKPA 1/2 Mtr"]["type_name"] == "NKPA Mtr Team"
    assert contact.in_play_count(board, "NKPA Mtr Team") == 2


def test_g_rated_unit_cannot_concentrate_fire(board):
    """L662 (Weapons Capability Chart): a G! unit (57mm RCL, Mortar Team) cannot Concentrate Fire;
    an H unit (75mm RCL, Mortar Section) can."""
    import pytest

    from fof import commands, rules

    board["units"]["1/57mm RCL"] = unit("11", vof="G", rng="V", target="21", pdf_only=True)
    board["units"]["G1"] = unit("21", side="Enemy")
    ctx = type("C", (), {})()
    ctx.recipient, ctx.target_name, ctx.o, ctx.success, ctx.prot = (
        board["units"]["1/57mm RCL"],
        "1/57mm RCL",
        {},
        "yes",
        [],
    )
    with pytest.raises(rules.Violation, match="cannot Concentrate Fire"):
        commands._order_concentrate_fire(board, ctx)
