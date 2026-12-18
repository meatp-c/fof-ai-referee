"""L744: Tank Support Area cards (staging, beside the rows, L737) are no mission rows or columns: the top row and the
off-map Fall Back at the enemy edge ignore them."""

from conftest import card, german


def test_support_cards_do_not_raise_the_top_row(board):
    from fof import enemy, state

    for r in (1, 2, 3, 4):
        board["cards"][f"{r}0"] = card(r, 0, staging=True, support=True)
    board["cards"]["40"]["row"] = 4
    board["cards"]["50"] = card(5, 0, staging=True, support=True)
    assert state.top_row(board) == 3
    e = german("33", vof="S")
    board["units"]["E1"] = e
    assert "43" in (enemy.fall_back_offmap(board, e) or "")
