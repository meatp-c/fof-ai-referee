"""L655: Naktong Mission 4 (daytime defense against tanks and trucks): placement by column, trucks with a mounted
squad, enemy vehicles moving towards and off the bottom of the map."""

import pytest
from conftest import card, unit
from fof import briefing, contact, enemy, events, state, vehicles


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(state, "save_state", lambda s, text, rule=None: s["protocol"].append({"text": text}))
    monkeypatch.setattr(briefing, "print_board", lambda prot, s: None)


def _exit_board(board):
    s = board
    s.update(phase="3.6", type="defensive")
    s["special_rules"] = {"tank_priorities": ["..."], "vehicle_exit": "bottom"}
    for c in s["cards"].values():
        c.update(cc=0, vehicles=True)
    s["units"]["T-34/85 1"] = unit(
        "32",
        side="Enemy",
        type="Vehicle",
        vehicle="T-34/85",
        vof="H",
        rng="V",
        steps=2,
        status=["Activated"],
        ammo={"type": "Tank", "points": 4, "start": 4},
    )
    return s


def test_direction_table_by_column(board):
    board["direction_table"] = {
        "column": 5,
        "by_column": {"1": {"1": "Front"}, "2-3": {"1": "Left Front", "4": "Right Front"}},
    }
    assert contact.direction_table(board, "11") == {"column": 5, "1": "Front"}
    assert contact.direction_table(board, "23")["4"] == "Right Front"
    board["direction_table"] = {"column": 10, "1-4": "Front"}
    assert contact.direction_table(board, "11") == {"column": 10, "1-4": "Front"}


def test_tank_moves_towards_the_card_with_the_least_vof_and_leaves_the_map(board, quiet):
    s = _exit_board(board)
    s["units"]["1/1"] = unit("21", target="21")  # Point Blank VOF on 21 hits the enemy there only; none here
    s["cards"]["21"]["external"] = [{"type": "Heavy Weapons", "value": -3, "source": "x"}]
    s["cards"]["23"]["external"] = [{"type": "Small Arms", "value": 0, "source": "y"}]
    st = vehicles.at36(s)
    vehicles.enemy_tank_action(s, st, "T-34/85 1", {"--route": "22,12"})  # 11-13 equal on row 1: drawn
    kinds = [(x["kind"], x.get("card")) for x in st["action"]["plan"] if x["kind"] in ("tankmove", "tankexit")]
    assert kinds == [("tankmove", "22"), ("tankmove", "12"), ("tankexit", None)]


def test_equal_cards_are_drawn_and_slow_ends_the_move(board, quiet):
    s = _exit_board(board)
    s["cards"]["22"]["external"] = [{"type": "Heavy Weapons", "value": -3, "source": "x"}]
    with pytest.raises(Exception, match="R# column 2"):
        vehicles.exit_route(s, "T-34/85 1", [])
    s["cards"]["21"]["vehicles"] = "SLOW"
    assert vehicles.exit_route(s, "T-34/85 1", ["23", "13"]) == ["23", "13", "EXIT"]  # regular before SLOW
    with pytest.raises(Exception, match="12, 13 equal"):
        vehicles.exit_route(s, "T-34/85 1", [])  # 21 (SLOW) no longer ties with 23
    s["cards"]["23"]["vehicles"] = "SLOW"
    assert vehicles.exit_route(s, "T-34/85 1", ["21"]) == ["21"]  # a SLOW card ends the move


def test_truck_with_mounted_squad_leaves_the_map(board, quiet):
    s = _exit_board(board)
    del s["units"]["T-34/85 1"]
    s["units"]["Truck 1"] = unit(
        "21", side="Enemy", type="Vehicle", vehicle="Truck", vof=None, steps=1, status=["Activated"]
    )
    s["units"]["NKPA 1"] = unit("21", side="Enemy", on_board="Truck 1")
    assert "Truck 1" in vehicles.enemy_actors(s)
    st = vehicles.at36(s)
    prot = vehicles.enemy_tank_action(s, st, "Truck 1", {"--route": "11"})
    assert "MSR 2" in prot[0]
    assert [x["kind"] for x in st["action"]["plan"]] == ["vof", "tankmove", "tankexit", "end"]  # L668: VOF first
    out = []
    vehicles.tank_exit_step(s, "Truck 1", st["action"], out)
    assert "Truck 1" not in s["units"] and "NKPA 1" not in s["units"]


def test_mounted_units_make_no_activity_check_and_no_fall_back(board):
    board.update(type="defensive", turn=3)
    board["units"]["Truck 1"] = unit("31", side="Enemy", type="Vehicle", vehicle="Truck", vof=None, steps=1)
    board["units"]["NKPA 1"] = unit("31", side="Enemy", on_board="Truck 1")
    board["units"]["NKPA 2"] = unit("32", side="Enemy")
    board["cards"]["41"] = card(4, 1)
    board["cards"]["42"] = card(4, 2)
    prot = []
    enemy.prepare_enemy_check(board, prot)
    assert not board["units"]["NKPA 1"].get("check_open") and board["units"]["NKPA 2"]["check_open"]
    board["event_units"] = []
    events._enemy_fall_back(board, {"text": "Fall Back"}, {}, [], "fall_back", [])
    assert board["units"]["NKPA 1"]["card"] == "31" and board["units"]["Truck 1"]["card"] == "31"
    assert board["units"]["NKPA 2"]["card"] == "42"


def test_truck_without_vof_does_not_open_fire(board):
    """L656: a truck without a VOF (no_vof package unit) places no PDF and gets no 'opens fire in Clean Up' note."""
    e = unit("31", side="Enemy", type="Vehicle", vehicle="Truck", vof=None, steps=1)
    board["units"]["Truck 1"] = e
    prot = []
    contact.package_open_fire(
        board, e, "Truck 1", "31", "21", {"place_vof": False}, {}, board["cards"]["21"], None, prot
    )
    assert not prot and not e.get("no_fire_until_clean_up") and e["target"] is None


def test_no_vehicle_placed_on_a_no_card(board):
    """L657: a tank is never placed on a card vehicles may not enter (rules forum)."""
    board["cards"]["31"]["vehicles"] = False
    tank = {"unit": "T-34/85", "vehicle": "T-34/85", "vof_rating": "H", "place": "max"}
    assert "NO" in contact.check_placement(board, tank, "31", "21", {"place_vof": True})
    board["cards"]["31"]["vehicles"] = True
    assert contact.check_placement(board, tank, "31", "21", {"place_vof": True}) is None
