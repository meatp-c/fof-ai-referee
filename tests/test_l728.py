"""L728 [Heartbreak Ridge M3 p.22]: 'A successful Napalm attack hits the target card and 1 adjacent card'; the player
chooses the second card, out of LOS allowed (rules forum). Synthetic board."""

from types import SimpleNamespace

import pytest

from fof import fire_support, rules


def _ctx(s, **o):
    s.update(
        fm_values={"Air Strike": -8},
        fire_missions={"Air Strike": 3},
        fm_air=["Air Strike"],
        fm_two_cards=["Air Strike"],
    )
    return SimpleNamespace(o={f"--{k}": v for k, v in o.items()}, agency="Air Strike", target_name="FAC", prot=[])


def test_napalm_needs_an_adjacent_second_card(board):
    s = board
    ctx = _ctx(s)
    with pytest.raises(rules.Violation, match="--second"):
        fire_support._cff_pending(s, ctx, "22", "22")
    ctx = _ctx(s, second="42")  # two rows away
    with pytest.raises(rules.Violation, match="--second"):
        fire_support._cff_pending(s, ctx, "22", "22")


def test_napalm_places_two_pending_markers(board):
    s = board
    ctx = _ctx(s, second="32")
    fire_support._cff_pending(s, ctx, "22", "22")
    for k in ("22", "32"):
        assert any(x["type"] == "Pending" and x.get("air") for x in s["cards"][k]["external"])
    assert s["fire_missions"]["Air Strike"] == 2


def test_short_napalm_hits_one_card_only(board):
    s = board
    ctx = _ctx(s)
    fire_support._cff_pending(s, ctx, "22", "21")  # Short elsewhere: no second card asked
    assert sum(1 for k in s["cards"] if any(x["type"] == "Pending" for x in s["cards"][k].get("external", []))) == 1
