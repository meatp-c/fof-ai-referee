"""Point Blank placement next to enemy units and the package listing of an edge row. Synthetic boards only (no game
data).
L718 a package unit is not placed at Point Blank on a trigger card that already holds enemy units (8.4.3 'Other Enemy
Units'); markers of a package still go there. L719 'pc <card>' lists the packages as the contact places them: on an
edge row Close Range units go to Point Blank and Spotters are left out; a placement by R# may land on the trigger card.
The ammo drop event names the pick up action 4.2.2h. L721 Keep Pushing without a Secondary Objective."""

import pytest
from conftest import card, unit

from fof import briefing, contact, events, rules, state


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)


SQUAD = {
    "unit": "Squad X", "type": "Squad", "vof_rating": "S", "range": "L", "steps": 3, "fire_team_side": False,
    "last_step": "Fire Team", "experience": "Line",
}  # fmt: skip
SPOTTER = {
    "unit": "Spotter X", "type": "Spotter", "vof_rating": None, "range": "V", "steps": 1, "spotter": True,
    "cover": "Basic Cover", "cover_value": 1, "place": "max_los", "experience": "Line",
}  # fmt: skip


def campaign_board(s):
    s.update(
        campaign={"attempt": 1, "xp_table": {}}, countermix={"Squad X": 9, "Spotter X": 1},
        packages={}, event_units=[], enemy_tactic="Deliberate", activity="Contact", max_turns=10,
        pc_start={}, direction_table={"column": 10, "1-10": "Front"}, phase="3.7.2",
    )  # fmt: skip
    for c in s["cards"].values():
        c.update(cc=0, assets=[], ammo={}, pc=None)
    s["cards"]["S1"] = card(0, 1, staging=True, cc=0, assets=[], ammo={}, pc=None)
    return s


def _contact(s, card_id, pk, **o):
    s["packages"]["1"] = pk
    contact.pc_contact_campaign(s, card_id, "1", pk, {"--" + k: v for k, v in o.items()})


def _foes(s):
    return sorted(e["card"] for e in s["units"].values() if e["side"] == "Enemy")


# ---- L718
def test_point_blank_unit_not_next_to_enemy_units(board, quiet):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("21")
    s["units"]["Foe"] = unit("21", side="Enemy")
    s["cards"]["21"]["pc"] = "A"
    pk = {"name": "Teams", "place_vof": True, "spotted": True, "units": [dict(SQUAD, place="pb")]}
    with pytest.raises(rules.Violation, match="no Point Blank placement, 21: enemies already there"):
        _contact(s, "21", pk)
    assert _foes(s) == ["21"] and s["cards"]["21"]["pc"] == "A"
    del s["units"]["Foe"]
    _contact(s, "21", pk)
    assert _foes(s) == ["21"] and s["cards"]["21"]["pc"] is None


def test_placement_by_r_number_at_point_blank_is_redrawn(board, quiet):
    s = campaign_board(board)
    s["units"]["1/1"] = unit("21")
    s["units"]["Foe"] = unit("21", side="Enemy")
    s["cards"]["21"]["pc"] = "A"
    pk = {
        "name": "Assault", "place_vof": True, "spotted": True, "r_place": {"1": "pb", "2": "close", "column": 2},
        "units": [dict(SQUAD, place="r")],
    }  # fmt: skip
    with pytest.raises(rules.Violation, match="redraw the placement R#"):
        _contact(s, "21", pk, r="1")
    _contact(s, "21", pk, r="2")
    assert _foes(s) == ["21", "31"]


