"""L758 to L762, notes collected in play: Infiltrate offer for Fire and Litter Teams (4.2.5), target card of a Grenade
Attack from --unit (7.10.1), repeat rule for every team of a Reconstitute Squad attempt (4.2), no HQ originator for
a unit's own action under General Initiative (6.5.1), sequence --draw from the virtual deck. Synthetic boards."""

from types import SimpleNamespace

import pytest
from conftest import card, unit
from test_l702_l715 import campaign_board

from fof import commands, deck, grenades, rules, setup, state, vehicles


def test_l758_litter_team_infiltrates_only_to_a_friendly_card_without_vof(board):
    s = campaign_board(board)
    s["cards"]["S1"] = card(0, 1, staging=True)
    s["units"]["1/1"] = unit("21", steps=3, target="21")  # its Point Blank VOF marker lies on 21 (5.1.4)
    s["units"]["E 1"] = unit("21", side="Enemy", vof=None)
    lt = s["units"]["L 21"] = unit("21", type="Litter Team", vof=None, steps=1)
    ft = s["units"]["FT 21"] = unit("21", type="Fire Team", steps=1)
    at = s["units"]["AT 21"] = unit("21", type="Assault Team", steps=1)
    assert not commands.infiltrate_possible(s, lt, "S1") and not commands.infiltrate_possible(s, ft, "11")
    s["units"]["2/1"] = unit("11", steps=3)
    assert commands.infiltrate_possible(s, lt, "11") and commands.infiltrate_possible(s, ft, "11")
    assert commands.infiltrate_possible(s, at, "22")  # the Assault Team has no such limit


def test_l759_grenade_target_card_comes_from_the_named_unit(board):
    s = campaign_board(board)
    e = s["units"]["2/W/1"] = unit("21", steps=1, type="Weapons Team")
    s["units"]["E 1"] = unit("31", side="Enemy")
    o = {"--unit": "E 1"}
    assert grenades._target_card(s, e, o) == "31" and o["--target"] == "31"
    assert grenades._target_card(s, e, {"--unit": "C1"}) == "21"
    assert grenades._target_card(s, e, {"--unit": "E 1", "--target": "22"}) == "22"


def test_l760_further_teams_of_a_reconstitute_attempt_cannot_repeat_it(board):
    s = campaign_board(board)
    s.update(removed_from_play=["1/2"], setup_units={"1/2": {"steps": 3}}, impulse_actions={"FT b": ["4.2.3i"]})
    for n in ("FT a", "FT b", "FT c"):
        s["units"][n] = unit("21", type="Fire Team", steps=1)
    ctx = SimpleNamespace(
        target_name="FT a", recipient=s["units"]["FT a"], o={"--squad": "1/2", "--with": "FT b,FT c"},
        action_id="4.2.3i", name="Attempt to Reconstitute Squad", late_order=None, success="no", prot=[], moved=[],
    )  # fmt: skip
    with pytest.raises(rules.Violation, match="FT b already took part"):
        commands._check_reconstitute_squad(s, ctx)
    s["impulse_actions"] = {}
    commands._order_reconstitute_squad(s, ctx)
    assert ctx.moved == ["FT a", "FT b", "FT c"]


def test_l761_no_hq_originator_for_a_rally_under_general_initiative(board):
    s = campaign_board(board)
    s["units"]["HQ"] = unit("21", type="HQ", level="PLT", platoon="1", steps=1, vof=None)
    p = s["units"]["P 21"] = unit("21", type="Paralyzed Team", steps=1, vof=None)
    ctx = SimpleNamespace(
        gi=True, o={"--originator": "HQ"}, target_name="P 21", recipient=p, action_id="4.2.3b",
        originator_kind=None, name="Rally", rule="4.2.3b p.24",
    )  # fmt: skip
    with pytest.raises(rules.Violation, match="own attempt"):
        commands.resolve_originator(s, ctx)
    ctx.o = {}
    commands.resolve_originator(s, ctx)
    assert ctx.orig_name == "P 21"
    ctx.o, ctx.action_id = {"--originator": "HQ"}, "4.2.3i"  # always needs an HQ (4.1.3)
    commands.resolve_originator(s, ctx)
    assert ctx.orig_name == "HQ"


def test_l762_sequence_draw_takes_its_cards_from_the_virtual_deck(board, monkeypatch):
    cards = {str(n): {"random": {str(c): 1 for c in range(2, 13)}} for n in range(1, 9)}
    cards["9"] = {"type": "Reshuffle Action Deck"}
    monkeypatch.setattr(vehicles, "_cards", lambda: cards)
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s.setdefault("log", []).append(text))
    monkeypatch.setattr(setup.briefing, "print_board", lambda prot, s: None)
    setup.cmd_sequence(board, ["a,b,c", "--draw"])
    d = __import__("json").loads((state.game_dir() / deck.FILE).read_text(encoding="utf-8"))
    assert "virtual deck" in board["log"][0] and len(d["pile"]) + len(d["discard"]) == 9
    # two cards used; the reshuffle card with the second draw empties the discards, with the first it leaves one
    assert len(d["discard"]) in (0, 1, 2)
