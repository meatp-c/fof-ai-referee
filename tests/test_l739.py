"""L739: a Limited Action Team is not part of a platoon and cannot use an Auto skill of its PLT HQ (12.7)."""

import pytest
from conftest import unit


def test_lat_cannot_use_a_platoon_skill(board):
    from fof import commands, rules

    s = board
    s["units"]["HQ"] = unit("12", type="HQ", level="PLT", platoon=1, steps=1, skills=["Auto Infiltrate"])
    s["units"]["AT 12"] = unit("12", type="Assault Team", platoon=1, steps=1, vof="A", rng="P")

    class Ctx:
        skill, action_id, o, target_name = "Auto Infiltrate", "4.2.2c", {}, "AT 12"
        recipient = s["units"]["AT 12"]

    with pytest.raises(rules.Violation, match="Limited Action Team"):
        commands.apply_skill(s, Ctx)
