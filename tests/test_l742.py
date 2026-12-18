"""L742: an enemy unit that leaves its Bunker for a Point Blank Grenade Attack (5.3) loses a Grenade marker on it,
which becomes a Grenade Miss (7.10.4), and fires on its own card from then on (no PDF out of the Bunker)."""

from conftest import german, unit


def test_bunker_exit_expires_the_grenade_and_retargets(b342):
    from fof import enemy

    s = b342
    s["cards"]["32"]["cover"].append({"id": "C2", "type": "Bunker", "value": 3, "field": True, "direction": [-1, 0]})
    s["units"]["AT 32"] = unit("32", vof="A", rng="P", steps=1, type="Assault Team")
    s["units"]["HMG"] = german(
        "32", area="C2", no_point_blank=True, bunker_direction="22", type="Weapons Team", target="22", grenade=[-4]
    )
    enemy.cmd_enemy_action(s, ["HMG", "Grenade Attack", "--success=no", "--unit=AT 32"])
    e = s["units"]["HMG"]
    assert e["area"] == "open" and not e.get("grenade") and s["cards"]["32"].get("grenade_miss")
    assert e["target"] == "32"


def test_correcting_a_grenade_in_combat_effects_records_the_ncm_again(b342):
    from fof import combat, commands

    s = b342
    s["phase"] = "3.7.4"
    s["units"]["AT 32"] = unit("32", vof="A", rng="P", steps=1, type="Assault Team", target="32")
    s["units"]["E1"] = german("32", grenade=[-4], target="32")
    s["combat_open"] = ["E1"]
    s["combat_ncm"] = {"E1": [list(x) for x in combat.ncm_rows(s, "E1")]}
    assert any("Grenade" in r[0] and r[1] == -4 for r in s["combat_ncm"]["E1"])
    commands.cmd_correct(s, ["grenade", "E1", "expired", "32", "--reason=test"])
    assert not any(r[1] == -4 for r in s["combat_ncm"]["E1"]) and "E1" in s["combat_open"]
