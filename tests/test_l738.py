"""L738: with the level of a missing card fixed by the mission map (card_elevation), no map extension is asked for
when a dark-edged card in between blocks the LOS to it (5.2.2); otherwise reading a of 8.4.5 stays."""

from conftest import card


def test_fixed_level_behind_an_uphill_card_is_not_extended(board):
    from fof import contact

    s = board
    s["cards"]["21"] = card(2, 1, elevation=2, edges="green")
    s["cards"]["31"] = card(3, 1, elevation=3, edges="green")
    s["card_elevation"] = {"41": 4}
    why = contact._fixed_level_blocks(s, "21", 4, 1, False, 0)
    assert why and "level 4" in why and "41" not in s["cards"]


def test_no_fixed_level_or_open_line_keeps_the_extension(board):
    from fof import contact

    s = board
    assert contact._fixed_level_blocks(s, "21", 4, 1, False, 0) is None
    s["card_elevation"] = {"41": 1}
    assert contact._fixed_level_blocks(s, "21", 4, 1, False, 0) is None
