"""L836: an event table without a column for the current turn gives no event and asks for no draw."""

import pytest
from conftest import unit
from fof import events, rules


def _board(board, turn):
    board.update(
        turn=turn,
        phase="3.4.1",
        event_tables={"friendly": [], "enemy": [{"id": "rally", "text": "Rally", "r": {"2-6": "1-10"}}]},
    )
    board["units"]["US1"] = unit("21")
    return board


def test_column_by_turn(board):
    assert events.has_column(_board(board, 6), False) and not events.has_column(_board(board, 7), False)


def test_no_draw_without_a_column(board):
    with pytest.raises(rules.Violation, match="no column for turn 7"):
        events.cmd_event(_board(board, 7), ["?", "yes", "3"])
