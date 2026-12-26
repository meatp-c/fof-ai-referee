"""L746: a sharp crest between two columns (mission special rule): LOS across it only straight to the side, fire across
it gets +1, also a Sniper and Grenade markers that came across; Keep Pushing with a random Secondary column.
Synthetic board."""

import pytest

from fof import combat, events, fire, geometry, grenades, rules


def card(row, col):
    return {
        "terrain": "Open", "cc": 0, "cover_max": 1, "cover_draw": 1, "edges": "white", "elevation": 1, "cover": [],
        "external": [], "assets": [], "ammo": {}, "pc": None, "row": row, "column": col,
    }  # fmt: skip


def unit(side, card_id, **kw):
    e = {
        "type": "Squad", "side": side, "steps": 3, "status": [], "area": "open", "target": None, "card": card_id,
        "vof_rating": "S", "range": "L", "experience": "Line",
    }  # fmt: skip
    e.update(kw)
    return e


def board(crest=True):
    s = {
        "cards": {f"{r}{c}": card(r, c) for r in (1, 2, 3) for c in (1, 2)},
        "units": {}, "sight": "day", "light": 0, "weather": 0, "turn": 2, "phase": "3.3", "options": {},
    }  # fmt: skip
    s["cards"]["S1"] = dict(card(0, 1), staging=True)
    if crest:
        s["crest"] = {"after_column": 1, "ncm": 1}
    return s


def test_los_across_the_crest_only_to_the_side():
    s = board()
    assert geometry.los(s, "21", "22")[0]
    assert geometry.los(s, "11", "31")[0]
    r = geometry.los_detail(s, "11", "22")
    assert not r.ok and r.code == "crest"
    assert not geometry.los(s, "22", "31")[0]
    assert geometry.los(board(crest=False), "11", "22")[0]


def test_fire_across_the_crest_gets_plus_one():
    s = board()
    s["units"]["E1"] = unit("Enemy", "22", target="21")
    s["units"]["A"] = unit("US", "21")
    rows = combat.ncm_rows(s, "A")
    assert ("Fire across the crest (mission special rule)", 1) in rows
    assert sum(v for _, v in rows) == rules.VOF_VALUE["S"] + 1
    # the same fire along the column as well: that effect has no crest row and is the stronger one
    s["units"]["E2"] = unit("Enemy", "31", target="21")
    with_column = combat.ncm_rows(s, "A")
    assert all(label != "Fire across the crest (mission special rule)" for label, _ in with_column)
    assert fire.crossfire(s, "21", "US")


def test_no_crest_row_without_the_setup_key():
    s = board(crest=False)
    s["units"]["E1"] = unit("Enemy", "22", target="21")
    s["units"]["A"] = unit("US", "21")
    assert all("crest" not in label for label, _ in combat.ncm_rows(s, "A"))


def test_grenade_markers_across_the_crest():
    s = board()
    s["units"]["A"] = unit("US", "21")
    prot = []
    grenades.apply_grenade(s, "A", -3, False, prot, "7.10.1", from_card="22")
    assert s["units"]["A"]["grenade_crest"] == 1
    assert ("Fire across the crest (mission special rule)", 1) in combat.ncm_rows(s, "A")
    # a second marker thrown on the card itself: not every marker came across, no modifier
    grenades.apply_grenade(s, "A", -3, False, prot, "7.10.1", from_card="21")
    assert all("crest" not in label for label, _ in combat.ncm_rows(s, "A"))


def test_keep_pushing_random_secondary_column(monkeypatch):
    s = board()
    s["turn"] = 7
    s["objectives"] = {"primary": "31"}
    ev = {"id": "keep_pushing", "secondary_column": "random", "source": "synthetic"}
    with pytest.raises(rules.Violation, match="random column"):
        events._friendly_keep_pushing(s, ev, {}, [], "keep_pushing")
    assert "41" not in s["cards"]
    prot = []
    events._friendly_keep_pushing(s, ev, {"--column": "1"}, prot, "keep_pushing")
    assert s["objectives"]["secondary"] == "41" and s["cards"]["42"]["pc"] == "A"
