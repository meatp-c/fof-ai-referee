"""L756: a Rally Action is automatic only without any VOF marker on the card (Action Menu 4.2.3, 6.5.1); the player's own
Point Blank VOF counts. Synthetic board."""

import pytest
from conftest import unit
from test_l702_l715 import campaign_board

from fof import briefing, commands, fire, rules, state


@pytest.fixture
def pinned(board, monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: None)
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)
    s = campaign_board(board)
    s["units"]["1/1"] = unit("21", steps=3, target="21")
    s["units"]["1/2"] = unit("21", status=[rules.PINNED])
    s["units"]["E 1"] = unit("21", side="Enemy", vof=None)
    return s


def _rally(s, success):
    e = s["units"]["1/2"]
    ctx = type(
        "Ctx", (), {"recipient": e, "target_name": "1/2", "prot": [], "success": success, "action_id": "4.2.3a"}
    )()
    commands._order_rally(s, ctx)
    return state.pinned(e)


def test_own_point_blank_vof_makes_the_rally_an_attempt(pinned):
    assert fire.vof_against(pinned, "21", "US") is None and fire.any_vof(pinned, "21")
    assert _rally(pinned, "no")
    assert not _rally(pinned, "yes")


def test_no_vof_marker_is_automatic(pinned):
    pinned["units"]["1/1"]["target"] = None
    assert not fire.any_vof(pinned, "21") and not _rally(pinned, None)
