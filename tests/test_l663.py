"""L663 (E166): the Leader of the Human Wave package joins a squad that is out of cover and Exposed, so it is placed
Exposed as well; the setups carry the flag and older game states get it from the human_wave package."""

import json
import pathlib

LEADER = {"unit": "NKPA Leader", "type": "HQ", "type_name": "NKPA Leader", "steps": 1, "place": "with_random"}


def place(board, u, pk):
    from fof import contact

    prot = []
    e = contact.package_unit(board, dict(u), {"pc": 3}, "33", "33", "4", pk, None, None, {}, prot)
    return e, prot


def test_human_wave_leader_is_exposed_without_the_setup_flag(board):
    from fof import rules

    e, prot = place(board, LEADER, {"human_wave": True})
    assert rules.EXPOSED in e["status"] and e["human_wave"]
    assert any("E166" in p for p in prot)


def test_leader_of_another_package_stays_unexposed(board):
    from fof import rules

    e, _ = place(board, LEADER, {})
    assert rules.EXPOSED not in e["status"]


def test_setup_flag_marks_once(board):
    from fof import rules

    e, prot = place(board, dict(LEADER, exposed=True), {"human_wave": True})
    assert e["status"].count(rules.EXPOSED) == 1 and len([p for p in prot if "Exposed" in p]) == 1


def test_naktong_setups_carry_the_flag():
    root = pathlib.Path(__file__).resolve().parents[1] / "korea"
    for f in ("setup_naktong_m1.json", "setup_naktong_m3.json", "setup_naktong_m4.json"):
        p = root / f
        if not p.exists():  # the kit ships no setups
            continue
        pk = json.loads(p.read_text(encoding="utf-8"))["packages"]
        waves = [x for x in (pk.values() if isinstance(pk, dict) else pk) if x.get("human_wave")]
        assert waves and all(u.get("exposed") for w in waves for u in w["units"])
