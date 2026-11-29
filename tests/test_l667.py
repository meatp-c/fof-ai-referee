"""L667: an H VOF RCL marked Exposed cannot fire at all (7.4), so no AT Fire and no Reaction Fire."""

from fof import rules, vehicles


def _rcl(status):
    return {"type": "Weapons Team", "vof_rating": "H", "at_weapon": "75mm RCL", "status": status, "side": "US"}


def test_exposed_h_rcl_cannot_fire():
    assert vehicles.exposed_no_fire(_rcl([rules.EXPOSED]))
    assert not vehicles.exposed_no_fire(_rcl([]))


def test_g_rated_bazooka_not_affected():
    e = {"type": "Weapons Team", "vof_rating": "G", "at_weapon": "M20 Bazooka", "status": [rules.EXPOSED], "side": "US"}
    assert not vehicles.exposed_no_fire(e)
