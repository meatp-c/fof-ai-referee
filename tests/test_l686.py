"""L686: map extension for Max LOS/Range follows the official reading (K75): keep drawing out to the maximum range,
a card that blocks the view ends neither the walk nor the extension [RULE 8.4.5 p.65]. A new card behind occupied
cards is not asked for when the unit cannot fire over them [RULE 8.4.3 p.63-64, example 1]."""

import pytest
from conftest import card, unit

SQUAD = {"unit": "Squad", "type_name": "Squad", "place": "max", "vof_rating": "S", "range": "L"}
HMG = {"unit": "HMG", "type_name": "HMG", "place": "max", "vof_rating": "A", "range": "V", "tripod": True}
PDF = {"place_vof": True}


def test_extension_is_asked_for_although_a_valid_card_exists(board):
    """Front from 21: 31 is valid, range L reaches row 4; reading a draws the card, reading b (E18) stays on 31."""
    from fof import contact, rules

    board["units"]["US1"] = unit("21")
    board["options"]["U19_extend_to_range"] = False
    assert contact._place_in_direction(board, dict(SQUAD), "21", "Front", 2, PDF) == "31"
    board["options"]["U19_extend_to_range"] = True
    with pytest.raises(rules.Violation, match="card row 4 column 1 missing"):
        contact._place_in_direction(board, dict(SQUAD), "21", "Front", 2, PDF)
    board["cards"]["41"] = card(4, 1)
    assert contact._place_in_direction(board, dict(SQUAD), "21", "Front", 2, PDF) == "41"


def test_reading_a_walks_on_behind_a_card_without_los(board):
    """Front from 11 at range V: the Hill on 21 hides 31, the walk still reaches row 4 (a Hill there could see).
    Smoke or Incoming! on the line is different, it blocks at every elevation (L735, tests/test_l731_l736.py)."""
    from fof import contact

    board["units"]["US1"] = unit("11")
    board["cards"]["21"]["elevation"] = 2
    cands, missing, reasons = contact._scan_direction(board, dict(HMG), "11", "Front", 3, PDF)
    assert cands == ["21"] and missing == (4, 1) and any(r.startswith("31: no LOS") for r in reasons)
    board["options"]["U19_extend_to_range"] = False
    assert contact._scan_direction(board, dict(HMG), "11", "Front", 3, PDF)[1] is None


@pytest.mark.parametrize("side, word", [("Enemy", "own enemy"), ("US", "friendly")])
def test_no_extension_behind_occupied_cards_for_a_squad(board, side, word):
    """Front from 21 with units on 31: a squad cannot fire through them, so no card is drawn for row 4."""
    from fof import contact

    board["units"]["US1"] = unit("21")
    board["units"]["X"] = unit("31", side=side)
    cands, missing, reasons = contact._scan_direction(board, dict(SQUAD), "21", "Front", 2, PDF)
    assert cands == [] and missing is None
    assert f"row 4 column 1: no map extension, {word} units on 31 lie in between (8.4.3)" in reasons


def test_extension_behind_occupied_cards_for_a_weapon_that_can_fire_over_them(board):
    """An HMG on a tripod could fire over the units from a Hill: the card is drawn; a package without PDF as well."""
    from fof import contact

    board["units"]["US1"] = unit("21")
    board["units"]["E1"] = unit("31", side="Enemy")
    assert contact._scan_direction(board, dict(HMG), "21", "Front", 3, PDF)[1] == (4, 1)
    patrol = dict(SQUAD, place="max_los")
    assert contact._scan_direction(board, patrol, "21", "Front", 3, {"place_vof": False})[1] == (4, 1)
