"""L725 [RULE 12.4 p.81]: Green Replacement steps rebuild a company unit between missions (synthetic board)."""

from conftest import unit


def _board(board, monkeypatch):
    from fof import briefing, state

    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)
    s = board
    s.update(campaign={"attempt": 1}, mission_end=True)
    s["setup_units"] = {"HMG": unit("S1", type="Weapons Team", steps=1), "1/1": unit("S1", steps=3)}
    s.setdefault("removed_from_play", []).append("HMG")
    s["units"].pop("HMG", None)
    return s


def test_replacement_rebuilds_a_removed_weapons_team(board, monkeypatch):
    from fof import campaign

    s = _board(board, monkeypatch)
    campaign.cmd_reconstitute(s, ["HMG", "--replacement=1"])
    e = s["units"]["HMG"]
    assert e["steps"] == 1 and e["experience"] == "Green" and e["replacement_steps"] == 1
    assert "HMG" not in s["removed_from_play"]


def test_replacement_adds_to_lats_and_respects_the_step_limit(board, monkeypatch):
    import pytest
    from fof import campaign, rules

    s = _board(board, monkeypatch)
    s["units"]["FT1"] = unit("S1", type="Fire Team", steps=1)
    with pytest.raises(rules.Violation, match="at most 3"):
        campaign.cmd_reconstitute(s, ["1/1", "--from=FT1", "--replacement=3"])
    campaign.cmd_reconstitute(s, ["1/1", "--from=FT1", "--replacement=2"])
    assert s["units"]["1/1"]["steps"] == 3 and "FT1" not in s["units"]
    with pytest.raises(rules.Violation, match="--replacement"):
        campaign.cmd_reconstitute(s, ["HMG"])


def test_replacement_steps_cannot_be_promoted(board, monkeypatch):
    import pytest
    from fof import campaign, rules

    s = _board(board, monkeypatch)
    s["xp"] = [{"turn": 10, "attempt": 1, "points": 5, "reason": "test"}]
    campaign.cmd_reconstitute(s, ["HMG", "--replacement=1"])
    with pytest.raises(rules.Violation, match="Replacements"):
        campaign.cmd_xp_promote(s, ["HMG", "--from=Green"])


def test_rename_keeps_guard_and_prisoner_records(board):
    """L726: a later unit taking a captured unit's old name and being renamed must not rewrite the guard record."""
    from fof import naming

    s = board
    s["guards"] = [{"unit": "AT 31", "prisoners": ["NKPA P 31"]}]
    s["prisoners"] = ["NKPA P 31"]
    s["units"]["NKPA P 31"] = unit("31", side="Enemy", type="Paralyzed Team", steps=1)
    naming.rename_unit(s, "NKPA P 31", "NKPA P 41")
    assert s["guards"][0]["prisoners"] == ["NKPA P 31"] and s["prisoners"] == ["NKPA P 31"]
    assert "NKPA P 41" in s["units"]


def test_hq_units_table_lists_the_platoon_with_experience_and_ammo(board):
    """L727 (V60): the impulse start shows the units of the HQ."""
    from fof import commands

    s = board
    s["units"]["1st PLT HQ"] = unit("22", vof=None, type="HQ", level="PLT", platoon="1", steps=1)
    s["units"]["1/1"] = unit("22", platoon="1", steps=3)
    s["units"]["1/W/1"] = unit("22", platoon="1", type="Weapons Team", steps=1)
    s["units"]["1/W/1"]["ammo"] = {"type": "MG", "points": 4, "start": 5}
    s["units"]["2/2"] = unit("22", platoon="2", steps=3)
    lines = commands.hq_units_table(s, "1st PLT HQ")
    text = "\\n".join(lines)
    assert "1/1 (3 steps)" in text and "MG 4" in text and "2/2" not in text
