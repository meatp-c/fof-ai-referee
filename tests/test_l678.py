"""L678 to L681 (built before the kit release after Naktong Mission 4).
L678: the retreat destination counts free Cover markers for the best Cover & Concealment value (K34).
L679: every CHECKSTAMP of an impulse carries the Commands line of the active HQ.
L680: 'no valid card' names the reason per card; 'pc options <card>' lists every package of the PC column with its
placement per direction (E94).
L681: 'sequence' turns R# draws into a random order and notes it."""

import pytest
from conftest import unit


# ---- L678
def test_retreat_ignores_cover_markers_when_choosing_the_card(board):
    from fof import phase

    board["units"]["E1"] = unit("33", side="Enemy", target="22")
    board["units"]["PT"] = unit("22", type="Paralyzed Team", steps=1, vof=None)
    assert phase.retreat_cards(board, board["units"]["PT"]) == ["11", "12", "13"]
    board["cards"]["13"]["cover"] = [{"id": "C1", "type": "Foxholes", "value": 1}]
    assert phase.retreat_cards(board, board["units"]["PT"]) == ["11", "12", "13"]  # L819
    board["units"]["E2"] = unit("13", side="Enemy", area="C1")  # the marker is taken by the enemy
    assert phase.retreat_cards(board, board["units"]["PT"]) == ["11", "12", "13"]


# ---- L679
def test_commands_line_of_the_active_hq(board):
    from fof import briefing

    board["units"]["1st PLT HQ"] = unit("11", vof=None, type="HQ", level="PLT", experience="Green", steps=1)
    board["commands"]["1st PLT HQ"] = {"available": 2, "saved": 5, "activated": True, "done": False}
    board["active_hq"] = "1st PLT HQ"
    assert briefing.commands_line(board) is None  # no draw yet in this impulse
    board["commands"]["1st PLT HQ"]["drawn"] = [board["turn"], board["phase"]]
    board["impulse_spent"]["1st PLT HQ"] = 3
    line = briefing.commands_line(board)
    assert line.startswith(
        "Commands 1st PLT HQ: 7 left in total / 3 spendable in this impulse / 3 of them can be saved"
    )
    assert line in briefing.check_stamp(board)


def test_commands_line_of_the_general_initiative(board):
    from fof import briefing

    board["commands"]["GI"] = {"available": 2, "saved": 0, "activated": True, "done": False}
    board["active_hq"] = "GI"
    assert (
        "Commands GI: 2 left in total / 2 spendable in this impulse / 0 of them can be saved"
        in briefing.commands_line(board)
    )


# ---- L680
SQUAD = {"unit": "S", "type_name": "S", "type": "Squad", "place": "max", "range": "L"}


def test_no_valid_card_names_the_reason_per_card(board):
    from fof import contact, rules

    board["units"]["E1"] = unit("21", side="Enemy")
    board["cards"]["31"]["external"].append({"type": "Smoke", "value": 0, "source": "HC Smoke"})
    with pytest.raises(rules.Violation, match="21: enemies already there.*31: no LOS"):
        contact._place_in_direction(board, dict(SQUAD), "11", "Front", 2, {"place_vof": True})


def _pc_board(board):
    board["type"] = "defensive"
    board["campaign"] = {"name": "x"}
    board["activity"] = "No Contact"
    board["cards"]["11"]["pc"] = "A"
    board["units"]["US1"] = unit("11")
    board["packages"] = {
        "1": {"name": "Probe", "place_vof": False, "units": [dict(SQUAD)]},
        "2": {"name": "Two squads", "place_vof": True, "units": [dict(SQUAD), dict(SQUAD)]},
    }
    board["package_table"] = {"PC A": {"1": "1-5/10", "2": "6-10/10"}}
    board["direction_table"] = {"column": 2, "1": "Front", "2": "Right Front"}
    board["countermix"] = {"S": 3}
    return board


def test_pc_options_lists_packages_and_directions(board, capsys):
    from fof import contact

    s = _pc_board(board)
    s["units"]["E1"] = unit("22", side="Enemy")  # Right Front from 11 is taken: 22 and 33
    s["units"]["E2"] = unit("33", side="Enemy")
    contact.pc_options(s, "11")
    out = capsys.readouterr().out
    assert "package 1 (R# 1-5/10) Probe: placeable" in out
    assert "Front: card 31" in out and "Right Front: none (22: enemies already there" in out
    assert "package 2 (R# 6-10/10) Two squads: NOT placeable, 2 different directions needed, 1 valid" in out
    assert "Draw only among: R# 1-5/10 = package 1; any other R#: draw again" in out