def test_marker_of_a_package_still_lands_next_to_enemy_units(board, quiet):
    s = campaign_board(board)
    s.update(edge_rows=[3], extend_front_rows=0)
    s["units"]["1/1"] = unit("32")
    s["units"]["Foe"] = unit("32", side="Enemy")
    s["cards"]["32"]["pc"] = "A"
    pk = {
        "name": "Fire", "place_vof": True, "spotted": False,
        "marker": [{"type": "Incoming", "value": -3, "place": "trigger"}],
        "variants": {"Mortar": {"value": -3, "missions": 3, "card_sequence": 3}}, "units": [dict(SPOTTER)],
    }  # fmt: skip
    _contact(s, "32", pk)
    assert [(x["type"], x["value"]) for x in s["cards"]["32"]["external"]] == [("Incoming", -3)]
    assert not any(e.get("spotter") for e in s["units"].values())


# ---- L719
def _listing(s, card_id, capsys):
    capsys.readouterr()
    contact.pc_options(s, card_id)
    return capsys.readouterr().out


def test_listing_of_an_edge_row(board, capsys):
    s = campaign_board(board)
    s.update(edge_rows=[3], extend_front_rows=0, package_table={"PC A": {"1": "1-5/10", "2": "6-10/10"}})
    s["packages"] = {
        "1": {"name": "Squad", "place_vof": True, "spotted": True, "units": [dict(SQUAD, place="close")]},
        "2": {
            "name": "Fire", "place_vof": True, "spotted": False,
            "marker": [{"type": "Incoming", "value": -3, "place": "trigger"}], "units": [dict(SPOTTER)],
        },
    }  # fmt: skip
    s["units"]["1/1"] = unit("32")
    s["cards"]["32"]["pc"] = "A"
    out = _listing(s, "32", capsys)
    assert "package 1 (R# 1-5/10) Squad: placeable, no direction needed" in out
    assert "package 2 (R# 6-10/10) Fire: placeable, no direction needed" in out
    s["units"]["Foe"] = unit("32", side="Enemy")
    out = _listing(s, "32", capsys)
    assert "package 1 (R# 1-5/10) Squad: NOT placeable, 32: enemies already there" in out
    assert "package 2 (R# 6-10/10) Fire: placeable, no direction needed" in out
    assert "Draw only among: R# 6-10/10 = package 2" in out


def test_listing_counts_a_point_blank_placement_by_r_number(board, capsys):
    s = campaign_board(board)
    s.update(extend_front_rows=0, package_table={"PC A": {"1": "1-10/10"}})
    s["packages"] = {
        "1": {
            "name": "Assault", "place_vof": True, "spotted": True,
            "r_place": {"1": "pb", "2": "close", "column": 2}, "units": [dict(SQUAD, place="r")],
        }
    }  # fmt: skip
    s["units"]["1/1"] = unit("32")
    s["cards"]["32"]["pc"] = "A"
    out = _listing(s, "32", capsys)  # no card in front of row 3, the trigger card itself remains
    assert "package 1 (R# 1-10/10) Assault: placeable" in out and "Squad X, Point Blank: card 32" in out
    s["units"]["Foe"] = unit("32", side="Enemy")
    out = _listing(s, "32", capsys)
    assert "package 1 (R# 1-10/10) Assault: NOT placeable" in out
    assert "No package can be placed from 32" in out


# ---- text of the ammo drop
def test_ammo_drop_names_the_pick_up_action(board):
    s = campaign_board(board)
    prot = []
    events.friendly_event(s, {"id": "ammo_x", "drop": {"RCL": 2}, "text": "Ammo: dropped"}, {"--place": "S1"}, prot)
    assert any("pick it up with 4.2.2h" in line for line in prot)


# ---- L721
def test_keep_pushing_without_a_secondary_objective(board):
    s = campaign_board(board)
    s.update(objectives={"primary": "32"}, turn=7)
    prot = []
    ev = {"id": "keep_pushing", "secondary_column": None, "text": "Keep Pushing: one more row"}
    events.friendly_event(s, ev, {}, prot)
    assert sorted(k for k in s["cards"] if k.startswith("4")) == ["41", "42", "43"]
    assert s["objectives"] == {"primary": "32"} and not any("Secondary Objective" in line for line in prot)
