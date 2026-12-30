"""L812 [7.10.1]: only Point Blank combat stops a Ranged Grenade Attack, not an Unspotted Spotter on the own card."""

import pytest

from conftest import _hq_board, unit
from fof import commands, rules


def test_unspotted_spotter_on_the_own_card_is_no_combat(board, monkeypatch):
    s = _hq_board(board, monkeypatch)
    s["units"]["2/1"] = unit("22", grenade_launcher=True, grenade_ranged=True, platoon="1")
    s["units"]["G1"] = unit("33", side="Enemy")
    s["units"]["Spotter"] = e = unit("22", side="Enemy", vof=None, spotter=True)
    args = ["1st PLT HQ", "2/1", "4.2.4d", "--target=33", "--unit=G1", "--success=yes"]
    with pytest.raises(rules.Violation, match="Point Blank combat"):
        commands.cmd_order(s, args)
    e["spotted"] = False
    commands.cmd_order(s, args)
    assert any("Grenade VOF" in p["text"] for p in s["protocol"]), s["protocol"][-1]
