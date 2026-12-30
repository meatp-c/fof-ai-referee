"""L837 to L839: the mark of the observer for a Short of an Air Strike, a second-turn flight of Attack Helicopters
(10.8.5), an aircraft that occupies its card."""

from conftest import unit
from fof import campaign, fire_support, state


def test_l837_the_short_of_an_air_strike_uses_the_mark_of_its_observer(board):
    board.update(fm_air=["Air Strike"], strobe_marks={"A": "11", "B": "23"}, strobe_lights=True)
    board["units"]["A"] = unit("11")
    board["units"]["B"] = unit("23")
    assert fire_support.air_strike_mark(board, "33", "B") == "23"
    assert fire_support.short_place(board, board["units"]["B"], "33", {"--place": "22"}, "Air Strike", "B") == "22"


def test_l838_a_flight_in_its_second_turn_can_be_redirected(board):
    board.update(turn=4, fm_vof_type={"Attack Helicopters": "H"}, fire_missions={"Attack Helicopters": 0})
    board["cards"]["31"]["external"] = [{"type": "H", "value": -3, "agency": "Attack Helicopters", "until_turn": 5}]
    assert fire_support.flight_markers(board, "Attack Helicopters") and not fire_support.flight_second_turn(
        board, "Attack Helicopters"
    )
    board["turn"] = 5
    assert fire_support.flight_second_turn(board, "Attack Helicopters")
    assert not fire_support.flight_second_turn(board, "Air Strike")


def test_l839_an_aircraft_occupies_its_card(board):
    board["pc_start"] = {"22": "C"}
    assert not campaign.is_secured(board, "22")
    board["gunship"] = {"name": "AC-47", "at": "22"}
    assert state.aircraft_on(board, "22") and state.pc_trigger(board, "22") and campaign.is_secured(board, "22")
    board["cards"]["22"]["pc"] = "C"
    assert not campaign.is_secured(board, "22")  # not Cleared while the marker lies there
