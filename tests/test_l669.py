"""L669: a Litter Team converted by a hit (F/P/A) drops the casualties it carries (6.4.3, 5.1.6E)."""

from fof import combat


def test_litter_team_hit_f_drops_casualty():
    s = {"cards": {"16": {"casualties": 0}}, "units": {}}
    s["units"]["L 16"] = {"type": "Litter Team", "side": "US", "card": "16", "status": [], "carries_casualties": 1}
    prot = []
    combat.reduce_unit(s, "L 16", "F", prot)
    assert s["units"]["L 16"]["type"] == "Fire Team"
    assert s["units"]["L 16"]["carries_casualties"] == 0 and s["cards"]["16"]["casualties"] == 1
