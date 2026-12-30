"""L670 to L673 (collected after Naktong Mission 4).
L670: Flip to Front (4.2.3f) of a weapons team with 0 ammo is refused even after a HIT cleared the ooa_flip mark.
L671 (E181): a retreating Paralyzed/Litter Team ends under a free Cover marker of the destination card.
L672: no Point Blank fallback on the trigger card for Max LOS, Max LOS/Range and Close Range packages (8.4.1).
L673: the enemy Target marker of a second package of the same type is moved; option U46 keeps the weaker VOF marker.
L676: a package without PDF is placed by the view of the triggering unit only; out of its own smoke it sees nothing."""

import copy
from types import SimpleNamespace

import pytest
from conftest import unit


# ---- L670
def test_flip_to_front_with_no_ammo_is_refused_without_the_ooa_mark(board):
    from fof import commands, rules

    z = unit("21", type="Weapons Team", status=[rules.FIRE_TEAM_SIDE], ammo={"type": "RCL", "points": 0})
    board["units"]["W1"] = z
    ctx = SimpleNamespace(recipient=z, o={}, target_name="W1", prot=[], success=None, action_id="4.2.3f")
    with pytest.raises(rules.Violation, match="--ooa-flip"):
        commands._order_flip_to_front(board, ctx)
    assert rules.FIRE_TEAM_SIDE in z["status"]


def test_flip_to_front_with_ammo_left_still_works(board):
    from fof import commands, rules

    z = unit("21", type="Weapons Team", status=[rules.FIRE_TEAM_SIDE], ammo={"type": "RCL", "points": 2})
    board["units"]["W1"] = z
    ctx = SimpleNamespace(recipient=z, o={}, target_name="W1", prot=[], success=None, action_id="4.2.3f")
    commands._order_flip_to_front(board, ctx)
    assert rules.FIRE_TEAM_SIDE not in z["status"]


# ---- L671
@pytest.fixture
def retreat_board(board, monkeypatch):
    from fof import briefing, state

    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)
    board.update(phase="3.5.2", mission="x")
    board["units"]["E1"] = unit("33", side="Enemy", target="22")
    board["units"]["PT"] = unit("22", type="Paralyzed Team", steps=1, vof=None)
    return board


def test_retreat_ends_under_the_only_cover_marker(retreat_board):
    from fof import phase

    s = retreat_board
    s["cards"]["12"]["cover"] = [{"id": "C1", "type": "Foxholes", "value": 1}]
    phase.cmd_retreat(s, ["PT", "12"])
    assert s["units"]["PT"]["card"] == "12" and s["units"]["PT"]["area"] == "C1"


def test_retreat_with_two_cover_markers_asks_the_player(retreat_board):
    from fof import phase, rules

    s = retreat_board
    s["cards"]["12"]["cover"] = [
        {"id": "C1", "type": "Foxholes", "value": 1},
        {"id": "C2", "type": "Foxholes", "value": 1},
    ]
    with pytest.raises(rules.Violation, match="C1, C2, the player chooses"):
        phase.cmd_retreat(s, ["PT", "12"])
    assert s["units"]["PT"]["card"] == "22"  # nothing booked
    phase.cmd_retreat(s, ["PT", "12", "--area=C2"])
    assert s["units"]["PT"]["area"] == "C2"


def test_retreat_into_the_open_stays_possible_and_enemy_cover_is_not_used(retreat_board):
    from fof import phase

    s = retreat_board
    s["cards"]["12"]["cover"] = [{"id": "C1", "type": "Foxholes", "value": 1}]
    s["units"]["E2"] = unit("12", side="Enemy", area="C1")
    phase.cmd_retreat(s, ["PT", "12"])
    assert s["units"]["PT"]["area"] == "open"


# ---- L672
@pytest.mark.parametrize("place", ["max", "max_los", "close"])
def test_no_point_blank_placement_on_the_trigger_card(board, place):
    from fof import contact, rules

    u = {"unit": "S", "type_name": "S", "type": "Squad", "place": place, "range": "L"}
    with pytest.raises(rules.Violation, match="8.4.1"):
        contact._given_place(board, u, "11", "11", "Front", 3)


# ---- L673
def test_second_spotter_package_moves_the_target_marker(board):
    from fof import contact

    u = {"unit": "Spotter", "type": "Spotter", "type_name": "Mortar Spotter", "steps": 1, "place": "max_los"}
    prot = []
    contact.package_unit(board, dict(u), {"pc": 3}, "33", "13", "1", {}, None, None, {}, prot)
    assert any("Place the enemy Target marker (Mortar Spotter) on 13" in p for p in prot)
    prot = []
    contact.package_unit(board, dict(u), {"pc": 3}, "32", "12", "1", {}, None, None, {}, prot)
    assert any("Move the enemy Target marker (Mortar Spotter) from 13 to 12" in p for p in prot)
    assert board["enemy_target"]["Mortar Spotter"] == "12"


def _two_shooters(board):
    board["units"]["US1"] = unit("22")
    board["units"]["E1"] = unit("32", side="Enemy", target="22")
    old = copy.deepcopy(board)
    board["units"]["E2"] = unit("21", side="Enemy", vof="A", target="22")
    return old, board


def test_stronger_vof_swaps_the_marker_by_default(board):
    from fof import state

    old, new = _two_shooters(board)
    lines = state.marker_changes(old, new)
    assert any("22: VOF marker Small Arms +0 becomes Automatic Weapons -1" in x for x in lines)


def test_option_u46_adds_the_stronger_marker_and_keeps_the_weaker(board):
    from fof import state

    board["options"]["U46_weaker_vof_marker_stays"] = True
    old, new = _two_shooters(board)
    lines = state.marker_changes(old, new)
    assert any("22: add the VOF marker Automatic Weapons -1 next to Small Arms +0" in x for x in lines)
    back = state.marker_changes(new, old)  # the stronger source ends, the weaker one still fires
    assert any("22: remove the VOF marker Automatic Weapons -1; Small Arms +0 now counts" in x for x in back)


# ---- L676
def _place_from(board, place_vof, smoke_on):
    from fof import contact

    board["cards"][smoke_on]["external"].append({"type": "Smoke", "value": 0, "source": "HC Smoke"})
    u = {"unit": "S", "type_name": "S", "type": "Squad", "place": "max", "range": "L"}
    places = []
    contact.contact_choose_places(board, [u], [u], "11", {}, {"place_vof": place_vof}, places, [], [], ["Front"], {})
    return places


def test_package_without_pdf_has_no_place_when_the_trigger_card_is_smoked(board):
    from fof import rules

    with pytest.raises(rules.Violation, match="no valid card"):
        _place_from(board, False, "11")


def test_package_with_pdf_still_fires_into_the_smoked_trigger_card(board):
    assert _place_from(board, True, "11") == ["31"]


def test_package_without_pdf_is_seen_on_a_smoked_card(board):
    assert _place_from(board, False, "31") == ["31"]
