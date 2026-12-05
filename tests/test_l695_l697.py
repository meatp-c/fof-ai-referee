"""Naktong Mission 6 (Battle for Hill 201):
L695 [Naktong M6 MSR 2 p.39]: KATUSA steps do not supplement or reconstitute regular squads or a Platoon HQ and are
not promoted to Veteran.
L696 [RULE 7.16.2 G p.58]: an Air Strike needs a mark (colored smoke on the closest friendly card or a WP Fire
Mission on the target) and flips to an Air Strike! marker in 3.7.1.
L697 [Naktong M6 p.38]: Flank Company Pinned Down adds a column inside the boundary with the PC markers of each row."""

import pytest
from conftest import unit

from fof import briefing, campaign, events, fire_support, phase, rules, state


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)


def test_katusa_is_not_promoted_to_veteran(board, quiet):
    s = board
    s.update(campaign={"attempt": 1, "xp": 10}, mission_end=True)
    s["units"]["1/KATUSA"] = unit("11", type="Squad", steps=3, experience="Line", katusa=True)
    with pytest.raises(rules.Violation, match="KATUSA units cannot be promoted to Veteran"):
        campaign.cmd_xp_promote(s, ["1/KATUSA", "--from=Line"])


def test_katusa_does_not_reconstitute_a_platoon_hq(board, quiet):
    s = board
    s.update(campaign={"attempt": 1, "xp": 10}, mission_end=True, removed_from_play=["1st PLT HQ"])
    s["setup_units"] = {"1st PLT HQ": unit("11", vof=None, type="HQ", level="PLT", platoon="1", steps=1)}
    s["units"]["KATUSA FT"] = unit("21", type="Fire Team", steps=1, platoon="1", katusa=True)
    with pytest.raises(rules.Violation, match="KATUSA steps cannot be used to reconstitute a Platoon HQ"):
        campaign.cmd_reconstitute(s, ["1st PLT HQ", "--from=KATUSA FT"])


def _air(board):
    s = board
    s["fm_air"] = ["Air Strike"]
    s["units"]["FAC"] = unit("11", vof=None, type="FO", steps=1)
    s["units"]["1/1"] = unit("21", vof="A", steps=2)
    return s


def test_air_strike_without_mark_is_refused(board):
    s = _air(board)
    with pytest.raises(rules.Violation, match=r"place a mark first.*\(21; Deploy Pyrotechnic"):
        fire_support.air_strike_mark(s, "31")


@pytest.mark.parametrize("where", ["smoke", "wp"])
def test_air_strike_with_mark(board, where):
    s = _air(board)
    if where == "smoke":
        s["cards"]["21"]["pyro"] = ["Red Smoke"]
    else:
        s["cards"]["31"]["external"].append({"type": "Pending", "agency": "105mm WP", "side": "US", "value": -4})
    fire_support.air_strike_mark(s, "31")  # no Violation


def test_smoke_on_a_farther_card_is_no_mark(board):
    s = _air(board)
    s["cards"]["11"]["pyro"] = ["Red Smoke"]  # FAC's card, two cards from 31; 1/1 on 21 is closer
    with pytest.raises(rules.Violation, match="place a mark first"):
        fire_support.air_strike_mark(s, "31")


def test_pending_air_strike_flips_to_air_strike_marker(board):
    s = board
    s["cards"]["31"]["external"].append(
        {"type": "Pending", "agency": "Air Strike", "side": "US", "value": -7, "air": True}
    )
    prot = []
    phase._enter_3_7_1(s, prot)
    x = s["cards"]["31"]["external"][0]
    assert x["type"] == "AirStrike" and "air" not in x
    assert any("Air Strike" in p for p in prot)


def _m6(board):
    s = board  # rows 1-3, columns 1-3; row 1 PC C, row 2 PC B, row 3 without
    for k, c in s["cards"].items():
        c["pc"] = {1: "C", 2: "B"}.get(c["row"])
    s["cards"]["33"]["elevation"] = 2  # the neighbouring card gives the elevation of the new one
    s["cards"]["S1"] = {"terrain": "Staging Area", "row": 0, "column": 1, "staging": True, "cover": [], "external": []}
    s["pc_start"] = {k: c["pc"] for k, c in s["cards"].items() if c.get("pc")}
    return s


