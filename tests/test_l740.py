"""L740: the PDF and VOF marker changes of one save as one table (card | change), sorted by origin card, beneath each
PDF row the row of its target card with what lies there afterwards (V58). L741: the end of a turn names the Turn
marker move (V64)."""

import copy

from conftest import unit


def _rows(old, new):
    from fof import state

    out = state.marker_table(old, new, state.marker_changes(old, new))
    return out[0].split("\n  ")[1:] if out else []


def _firing(board):
    board["units"]["2/3"] = unit("11", target="21")
    board["units"]["NKPA 1/1/1"] = unit("21", side="Enemy")
    quiet = copy.deepcopy(board)
    quiet["units"]["2/3"]["target"] = None
    return quiet, board


def test_new_pdf_row_is_followed_by_its_target_card(board):
    quiet, firing = _firing(board)
    assert _rows(quiet, firing) == ["11>21 | PDF new (2/3)", "21 | VOF marker Small Arms +0; lies: Small Arms +0"]


def test_gone_pdf_names_what_still_lies_on_the_target_card(board):
    quiet, firing = _firing(board)
    assert _rows(firing, quiet) == ["11>21 | PDF gone", "21 | remove the VOF marker (Small Arms +0); lies: nothing"]


def test_pdf_across_a_shared_edge_names_the_double_arrow(board):
    quiet, firing = _firing(board)
    for s in (quiet, firing):
        s["units"]["NKPA 1/1/1"]["target"] = "11"
    assert _rows(quiet, firing)[0] == "11>21 | PDF new (2/3), double-arrow marker between 11 and 21"
    assert _rows(firing, quiet)[0] == "11>21 | PDF gone, marker between 11 and 21 back to the single arrow"


def test_rows_are_sorted_by_origin_card_and_a_target_card_is_listed_once(board):
    quiet, firing = _firing(board)
    firing["units"]["1/1"] = unit("22", target="21")
    quiet["units"]["1/1"] = unit("22")
    rows = _rows(quiet, firing)
    assert [r.split(" | ")[0] for r in rows] == ["11>21", "21", "22>21"]
    assert rows[1].endswith("lies: Small Arms +0, Crossfire")


def test_point_blank_change_without_a_pdf_gets_its_own_card_row(board):
    board["units"]["2/3"] = unit("21", target="21")
    board["units"]["NKPA AT 21"] = unit("21", side="Enemy", vof="A", rng="P", steps=1, target="21")
    quiet = copy.deepcopy(board)
    for e in quiet["units"].values():
        e["target"] = None
    rows = _rows(quiet, board)
    assert len(rows) == 1 and rows[0].startswith("21 | ")
    assert rows[0].endswith("lies: upper right Small Arms +0, lower left Automatic Weapons -1")


def test_weaker_marker_that_stays_is_listed(board):
    quiet, firing = _firing(board)
    firing["options"] = {"U46_weaker_vof_marker_stays": True}
    more = copy.deepcopy(firing)
    more["units"]["1/W/1"] = unit("12", vof="A", target="21", steps=1)
    rows = _rows(firing, more)
    assert rows[0] == "12>21 | PDF new (1/W/1)"
    assert rows[1].endswith("lies: Automatic Weapons -1, Small Arms +0, Crossfire")


def test_no_table_without_a_marker_change(board):
    _, firing = _firing(board)
    assert _rows(firing, copy.deepcopy(firing)) == []


def test_save_prints_the_table_and_endturn_names_the_turn_marker(cli_game, fof_cli):
    cli_game(phase="3.8", units={"2/3": unit("11"), "NKPA 1/1/1": unit("21", side="Enemy")})
    code, out = fof_cli("endturn")
    assert code == 0, out
    assert "Turn marker from 1 to 2 [3.8 p.17]" in out
    assert "Marker table, card | change (V58):\n  11>21 | PDF new (2/3)" in out