def test_pc_options_when_nothing_can_be_placed(board, capsys):
    from fof import contact

    s = _pc_board(board)
    for i, k in enumerate(("21", "31", "22", "33")):
        s["units"][f"E{i}"] = unit(k, side="Enemy")
    contact.pc_options(s, "11")
    out = capsys.readouterr().out
    assert "No package can be placed from 11" in out and "pc clear 11" in out


# ---- L681
@pytest.fixture
def quiet(monkeypatch):
    from fof import briefing, state

    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)


def test_sequence_follows_the_shrinking_columns(board, quiet):
    from fof import setup

    setup.cmd_sequence(board, ["11,12,13,14,15,16", "5", "2", "4", "1", "1"])
    assert board["protocol"][-1]["text"] == ("NOTE: Order by R# (R6=5, R5=2, R4=4, R3=1, R2=1): 15, 12, 16, 11, 13, 14")


def test_sequence_asks_for_the_right_number_of_draws_and_checks_the_columns(board, quiet):
    from fof import rules, setup

    with pytest.raises(rules.Violation, match="draw 2 R#, in the columns 3, 2"):
        setup.cmd_sequence(board, ["a,b,c", "1"])
    with pytest.raises(rules.Violation, match="R# 3 does not exist in column 2"):
        setup.cmd_sequence(board, ["a,b,c", "1", "3"])
    assert not board["protocol"]


def test_sequence_draw_reads_one_card_per_column_and_two_cards_above_twelve(monkeypatch):
    from fof import setup

    cards = {str(n): {"random": {str(c): 1 + (n + c) % c for c in range(2, 13)}} for n in range(1, 6)}

    class Rng:
        def __init__(self):
            self.i = 0

        def choice(self, seq):
            self.i += 1
            return seq[self.i % len(seq)]

    numbers, rng = sorted(cards), Rng()
    drawn = []
    v = setup._random_column(cards, lambda: rng.choice(numbers), 5, drawn)
    assert 1 <= v <= 5 and len(drawn) == 1 and drawn[0].endswith("R5")
    drawn = []
    v = setup._random_column(cards, lambda: rng.choice(numbers), 13, drawn)
    assert 1 <= v <= 13 and all("R7 + #" in d for d in drawn)


# ---- L682 Between Mission Sequence: campaign between, campaign company, apply_company
@pytest.fixture
def ended(board, quiet):
    from fof import rules

    s = board
    s.update(mission_end=True, mission="x", campaign={"name": "Test", "mission_no": 4, "attempt": 1})
    s["cards"]["S1"] = {"row": 0, "column": 1, "staging": True, "cover": [], "external": [], "elevation": 1}
    s["xp"] = [{"turn": 1, "attempt": 1, "points": 5, "reason": "x"}]
    hq = unit("11", vof=None, type="HQ", level="PLT", platoon="1", steps=1, experience="Veteran")
    s["setup_units"] = {
        "1st PLT HQ": dict(hq, skills=["Auto Spot"]),
        "CO XO": unit("11", vof=None, type="Staff", steps=1, experience="Veteran", skills=["Auto Cover"]),
        "1/1": unit("11", steps=3, platoon="1"),
        "2/1": unit("11", steps=3, platoon="1"),
        "Arty FO": unit("11", vof=None, type="FO", steps=1, attachment=True),
    }
    s["units"]["1st PLT HQ"] = dict(hq, status=[rules.FIRE_TEAM_SIDE], skills=["Auto Spot"])
    s["units"]["1/1"] = unit("11", steps=1, platoon="1")
    s["units"]["FT 12"] = unit("12", type="Fire Team", steps=1, rng="C")
    s["units"]["P 13"] = unit("13", type="Paralyzed Team", steps=1, vof=None)
    s["guards"] = [{"unit": "FT 25", "experience": "Veteran", "card": "22", "turn": 3, "prisoners": []}]
    s["commands"]["1st PLT HQ"] = {"available": 0, "saved": 0, "activated": False, "done": False}
    return s


def test_campaign_between_runs_steps_one_to_three(ended):
    from fof import campaign, rules

    campaign.cmd_campaign(ended, ["between"])
    hq = ended["units"]["1st PLT HQ"]
    assert rules.FIRE_TEAM_SIDE not in hq["status"] and "skills" not in hq  # unused Skill markers are lost (12.7)
    assert ended["units"]["FT 25"]["guard_return"] and "guards" not in ended
    text = ended["protocol"][-1]["text"]
    assert "Step 1: Experience Points of the mission 5" in text and "guard step FT 25 is back" in text
    assert campaign.absent_units(ended) == ["CO XO", "2/1"]
    n = len(ended["protocol"])
    campaign.cmd_campaign(ended, ["between"])  # a second call only shows the overview
    assert len(ended["protocol"]) == n


