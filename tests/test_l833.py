"""L833: a Fall Back event that leads away from the closest US unit towards the best terrain (setup key away)."""

from conftest import unit
from fof import events
from test_l731_l736 import campaign_board


def _board(board):
    s = campaign_board(board)
    s.update(no_enemy_side=True)
    s["units"]["US1"] = unit("21")
    s["units"]["E1"] = unit("22", side="Enemy", type_name="Squad X", steps=2, spotted=True)
    return s


def test_takes_the_far_side_card_with_the_best_terrain(board):
    s = _board(board)
    s["cards"]["13"]["cc"], s["cards"]["33"]["cc"] = 1, 3
    assert events.away_fall_back(s, s["units"]["E1"]) == (["33"], None)


def test_tie_and_us_held_cards(board):
    s = _board(board)
    assert events.away_fall_back(s, s["units"]["E1"])[0] == ["13", "23", "33"]
    s["units"]["US2"] = unit("23")  # now 21 and 23 are equally close: their directions cancel, both far sides count
    s["units"]["US3"] = unit("12")
    assert "12" not in events.away_fall_back(s, s["units"]["E1"])[0]
