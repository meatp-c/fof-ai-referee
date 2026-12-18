"""L743: fixes found in play. No Infiltrate offer to an Exposed unit (5.1.4); one fire-target draw per card and no
extra PDF for a unit that can fire along the card's PDF (6.3.5); the R# column that keeps the proportions of the
placeable packages (V63)."""

import types

import pytest
from conftest import german, unit


def test_proportional_draw_keeps_the_proportions():
    from fof import contact

    two = ["R# 9/10 = package 5", "R# 10/10 = package 7"]
    assert contact.proportional_draw(two, 6) == [
        "Same proportions in one draw (V63): R2: 1 = package 5; 2 = package 7."
    ]
    five = [f"R# {b}/10 = package {p}" for p, b in (("1", "1-4"), ("2", "5-6"), ("3", "7"), ("4", "8"), ("5", "9"))]
    assert contact.proportional_draw(five, 6) == [
        "Same proportions in one draw (V63): R9: 1-4 = package 1; 5-6 = package 2; 7 = package 3; 8 = package 4; "
        "9 = package 5."
    ]
    assert contact.proportional_draw(["R# 1-4/10 = package 1", "R# 5-6/10 = package 2"], 6)[0].startswith(
        "Same proportions in one draw (V63): R3: 1-2 = package 1; 3 = package 2"
    )


def test_proportional_draw_single_package_and_nothing_to_redraw():
    from fof import contact

    assert contact.proportional_draw(["R# 7/10 = package 3"], 6) == [
        "Only package 3 can be placed: take it without a draw (V63)."
    ]
    assert contact.proportional_draw(["R# 1-5/10 = package 1", "R# 6-10/10 = package 2"], 2) == []


def _two_pending(board):
    board["units"]["US1"] = unit("11")
    board["units"]["US2"] = unit("13")
    board["units"]["E1"] = german("22", vof="S", rng="C")
    board["units"]["E2"] = german("22", vof="S", rng="C")
    return board


def test_one_draw_per_card_and_no_repeated_prompt(board):
    from fof import fire

    s, prot = _two_pending(board), []
    fire.open_fire(s, prot)
    fire.open_fire(s, prot)  # the Clean Up calls it more than once
    assert s["units"]["E1"]["target_open"] == s["units"]["E2"]["target_open"] == ["11", "13"]
    assert [x for x in prot if x.startswith("E1")] == [
        'E1: determine fire target by R# from 11, 13, then fof.py fire "E1" <card> [6.1.1]'
    ]
    assert [x for x in prot if x.startswith("E2")] == [
        "E2: joins the PDF drawn for E1 if it can fire along it, no draw of its own [6.3.5 p.43]"
    ]


def test_fire_refuses_an_extra_pdf_after_the_unit_joined(board, monkeypatch):
    from fof import briefing, commands, fire, rules, state

    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: None)
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)
    s = _two_pending(board)
    fire.open_fire(s, [])
    commands.cmd_fire(s, ["E1", "13"])
    assert s["units"]["E2"]["target"] == "13" and "target_open" not in s["units"]["E2"]
    with pytest.raises(rules.Violation, match="no extra PDF"):
        commands.cmd_fire(s, ["E2", "11"])


def test_no_infiltrate_offer_for_an_exposed_unit(board):
    from fof import commands, rules

    s = board
    s["cards"]["21"]["cover"] = [{"id": "C1", "type": "Basic Cover", "value": 1}]
    s["units"]["E1"] = german("31", vof="S", target="21")
    e = unit("21", vof=None, type="FO", steps=1, status=[rules.EXPOSED])
    s["units"]["FO"] = e
    ctx = types.SimpleNamespace(recipient=e, recipient_card=s["cards"]["21"], target_name="FO")
    commands._offer_infiltrate_within(s, ctx, None, "C1")  # no Violation
    e["status"] = []
    with pytest.raises(rules.Violation, match="could infiltrate within"):
        commands._offer_infiltrate_within(s, ctx, None, "C1")
