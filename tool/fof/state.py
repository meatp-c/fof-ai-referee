"""Game state: load/save, protocol, basic accessors for units and cards.

Import cycle: state imports briefing and rules at module level (briefing imports state back, used only at call time);
fire and history import state at module level, so state imports them inside the functions that need them
(marker_summary, cmd_undo)."""

from __future__ import annotations

import copy
import datetime
import json
import os
import pathlib
import re
import sys
from typing import Any, Callable

from . import briefing, migrate, rules

# (S8): names for the dict structures crossing module boundaries (keys and lifetimes: fof/keys.py)
GameState = dict[str, Any]  # the game state s (keys.GAME)
Unit = dict[str, Any]  # s["units"][name] (keys.UNIT)
Card = dict[str, Any]  # s["cards"][id] (keys.CARD)
Prot = list[str]  # protocol lines of one command


ROOT = pathlib.Path(__file__).resolve().parents[2]  # <project>/tool/fof/state.py -> <project>


DATA = ROOT / "data"
STATE_FILE = "game_state.json"  # the game state in the game folder
HISTORY_DIR = "history"  # snapshots of the state after each protocol entry (for undo)
COMMAND_LOG = "commands.txt"  # every command line that changed the game, in order (replayable)
POINTER = ".current_game"  # in ROOT: name of the current game folder
DEFAULT_GAME = "game1"
# the names of earlier releases (spielstand.json, verlauf/, .aktuelle_partie, FOF_PARTIE) are read too, see
# migrate.FILES; a game folder is renamed to the English names when it is loaded


def game_dir() -> pathlib.Path:
    """Game folder: environment variable FOF_GAME (tests, step.py) before ROOT/.current_game before 'game1'."""
    name = migrate.env("FOF_GAME", os.environ)
    if name:
        return ROOT / name
    pointer = migrate.path(ROOT, POINTER)
    return ROOT / (pointer.read_text(encoding="utf-8").strip() if pointer.exists() else DEFAULT_GAME)


def state_path(folder: pathlib.Path | None = None) -> pathlib.Path:
    """The state file of a game folder (default: the current one), after renaming the names of an earlier release."""
    folder = game_dir() if folder is None else folder
    if folder.is_dir():
        migrate.adopt(folder)
    return folder / STATE_FILE


def data_file(name: str) -> pathlib.Path:
    """A file in data/, or the same file under its name of an earlier release (rule texts built before)."""
    return migrate.path(DATA, name, migrate.DATA_FILES)


def check_new_game_folder(name: str, force: bool = False) -> pathlib.Path:
    """'new' must not overwrite a game silently. Raises a Violation if the folder ROOT/name already holds a
    game state and force is not set; returns the folder path. Call it before .current_game is switched."""
    folder = ROOT / name
    if migrate.path(folder, STATE_FILE).exists() and not force:
        raise rules.Violation(
            f"Game folder {name} already holds a game ({STATE_FILE}); choose another name or add --force to overwrite it"
        )
    return folder


# The state as last read from or written to disk: save_state diffs the markers against the old file without
# reading it again, and needs no JSON parse at all for the phase/protocol bookkeeping of the Combat Effects segment.
_DISK: dict[str, Any] = {}


def _remember_disk(path: pathlib.Path, text: str, s: GameState) -> None:
    _DISK.clear()
    try:
        st = path.stat()
    except OSError:
        return
    _DISK.update(
        path=str(path),
        stat=(st.st_mtime_ns, st.st_size),
        text=text,
        phase=s.get("phase"),
        entries=len(s["protocol"]) if isinstance(s.get("protocol"), list) else None,
    )


def _disk_before_save(path: pathlib.Path) -> tuple[str, int, Callable[[], GameState]] | None:
    """(phase, protocol length, loader of the full old state) of the state file as it is on disk; None without a file.
    Uses the cached text when the file is unchanged since it was loaded or written; otherwise reads it (as before)."""
    try:
        st = path.stat()
    except FileNotFoundError:
        return None
    c = _DISK
    if (
        c.get("path") == str(path)
        and c.get("stat") == (st.st_mtime_ns, st.st_size)
        and c.get("phase") is not None
        and c.get("entries") is not None
    ):
        text = c["text"]
        return c["phase"], c["entries"], lambda: migrate.state(json.loads(text))
    old = migrate.state(json.loads(path.read_text(encoding="utf-8")))
    return old["phase"], len(old["protocol"]), lambda: old


