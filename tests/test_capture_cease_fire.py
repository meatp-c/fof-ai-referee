"""L889 [6.1.1 p.39]: after a capture the captors go on firing on that card until an order (replaces L468)."""

from conftest import unit


def test_fire_goes_on_after_a_capture(board, monkeypatch):
    from fof import combat

    s = board
    s["phase"] = "3.5.1"
    s["units"]["PT"] = unit("22", side="Enemy", steps=1)
    s["units"]["PT"]["type"] = "Paralyzed Team"
    s["units"]["A"] = unit("22", target="22")
    s["units"]["B"] = unit("22", target="22")
    monkeypatch.setattr(combat.campaign, "book_xp", lambda *a, **k: None)
    monkeypatch.setattr(combat.state, "save_state", lambda *a, **k: None)
    monkeypatch.setattr(combat.briefing, "print_board", lambda *a, **k: None)
    combat.cmd_capture(s, ["PT", "B"])
    assert s["units"]["A"]["target"] == "22"
