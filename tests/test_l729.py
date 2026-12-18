"""L729: opposing PDFs with a card in between are announced as two single-arrow markers (6.3.1), when the pair
appears and again whenever a VOF marker on that line changes."""

from conftest import unit


def _facing(board):
    board["units"]["2/3"] = unit("11", target="31")
    board["units"]["NKPA 1/1/1"] = unit("31", side="Enemy", target="11")
    return board


def test_new_facing_pair_is_announced_as_two_single_arrows(board):
    from fof import state

    new = _facing(board)
    old = state.copy.deepcopy(new)
    old["units"]["2/3"]["target"] = None
    lines = [x for x in state.marker_changes(old, new) if "single-arrow" in x]
    assert state.facing_pdfs(new) == {("11", "31")}
    assert len(lines) == 1 and "PDF 11 to 31 and 31 to 11" in lines[0] and "21 gets no PDF marker" in lines[0]
    assert not any("double-arrow" in x for x in state.marker_changes(old, new))


def test_said_again_when_a_unit_enters_the_line(board):
    from fof import state

    old = _facing(board)
    new = state.copy.deepcopy(old)
    new["units"]["AT 21"] = unit("21", vof="A", rng="P", steps=1)
    assert any("single-arrow" in x for x in state.marker_changes(old, new))


def test_silent_when_nothing_on_the_line_changes(board):
    from fof import state

    old = _facing(board)
    new = state.copy.deepcopy(old)
    new["units"]["1/1"] = unit("13")
    assert not any("single-arrow" in x for x in state.marker_changes(old, new))


def test_adjacent_cards_are_not_facing(board):
    from fof import state

    board["units"]["2/3"] = unit("21", target="32")
    board["units"]["NKPA 1/1/1"] = unit("32", side="Enemy", target="21")
    assert state.facing_pdfs(board) == set()


def test_own_marker_goes_when_one_side_of_a_facing_pair_ceases_fire(board):
    from fof import state

    old = _facing(board)
    new = state.copy.deepcopy(old)
    new["units"]["2/3"]["target"] = None
    assert "PDF from 11 to 31: nobody fires along it any more, remove the PDF marker [6.1.2]" in state.marker_changes(
        old, new
    )


def test_fire_past_the_neighbour_shares_the_marker_with_its_return_fire(board):
    """The enemy on 31 fires at 11, a unit steps onto 21 and fires at 31: both markers lie on the edge 21/31."""
    from fof import state

    old = _facing(board)
    old["units"]["2/3"]["target"] = None
    new = state.copy.deepcopy(old)
    new["units"]["3/3"] = unit("21", target="31")
    assert state.mutual_pdfs(new) == {("21", "31")} and state.pdf_shared(new, "21", "31")
    lines = state.marker_changes(old, new)
    assert any("edge between 21 and 31 both ways" in x and "double-arrow" in x for x in lines)
    gone = state.copy.deepcopy(new)
    gone["units"]["3/3"]["target"] = None
    assert any("no longer mutual" in x for x in state.marker_changes(new, gone))
