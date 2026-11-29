"""L664: a double-headed PDF marker only between adjacent cards. The marker lies on the edge of the firing card
(6.3.1), so with a card in between each side keeps its own single-arrow marker."""

from conftest import unit


def test_mutual_fire_across_a_card_keeps_two_markers(board):
    from fof import state

    board["units"]["2/3"] = unit("11", target="31")
    board["units"]["NKPA 1/1/1"] = unit("31", side="Enemy", target="11")
    assert state.mutual_pdfs(board) == set()
    old = state.copy.deepcopy(board)
    old["units"]["NKPA 1/1/1"]["target"] = None
    assert not any("double-arrow" in x for x in state.marker_changes(old, board))


def test_adjacent_mutual_fire_shares_one_marker(board):
    from fof import state

    board["units"]["2/3"] = unit("21", target="32")
    board["units"]["NKPA 1/1/1"] = unit("32", side="Enemy", target="21")
    assert state.mutual_pdfs(board) == {("21", "32")}
