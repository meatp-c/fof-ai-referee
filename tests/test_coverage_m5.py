"""Rules added before Normandy M5 from the coverage list (L138 to L146)."""

import types

import pytest
from conftest import unit

from fof import briefing, campaign, commands, enemy, rules, state
from fof import grenades  # L556: split from commands
from fof import pyro  # L556: split from commands


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)


def test_colored_smoke_not_at_night(board):
    """[RULE 4.4.1 p.30] colored smoke cannot signal during night missions (Moon +2 or higher). L138"""
    board["sight"], board["light"] = "limited", 2
    board["units"]["CO XO"] = unit("11", vof=None, type="Staff", assets=["Red Smoke", "RSP"])
    with pytest.raises(rules.Violation, match="colored smoke"):
        pyro.execute_pyro(board, board["units"]["CO XO"], "CO XO", {"--asset": "Red Smoke"}, [])
    board["light"] = 1
    board["units"]["CO XO"]["assets"] = ["Red Smoke"]
    try:
        pyro.execute_pyro(board, board["units"]["CO XO"], "CO XO", {"--asset": "Red Smoke"}, [])
    except rules.Violation as ex:  # other checks may follow, but not the night ban
        assert "colored smoke" not in str(ex)


def test_concentrate_fire_target_must_be_spotted_enemy_on_target_card(board):
    """[RULE 7.11.1 p.56] L140"""
    board["units"]["Enemy 1"] = unit("13", side="Enemy", spotted=False)
    board["units"]["Enemy 2"] = unit("12", side="Enemy")
    with pytest.raises(rules.Violation, match="Unspotted"):
        commands.cf_target_check(board, "13", "Enemy 1")
    with pytest.raises(rules.Violation, match="not an opposing unit on the target card"):
        commands.cf_target_check(board, "13", "Enemy 2")
    commands.cf_target_check(board, "12", "Enemy 2")


def test_largest_target_first_on_own_card(board):
    """[RULE 8.6.1B p.66] L143: a stack under a cover marker counts as one target."""
    board["cards"]["12"]["cover"] = [{"id": "C1", "type": "Foxholes", "value": 1}]
    board["units"]["1/1"] = unit("12", steps=3)
    board["units"]["1/2"] = unit("12", steps=2, area="C1")
    board["units"]["1/3"] = unit("12", steps=2, area="C1")
    assert set(enemy.largest_targets(board, "12")) == {"1/2", "1/3"}  # stack of 4 beats the single squad of 3
    board["units"]["1/1"]["steps"] = 4
    assert set(enemy.largest_targets(board, "12")) == {"1/1", "1/2", "1/3"}  # tie: random


def test_fall_back_candidates_prefer_hidden_then_cover(board):
    """[RULE 8.6.3 p.66] L141: priority 2 out of US LOS, priority 3 highest cover value."""
    board["units"]["Enemy 1"] = unit("21", side="Enemy")
    board["units"]["1/1"] = unit(
        "11"
    )  # US on 11 sees 31 straight up the column but not 32 (not a straight line? 11-32 is not)
    board["cards"]["32"]["cc"] = 2
    board["cards"]["31"]["cc"] = 3
    # 11 to 31: straight column, LOS; 11 to 32: no straight line, so out of LOS
    assert enemy.fall_back_candidates(board, board["units"]["Enemy 1"]) == ["32"]
    board["units"].pop("1/1")
    assert enemy.fall_back_candidates(board, board["units"]["Enemy 1"]) == ["31"]  # now only cover decides


def test_enemy_leader_extra_card(board):
    """[RULE 8.9 p.67] L142"""
    board["units"]["Enemy 1"] = unit("21", side="Enemy", experience="Line")
    assert enemy.enemy_attempt_cards(board, board["units"]["Enemy 1"]) == 2
    board["units"]["Leader"] = unit("21", side="Enemy", type="HQ", vof=None, leader=True, steps=1)
    assert enemy.enemy_attempt_cards(board, board["units"]["Enemy 1"]) == 3
    board["units"]["Enemy 1"]["tripod"] = True
    assert enemy.enemy_attempt_cards(board, board["units"]["Enemy 1"], concentrate=True) == 4


