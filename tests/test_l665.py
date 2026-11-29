"""L665: a unit under a Grenade VOF marker is under a VOF marker and keeps its Pinned marker in 3.7.3."""

from conftest import unit


def test_grenade_marker_keeps_pinned(board):
    from fof import phase, rules

    board["units"]["NKPA 1/1/3"] = unit("33", side="Enemy", status=[rules.PINNED], grenade=[-4])
    board["units"]["NKPA P 31"] = unit("31", side="Enemy", status=[rules.PINNED])
    phase._enter_3_7_3(board, [])
    assert rules.PINNED in board["units"]["NKPA 1/1/3"]["status"]
    assert rules.PINNED not in board["units"]["NKPA P 31"]["status"]
