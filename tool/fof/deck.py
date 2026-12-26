"""Virtual Action Deck (2.2.3): a shuffled draw pile and a discard pile in <game>/deck.json. The file lies outside the
game state, so an undo does not put drawn cards back. The cards come from the local action card data
(data/action_cards.json); without that data there is no virtual deck."""

from __future__ import annotations

import json
import random

from . import briefing, options, rules, state, vehicles

FILE = "deck.json"
USAGE = "draw <n> [--r=<column>] [--ncm=<column>] [--hit=yes] [--for=<text>]"


def _shuffled(numbers):
    pile = sorted(numbers, key=int)
    random.SystemRandom().shuffle(pile)
    return pile


def _load(numbers):
    try:
        d = json.loads((state.game_dir() / FILE).read_text(encoding="utf-8"))
        if sorted(d["pile"] + d["discard"]) == sorted(numbers):
            return d
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"pile": _shuffled(numbers), "discard": []}  # first draw of the game, or the card data changed


def draw(count, cards=None):
    """[RULE 2.2.3 p.10] the full number of cards is drawn; the reshuffle card does not count as one of them, the draw
    is finished and then all cards, the reshuffle card included, are shuffled again. Returns (numbers, reshuffled)."""
    cards = vehicles._cards() if cards is None else cards
    numbers = [k for k in cards if str(k).isdigit()]
    if not any("random" in cards[k] for k in numbers):
        raise rules.Violation("draw needs the action card data (data/action_cards.json); draw from your own deck")
    d = _load(numbers)
    drawn, reshuffle = [], False
    while len(drawn) < count:
        if not d["pile"]:  # only after the reshuffle card of this draw: go on with the shuffled discards
            d["pile"], d["discard"] = _shuffled(d["discard"]), []
        no = d["pile"].pop(0)
        if "random" in cards[no]:
            drawn.append(no)
        else:
            reshuffle = True
    d = {"pile": _shuffled(numbers), "discard": []} if reshuffle else {**d, "discard": d["discard"] + drawn}
    (state.game_dir() / FILE).write_text(json.dumps(d), encoding="utf-8")
    return drawn, reshuffle


def card_line(no, card, r=None, ncm=None, hit=False):
    """One drawn card: the fields of 2.8 the draw is read for. The Hit Effects are read from a further card drawn for
    them (6.4.2C), so they are shown only for such a draw."""
    if hit:
        e = card["hit_effect"]
        return f"#{no}: Hit Effects Veteran {e['Vet']}, Line {e['Line']}, Green {e['Green']}"
    text = (
        f"#{no}: helmet {card['commands']}, star {card['initiative']}, attempt {card.get('attempt') or '-'}, "
        f"symbols {', '.join(card.get('symbols') or []) or '-'}, AT {card.get('at')}"
    )
    if r is not None:
        text += f", R{r} = {card['random'][str(r)]}"
    if ncm is not None:
        column = max(-4, min(6, ncm))
        text += f", NCM {column:+d}: {card['combat'][f'{column:+d}' if column else '0']}"
    return text


def cmd_draw(s, args):
    """draw <n> [--r=<column>] [--ncm=<column>] [--hit=yes] [--for=<text>]: n Action cards from the virtual deck, noted
    in the log. --r adds the R# of that column, --ncm the Combat Resolution result of that column; --hit=yes reads
    the cards as Hit Effects draws."""
    words = [a for a in args if not a.startswith("--")]
    rules.need(words, 1, USAGE)
    o = options.parse_opts(args)
    count = rules.int_value(words[0], "draw <n>")
    r = rules.int_value(o["--r"], "--r=<column>") if "--r" in o else None
    ncm = rules.int_value(o["--ncm"], "--ncm=<column>") if "--ncm" in o else None
    if not 1 <= count <= 20 or (r is not None and not 2 <= r <= 12):
        raise rules.Violation(f"{USAGE}: 1 to 20 cards, R# columns 2 to 12")
    cards = vehicles._cards()
    drawn, reshuffle = draw(count, cards)
    lines = [card_line(no, cards[no], r, ncm, "--hit" in o) for no in drawn]
    if reshuffle:
        lines.append("reshuffle card drawn: the draw is finished, then the whole deck is shuffled again [2.2.3 p.10]")
    what = o.get("--for")
    state.save_state(
        s, f"NOTE: Virtual draw{f' for {what}' if isinstance(what, str) else ''}: " + "; ".join(lines), None
    )
    briefing.print_board(lines, s)
