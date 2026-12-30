"""L829 [Enemy Activity chart key, 5.1.4]: an Infiltrate that is not possible is played as Advance Straight Ahead."""

from conftest import unit
from test_l731_l736 import campaign_board


def _game(board, cli_game, **e1):
    s = campaign_board(board)
    s.update(phase="3.4.2", turn=2, activity="Contact")
    s["units"]["E1"] = unit("32", side="Enemy", type_name="Squad X", steps=2, **e1)
    s["units"]["US1"] = unit("21")
    cli_game(**s)


def test_no_vof_marker_plays_as_advance(cli_game, board, fof_cli):
    _game(board, cli_game)
    code, out = fof_cli("enemyaction", "E1", "Infiltrate towards closest opposing unit")
    assert code == 0 and "played as Advance Straight Ahead" in out and "E1 advances straight ahead to 22" in out, out


def test_mortar_never_infiltrates(cli_game, board, fof_cli):
    _game(board, cli_game, mortar=True, target="21")
    code, out = fof_cli("enemyaction", "E1", "Infiltrate towards closest opposing unit")
    assert code == 0 and "mortar units do not infiltrate" in out, out