def load_state() -> GameState:
    p = state_path()
    if not p.exists():
        sys.exit("No game state. First: fof.py new <setup.json>")
    try:
        text = p.read_text(encoding="utf-8")
        s = migrate.state(json.loads(text))  # a game saved before is read with English keys and values
        _remember_disk(p, text, s)
        from . import vehicles

        vehicles.refresh_jeeps(s)  # derived value, recomputed from the passengers
        return s
    except ValueError as err:  # a damaged file names the latest snapshot instead of a traceback
        snaps = sorted(
            (int(f.stem) for f in (game_dir() / HISTORY_DIR).glob("*.json") if f.stem.isdigit()), reverse=True
        )
        hint = f" Latest snapshot: {HISTORY_DIR}/{snaps[0]}.json (copy it over {STATE_FILE})." if snaps else ""
        sys.exit(f"{STATE_FILE} is not valid JSON ({err}).{hint}")


HISTORY_KEEP = 40


def save_snapshot(num: int, text: str, keep: int | None = None) -> None:
    """Keep the state after protocol entry num as history/<num>.json; prune snapshots older than HISTORY_KEEP entries.
    L880: keep names one that is still needed (the start of a long Combat Effects Segment)."""
    d = game_dir() / HISTORY_DIR
    try:
        d.mkdir(exist_ok=True)
        target = d / f"{num}.json"
        oldest = d / f"{num - HISTORY_KEEP - 1}.json"
        if not target.exists() and oldest.exists() and oldest.stem != str(keep):
            # reuse the snapshot that drops out of the window (rename + overwrite): the history stays at
            # HISTORY_KEEP files even where deleting is not allowed (sandboxed shell on a synced folder)
            oldest.rename(target)
        write_atomic(target, text)  # never a half-written snapshot
        for f in d.glob("*.json"):
            if f.stem.isdigit() and int(f.stem) < num - HISTORY_KEEP and f.stem != str(keep):
                try:
                    f.unlink()
                except OSError:
                    pass  # no-delete folder: the rename above keeps the count bounded
    except OSError as err:
        # history is a convenience; a read-only or no-delete folder must not block the game, but say so
        # also when the reused (renamed) old file still sits under the new number; cmd_undo checks
        # the protocol length of a snapshot before using it
        print(f"NOTE: snapshot {HISTORY_DIR}/{num}.json not written ({err}); undo to this entry is not possible")


def snapshot_text(s: GameState) -> str:
    """A snapshot is the state without its protocol (the largest part by far); only the entry count is kept."""
    body = {k: v for k, v in s.items() if k != "protocol"}
    return json.dumps({**body, "protocol_entries": len(s["protocol"])}, indent=1, ensure_ascii=False)


def load_snapshot(num: int, protocol: list[dict[str, Any]]) -> GameState | None:
    """The state after protocol entry num, None without a snapshot. The protocol is cut from the current one; a
    snapshot written with its own protocol (earlier releases) is read as it is. ValueError: damaged file."""
    snap = game_dir() / HISTORY_DIR / f"{num}.json"
    if not snap.exists():
        return None
    old = json.loads(snap.read_text(encoding="utf-8"))
    if "protocol_entries" in old:
        old["protocol"] = copy.deepcopy(protocol[: old.pop("protocol_entries")])
    return migrate.state(old)


def cmd_undo(s: GameState, args: list[str]) -> None:
    """Alias of history.cmd_undo (a CLI handler, not state access) for old callers."""
    from . import history

    return history.cmd_undo(s, args)


MARKER_NOTES: list[str] = []  # VOF/Crossfire marker changes of the last save, printed before the CHECKSTAMP


def marker_summary(s):
    """Per card the VOF markers on the board (6.2.1): the strongest VOF from outside or off-map at the top, the best friendly
    Point Blank VOF upper right and the best enemy Point Blank VOF lower left, each only if better than the top marker;
    plus whether a Crossfire marker lies there."""
    from . import fire

    with fire.cached(s):  # read-only loop: one fire map for all cards
        return _marker_summary(s, fire)


def _marker_summary(s, fire):
    out = {}
    for k in s["cards"]:
        entries = fire.vof_entries(s, k)
        whole = [x for x in entries if x[3] is None and x[0] != "Mines"]  # L879: Mines! hit only a failed check (7.18)
        top = min(whole, key=lambda x: x[1]) if whole else None
        top_v = top[1] if top else 99
        # entry x[3] is the side that is hit: a friendly (US) Point Blank VOF hits the enemy, and vice versa
        by_us = [x for x in entries if x[3] == "Enemy" and x[1] < top_v]
        by_enemy = [x for x in entries if x[3] == "US" and x[1] < top_v]
        us_b = min(by_us, key=lambda x: x[1]) if by_us else None
        en_b = min(by_enemy, key=lambda x: x[1]) if by_enemy else None
        cf = fire.crossfire(s, k, "Enemy") or fire.crossfire(s, k, "US")
        if top or us_b or en_b or cf:
            out[k] = (
                (top[0], top[1]) if top else None,
                cf,
                (us_b[0], us_b[1]) if us_b else None,  # upper right: friendly Point Blank
                (en_b[0], en_b[1]) if en_b else None,  # lower left: enemy Point Blank
            )
    return out