def test_returned_guard_step_keeps_its_level_and_a_rebuilt_staff_has_no_old_skills(ended):
    from fof import campaign

    campaign.cmd_campaign(ended, ["between"])
    campaign.cmd_reconstitute(ended, ["1/1", "--from=FT 25,FT 12"])
    assert ended["units"]["1/1"]["step_levels"] == ["Line", "Veteran", "Green"]
    campaign.cmd_reconstitute(ended, ["CO XO", "--from=P 13"])
    xo = ended["units"]["CO XO"]
    assert xo["experience"] == "Green" and "skills" not in xo


def test_company_record_and_apply_company(ended, tmp_path, capsys):
    import json

    from fof import campaign

    campaign.cmd_campaign(ended, ["between"])
    campaign.cmd_reconstitute(ended, ["CO XO", "--from=P 13"])
    campaign.cmd_xp_skill(ended, ["1st PLT HQ", "Extra", "Draw"])
    out, md = tmp_path / "company.json", tmp_path / "company.md"
    campaign.cmd_campaign(ended, ["company", f"--out={out}", f"--md={md}"])
    rec = json.loads(out.read_text(encoding="utf-8"))
    assert rec["after_mission"] == 4 and rec["absent"] == ["2/1"] and rec["xp_left"] == 4
    assert rec["units"]["1st PLT HQ"] == {
        "type": "HQ",
        "steps": 1,
        "experience": "Veteran",
        "platoon": "1",
        "skills": ["Extra Draw"],
    }
    assert rec["units"]["CO XO"]["experience"] == "Green" and "Arty FO" not in rec["units"]
    assert sorted(rec["unused_steps"]) == ["FT 12", "FT 25"]
    assert "## Company for the next mission" in md.read_text(encoding="utf-8")
    nxt = {"units": {n: dict(u) for n, u in ended["setup_units"].items()}}
    notes = campaign.apply_company(nxt, rec)
    assert "2/1" not in nxt["units"] and "Arty FO" in nxt["units"]  # attachments are replaced, not carried
    assert nxt["units"]["1/1"]["steps"] == 1 and nxt["units"]["CO XO"]["experience"] == "Green"
    assert nxt["units"]["1st PLT HQ"]["skills"] == ["Extra Draw"] and "skills" not in nxt["units"]["CO XO"]
    assert any("2/1 not on the roster" in x for x in notes)


def test_l797_l798_rotation_before_reconstitution_and_the_green_plt_hq(ended):
    import pytest

    from fof import campaign, rules

    ended["campaign"]["veteran_steps_removed"] = 2
    ended["units"]["1/1"].update(steps=3, experience="Line", step_levels=["Veteran", "Green", "Green"])
    campaign.cmd_campaign(ended, ["between"])
    assert "step_levels" not in ended["units"]["1/1"]  # the pool mix of the setup ends with the mission (12.4)
    with pytest.raises(rules.Violation, match="not a Veteran unit"):
        campaign.cmd_campaign(ended, ["rotate", "1/1"])
    campaign.cmd_campaign(ended, ["rotate", "1st PLT HQ"])
    assert "1st PLT HQ" not in ended["units"] and ended["veteran_steps_rotated"] == 1
    campaign.cmd_reconstitute(ended, ["1st PLT HQ", "--from=P 13"])
    with pytest.raises(rules.Violation, match="not a Line or Veteran PLT HQ"):
        campaign.cmd_campaign(ended, ["rotate", "1st PLT HQ", "--replacement=1"])
    ended["units"]["1st PLT HQ"]["experience"] = "Line"
    campaign.cmd_campaign(ended, ["rotate", "1st PLT HQ", "--replacement=1"])
    assert ended["units"]["1st PLT HQ"]["experience"] == "Green" and ended["plt_hq_replaced"] == "1st PLT HQ"


def test_l799_a_unit_rebuilt_from_replacements_alone_joins_the_co_hq_without_a_staging_area(ended):
    from fof import campaign

    del ended["cards"]["S1"]
    ended["units"]["CO HQ"] = unit("22", vof=None, type="HQ", level="CO", steps=1)
    campaign.cmd_campaign(ended, ["between"])
    campaign.cmd_reconstitute(ended, ["CO XO", "--replacement=1"])
    assert ended["units"]["CO XO"]["card"] == "22"
