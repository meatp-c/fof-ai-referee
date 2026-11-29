"""L651: end-of-mission housekeeping collected during Naktong Mission 3."""

import pytest
from conftest import card, unit
from fof import briefing, campaign, combat, commands, enemy, state


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)


def test_replacement_text_names_a_campaign_without_replacements():
    assert "8 Green plus 2 Veteran" in campaign.replacement_text(
        {"replacement_green": 8, "veteran_per_casualties": 4}, 11
    )
    k = {"replacement_green": 0, "veteran_per_casualties": 0, "replacement_note": "CSR 4"}
    assert campaign.replacement_text(k, 11) == "no replacements after this mission (CSR 4)"


def test_move_into_the_staging_area_gets_the_infiltrate_hint(board, quiet):
    """L677 (K66) replaces L651 (b): a Move from the map into the Staging Area marks the unit Exposed, so an
    Infiltrate is worth offering; an intended Move goes with --plain=yes and ends Exposed."""
    from fof import rules

    board.update(turn=2, active_hq="1st PLT HQ")
    board["cards"]["S1"] = card(0, 1, staging=True)
    board["commands"]["1st PLT HQ"] = {"available": 6, "saved": 0, "activated": True, "done": False}
    board["units"]["1st PLT HQ"] = unit("11", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    board["units"]["Enemy 1"] = unit("21", side="Enemy", target="11")  # VOF on the origin card (5.1.4)
    with pytest.raises(rules.Violation, match="could infiltrate to S1"):
        commands.cmd_order(board, ["1st PLT HQ", "1st PLT HQ", "4.2.2a", "--target=S1"])
    commands.cmd_order(board, ["1st PLT HQ", "1st PLT HQ", "4.2.2a", "--target=S1", "--plain=yes"])
    hq = board["units"]["1st PLT HQ"]
    assert hq["card"] == "S1" and rules.EXPOSED in hq["status"]


def test_last_step_message_names_the_pinned_marker(board):
    board["units"]["Enemy 1"] = unit("21", side="Enemy", steps=1, last_step="Fire Team", type="Squad")
    prot = []
    assert combat.last_step_conversion(board, "Enemy 1", prot)
    assert any("generic Fire Team" in line and ", Pinned" in line for line in prot)


def test_enemy_beyond_a_side_boundary_advances_diagonally(board, quiet):
    """L652 (E162, rules forum): no card straight ahead, the way to the staging area is diagonal."""
    board.update(phase="3.4.2", enemy_tactic="Overrun")
    board["cards"]["20"] = card(2, 0, outside=True)
    board["units"]["Enemy 1"] = unit("20", side="Enemy")
    board["units"]["1/1"] = unit("11")
    enemy.cmd_enemy_action(board, ["Enemy 1", "Advance Straight Ahead"])
    assert board["units"]["Enemy 1"]["card"] == "11"