def point_blank_vof(s: GameState) -> dict[str, tuple[tuple[str, int] | None, tuple[str, int] | None]]:
    """Per card (best friendly, best enemy) Point Blank VOF as (type, value), also where 6.2.1b places no marker for
    it because a VOF on the whole card is at least as good (L747)."""
    from . import fire

    out = {}
    with fire.cached(s):
        for k in s["cards"]:
            entries = fire.vof_entries(s, k)
            by_us = [x for x in entries if x[3] == "Enemy"]
            by_enemy = [x for x in entries if x[3] == "US"]
            if by_us or by_enemy:
                out[k] = (
                    min(by_us, key=lambda x: x[1])[:2] if by_us else None,
                    min(by_enemy, key=lambda x: x[1])[:2] if by_enemy else None,
                )
    return out


def underlying_vof(s: GameState) -> dict[str, dict[tuple[str, int], list[str]]]:
    """Per card the VOF from outside that lies beneath the top marker: {(type, value): [sources]}."""
    from . import fire

    out = {}
    with fire.cached(s):
        for k in s["cards"]:
            whole = [x for x in fire.vof_entries(s, k) if x[3] is None]
            if any(x[4] is not None and x[0] != "Pinned" for x in whole):
                # L818 (V83) [6.2.2 p.42]: All Pinned needs every unit firing at the card from outside to be Pinned
                whole = [x for x in whole if x[0] != "Pinned"]
            if len(whole) < 2:
                continue
            top = min(whole, key=lambda x: x[1])[:2]
            below: dict[tuple[str, int], list[str]] = {}
            for x in whole:
                if x[:2] != top:
                    below.setdefault(x[:2], []).append(x[2])
            out[k] = below
    return out


def pdf_pairs(s: GameState) -> set[tuple[str, str]]:
    """(from card, to card) of every direct PDF on the board."""
    pdf = set()
    for e in s["units"].values():
        target_card = e.get("target")
        if target_card and target_card != e.get("card") and not e.get("indirect"):
            pdf.add((e["card"], target_card))
    return pdf


def _touching(s, a, b):
    """Cards that share an edge or a corner, so one PDF marker lies on the edge of both."""
    ca, cb = s["cards"].get(a, {}), s["cards"].get(b, {})
    if None in (ca.get("row"), ca.get("column"), cb.get("row"), cb.get("column")):
        return False
    return max(abs(ca["row"] - cb["row"]), abs(ca["column"] - cb["column"])) == 1