def test_enemy_fall_back_drops_surplus_ammo(board, quiet):
    """[RULE 8.11 p.68] L145: HMG with 8 ammo carries 6, the rest stays on the card."""
    hmg = unit(
        "21",
        side="Enemy",
        vof="A",
        type="Weapons Team",
        steps=1,
        tripod=True,
        ammo={"type": "MG", "points": 8, "start": 8},
    )
    board["units"]["HMG"] = hmg
    board["phase"] = "3.4.2"
    ctx = types.SimpleNamespace(n="HMG", e=hmg, o={"--target": "31"}, prot=[], a="fall back")
    enemy._enemy_fall_back(board, ctx)
    assert hmg["ammo"]["points"] == 6 and board["cards"]["21"]["ammo"] == {"MG": 2}
    assert hmg["card"] == "31"


def test_grenade_response_is_offered_and_booked(board, quiet):
    """[RULE 7.10.5 p.55] L144"""
    board.update(turn=2, active_hq="1st PLT HQ", xp=[])
    board["commands"]["1st PLT HQ"] = {"available": 6, "saved": 0, "activated": True, "done": False}
    board["units"]["1st PLT HQ"] = unit("22", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    board["units"]["1/1"] = unit("22", vof="S", platoon="1", target="22")
    board["units"]["Enemy 1"] = unit("22", side="Enemy", vof="S", target="22")
    commands.cmd_order(board, ["1st PLT HQ", "1/1", "4.2.4d", "--success=yes", "--unit=Enemy 1"])
    rec = board["grenade_responses"]
    assert len(rec) == 1 and {k: rec[0][k] for k in ("launcher", "attacker", "card")} == {
        "launcher": "Enemy 1",
        "attacker": "1/1",
        "card": "22",
    }
    assert rec[0]["turn"] == 2  # L231 (review H9): records carry the turn
    with pytest.raises(rules.Violation, match="draw 2 Action cards"):
        grenades.cmd_grenade(board, ["response", "Enemy 1"])
    grenades.cmd_grenade(board, ["response", "Enemy 1", "--success=yes"])
    assert board["units"]["1/1"]["grenade"] == [rules.GRENADE_VOF_DEFAULT] and board["grenade_responses"] == []
    with pytest.raises(rules.Violation, match="no open free response"):
        grenades.cmd_grenade(board, ["response", "Enemy 1", "--success=yes"])


def test_xp_promote_and_skill(board, quiet):
    """[RULE 12.3 p.81, 12.7 p.82] L146"""
    board.update(
        campaign={"attempt": 1}, mission_end=True, xp=[{"turn": 1, "attempt": 1, "points": 6, "reason": "test"}]
    )
    board["units"]["1/1"] = unit("11", experience="Green")
    board["units"]["Eng"] = unit("11", experience="Green", attachment=True)
    board["units"]["1st PLT HQ"] = unit("11", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    campaign.cmd_xp(board, ["promote", "1/1", "--from=Green", "--steps=3"])
    assert board["units"]["1/1"]["experience"] == "Line" and sum(x["points"] for x in board["xp"]) == 3
    with pytest.raises(rules.Violation, match="already promoted"):
        campaign.cmd_xp(board, ["promote", "1/1", "--from=Line", "--steps=1"])
    with pytest.raises(rules.Violation, match="attachment"):
        campaign.cmd_xp(board, ["promote", "Eng", "--from=Green"])
    campaign.cmd_xp(board, ["skill", "1st PLT HQ", "General Initiative"])
    assert (
        board["units"]["1st PLT HQ"]["skills"] == ["General Initiative"] and sum(x["points"] for x in board["xp"]) == 1
    )
    with pytest.raises(rules.Violation, match="Not enough"):
        campaign.cmd_xp(board, ["skill", "1st PLT HQ", "Paralyzed to Assault Team"])


def test_draw_watch_names_jam_and_critical_hit(board):
    """L153: Jam for jam-prone units (7.12: A, G!, H weapons teams, A squads with ammo), Critical Hit (7.10.3, 7.11.4)."""
    bazooka = unit("11", vof="G", rng="C", type="Weapons Team", steps=1)
    squad = unit("11", vof="S")
    w = grenades.draw_watch(board, "grenade", bazooka, ranged=True)
    assert "Jam icon = weapon malfunction" in w and "Critical Hit" in w
    assert "no effect at Point Blank" in grenades.draw_watch(board, "grenade", bazooka, ranged=False)
    assert "never counts as Crosshairs" in grenades.draw_watch(board, "cf", squad)
    assert "Short" in grenades.draw_watch(board, "cff", squad)


def test_concentrate_fire_critical_hit(board, quiet):
    """[RULE 7.11.4 p.56] L154: under cover the stack loses its cover benefit, out of cover a second CF marker."""
    board.update(turn=2, active_hq="1st PLT HQ")
    board["commands"]["1st PLT HQ"] = {"available": 6, "saved": 0, "activated": True, "done": False}
    board["units"]["1st PLT HQ"] = unit("21", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    board["units"]["1/1"] = unit("21", vof="S", platoon="1", target="22")
    board["cards"]["22"]["cover"] = [{"id": "C1", "type": "Foxholes", "value": 1}]
    board["units"]["Enemy 1"] = unit("22", side="Enemy", area="C1")
    board["units"]["Enemy 2"] = unit("22", side="Enemy")
    with pytest.raises(rules.Violation, match="WATCH: 2 or more Crosshairs"):
        commands.cmd_order(board, ["1st PLT HQ", "1/1", "4.2.4b"])
    commands.cmd_order(board, ["1st PLT HQ", "1/1", "4.2.4b", "--success=yes", "--unit=Enemy 1", "--critical=yes"])
    assert board["units"]["Enemy 1"]["cf_critical"] is True
    from fof import combat

    rows = combat.ncm_rows(board, "Enemy 1")
    assert any("lost (Critical Hit Concentrated Fire)" in r[0] and r[1] == 0 for r in rows)
    board["impulse_actions"] = {}
    commands.cmd_order(board, ["1st PLT HQ", "1/1", "4.2.4b", "--success=yes", "--unit=Enemy 2", "--critical=yes"])
    assert board["units"]["Enemy 2"]["cf"] == 2


def test_ncm_groups_card_by_card_numbered(board, capsys):
    """V18/L155: Combat Effects per card and per NCM value; numbered list shows how many cards to draw."""
    from fof import combat

    board["phase"] = "3.7.4"
    board["units"]["MG"] = unit("11", side="Enemy", vof="A", target="22")
    board["units"]["1/1"] = unit("22")
    board["units"]["1/2"] = unit("22")
    board["units"]["1/3"] = unit("22", status=["Pinned"])
    board["combat_open"] = ["1/1", "1/2", "1/3"]
    groups = combat.ncm_groups(board)
    assert groups == [("22", -1, ["1/1", "1/2"]), ("22", 0, ["1/3"])]
    combat.cmd_ncm(board, ["next"])
    out = capsys.readouterr().out
    assert "Draw 2 Action cards" in out and "1. 1/1" in out and "2. 1/2" in out and "group 1 of 2" in out


def test_hill_dark_edges_supersede_white_edges(board):
    """[RULE 5.2.2A p.35, rules forum] L157: terrain on a Hill card always has dark edges."""
    from fof import setup

    board["terrain_catalog"] = {"Hedgerow/Bocage": {"cc": 2, "cc2": 1, "cover_max": 2, "cover_draw": 4, "edges": None}}
    setup.set_terrain(board, "12", "Hedgerow/Bocage", {"--hill": "1", "--edges": "bottom:white"})
    assert board["cards"]["12"]["edges"] == "green" and board["cards"]["12"]["elevation"] == 2


def test_skill_markers_two_sided_counter_mix():
    """L158/E67: three markers carry Auto Grenade or Auto Infiltrate, one of them both faces (E38)."""
    from fof import campaign, rules

    m = rules.SKILL_MARKERS_NORMANDY
    assert campaign.skill_markers_fit(m, ["Auto Grenade", "Auto Grenade", "Auto Infiltrate", "Auto Spot"])
    assert not campaign.skill_markers_fit(m, ["Auto Grenade", "Auto Grenade", "Auto Infiltrate", "Auto Infiltrate"])
    assert campaign.skill_markers_fit(m, ["General Initiative"] * 3 + ["Extra Draw"])
    assert not campaign.skill_markers_fit(m, ["General Initiative"] * 3 + ["Extra Draw"] * 2)


def test_l643_concentrate_fire_refuses_another_target_card(board, quiet):
    """L643: --target names a card the unit does not fire at; refused instead of silently using its real target."""
    board.update(turn=2, active_hq="1st PLT HQ")
    board["commands"]["1st PLT HQ"] = {"available": 6, "saved": 0, "activated": True, "done": False}
    board["units"]["1st PLT HQ"] = unit("21", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    board["units"]["1/1"] = unit("21", vof="S", platoon="1", target="22")
    board["units"]["Enemy 1"] = unit("22", side="Enemy")
    with pytest.raises(rules.Violation, match="fires at 22, not 12"):
        commands.cmd_order(board, ["1st PLT HQ", "1/1", "4.2.4b", "--target=12", "--success=no"])


def test_l645_conversion_changes_range_and_fire(board, quiet):
    """L645 [6.1.1]: Fire Team to Assault Team (range P) ceases fire on the adjacent card; back to Fire Team it opens fire."""
    board.update(turn=2, active_hq="1st PLT HQ")
    board["commands"]["1st PLT HQ"] = {"available": 6, "saved": 0, "activated": True, "done": False}
    board["units"]["1st PLT HQ"] = unit("21", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    board["units"]["FT 21"] = unit("21", vof="S", rng="C", type="Fire Team", platoon="1", steps=1, target="22")
    board["units"]["Enemy 1"] = unit("22", side="Enemy", spotted=True)
    commands.cmd_order(board, ["1st PLT HQ", "FT 21", "4.2.3d", "--success=yes"])
    assert board["units"]["FT 21"]["target"] is None
    board["impulse_actions"] = {}
    commands.cmd_order(board, ["1st PLT HQ", "FT 21", "4.2.3e"])
    assert board["units"]["FT 21"]["target"] == "22"


def test_l647_detached_team_opens_fire(board, quiet):
    """L647 [6.1.1]: a detached Assault Team opens fire on a Spotted enemy on its own card (Point Blank)."""
    board.update(turn=2, active_hq="1st PLT HQ")
    board["commands"]["1st PLT HQ"] = {"available": 6, "saved": 0, "activated": True, "done": False}
    board["units"]["1st PLT HQ"] = unit("21", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    board["units"]["1/1"] = unit("21", type="Squad", platoon="1", steps=3, target="21")
    board["units"]["Enemy 1"] = unit("21", side="Enemy", spotted=True)
    commands.cmd_order(board, ["1st PLT HQ", "1/1", "4.2.3g", "--what=AT"])
    team = next(n for n, e in board["units"].items() if e["type"] == "Assault Team")
    assert board["units"][team]["target"] == "21"


def test_l648_out_of_ammo_mortar_section_fires_point_blank(board):
    """L648 [7.18.2, 7.3.1]: a mortar section under an Out of Ammo marker fights with S VOF and may fire Point Blank."""
    from fof import geometry

    board["units"]["Mtr Sec"] = unit("21", vof="H", rng="C-L", type="Weapons Team", steps=2, mortar=True)
    assert geometry.no_point_blank(board, board["units"]["Mtr Sec"])
    board["units"]["Mtr Sec"]["out_of_ammo"] = True
    assert not geometry.no_point_blank(board, board["units"]["Mtr Sec"])


def test_l650_cease_fire_signal_ends_a_firing_fpl(board):
    """L650 [7.2.4 p.52]: a Cease Fire signal ends a firing FPL and takes its marker; a gun still waiting keeps it."""
    from fof import pyro

    board["pyro_codes"] = {"RSC": "CF"}
    board["units"]["1st PLT HQ"] = unit("21", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    board["units"]["1/HMG"] = unit("21", vof="A", rng="V", type="Weapons Team", steps=1, target="22")
    board["units"]["1/HMG"].update(fpl="right", fpl_firing=True)
    board["units"]["2/HMG"] = unit("21", vof="A", rng="V", type="Weapons Team", steps=1, fpl="left")
    pyro._pyro_signal(board, "RSC", "21", "1st PLT HQ", {}, [])
    assert "fpl" not in board["units"]["1/HMG"] and "fpl_firing" not in board["units"]["1/HMG"]
    assert board["units"]["2/HMG"]["fpl"] == "left"


def test_l646_vof_marker_flip_or_swap():
    """L646: Small Arms/All Pinned and Automatic Weapons/Heavy Weapons share one marker; the rest is a swap."""
    from fof import state

    assert state.vof_marker_flip("Small Arms +0", "All Pinned +2")
    assert state.vof_marker_flip("Heavy Weapons -3", "Automatic Weapons -1")
    assert not state.vof_marker_flip("Small Arms +0", "Automatic Weapons -1")
    assert not state.vof_marker_flip("Incoming! -3", "Heavy Weapons -3")
