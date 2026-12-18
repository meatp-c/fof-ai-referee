"""L730: the enemy's downhill hand grenade at Close Range (grenade_downhill) is booked as a Grenade Attack: a miss
places the Grenade Miss Modifier on the target card, a hit places the Grenade marker and no Concentrated Fire."""

import json

from conftest import unit
from test_l702_l715 import campaign_board


def _game(cli_game, board):
    s = campaign_board(board)
    s.update(grenade_downhill=True, phase="3.4.2", turn=2, activity="Contact")
    s["cards"]["31"]["elevation"] = 2
    s["units"]["E1"] = unit("31", side="Enemy", target="21", type_name="Squad X", steps=2)
    s["units"]["AT 21"] = unit("21", vof="A", rng="P", steps=1, type="Assault Team")
    return cli_game(**s)


def test_missed_downhill_grenade_places_the_miss_modifier(cli_game, board, fof_cli):
    game = _game(cli_game, board)
    code, out = fof_cli("enemyaction", "E1", "Grenade Attack (or Concentrate Fire)", "--success=no")
    assert code == 0 and "Grenade Miss Modifier (-1) on 21" in out, out
    assert json.loads((game / "game_state.json").read_text(encoding="utf-8"))["cards"]["21"].get("grenade_miss")


def test_downhill_grenade_hit_is_a_grenade_marker(cli_game, board, fof_cli):
    game = _game(cli_game, board)
    code, out = fof_cli("enemyaction", "E1", "Grenade Attack (or Concentrate Fire)", "--success=yes", "--unit=AT 21")
    assert code == 0 and "Concentrated Fire marker" not in out, out
    e = json.loads((game / "game_state.json").read_text(encoding="utf-8"))["units"]["AT 21"]
    assert not e.get("cf") and "Grenade" in out
