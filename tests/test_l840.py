"""L840 [RULE 8.5 p.65, 8.11.1 p.68]: an Out of Ammo team that falls back out of LOS onto a card with a Spotted
enemy unit stays Spotted; the save was refused before (Spotted and Unspotted enemies on one card)."""

from conftest import unit
from fof import rules
from test_l731_l736 import campaign_board


def _board(board, other_spotted):
    s = campaign_board(board)
    s.update(phase="3.4.2", turn=2, activity="Contact", sight="limited", light=2, weather=0)
    s["units"]["US1"] = unit("11")
    team = dict(side="Enemy", type_name="Weapons Team", steps=1, ooa_fallback=True, ooa_flip=True)
    s["units"]["E1"] = unit("21", spotted=True, status=[rules.FIRE_TEAM_SIDE], **team)
    s["units"]["E2"] = unit("31", side="Enemy", type_name="Squad X", steps=2, spotted=other_spotted)
    return s


def test_next_to_a_spotted_unit_the_team_stays_spotted(cli_game, board, fof_cli):
    cli_game(**_board(board, True))
    code, out = fof_cli("enemyaction", "E1", "Fall Back", "--target=31")
    assert code == 0 and "stays Spotted" in out, out


def test_an_unspotted_unit_there_is_spotted_by_the_arrival_and_keeps_the_team_spotted(cli_game, board, fof_cli):
    cli_game(**_board(board, False))
    code, out = fof_cli("enemyaction", "E1", "Fall Back", "--target=31")
    assert code == 0 and "now all Spotted" in out and "stays Spotted" in out, out


def test_alone_on_its_new_card_the_team_becomes_unspotted(cli_game, board, fof_cli):
    s = _board(board, True)
    del s["units"]["E2"]
    cli_game(**s)
    code, out = fof_cli("enemyaction", "E1", "Fall Back", "--target=31")
    assert code == 0 and "place an Unspotted marker" in out, out