def _cards_between(s, a, b):
    """Cards on the straight line between a and b (same row, column or diagonal), without a and b."""
    ca, cb = s["cards"].get(a, {}), s["cards"].get(b, {})
    if None in (ca.get("row"), ca.get("column"), cb.get("row"), cb.get("column")):
        return []
    dr, dc = cb["row"] - ca["row"], cb["column"] - ca["column"]
    n = max(abs(dr), abs(dc))
    if n < 2 or (dr and dc and abs(dr) != abs(dc)):
        return []
    at = {(c.get("row"), c.get("column")): k for k, c in s["cards"].items()}
    steps = [(ca["row"] + i * dr // n, ca["column"] + i * dc // n) for i in range(1, n)]
    return [at[p] for p in steps if p in at]


def pdf_edge(s, a, b):
    """[6.3.1] The edge the PDF marker from a towards b lies on: (a, first card on the line to b)."""
    between = _cards_between(s, a, b)
    return (a, between[0] if between else b)


def pdf_edges(s):
    """{marker edge: the PDFs (from card, to card) whose marker lies on it}."""
    out: dict[tuple[str, str], set[tuple[str, str]]] = {}
    for p in pdf_pairs(s):
        out.setdefault(pdf_edge(s, *p), set()).add(p)
    return out


def pdf_back(s, a, b):
    """Units whose PDF crosses the marker edge of the PDF from a towards b in the opposite direction: both PDFs
    share one double-headed marker (6.3.1), also when one of them fires on past the neighbouring card (L729)."""
    x, y = pdf_edge(s, a, b)
    if not _touching(s, x, y):
        return []
    return sorted(
        n
        for n, e in s["units"].items()
        if e.get("target") and e["target"] != e.get("card") and not e.get("indirect")
        if pdf_edge(s, e["card"], e["target"]) == (y, x)
    )


def pdf_shared(s, a, b):
    """One double-headed PDF marker serves the PDF from a towards b and a PDF coming back across the same edge."""
    return bool(pdf_back(s, a, b))


def mutual_pdfs(s):
    """Pairs of adjacent cards with one double-headed PDF marker on their common edge (V16). The marker lies on the
    edge of the firing card [6.3.1], so two PDFs share it when they cross the same edge in opposite directions, also
    when one of them fires on past the neighbour (L729). Opposing PDFs whose markers lie on different edges (a card
    in between) keep two single-arrow markers (L664)."""
    edges = pdf_edges(s)
    return {tuple(sorted(e)) for e in edges if (e[1], e[0]) in edges and _touching(s, *e)}


def facing_pdfs(s):
    """L729 (E179, E201): pairs of non-adjacent cards whose units fire at each other. Each firing card keeps its own
    single-arrow PDF marker on its own edge [6.3.1]; the VOF lies on the closest occupied card [6.1.2]. A pair whose
    markers share an edge with another PDF is covered by mutual_pdfs."""
    pdf, shared = pdf_pairs(s), mutual_pdfs(s)
    return {
        tuple(sorted(p))
        for p in pdf
        if (p[1], p[0]) in pdf and not _touching(s, *p) and tuple(sorted(pdf_edge(s, *p))) not in shared
    }


def sniper_vof_cards(s):
    """[RULE 7.15 p.57]: cards that carry a Sniper VOF marker (-3): a firing S! unit that is not Pinned and not on
    its Fire Team side places it on its target card, next to the Small Arms VOF. {card: [snipers]}."""
    out = {}
    for n, e in s.get("units", {}).items():
        if e.get("vof_rating") != "S!" or not e.get("target") or pinned(e) or fire_team_side(e):
            continue
        out.setdefault(e["target"], []).append(n)
    return out


def marker_changes(old, new):
    """Board lines for every card whose VOF marker or Crossfire marker changed between two states."""

    def name(v):
        return f"{rules.VOF_NAME.get(v[0], v[0])} {v[1]:+d}" if v else "none"

    a, b = marker_summary(old), marker_summary(new)
    lines = []
    keep_weaker = "options" in new and option(new, "U46_weaker_vof_marker_stays")
    keep_old, keep_new = (underlying_vof(old), underlying_vof(new)) if keep_weaker else ({}, {})
    # L747 (U46): the Point Blank markers lie there too when a VOF on the whole card is at least as good
    pb_old, pb_new = (point_blank_vof(old), point_blank_vof(new)) if keep_weaker else ({}, {})
    ma, mb = mutual_pdfs(old), mutual_pdfs(new)
    edges = pdf_edges(new)
    for x, y in sorted(mb - ma):
        direct = edges[(x, y)] | edges[(y, x)] == {(x, y), (y, x)}
        lines.append(
            (f"PDF {x} and {y} fire at each other" if direct else f"PDFs cross the edge between {x} and {y} both ways")
            + ": turn the PDF marker to the double-arrow side (one marker) [6.3.1, V16]"
        )
    left = pdf_pairs(new)
    for x, y in sorted(ma - mb):
        if (x, y) in edges or (y, x) in edges:
            lines.append(
                f"PDF between {x} and {y} no longer mutual: turn the PDF marker back to the single arrow [6.3.1]"
            )
        else:  # nobody fires along this PDF any more
            lines.append(
                f"PDF between {x} and {y}: nobody fires along it any more, remove the PDF marker [6.1.2, 6.3.1]"
            )
    for x, y in sorted(pdf_pairs(old) - left):  # a one-way PDF disappeared
        if tuple(sorted(pdf_edge(old, x, y))) in ma:
            continue  # a shared marker is handled above; with a card in between x has its own marker (L729)
        lines.append(f"PDF from {x} to {y}: nobody fires along it any more, remove the PDF marker [6.1.2]")
    for k in sorted(set(a) | set(b) | set(pb_old) | set(pb_new)):
        va, ca, ua, ea = a.get(k, (None, False, None, None))
        vb, cb, ub, eb = b.get(k, (None, False, None, None))
        if keep_weaker:
            (ua, ea), (ub, eb) = pb_old.get(k, (None, None)), pb_new.get(k, (None, None))
        for where, x, y in (
            ("", va, vb),
            (" upper right (friendly Point Blank)", ua, ub),
            (" lower left (enemy Point Blank)", ea, eb),
        ):
            if x == y:
                continue
            rule = " [6.2.1b]" if where else " (strongest VOF counts) [6.2.2, FM1 p.44]"
            if where and y and vb and y[1] >= vb[1]:
                # L747 (U46): 6.2.1b needs no marker here; the table convention keeps it for the overview
                rule += f"; lies beneath {name(vb)}, which counts (marker kept for the overview)"
            if y is None:
                lines.append(f"{k}: remove the VOF marker{where} ({name(x)})")
            elif x is None:
                lines.append(f"{k}: VOF marker{where} {name(y)}" + (rule if where else ""))
            elif not where and keep_weaker and x in keep_new.get(k, {}):
                # U46 (V49): the old source still fires, its marker stays and the stronger one is added
                lines.append(
                    f"{k}: add the VOF marker {name(y)} next to {name(x)}, which stays (its source still fires)"
                )
            elif not where and keep_weaker and y in keep_old.get(k, {}):
                # U46 (V49): the weaker marker already lies there, only the stronger one goes
                lines.append(
                    f"{k}: remove the VOF marker {name(x)}; {name(y)} now counts (its marker stays, place it if missing)"
                )
            else:
                how = "flip the marker" if vof_marker_flip(name(x), name(y)) else "swap the marker"
                lines.append(f"{k}: VOF marker{where} {name(x)} becomes {name(y)} ({how}){rule}")
        if ca != cb:
            lines.append(f"{k}: {'place' if cb else 'remove'} the Crossfire marker [6.2.4]")
    ua_, ub_ = underlying_vof(old), underlying_vof(new)
    for k in sorted(set(ua_) | set(ub_)):
        # a weaker VOF beneath the marker comes or goes while the marker itself stays or changes
        before, after, tops = ua_.get(k, {}), ub_.get(k, {}), (a.get(k, (None,))[0], b.get(k, (None,))[0])
        for v in sorted(set(before) ^ set(after)):
            if v in tops or tops[1] is None:
                continue  # that change is the marker line above
            gone = v in before
            who = ", ".join((before if gone else after)[v])
            if keep_weaker:
                # L800 (U46, V49): the weaker marker lies next to the stronger one, so it is placed or taken away
                lines.append(
                    f"{k}: remove the VOF marker {name(v)} ({who}) lying next to {name(tops[1])} [6.2.2]"
                    if gone
                    else f"{k}: add the VOF marker {name(v)} ({who}) next to {name(tops[1])}, which counts [6.2.2]"
                )
                continue
            lines.append(
                f"{k}: beneath the {name(tops[1])} marker {name(v)} ({who}) "
                + ("no longer applies" if gone else "now applies as well")
                + " (no marker change) [6.2.2]"
            )
    sa, sb = sniper_vof_cards(old), sniper_vof_cards(new)
    for k in sorted(set(sa) | set(sb)):
        if k in sb and k not in sa:
            lines.append(
                f"{k}: place the Sniper VOF marker (-3) from {', '.join(sb[k])} next to the Small Arms VOF [7.15 p.57]"
            )
        elif k in sa and k not in sb:
            lines.append(f"{k}: remove the Sniper VOF marker (-3) [7.15 p.57]")
    fa = facing_pdfs(old)
    changed = {k for k in set(a) | set(b) if a.get(k) != b.get(k)} | (set(sa) ^ set(sb))
    for x, y in sorted(facing_pdfs(new)):
        between = _cards_between(new, x, y)
        if (x, y) in fa and not changed & {x, y, *between}:
            continue
        lines.append(  # L729: said again whenever a marker on this line changes, so it is not announced as mutual
            f"PDF {x} to {y} and {y} to {x} with a card in between: two single-arrow markers, one on the edge of "
            f"each firing card; no double arrow, {', '.join(between) or 'the card between'} gets no PDF marker from "
            f"this pair, only the VOF lies on the closest occupied card [6.3.1, 6.1.2, E179]"
        )
    return lines


def marker_table(old, new, lines):
    """L740 (V58): the PDF and VOF marker changes of one save as one table (card | change), sorted by origin card;
    beneath each PDF row the row of its target card with the markers that lie there afterwards. lines: the result of
    marker_changes(old, new), whose card lines become the VOF rows."""

    def name(v):
        return f"{rules.VOF_NAME.get(v[0], v[0])} {v[1]:+d}"

    vof: dict[str, list[str]] = {}
    for x in lines:
        k, _, rest = x.partition(": ")
        if k in new["cards"]:
            vof.setdefault(k, []).append(re.sub(r" \[[^\]]*\]| \(strongest VOF counts\)", "", rest))
    b, snipers = marker_summary(new), sniper_vof_cards(new)
    keep_weaker = "options" in new and option(new, "U46_weaker_vof_marker_stays")
    below = underlying_vof(new) if keep_weaker else {}
    point_blank = point_blank_vof(new) if keep_weaker else {}

    def card_row(k):
        top, cf, us, en = b.get(k, (None, False, None, None))
        if keep_weaker:  # L747: the Point Blank markers stay beneath a whole-card VOF that is at least as good
            us, en = point_blank.get(k, (None, None))
        beneath = {v: " (beneath)" if top and v and v[1] >= top[1] else "" for v in (us, en)}
        lies = (
            ([name(top)] if top else [])
            + [name(v) for v in sorted(below.get(k, {}))]  # weaker markers that stay next to the top one (V49)
            + ([f"upper right {name(us)}{beneath[us]}"] if us else [])
            + ([f"lower left {name(en)}{beneath[en]}"] if en else [])
            + (["Sniper -3"] if k in snipers else [])
            + (["Crossfire"] if cf else [])
        )
        return f"{k} | {'; '.join(vof.get(k, ['VOF unchanged']))}; lies: {', '.join(lies) or 'nothing'}"

    pa, pb, ea, eb = pdf_pairs(old), pdf_pairs(new), pdf_edges(old), pdf_edges(new)
    ma, mb = mutual_pdfs(old), mutual_pdfs(new)
    groups, done = [], set()
    for x, y in sorted(pa ^ pb):
        if (x, y) in pb:
            edge = pdf_edge(new, x, y)
            shared = tuple(sorted(edge))
            who = sorted(
                n
                for n, e in new["units"].items()
                if (e.get("card"), e.get("target")) == (x, y) and not e.get("indirect")
            )
            how = f"PDF new ({', '.join(who)})" + (
                f", double-arrow marker between {edge[0]} and {edge[1]}"
                if shared in mb and not (edge in ea and shared in ma)
                else ", marker already lies there"
                if edge in ea
                else ""
            )
        else:
            edge = pdf_edge(old, x, y)
            how = "PDF gone" + (
                ", marker stays (another PDF crosses this edge)"
                if edge in eb
                else f", marker between {edge[0]} and {edge[1]} back to the single arrow"
                if edge[::-1] in eb and tuple(sorted(edge)) in ma
                else ""
            )
        groups.append(((x, 0, y), [f"{x}>{y} | {how}"] + ([] if y in done else [card_row(y)])))
        done.add(y)
    groups += [((k, 1, ""), [card_row(k)]) for k in vof if k not in done]
    rows = [r for _, g in sorted(groups) for r in g]
    return ["Marker table, card | change (V58):\n  " + "\n  ".join(rows)] if rows else []


def write_atomic(path: pathlib.Path, text: str) -> None:
    """Write text to path via a temporary file and os.replace, so a crash mid-write keeps the old file intact."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def heat_check(s: GameState) -> None:
    """[Naktong M1 p.17 Heat Casualties]: friendly units newly marked Exposed while the event runs get a draw."""
    heat: dict[str, Any] = s.get("heat") or {}
    active = bool(heat) and s.get("turn", 0) <= heat["until_turn"] and (s.get("weather") or 0) < 2
    for n, e in s.get("units", {}).items():
        if e.pop("_new_exposed", None) and active:
            s.setdefault("heat_open", []).append(n)
            s.setdefault("_hints", []).append(
                f'Heat Casualties: {n} marked Exposed, draw a card, R#/4 = 1 (only 1) = one step Casualty: fof.py heat "{n}" <R#/4 value> [Naktong M1 p.17]'
            )
    if heat and s.get("turn", 0) > heat["until_turn"]:
        s.pop("heat")


def save_state(s: GameState, entry: str | None = None, rule: str | None = None) -> None:
    from . import keys

    from . import naming

    from . import fire

    # generic teams follow their counter type and card; Concentrated Fire markers follow 7.11.5
    from . import enemy

    # Lone Mortar Reaction first: the flip may open fire
    lone = enemy.lone_mortar_reaction(s)
    # L841 (was L830 for the Lone Mortar only): the Activity level follows the board at every save, so a command that
    # changes fire or a VOF marker without updating it is never refused by the consistency check (8.1)
    renamed = lone + fire.reconcile_concentrated(s) + naming.relabel(s)
    renamed += [x for x in [fire.update_activity(s)] if x]
    if renamed:
        MARKER_NOTES.extend(renamed)
        entry = "; ".join(([entry] if entry else []) + renamed)
    errors = briefing.consistency_check(s) + keys.check_state(s)  # register check only with FOF_KEY_CHECK=1
    if errors:
        raise rules.Violation("Check prevents saving: " + "; ".join(errors))
    if entry:
        s["protocol"].append(
            {
                "number": len(s["protocol"]) + 1,
                "turn": s["turn"],
                "phase": s["phase"],
                "text": entry,
                "rule": rule,
                "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
        )
    heat_check(s)
    from . import vehicles

    vehicles.refresh_jeeps(s)
    h = s.pop("_hints", None)
    for k in ("_order_opts", "_phase_before"):
        s.pop(k, None)
    path = state_path()
    try:
        old = _disk_before_save(path)  # the file as loaded, without reading and parsing it a second time
        if old is not None:
            old_phase, old_entries, old_state = old
            if s["phase"] == "3.7.4":
                # [RULE 3.7.4] VOF, PDF and level stay frozen until 3.8: announce the changes only when leaving
                if old_phase != "3.7.4":
                    s["_ce_start"] = old_entries
            else:
                base = None
                if old_phase == "3.7.4" and s.get("_ce_start"):
                    base = load_snapshot(s["_ce_start"], s["protocol"])
                s.pop("_ce_start", None)
                prev = base if base is not None else old_state()
                lines = marker_changes(prev, s)
                MARKER_NOTES.extend(lines + marker_table(prev, s, lines))
    except (ValueError, KeyError):
        pass  # announcement only; never blocks saving
    text = json.dumps(s, indent=1, ensure_ascii=False)  # serialized once, after the bookkeeping above
    write_atomic(path, text)  # never leave a half-written state file behind
    _remember_disk(path, text, s)
    save_snapshot(len(s["protocol"]), snapshot_text(s), s.get("_ce_start"))
    if h:
        s["_hints"] = h  # series rules: hints (e.g. radio path) are kept for output, not saved
    briefing.briefing(s, errors)  # the consistency check above is not run a second time


def clear_pc(c: Card, promote: bool = True) -> None:
    """the PC marker of card c is resolved or removed. promote=True: a second marker on the card
    (pc2, a face-down one waiting for 8.2.3) becomes the card's marker; promote=False removes both (fired over, COP,
    defensive clean up)."""
    c["pc"] = c.pop("pc2", None) if promote else None
    c.pop("pc2", None)


PENDING_LISTS = ("mine_checks", "rally_open", "heat_open", "capture_open")
PENDING_DICTS = ("mine_check_info", "sniper_open")


def forget_pending(s: GameState, name: str) -> None:
    """a counter that leaves the board owes no mine check, event Rally, heat check, capture or sniper
    result any more; otherwise its name blocks phase next for good (cmd_mine: 'Unit unknown')."""
    for k in PENDING_LISTS:
        if name in (s.get(k) or []):
            s[k].remove(name)
    for k in PENDING_DICTS:
        (s.get(k) or {}).pop(name, None)


def free_cover(s: GameState, card_id: str, side: str = "US", steps: int = 0) -> list[dict[str, Any]]:
    """Cover markers on card card_id not occupied by units of the opposing side of `side` (one helper for the six copies).
    For an enemy unit pass side="Enemy": markers with US units under them are taken. steps > 0: only markers with room for
    that many more steps (capacity, 5.3.2)."""
    other = opponent_of_side(side)
    out = []
    for c in card(s, card_id).get("cover", []):
        under = [s["units"][m] for m in units_on(s, card_id) if s["units"][m].get("area") == c["id"]]
        if any(x["side"] == other for x in under):
            continue
        if steps and c.get("capacity") and sum(_steps(x) for x in under) + steps > c["capacity"]:
            continue
        out.append(c)
    return out


def _steps(e: Unit) -> int:
    return e.get("steps", 1)


def sop(s: GameState) -> list[tuple[str, str]]:
    return rules.SOP_DEFENSIVE if s["type"] == "defensive" else rules.SOP_OFFENSIVE


def phase_name(s: GameState, row_id: str | None = None) -> str:
    return dict(sop(s)).get(row_id or s["phase"], "?")


def unit(s: GameState, name: str) -> Unit:
    if name not in s["units"]:
        raise rules.Violation(f"Unit '{name}' unknown. Known: {', '.join(s['units'])}")
    return s["units"][name]


def card(s: GameState, card_id: str) -> Card:
    if card_id not in s["cards"]:
        raise rules.Violation(f"Card '{card_id}' unknown. Known: {', '.join(s['cards'])}")
    return s["cards"][card_id]


def is_hq(e: Unit) -> bool:
    return e["type"] in ("HQ", "Staff")


def is_lat(e: Unit) -> bool:
    return e["type"] in ("Paralyzed Team", "Litter Team", "Fire Team", "Assault Team")


def pinned(e: Unit) -> bool:
    return rules.PINNED in e["status"]


def fire_team_side(e: Unit) -> bool:
    return rules.FIRE_TEAM_SIDE in e["status"]


def tripod_mounted(e: Unit) -> bool:
    """L722 [RULE 7.2.1 p.51 'An arrow symbol over the VOF rating indicates that the MG is on a heavy tripod mount']
    the counter side in play shows the tripod arrow. The named Fire Team side of a tripod machine gun keeps the arrow
    on most counters (E33); a setup marks a Fire Team side without it with ft_tripod false."""
    return bool(e.get("tripod")) and (not fire_team_side(e) or bool(e.get("ft_tripod", True)))


def in_deep_bunker(e: Unit) -> bool:
    """Inside a Deep Bunker (either side): no VOF, no Spot, no pyrotechnics, no Grenade Attack [rules.DEEP_BUNKER_REF]."""
    return bool(e.get("deep_bunker")) and e.get("area") == e["deep_bunker"]


def good_order(e: Unit) -> bool:
    return not pinned(e) and not is_lat(e) and not fire_team_side(e)


def steps(e: Unit) -> int:
    return e.get("steps", 1)


def aircraft_on(s, card_id):
    """L839 [rules forum]: an aircraft of the player on a card occupies it (Secured card, trigger of a PC marker): the
    Fixed Wing Gunship of the mission."""
    return (s.get("gunship") or {}).get("at") == card_id


def pc_trigger(s, card_id):
    """A PC marker is resolved on a card with a unit of the player on it, an aircraft included (L839)."""
    return bool(units_on(s, card_id, "US")) or aircraft_on(s, card_id)


def units_on(s: GameState, card_id: str | None, side: str | None = None) -> list[str]:
    return [n for n, e in s["units"].items() if e["card"] == card_id and (side is None or e["side"] == side)]


def opponent_of_side(side: str) -> str:
    return "Enemy" if side == "US" else "US"


def option(s: GameState, key: str) -> Any:
    """Value of an open rules question: setup 'options' before OPTIONEN_STANDARD."""
    return s.get("options", {}).get(key, rules.DEFAULT_OPTIONS[key][0])


def open_reading(s: GameState, key: str) -> str:
    """Tag '[open Ux]' for output, only if the mission tracks open questions (setup 'options')."""
    return f" [open {key.split('_')[0]}]" if "options" in s else ""


def company(s: GameState) -> bool:
    """CO HQ is a unit on the board (CAC, campaign; also after its loss); PAC: co_hq = 'off-map'."""
    return s.get("co_hq") not in (None, "off-map")


def radio_active(s: GameState) -> bool:
    return bool(s.get("radio_active"))


def is_mortar(e: Unit) -> bool:
    return bool(e.get("mortar"))


def range_limits(s: GameState, e: Unit) -> tuple[int, int]:
    """[RULE 1.2.6 p.7] Range P/C/L/V; 'C-L' (Mtr Sec) = minimum and maximum range [open U12]."""
    r = e.get("range", "V") or "V"
    if e.get("out_of_ammo"):
        return 0, 1  # [RULE 7.18.2 p.61] Out of Ammo: range Close
    if fire_team_side(e) and e.get("ft_range"):
        r = e["ft_range"]  # E10: Fire Team side with its own range (German LMG: A/C)
    if "-" in r:
        a, b = r.split("-", 1)
        return rules.RANGE_CARDS.get(a, 0), rules.RANGE_CARDS.get(b, 3)
    return (1 if e.get("min_range") == "C" else 0), rules.RANGE_CARDS.get(r, 3)


def is_visible(e: Unit) -> bool:
    """US units always count as Spotted (8.5); enemies only with the flag."""
    return True if e["side"] == "US" else bool(e.get("spotted"))


def valid_target(s: GameState, card_id: str, shooter_side: str) -> list[str]:
    """Visible unit of the opposing side on the card (6.1.1)."""
    return [n for n in units_on(s, card_id, opponent_of_side(shooter_side)) if is_visible(s["units"][n])]


def is_campaign(s: GameState) -> bool:
    return "campaign" in s


def in_setup(s: GameState) -> bool:
    """Before the first 'phase next' (turn 1, phase 3.1) or during Reattempt preparation (3.9)."""
    return (s["turn"] == 1 and s["phase"] == sop(s)[0][0] and not s.get("setup_done")) or bool(s.get("reattempt_setup"))


def countermix_count(s: GameState, name: str) -> int:
    """Countermix count; if missing (null in the setup data = UNVERIFIED), 1 is assumed and reported."""
    v = s.get("countermix", {}).get(name, 1)
    if v is None:
        s.setdefault("_hints", []).append(f"Countermix {name}: count not recorded (UNVERIFIED), 1 assumed")
        return 1
    return v


def card_id(r: int, c: int) -> str:
    """Card id of row r, column c: '23'; negative rows and columns (map extension downwards and to the left) get an
    'm': row 2, column -1 is '2m1', row -1, column 5 is 'm15' (L796). Columns from 10 on are plain digits ('210')."""
    return (f"{r}" if r >= 0 else f"m{abs(r)}") + (f"{c}" if c >= 0 else f"m{abs(c)}")


def us_front(s: GameState) -> int:
    """Row of the foremost US unit (Staging = row 1)."""
    rs = [
        1 if c.get("staging") else c["row"]  # L870: off-map boxes (Pick-Up Zone, on patrol) are no map rows
        for e in s["units"].values()
        if e["side"] == "US" and e.get("card") in s["cards"]
        for c in [card(s, e["card"])]
    ]
    return max(rs) if rs else 1


def top_row(s: GameState) -> int:
    # L744: Staging and Tank Support Area cards (L737, rows 1 to 5 beside the map) are not mission rows
    return max(c["row"] for c in s["cards"].values() if not c.get("outside") and not c.get("staging"))


VOF_MARKER_SIDES = (("Small Arms", "All Pinned"), ("Automatic Weapons", "Heavy Weapons"))


def vof_marker_flip(x, y):
    """L646: the printed VOF markers are double-sided (counter photo): Small Arms/All Pinned and Automatic
    Weapons/Heavy Weapons; any other change needs another marker."""
    return any(
        (x.startswith(a) and y.startswith(b)) or (x.startswith(b) and y.startswith(a)) for a, b in VOF_MARKER_SIDES
    )
