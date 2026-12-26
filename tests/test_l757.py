"""L757: virtual Action Deck with discard pile and reshuffle card (2.2.3). Synthetic cards, deck file in the test's
own game folder."""

import json

import pytest

from fof import deck, rules, state


def _cards(n=5):
    c = {
        str(i): {
            "commands": i, "initiative": 1, "attempt": "Rally", "symbols": ["Burst"], "at": 0,
            "combat": {f"{v:+d}" if v else "0": "PIN" for v in range(-4, 7)},
            "hit_effect": {"Vet": "P", "Line": "L", "Green": "C"},
            "random": {str(k): 1 for k in range(2, 13)},
        }
        for i in range(1, n + 1)
    }  # fmt: skip
    c[str(n + 1)] = {"type": "Reshuffle Action Deck"}
    return c


def _file():
    return json.loads((state.game_dir() / deck.FILE).read_text(encoding="utf-8"))


def test_drawn_cards_go_to_the_discard_pile_until_the_reshuffle_card():
    cards = _cards()
    seen = []
    for _ in range(40):
        drawn, reshuffle = deck.draw(2, cards)
        assert len(drawn) == 2 and "6" not in drawn and len(set(drawn)) == 2
        d = _file()
        assert sorted(d["pile"] + d["discard"], key=int) == ["1", "2", "3", "4", "5", "6"]
        if reshuffle:
            assert d["discard"] == [] and len(d["pile"]) == 6
            seen = []
        else:
            assert not set(drawn) & set(seen)  # no card twice between two reshuffles
            seen += drawn
            assert sorted(d["discard"]) == sorted(seen)


def test_draw_larger_than_the_rest_of_the_pile_finishes_with_the_discards():
    cards = _cards()
    (state.game_dir() / deck.FILE).write_text(json.dumps({"pile": ["6", "1"], "discard": ["2", "3", "4", "5"]}))
    drawn, reshuffle = deck.draw(3, cards)
    assert reshuffle and drawn[0] == "1" and len(set(drawn)) == 3 and len(_file()["pile"]) == 6


def test_card_line_and_missing_card_data():
    line = deck.card_line("3", _cards()["3"], r=5, ncm=-7)
    assert "helmet 3" in line and "R5 = 1" in line and line.endswith("NCM -4: PIN")
    assert deck.card_line("3", _cards()["3"], hit=True) == "#3: Hit Effects Veteran P, Line L, Green C"
    assert "NCM +0: PIN" in deck.card_line("3", _cards()["3"], ncm=0)
    with pytest.raises(rules.Violation, match="action card data"):
        deck.draw(1, {})
