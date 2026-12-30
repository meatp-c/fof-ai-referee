"""L830 [RULE 8.6.5 p.67, 8.1]: the fire a lone mortar opens at the save moves the Activity marker in the same step."""

from conftest import unit
from test_l731_l736 import campaign_board


def test_lone_mortar_reaction_updates_activity(cli_game, board, fof_cli):
    s = campaign_board(board)
    s.update(phase="3.4.2", turn=2, activity="Engaged")
    s["units"]["US1"] = unit("21", target="31")
    s["units"]["E0"] = unit("31", side="Enemy", type_name="Squad X", steps=2, target="21", spotted=True)
    s["units"]["US2"] = unit("12")
    s["units"]["E1"] = unit(
        "22", side="Enemy", type_name="Mortar X", steps=1, mortar=True, vof_rating="G", fire_team_side=True
    )
    cli_game(**s)
    code, out = fof_cli("enemyaction", "E1", "Advance Straight Ahead")
    assert code == 0 and "flip it to its Fire Team side" in out and "becomes Heavily Engaged" in out, out


def test_l831_advance_takes_the_orthogonal_card_when_a_pdf_bars_the_diagonal(cli_game, board, fof_cli):
    s = campaign_board(board)
    s.update(phase="3.4.2", turn=2, activity="Contact", perimeter={"center": "22", "cards": {}})
    s["units"]["US1"] = unit("21", target="12")  # its PDF 21 to 12 lies across the diagonal 11 to 22
    s["units"]["E0"] = unit("12", side="Enemy", type_name="Squad X", steps=2, spotted=True)
    s["units"]["E1"] = unit("11", side="Enemy", type_name="Squad X", steps=2, spotted=True)
    cli_game(**s)
    code, out = fof_cli("enemyaction", "E1", "Advance Straight Ahead")
    assert code == 2 and "12, 21 are equally direct" in out, out
