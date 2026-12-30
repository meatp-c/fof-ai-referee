"""L825 [7.4]: a recoilless rifle of a package keeps its package cover instead of a building. L826 [8.4.3]: no
mortar package on a card mortars may not fire from."""

from conftest import unit
from fof import contact, fire


def test_rcl_by_weapon_name():
    assert fire.is_rcl({"at_weapon": "Type 36 57mm RCL"}) and not fire.is_rcl({"at_weapon": "Bazooka"})
    assert not fire.is_rcl({})


def test_mortar_package_not_on_banned_terrain(board):
    s = board
    s["units"].clear()
    s["units"]["US1"] = unit("22")
    s["no_mortar_fire_from"] = ["Jungle"]
    u = {"unit": "Mtr", "type": "Weapons Team", "mortar": True, "vof_rating": "G", "range": "C-L", "place": "max"}
    assert contact.check_placement(s, u, "32", "22", {"place_vof": True}) is None
    s["cards"]["32"]["terrain"] = "Jungle"
    assert "could not open fire" in contact.check_placement(s, u, "32", "22", {"place_vof": True})
    assert contact.check_placement(s, dict(u, mortar=False), "32", "22", {"place_vof": True}) is None
