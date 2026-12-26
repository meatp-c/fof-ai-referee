"""L748 (K100): Max LOS/Range of a package group ('+', units on one card) follows the longest weapon range of the
group; the units with a shorter range wait until a target is in their own range. Synthetic board."""

import pytest
from conftest import card, unit

from fof import briefing, contact, state

SQUAD = {
    "unit": "Squad X", "type": "Squad", "vof_rating": "S", "range": "L", "steps": 3, "fire_team_side": False,
    "last_step": "Fire Team", "experience": "Line", "place": "max",
}  # fmt: skip
HMG = {
    "unit": "HMG X", "type": "Weapons Team", "vof_rating": "A", "range": "V", "steps": 1, "tripod": True,
    "fire_team_side": True, "ft_vof": "A", "ft_range": "C", "experience": "Line", "place": "with_previous",
}  # fmt: skip


@pytest.fixture
def s(b342, monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)
    b342.update(
        campaign={"attempt": 1, "xp_table": {}}, countermix={"Squad X": 9, "HMG X": 2},
        packages={}, event_units=[], enemy_tactic="Deliberate", activity="Contact", max_turns=10,
        pc_start={}, direction_table={"column": 10, "1-10": "Front"}, phase="3.7.2",
    )  # fmt: skip
    for c in b342["cards"].values():
        c.update(cc=0, assets=[], ammo={}, pc=None)
    b342["cards"]["S1"] = card(0, 1, staging=True, cc=0, assets=[], ammo={}, pc=None)
    b342["units"]["1/1"] = unit("12")
    b342["cards"]["12"]["pc"] = "A"
    return b342


def _place(s, units):
    pk = {"name": "Strong Point", "place_vof": True, "spotted": False, "units": units}
    s["packages"]["1"] = pk
    contact.pc_contact_campaign(s, "12", "1", pk, {})
    return {e["type_name"]: e for e in s["units"].values() if e["side"] == "Enemy"}


def test_group_range_takes_the_longest_weapon_of_the_card(s):
    squad, hmg = dict(SQUAD), dict(HMG)
    assert contact.group_range([squad, hmg], squad) == 3  # Very Long by the HMG
    assert contact.group_range([squad], squad) == 2
    assert contact.group_range([squad, dict(hmg, vof_rating=None)], squad) == 2  # an unarmed companion adds nothing
    assert contact.group_range([dict(squad, place="close"), hmg], squad) == 2


def test_squad_and_hmg_go_to_very_long_range_and_only_the_hmg_fires(s):
    foes = _place(s, [dict(SQUAD), dict(HMG)])
    assert {e["card"] for e in foes.values()} == {"42"}
    assert foes["HMG X"]["target"] == "12" and not foes["Squad X"].get("target")


def test_squad_alone_stays_at_long_range(s):
    foes = _place(s, [dict(SQUAD)])
    assert foes["Squad X"]["card"] == "32" and foes["Squad X"]["target"] == "12"


def test_pc_listing_names_the_same_card(s, capsys):
    s["packages"]["1"] = {
        "name": "Strong Point",
        "place_vof": True,
        "spotted": False,
        "units": [dict(SQUAD), dict(HMG)],
    }
    s["package_table"] = {"PC A": {"1": "1-10/10"}}
    contact.cmd_pc(s, ["options", "12"])
    assert "Front: card 42" in capsys.readouterr().out
