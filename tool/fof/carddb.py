"""Terrain card database: printed values of every terrain card by deck and card number (data/terrain_cards.json).

With the database the setup only needs the card number: C&C, Burst, Cover Potential, Cover-Draw, vehicle symbol,
edges and the Multi-Story/OP/helicopter symbols come from the card itself. Without the file (the kit ships none)
nothing changes: the values are read off the board as before.
"""

import json
import os
import re

from . import rules

PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "terrain_cards.json"
)
# printed values a card carries over the catalog of its terrain type
VALUES = ("cc", "cc2", "burst", "cover_max", "cover_draw", "vehicles")
FLAGS = (("op", "op"), ("multi_story", "multistory"), ("helicopter", "helicopter"))  # (database key, card key)
DECKS = (("korea", "K"), ("naktong", "K"), ("heartbreak", "K"), ("vietnam", "V"), ("normandy", "N"))

_db = {}


def load(path=None):
    """{key: card} of the database file, {} without it."""
    path = path or PATH
    if path not in _db:
        try:
            with open(path, encoding="utf-8") as fh:
                _db[path] = json.load(fh).get("cards", {})
        except OSError:
            _db[path] = {}
    return _db[path]


def deck(s):
    """Deck letter of the mission: the setup key terrain_deck, else from the campaign and mission names."""
    if s.get("terrain_deck"):
        return s["terrain_deck"]
    name = ((s.get("campaign") or {}).get("name") or "") + " " + (s.get("mission") or "")
    return next((letter for word, letter in DECKS if word in name.lower()), None)


def lookup(s, number, path=None):
    """The database entry of card number in the mission's deck, or None."""
    if not number or not str(number).isdigit():
        return None
    letter = deck(s)
    if not letter:
        return None
    return load(path).get(f"{letter}{int(number):02d}")


def _norm(t):
    return re.sub(r"[^a-z]", "", (t or "").lower())


def check_type(entry, type_, number):
    """[RULE 2.2.1 p.9] the named terrain type must be the one printed on the card."""
    if _norm(entry["terrain"]) != _norm(type_):
        raise rules.Violation(f"Card #{number} is {entry['terrain']}, not {type_} (terrain card database)")


def edges(entry, rotated=False):
    """Printed edges as the tool keeps them; rotated: the card lies upside down (card number bottom left), so top and
    bottom, left and right swap. Corners of mixed colour count by majority (the tool knows one diagonal colour)."""
    e = entry.get("edges")
    if not isinstance(e, dict):
        return e
    e = dict(e)
    if str(e.get("diagonal", "")).startswith("mixed"):
        corners = re.findall(r"green|white", e["diagonal"])
        e["diagonal"] = "green" if corners.count("green") >= corners.count("white") else "white"
    if rotated:
        e["top"], e["bottom"], e["left"], e["right"] = e["bottom"], e["top"], e["right"], e["left"]
    return e


def symmetric(entry):
    """Rotating the card changes nothing (plain edges, or top equal bottom and left equal right)."""
    e = entry.get("edges")
    return not isinstance(e, dict) or (e["top"] == e["bottom"] and e["left"] == e["right"])


def catalog_entry(entry):
    """A catalog entry for a terrain type first met on the board, built from the card's printed values."""
    new = {k: entry[k] for k in VALUES if k in entry}
    if symmetric(entry):
        new["edges"] = edges(entry)
    if entry.get("elevation_plus"):
        new["elevation_plus"] = entry["elevation_plus"]
    new["source"] = "terrain card database (data/terrain_cards.json)"
    return new


def apply(c, entry, o):
    """Printed values of the card onto the card state; values given on the command line win."""
    for k in VALUES:
        if o.get("--" + k) is not None:
            continue
        if k in entry:
            c[k] = entry[k]
        elif k == "cc2" and c.get("cc2") is not None:
            c[k] = None  # not printed on this card (e.g. Hedgerow/Bocage #25 without the second C&C value)
        elif k == "burst":
            c.pop(k, None)
    for k, card_key in FLAGS:
        if entry.get(k):
            c[card_key] = True
        else:
            c.pop(card_key, None)


def hill_cards(s, path=None):
    """Number of Hill cards in the mission's deck (all alike: +0, one level up, dark edges), None without the file."""
    letter = deck(s)
    if not letter:
        return None
    try:
        with open(path or PATH, encoding="utf-8") as fh:
            return json.load(fh).get("hill_cards", {}).get(letter)
    except OSError:
        return None
