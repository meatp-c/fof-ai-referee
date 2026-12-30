"""L889 [RULE 6.1.1 p.39]: no Cease Fire of a
unit of the player by itself; what the rules change without an order stays (6.1.2, 6.3.4)."""

from conftest import _hq_board, card, german, unit

from fof import combat, commands, fire, phase, rules


def _night(s):
    s.update(light=2, weather=0, sight="limited")
    return s


def test_point_blank_target_out_of_range_the_fire_stays(board):
    s = board
    s["units"].update({"AT": unit("22", vof="A", rng="P", steps=1, target="22"), "E1": german("32")})
    s["units"]["1/1"] = unit("22", target="22")
    prot = []
    fire.fire_after_move(s, "E1", prot, origin="22")
    assert s["units"]["AT"]["target"] == "22" and s["units"]["1/1"]["target"] == "32"  # out of range; follows, 6.3.4
    assert any("AT: no target left on 22" in p for p in prot)


def test_an_engaged_unit_without_a_target_ignores_a_new_one_until_the_order(board, monkeypatch):
    s = _hq_board(board, monkeypatch)
    s["units"].update({"1/1": unit("22", platoon="1", target="22"), "E1": german("32")})
    fire.open_fire(s, [], only=["1/1"])
    assert s["units"]["1/1"]["target"] == "22" and fire.idle_fire(s) == {"22": ["1/1"]}
    prot = []
    phase._enter_3_3_1b(s, prot)
    assert any("Still firing at 22" in p for p in prot)
    commands.cmd_order(s, ["1st PLT HQ", "1/1", "4.2.4k"])
    assert s["units"]["1/1"]["target"] == "32" and not fire.idle_fire(s)


def test_light_gone_the_vof_hits_own_units_in_between_and_returns_with_the_light(board):
    s = _night(board)
    s["units"].update({"MG": unit("12", target="32"), "E1": german("32"), "2/1": unit("22")})
    prot = []
    fire.sight_changed(s, prot)
    assert s["units"]["MG"]["target"] == "32" and fire.vof_against(s, "22", "US") is not None
    assert any("out of sight" in p and "WATCH friendly fire" in p for p in prot)
    s["cards"]["32"]["illum"] = [{"top": -3, "bottom": -1, "source": "x"}]
    s["units"]["2/1"]["card"] = "21"
    fire.sight_changed(s, prot)
    assert fire.effective_fire_target(s, "MG") == "32" and "_range_vof" not in s["units"]["MG"]


def test_the_enemy_loses_sight_and_ceases_fire_by_8_6_4(board):
    s = _night(board)
    s["units"].update({"1/1": unit("12"), "E1": german("32", target="12")})
    fire.sight_changed(s, [])
    fire.enemy_cease_fire(s, [])
    assert s["units"]["E1"]["target"] is None


def test_a_revealed_card_blocks_the_sight_the_vof_lies_on_it(board):
    s = board
    s["cards"]["42"] = card(4, 2)
    s["units"].update({"1/1": unit("12", rng="V", target="42"), "E1": german("42")})
    s["cards"]["22"]["edges"] = "green"
    fire.sight_changed(s, [])
    assert s["units"]["1/1"]["target"] == "42" and fire.effective_fire_target(s, "1/1") == "22"


def test_a_move_still_ends_the_old_fire(board, monkeypatch):
    s = _hq_board(board, monkeypatch)
    s["units"].update({"1/1": unit("22", platoon="1", target="22"), "E1": german("31")})
    commands.cmd_order(s, ["1st PLT HQ", "1/1", "4.2.2a", "--target=21", "--plain=yes"])
    assert s["units"]["1/1"]["target"] == "31" and rules.EXPOSED in s["units"]["1/1"]["status"]


def test_l890_an_hq_on_its_fire_team_side_can_be_the_guard(board, monkeypatch):
    s = _hq_board(board, monkeypatch, "3.5.1")
    s["units"]["1st PLT HQ"].update(status=[rules.FIRE_TEAM_SIDE], ft_vof="S")
    s["units"]["P"] = german("22", vof=None, type="Paralyzed Team", steps=1)
    monkeypatch.setattr(combat.campaign, "book_xp", lambda *a, **k: None)
    combat.cmd_capture(s, ["P", "1st PLT HQ"])
    assert "P" not in s["units"]
