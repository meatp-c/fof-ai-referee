"""L658: terrain card database. With the card number the setup takes the printed values and edges of the very card."""

import json

import pytest


@pytest.fixture
def db(tmp_path, monkeypatch):
    from fof import carddb

    cards = {
        "K48": {
            "terrain": "Gully/Draw",
            "cc": 3,
            "cc2": 1,
            "vehicles": False,
            "cover_max": 1,
            "cover_draw": 3,
            "edges": {"top": "white", "bottom": "white", "left": "green", "right": "green", "diagonal": "green"},
        },
        "K49": {
            "terrain": "Embankment",
            "cc": 2,
            "cc2": 0,
            "vehicles": True,
            "elevation_plus": 1,
            "cover_max": 2,
            "cover_draw": 3,
            "edges": {"top": "green", "bottom": "green", "left": "white", "right": "white", "diagonal": "green"},
        },
        "K17": {
            "terrain": "Rice Paddy",
            "cc": 0,
            "vehicles": "SLOW",
            "cover_max": 1,
            "cover_draw": 3,
            "helicopter": True,
            "edges": "white",
        },
        "N29": {
            "terrain": "Hedgerow/Bocage",
            "cc": 2,
            "cc2": 1,
            "vehicles": "SLOW",
            "cover_max": 2,
            "cover_draw": 4,
            "edges": {
                "top": "green",
                "bottom": "white",
                "left": "green",
                "right": "white",
                "diagonal": "mixed (green,green,green,white)",
            },
        },
        "N37": {
            "terrain": "Village",
            "cc": 3,
            "vehicles": "SLOW",
            "cover_max": 3,
            "cover_draw": 4,
            "multi_story": True,
            "edges": "green",
        },
    }
    path = tmp_path / "terrain_cards.json"
    path.write_text(json.dumps({"cards": cards, "hill_cards": {"K": 1}}), encoding="utf-8")
    monkeypatch.setattr(carddb, "PATH", str(path))
    carddb._db.clear()
    yield
    carddb._db.clear()


def korea(board):
    s = board
    s["campaign"] = {"name": "Naktong River (Korea 1950)"}
    s["setup_done"] = False
    s["turn"] = 0
    s["terrain_catalog"] = {
        "Rice Paddy": {"cc": 0, "cover_max": 1, "cover_draw": 3, "edges": "white", "vehicles": "SLOW"}
    }
    return s


def test_card_number_alone_brings_type_values_and_edges(board, db):
    from fof import setup

    s = korea(board)
    setup.set_terrain(s, "11", "#48", {})
    c = s["cards"]["11"]
    assert c["terrain"] == "Gully/Draw" and (c["cc"], c["cc2"], c["cover_max"], c["cover_draw"]) == (3, 1, 1, 3)
    assert c["vehicles"] is False and c["card_number"] == "48"
    assert c["edges"]["left"] == "green" and c["edges"]["top"] == "white"
    assert "48" not in s.get("card_edges", {})  # the database is the record
    assert "Gully/Draw" in s["terrain_catalog"]  # a type first met on the board goes into the catalog


def test_embankment_elevation_and_helicopter_icon(board, db):
    from fof import setup

    s = korea(board)
    setup.set_terrain(s, "12", "Embankment", {"--no": "49"})
    assert s["cards"]["12"]["elevation"] == 2  # Embankment card itself one level up
    setup.set_terrain(s, "13", "Rice Paddy", {"--no": "17"})
    assert s["cards"]["13"]["helicopter"] is True


def test_wrong_type_for_the_card_number_is_a_violation(board, db):
    from fof import rules, setup

    s = korea(board)
    with pytest.raises(rules.Violation, match="#48 is Gully/Draw"):
        setup.set_terrain(s, "11", "Rice Paddy", {"--no": "48"})


def test_unknown_number_needs_the_type(board, db):
    from fof import rules, setup

    s = korea(board)
    with pytest.raises(rules.Violation, match="not in the terrain card database"):
        setup.set_terrain(s, "11", "#7", {})


def test_asymmetric_edges_rotated_and_hint(board, db):
    from fof import setup

    s = board
    s["campaign"] = {"name": "Normandy (9th Infantry Regiment)"}
    setup.set_terrain(s, "11", "#29", {})
    e = s["cards"]["11"]["edges"]
    assert (e["top"], e["bottom"], e["diagonal"]) == ("green", "white", "green")
    assert any("--rotated=yes" in h for h in s.get("_hints", []))
    s["card_edges"] = {"29": "green"}  # edges read off the board earlier win over the database
    setup.set_terrain(s, "12", "#29", {"--rotated": "yes"})
    assert s["cards"]["12"]["edges"] == "green"
    s["card_edges"] = {}
    setup.set_terrain(s, "13", "#29", {"--rotated": "yes"})
    assert s["cards"]["13"]["edges"]["top"] == "white" and s["cards"]["13"]["edges"]["right"] == "green"


def test_multistory_flag_and_command_line_wins(board, db):
    from fof import setup

    s = board
    s["campaign"] = {"name": "Normandy (9th Infantry Regiment)"}
    setup.set_terrain(s, "11", "#37", {"--cover_draw": "3"})
    c = s["cards"]["11"]
    assert c["multistory"] is True and c["cover_draw"] == 3 and c["cc"] == 3


def test_without_database_nothing_changes(board, tmp_path, monkeypatch):
    from fof import carddb, setup

    monkeypatch.setattr(carddb, "PATH", str(tmp_path / "missing.json"))
    carddb._db.clear()
    s = korea(board)
    setup.set_terrain(s, "11", "Rice Paddy", {"--no": "17"})
    assert s["cards"]["11"]["card_number"] == "17" and "helicopter" not in s["cards"]["11"]
    carddb._db.clear()


def test_more_hills_than_the_deck_has_is_hinted(board, db):
    from fof import setup

    s = korea(board)
    setup.set_terrain(s, "11", "#17", {"--hill": "1"})
    assert not any("Hill cards on the map" in h for h in s.get("_hints", []))
    setup.set_terrain(s, "12", "#17", {"--hill": "1"})
    assert any("2 Hill cards on the map, the deck has only 1" in h for h in s["_hints"])