def test_flank_company_pinned_down_needs_the_side(board):
    s = _m6(board)
    with pytest.raises(rules.Violation, match="--side=left\\|right"):
        events._friendly_flank_pinned(s, {}, {}, [], "flank_pinned")


def test_flank_company_pinned_down_adds_a_column(board):
    s = _m6(board)
    s["cards"]["24"] = {"terrain": None, "row": 2, "column": 4, "cover": [], "external": [], "outside": True}
    s["units"]["NKPA 1"] = unit("24", side="Enemy")
    prot = []
    events._friendly_flank_pinned(s, {}, {"--side": "right"}, prot, "flank_pinned")
    c = s["cards"]
    assert c["14"]["pc"] == "C" and s["pc_start"]["14"] == "C"
    assert not c["24"].get("outside") and c["24"].get("pc") is None and s["pc_start"]["24"] == "B"
    assert c["34"]["pc"] is None and "34" not in s["pc_start"] and c["34"]["elevation"] == 2
    assert c["S4"]["staging"]
    assert any("terrain 14" in p and "terrain 34" in p and "terrain 24" not in p for p in prot)
    s["units"].pop("NKPA 1")
    for k in ("11", "12", "13", "14", "21", "22", "23"):
        c[k]["pc"] = None
    assert campaign.is_cleared(s, "24") and not campaign.is_cleared(s, "34")


def test_flank_company_pinned_down_left(board):
    s = _m6(board)
    events._friendly_flank_pinned(s, {}, {"--side": "left"}, [], "flank_pinned")
    assert s["cards"]["10"]["pc"] == "C" and s["cards"]["20"]["pc"] == "B" and "S0" in s["cards"]


def test_short_air_strike_lands_next_to_the_mark(board):
    """L698 [RULE 7.16.4 p.59] 'When a "Short" is drawn for an Air Strike, randomly choose a card adjacent to the mark'."""
    s = _air(board)
    s["cards"]["21"]["pyro"] = ["Red Smoke"]
    obs = s["units"]["FAC"]
    with pytest.raises(rules.Violation, match="adjacent to the mark on 21"):
        fire_support.short_place(s, obs, "31", {}, "Air Strike")
    with pytest.raises(rules.Violation, match="adjacent to the mark on 21"):
        fire_support.short_place(s, obs, "31", {"--place": "33"}, "Air Strike")  # not next to 21
    assert fire_support.short_place(s, obs, "31", {"--place": "22"}, "Air Strike") == "22"
    assert "adjacent to the mark on 21" in fire_support.cff_friendly_fire(s, obs, "31", "Air Strike")


def test_katusa_assault_team_is_green(board):
    """L700 (E186): a KATUSA Assault Team draws as Green, a regular one as Line [RULE 4.2.5 p.26, Naktong M6 p.36]."""
    from fof import comms, combat

    s = board
    s["cards"]["11"]["cover_draw"] = 3
    kat = s["units"]["AT 11"] = unit("11", type="Assault Team", steps=1, katusa=True, experience="Green")
    reg = s["units"]["AT 11b"] = unit("11", type="Assault Team", steps=1, experience="Line")
    assert comms.card_count(s, "4.2.2e", kat, kat)[0] == 2
    assert comms.card_count(s, "4.2.2e", reg, reg)[0] == 3
    sq = unit("11", type="Squad", steps=3, katusa=True, experience="Green")
    assert combat.new_lat(sq, "Assault Team", "1/KATUSA")["experience"] == "Green"


def test_correct_platoon(board, quiet):
    """L701: an assignment missed at setup is corrected afterwards."""
    from fof import commands

    s = board
    s["units"]["1st PLT HQ"] = unit("11", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    s["units"]["1/57mm RCL"] = unit("11", type="Weapons Team", steps=1)
    commands.cmd_correct(s, ["platoon", "1/57mm RCL", "1", "--reason=photo"])
    assert s["units"]["1/57mm RCL"]["platoon"] == "1"
    with pytest.raises(rules.Violation, match="No platoon 4"):
        commands.cmd_correct(s, ["platoon", "1/57mm RCL", "4", "--reason=photo"])
