"""L722 [RULE 7.2.1 p.51]: the Fire Team side of a tripod machine gun keeps the tripod arrow on most counters, so it
still does not fire with an Exposed marker and still draws the extra card for Concentrate Fire; ft_tripod false marks
a counter whose Fire Team side has no arrow."""

from conftest import unit

from fof import comms, enemy, fire, options, state


def _hmg(card="22", **extra):
    u = unit(card, side="Enemy", vof="A", type="Weapons Team", steps=1)
    u.update(tripod=True, ft_vof="A", ft_range="C", fire_team_side=True, **extra)
    return u


def test_exposed_tripod_mg_on_its_fire_team_side_does_not_fire(board):
    u = _hmg()
    u["status"] += ["Fire Team side", "Exposed"]
    assert state.tripod_mounted(u)
    assert not fire.can_fire(u)
    u["status"].remove("Exposed")
    assert fire.can_fire(u)


def test_fire_team_side_without_arrow_fires_when_exposed(board):
    u = _hmg(ft_tripod=False)
    u["status"] += ["Fire Team side", "Exposed"]
    assert not state.tripod_mounted(u)
    assert fire.can_fire(u)
    u["status"].remove("Fire Team side")  # front side: tripod again
    assert not fire.can_fire(u)


def test_concentrate_fire_extra_card_on_the_fire_team_side(board):
    s = board
    s["units"]["HMG"] = _hmg()
    assert enemy.enemy_attempt_cards(s, s["units"]["HMG"], True) == 3  # base 2, Line, tripod +1
    s["units"]["HMG"]["status"].append("Fire Team side")
    assert enemy.enemy_attempt_cards(s, s["units"]["HMG"], True) == 2  # Fire Team side counts as Green, tripod +1 stays
    s["units"]["HMG"]["ft_tripod"] = False
    assert enemy.enemy_attempt_cards(s, s["units"]["HMG"], True) == 1
    assert comms  # the US count uses the same helper (comms.card_count)


def test_l723_card_option_is_known():
    """L723: 'event ? yes <R#> --card=<card>' (Heartbreak Ridge Sniper event) was refused as an unknown option."""
    assert options.parse_opts(["--card=11"]) == {"--card": "11"}


def test_l724_event_unit_joining_spotted_enemies_is_spotted(board):
    """L724 [RULE 8.5 p.65]: an event unit placed on a card with Spotted enemies becomes Spotted at once."""
    from fof import contact

    s = board
    s["units"]["E1"] = unit("21", side="Enemy", vof="S", type="Paralyzed Team", steps=1)
    s["units"]["E1"]["spotted"] = True
    s["units"]["E2"] = unit("21", side="Enemy", vof="S", type="Sniper", steps=1)
    s["units"]["E2"]["spotted"] = False
    s["units"]["E3"] = unit("31", side="Enemy", vof="S", steps=1)
    s["units"]["E3"]["spotted"] = False
    prot = []
    contact.spot_mixed_card(s, "Enemy", "21", prot)
    assert s["units"]["E2"]["spotted"] is True and s["units"]["E3"]["spotted"] is False
    assert prot and "8.5" in prot[0]
    prot.clear()
    contact.spot_mixed_card(s, "Enemy", "31", prot)  # all Unspotted: nothing changes
    assert s["units"]["E3"]["spotted"] is False and not prot
