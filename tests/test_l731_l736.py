"""L731 to L736, notes collected in a mission (synthetic board): no unit table for Staff, the counter name of a Target
marker, infiltration targets without a legal step, no map extension behind Smoke/Incoming!, full TO&E replacements."""

import pytest
from conftest import unit
from test_l702_l715 import campaign_board

HMG = {"unit": "HMG", "type_name": "HMG", "place": "max", "vof_rating": "A", "range": "V", "tripod": True}


def test_l731_staff_gets_no_unit_table(cli_game, board, fof_cli):
    s = campaign_board(board)
    s.update(phase="3.3.2c", turn=2)
    s["units"]["CO XO"] = unit("11", type="Staff", steps=1, vof=None)
    s["units"]["MG"] = unit("11", type="Weapons Team", steps=1)
    s["commands"] = {"CO XO": {"available": 0, "saved": 0, "activated": False, "done": False}}
    cli_game(**s)
    code, out = fof_cli("hq", "CO XO")
    assert code == 0 and "Units of CO XO" not in out, out


def test_l732_target_marker_line_names_the_counter():
    from types import SimpleNamespace

    from fof import fire_support

    s = {"target_marker_names": {"Battery A": "CONCENTRATION 1"}, "fm_group": {"A HE": "Battery A"}, "options": {}}
    ctx = SimpleNamespace(o={}, agency="A HE", prot=[])
    fire_support.move_target_marker(s, ctx, "31", "")
    assert s["target_marker"] and "counter CONCENTRATION 1" in ctx.prot[0]
    ctx2 = SimpleNamespace(o={}, agency="B HE", prot=[])
    fire_support.move_target_marker(s, ctx2, "32", "")
    assert "counter" not in ctx2.prot[0]


def test_l734_closest_card_without_a_step_is_not_offered(cli_game, board, fof_cli):
    s = campaign_board(board)
    s.update(no_diagonal=True, phase="3.4.2", turn=2, activity="Contact")
    s["units"]["E1"] = unit("21", side="Enemy", type_name="Squad X", steps=2)
    s["units"]["US1"] = unit("11", target="21")  # its VOF on 21 makes the Infiltration possible at all (L829)
    s["units"]["US2"] = unit("12")  # diagonal from 21: closest, but no step card
    cli_game(**s)
    code, out = fof_cli("enemyaction", "E1", "Infiltrate to nearest opponent")
    assert code == 2 and "1. 11" in out and "12 (step to -)" not in out, out


def test_l735_no_map_extension_behind_smoke(board):
    """Smoke on 31 blocks every LOS beyond it, at all elevation levels: no card is drawn for row 4."""
    from fof import contact

    board["units"]["US1"] = unit("11")
    board["options"]["U19_extend_to_range"] = True
    board["cards"]["31"]["external"].append({"type": "Smoke", "value": 0, "source": "HC Smoke"})
    cands, missing, reasons = contact._scan_direction(board, dict(HMG), "11", "Front", 3, {"place_vof": True})
    assert missing is None and any("Smoke/Incoming! on 31" in r for r in reasons), reasons


def _between(board, monkeypatch):
    from fof import briefing, state

    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)
    board.update(campaign={"attempt": 1, "replacement_green": "full"}, mission_end=True)
    board["setup_units"] = {"3/3": unit("S1", steps=2, toe_steps=3)}
    board.setdefault("removed_from_play", []).append("3/3")
    board["units"]["AT"] = unit("S1", type="Assault Team", steps=1)
    return board


def test_l736_toe_steps_allow_the_full_squad(board, monkeypatch):
    from fof import campaign, rules

    s = _between(board, monkeypatch)
    with pytest.raises(rules.Violation, match="at most 3"):
        campaign.cmd_reconstitute(s, ["3/3", "--from=AT", "--replacement=3"])
    campaign.cmd_reconstitute(s, ["3/3", "--from=AT", "--replacement=2"])
    assert s["units"]["3/3"]["steps"] == 3 and s["units"]["3/3"]["replacement_steps"] == 2


def test_l736_full_toe_text():
    from fof import campaign

    assert "fully replenish" in campaign.replacement_text({"replacement_green": "full"}, 3)
    prot = []
    campaign.guards_returning({"campaign": {"replacement_green": "full"}}, prot)
    assert prot == []
