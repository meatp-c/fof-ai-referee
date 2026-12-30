"""Potential contact, enemy packages and placement, external VOF markers, mines (8.1 to 8.4, 8.7)."""

import copy
import math
import types

from . import briefing, combat, commands, enemy, events, fire, geometry, grenades, migrate, options, rules, state


def package_units(pk):
    """Units of a package: list 'units' (series rules, e.g. package 7 'Squad in Trench + LMG in Bunker') or flat package (basic game)."""
    if pk.get("units"):
        return pk["units"]
    if pk.get("unit") or pk.get("unit_choice"):
        return [pk]
    return []


def in_play_count(s, type_name):
    return sum(1 for e in s["units"].values() if e["side"] == "Enemy" and e.get("type_name") == type_name)


def cover_count(s, type_):
    return sum(1 for c in s["cards"].values() for cv in c.get("cover", []) if cv["type"] == type_)


def type_free(s, u, needed=None):
    """Free counter types for a package unit; 'unit_choice' = choose the type at random [FM1 p.48], type in use: take another [RULE 8.3 p.62]."""
    cm, needed = s.get("countermix", {}), needed or {}
    names = u.get("unit_choice") or [u["unit"]]
    return [
        n for n in names if in_play_count(s, n) + needed.get(n, 0) < (cm.get(n, 1) if cm.get(n, 1) is not None else 1)
    ]


def package_available(s, p, choice=None):
    """[RULE 8.3 p.62/63, FM1 p.48 'Respect the counter mix'] all counters and markers of the package must be free.
    Marker packages without a unit (Incoming) are occupied as long as their marker is on the board ('in_play')."""
    pk = s["packages"][p]
    if pk.get("choice"):
        return any(
            all(type_free(s, u) for u in opt_) for opt_ in pk["choice"].values()
        )  # campaign: package with a choice (Normandy package 5)
    units = [u for u in package_units(pk) if not u.get("optional_r") and not u.get("only_if_available")]
    if not units and "place_vof" in pk:
        return True
    if not units:
        return not pk.get("in_play")
    cm = s.get("countermix", {})
    needed, cover_needed = {}, {}
    for u in units:
        free = type_free(s, u, needed)
        if choice and u.get("unit_choice"):
            free = [x for x in free if x == choice]
        if not free:
            return False
        needed[free[0]] = needed.get(free[0], 0) + 1
        if u.get("cover"):
            cover_needed[u["cover"]] = cover_needed.get(u["cover"], 0) + 1
    return all(
        cover_count(s, t) + n <= cm[t] for t, n in cover_needed.items() if cm.get(t) is not None
    )  # limit only cover types counted in the counter mix (Basic Cover unlimited); null = not recorded


def enemy_pdf_or_vof(s, k):
    """[RULE 8.4.3 p.63] 'cannot place a package on a card which is along the PDF of another enemy unit or if it has an enemy VOF marker'."""
    for n, e in s["units"].items():
        if e["side"] == "Enemy" and fire.is_firing(e) and e["target"] != e["card"]:
            if k in (geometry.line_between(s, e["card"], e["target"]) or []) + [e["target"]]:
                return f"along the PDF of {n}"
    for x in state.card(s, k).get("external", []):
        if x.get("side") == "Enemy" or any(pk.get("name") == x.get("source") for pk in s.get("packages", {}).values()):
            return "enemy VOF marker"
    return None


def valid_places(s, pk, card_id):
    out = []
    units = package_units(pk) or [pk]
    without_pb = all(u.get("cover") in rules.STRUCTURES for u in units)
    hi = min(rules.RANGE_CARDS.get((u.get("range") or "L").split("-")[-1], 2) for u in units)
    series = enemy.series_rules(s)  # one predicate for the series-rules placement restrictions
    for k, c in s["cards"].items():
        if pk.get("row") and c["row"] != pk["row"]:
            continue
        if c.get("staging") or state.units_on(s, k, "Enemy"):
            continue
        if state.units_on(s, k, "US") and k != card_id and not (series and without_pb):
            continue  # [RULE 8.4.3 p.63] '(unless Point Blank fire is not possible for the units in the package)'
        if series and without_pb and k == card_id:
            continue  # a bunker cannot fire Point Blank, but must be able to open fire on the trigger card
        if k != card_id:
            if (
                geometry.distance(s, k, card_id) > hi
                or not geometry.los(s, k, card_id, hb=geometry.card_height_bonus(s, card_id, "US"))[0]
            ):
                continue
            if any(state.units_on(s, between, "US") for between in (geometry.line_between(s, k, card_id) or [])):
                continue
        if series and enemy_pdf_or_vof(s, k):
            continue
        out.append(k)
    return out


def cmd_pc(s, args):
    """pc | pc <card> | pc reveal|set <card> <letter> | pc clear <card> | pc contact <card> <package> [..] (8.2-8.4).
    a switch over the sub-commands; each one is its own function."""
    if args and args[0] in ("reveal", "set") and cmd_pc_campaign(s, args):
        return None
    if not args:
        return pc_overview(s)
    if args[0] == "options":
        rules.need(args, 2, "pc options <card>")
        return pc_options(s, args[1])
    if args[0] not in ("contact", "clear"):
        return pc_draw_info(s, args[0])
    if args[0] == "clear":
        return pc_clear(s, args)
    return pc_contact(s, args)


def pc_overview(s):
    """pc: the PC markers on cards with friendly units, by letter."""
    open_ = sorted(
        (k for k, c in s["cards"].items() if c.get("pc") and state.pc_trigger(s, k)),
        key=lambda k: (str(s["cards"][k]["pc"]), k),
    )  # by PC letter like the 3.7.2 list
    print(
        "PC markers with friendly units: "
        + (", ".join(f"{k} (PC {s['cards'][k]['pc']})" for k in open_) if open_ else "none")
    )


def _pc_table(s, c):
    """(package table, counter-attack list in use) for the PC marker on card c [8.3, Normandy M1 MSR 1]."""
    tab = s.get("package_table", {}).get("PC " + c["pc"], {})
    # L710 [Heartbreak Ridge M1 p.17 'PC A - Row 5']: a row of the map with its own column
    tab = s.get("package_table_rows", {}).get(str(c["row"]), {}).get("PC " + c["pc"], tab)
    counter = bool(
        s.get("counterattack")
        and c["pc"] == "A"
        and s.get("package_table_counterattack")
        and state.option(s, "U28_counterattack_all_pc_a")
    )
    return (s["package_table_counterattack"]["PC A"] if counter else tab), counter


def proportional_draw(placeable, listed):
    """L743 (V63): instead of redrawing, one draw in the R# column that keeps the proportions of the placeable
    packages (their bands reduced by the common divisor); a single placeable package needs no draw. placeable:
    the 'R# <band> = package <p>' entries of pc_options, listed: the number of packages in the table."""
    if len(placeable) == listed:
        return []  # nothing to redraw
    parts = []
    for x in placeable:
        band, _, p = x.removeprefix("R# ").partition(" = package ")
        lo, _, hi = band.split("/")[0].partition("-")
        parts.append((p, int(hi or lo) - int(lo) + 1))
    if len(parts) == 1:
        return [f"Only package {parts[0][0]} can be placed: take it without a draw (V63)."]
    div = math.gcd(*(w for _, w in parts))
    total = sum(w for _, w in parts) // div
    if not 2 <= total <= 12:
        return []  # no R# column for it: keep redrawing
    rows, at = [], 1
    for p, w in parts:
        w //= div
        rows.append(f"{at}{f'-{at + w - 1}' if w > 1 else ''} = package {p}")
        at += w
    return [f"Same proportions in one draw (V63): R{total}: {'; '.join(rows)}."]


def pc_options(s, card_id):
    """pc options <card>: for every package of the PC column whether it can be placed from this card and where, per
    direction, with the reason for every card that is not valid. Check them all first, then draw only among the
    placeable ones (E94) [8.4.1-8.4.5]. Read-only (L680)."""
    c = state.card(s, card_id)
    if c.get("pc") not in ("A", "B", "C"):
        raise rules.Violation(f"{card_id} has no face-up PC marker")
    tab, _ = _pc_table(s, c)
    rt = direction_table(s, card_id)
    dirs = list(dict.fromkeys(v for b, v in rt.items() if b != "column"))
    print(f"Placement from {card_id}, package by package (nothing is booked):")
    placeable = []
    for p, band in tab.items():
        if p not in s["packages"]:
            continue
        pk = package_for_pc(s["packages"][p], c["pc"])
        head = f"- package {p} (R# {band}) {pk['name']}"
        if not package_available(s, p):
            print(f"{head}: NOT placeable, counters in use [8.3 p.62]")
            continue

        def directed(units):
            return [u for u in units if u.get("place") in ("max", "close", "max_los", "r") and not u.get("optional_r")]

        # L719: the listing follows the contact itself: edge-row rule first, then the trigger card as a place
        edge = c["row"] in s.get("edge_rows", [])
        blocked = trigger_card_blocked(s, card_id, pk)
        all_units = edge_row_units(package_units(pk), edge)
        options_ = [edge_row_units(opt, edge) for opt in (pk.get("choice") or {}).values()]
        if blocked:
            options_ = [opt for opt in options_ if not any(_point_blank(u) for u in opt)]
        if blocked and (any(_point_blank(u) for u in all_units) or (pk.get("choice") and not options_)):
            print(f"{head}: NOT placeable, {blocked}")
            continue
        choices = [directed(opt) for opt in options_]
        own = directed(all_units) or [u for opt in choices for u in opt]
        if not own or not dirs:
            print(f"{head}: placeable, no direction needed")
            placeable.append(f"R# {band} = package {p}")
            continue
        kinds = {}

        def kind(u):
            return (u.get("unit") or "/".join(u.get("unit_choice") or []) or u.get("type_name") or "unit", u["place"])

        for u in own:
            kinds.setdefault(kind(u), u)
        rows, valid, at_trigger = [], set(), 0
        for (uname, place_), u in kinds.items():
            modes = [m for b, m in (pk.get("r_place") or {}).items() if b != "column"] or ["close", "max"]
            variants = list(modes) if place_ == "r" else [place_]
            if edge:
                variants = ["pb" if v == "close" else v for v in variants]
            for variant in dict.fromkeys(variants):
                if variant == "pb":
                    # a placement by R# may land on the trigger card itself: no direction, unless enemies stand there
                    if blocked:
                        rows.append(f"    {uname}, Point Blank: none ({blocked})")
                    else:
                        at_trigger += sum(1 for x in own if kind(x) == (uname, place_))
                        rows.append(f"    {uname}, Point Blank: card {card_id}")
                    continue
                uu = dict(u, place=variant)
                group = next((x for x in [all_units, *options_] if any(y is u for y in x)), [])
                hi = 3 if _is_spotter(uu) else max(range_of(uu), group_range(group, u) if variant == "max" else 0)
                label = f"{uname}, {PLACE_WORD.get(variant, 'Max LOS')}: " if len(kinds) > 1 or place_ == "r" else ""
                for d in dirs:
                    cands, missing, reasons = _scan_direction(s, uu, card_id, d, hi, pk)
                    if missing and (variant == "close" or not cands or state.option(s, "U19_extend_to_range")):
                        valid.add(d)
                        rows.append(
                            f"    {label}{d}: new card row {missing[0]} column {missing[1]} (map extension) [8.4.5]"
                        )
                    elif cands:
                        valid.add(d)
                        rows.append(f"    {label}{d}: card {cands[-1]}")
                    else:
                        rows.append(f"    {label}{d}: none ({'; '.join(reasons) or 'no card in range'})")
        # each unit draws its own direction, a Human Wave may share one; a package with a choice needs the smaller set
        needed = 1 if pk.get("human_wave") else (max(1, min(len(x) for x in choices)) if choices else len(own))
        if at_trigger:
            needed = 0 if pk.get("human_wave") else max(0, needed - at_trigger)
        if len(valid) >= needed:
            print(f"{head}: placeable")
            placeable.append(f"R# {band} = package {p}")
        elif valid:
            print(f"{head}: NOT placeable, {needed} different directions needed, {len(valid)} valid [8.4.3 p.64]")
        else:
            print(f"{head}: NOT placeable")
        for r in rows:
            print(r)
    if placeable:
        print(
            f"Draw only among: {'; '.join(placeable)}; any other R#: draw again [8.4.3 p.64, E94]. "
            "Direction: redraw one that is listed as 'none'."
        )
        for line in proportional_draw(placeable, len(tab)):
            print(line)
    else:
        print(
            f"No package can be placed from {card_id}: the PC marker is discarded without contact, "
            f"fof.py pc clear {card_id} [8.4.3 p.64]"
        )


def pc_draw_info(s, card_id):
    """pc <card>: legality of resolving the PC marker and the draw instructions [8.2.4, 8.3]."""
    c = state.card(s, card_id)
    if not c.get("pc"):
        raise rules.Violation(f"{card_id} has no PC marker")
    if not state.pc_trigger(s, card_id):
        raise rules.Violation(
            f"{card_id}: a PC marker is only resolved with a friendly unit on the card [RULE 8.2.4 p.62]"
        )
    if s["phase"] != "3.7.2":
        print(f"Note: PC resolution belongs in 3.7.2, currently {s['phase']}")
    # E39 (the player 07.10.2026): reveal ?-markers only on cards with friendly units (8.2.4; rules forum)
    if "?" in (c.get("pc"), c.get("pc2")) or any(
        "?" in (cc.get("pc"), cc.get("pc2")) for other_id, cc in s["cards"].items() if state.units_on(s, other_id, "US")
    ):
        raise rules.Violation(
            "First reveal the PC markers showing '?' on cards with friendly units: fof.py pc reveal <card> <A|B|C> [RULE 8.2.4 p.62, E39]"
        )
    higher = [k for k, cc in s["cards"].items() if cc.get("pc") and state.pc_trigger(s, k) and cc["pc"] < c["pc"]]
    if higher:
        raise rules.Violation(f"First resolve the higher letters: {', '.join(higher)} [RULE 8.2.4 p.62]")
    n = rules.PC_DRAWS[c["pc"]][s["activity"] or "No Contact"]
    print(
        f"PC {c['pc']} on {card_id} at {s['activity']}: "
        + (
            "Auto, contact without a draw"
            if n == 0
            else f"draw {n} Action cards (all), contact if one shows 'Contact' at the top"
        )
        + " [8.2.4, Charts 1]"
    )
    tab, counter = _pc_table(s, c)
    if counter:
        print(
            "Counter-attack active: PC A uses the Counter-Attack list"
            + state.open_reading(s, "U28_counterattack_all_pc_a")
            + " [Normandy M1 MSR 1 p.19]"
        )
    print(
        "On contact: draw an Action card, column PC "
        + c["pc"]
        + ": "
        + "; ".join(
            f"R# {v} = package {p} ({s['packages'][p]['name']}, {'free' if package_available(s, p) else 'IN USE'})"
            for p, v in tab.items()
            if p in s["packages"]
        )
    )
    if state.is_campaign(s):
        rt = direction_table(s, card_id)
        print(
            f"Package that cannot be placed: draw again (8.3 p.63, Normandy p.19; E6); if none can be placed, no contact. Direction per unit on the friendly card: R# column {rt.get('column', 8)}: "
            + ", ".join(f"{b} {v}" for b, v in rt.items() if b != "column")
            + " [8.4.2 p.63]. Then fof.py pc contact <card> <package> --direction=.. (the tool names any further inputs)"
        )
        try:
            pc_options(s, card_id)
        except Exception as exc:  # the overview is a convenience: never let it break the draw instructions
            print(f"Note: placement overview not available ({type(exc).__name__}: {exc}); use pc contact as usual")
    elif state.company(s):
        print(
            "Occupied package drawn: ignore the draw and choose from the placeable packages (E6, FM1 p.48); if none can be placed, no contact. Squad type (A or A/S) at random [FM1 p.48]."
        )
    else:
        print(
            "Occupied package drawn: ignore the draw and draw again until an available package comes up (8.3); FM1 p.26 instead allows choosing from the available ones; if none can be placed, no contact."
        )


def pc_clear(s, args):
    """pc clear <card>: no contact, the PC marker is removed [8.2.4]."""
    rules.need(args, 2, "pc clear <card>")  # usage names the English word the CLI knows
    card_id = args[1]
    c = state.card(s, card_id)
    if not c.get("pc"):
        raise rules.Violation(f"{card_id} has no PC marker")
    old = c["pc"]
    state.clear_pc(c)
    state.save_state(s, f"PC {old} on {card_id}: no contact, PC marker removed", "8.2.4 p.62")
    print(f"No contact on {card_id}. Remove the PC marker [8.2.4].")
    print(briefing.check_stamp(s))


def pc_contact(s, args):
    """pc contact <card> <package> [--place=..] [--direction=..]: place the package (campaign: pc_contact_campaign) [8.3, 8.4]."""
    rules.need(args, 3, "pc contact <card> <package> [--place=..] [--direction=..]")
    card_id, package = args[1], args[2]
    o = options.parse_opts(args[3:])
    c = state.card(s, card_id)
    if not c.get("pc"):
        raise rules.Violation(f"{card_id} has no PC marker")
    pk = s.get("packages", {}).get(package)
    if not pk:
        raise rules.Violation(f"Package {package} unknown")
    if not state.pc_trigger(s, card_id):
        raise rules.Violation(
            f"{card_id}: a PC marker is only resolved with a friendly unit on the card [RULE 8.2.4 p.62, 3.7.2 p.17]"
        )
    if "place_vof" in pk:
        if c.get("pc") == "?":
            raise rules.Violation("Reveal the PC marker first: fof.py pc reveal <card> <A|B|C>")
        return pc_contact_campaign(s, card_id, package, pk, o)
    if not package_available(s, package):
        raise rules.Violation(f"Package {package} not available (counter mix); ignore the draw [8.3 p.63, FM1 p.26]")
    prot = []
    pc_old = c["pc"]
    units = package_units(pk)
    if units:
        place = o.get("--place", card_id if pk["place"].startswith("trigger") else None)
        valid = valid_places(s, pk, card_id)
        if not place:
            raise rules.Violation(
                f"Package {package} ('{pk['place']}'): valid cards {', '.join(valid) if valid else 'NONE (redraw the package; if none can be placed, remove the PC marker without contact)'}; draw a random card, column {len(valid)}, and --place=<card> [8.4.3]"
            )
        state.card(s, place)
        if place not in valid:
            raise rules.Violation(
                f"{place} is not a valid place (row, LOS, range, enemies, friendly units in between, enemy PDF/VOF). Valid: {', '.join(valid) or 'none'} [8.4.3 p.63]"
            )
        types_ = series_counter_types(s, units, o, prot)  # split for readability
        new_units = [
            place_series_unit(s, u, type_name, place, card_id, package, pk, pc_old, prot)
            for u, type_name in zip(units, types_)
        ]
        contact_tail(s, new_units, prot, pdf_needs_vof=False)
    else:
        c.setdefault("external", []).append(
            {"type": "Incoming", "value": pk.get("value", -3), "source": pk["name"], "side": "Enemy"}
        )
        prot.append(
            f"{pk['name']}: Incoming marker (VOF {pk.get('value', -3)}) active on {card_id}, takes effect in this Combat Effects Segment; blocks LOS out of {card_id} [8.10, 5.4]"
        )
        fire.cease_fire_on_los_loss(s, prot)  # also fire THROUGH the card (5.4)
    pk["in_play"] = True
    state.clear_pc(c)  # a second marker on the card stays
    prot.append(f"Remove PC marker from {card_id} [8.2.4]")
    activity_note = fire.update_activity(s)
    if activity_note:
        prot.append(activity_note)
    state.save_state(
        s, f"Contact on {card_id}: package {package} {pk['name']}; " + "; ".join(prot), "8.3 p.62, 8.4.3 p.63"
    )
    print("CONTACT [RULE 8.3 p.62, 8.4.3 p.63]")
    briefing.print_board(prot, s)


def series_counter_types(s, units, o, prot):
    """series rules packages: the counter type of each unit (a free one; several free: random by --type, FM1 p.48)."""
    needed, types_ = {}, []
    for u in units:
        free = type_free(s, u, needed)
        if u.get("unit_choice") and len(free) > 1:
            w = o.get("--type")
            if w not in free:
                raise rules.Violation(
                    f"Choose the squad type at random (R#/{len(free)}): {', '.join(free)}; then --type=<counter name> [FM1 p.48]"
                )
            prot.append(f"Squad type at random: {w} [FM1 p.48]")
            free = [w]
        elif u.get("unit_choice") and len(free) == 1 and len(u["unit_choice"]) > 1:
            prot.append(f"Squad type: only {free[0]} is free, this one is taken [RULE 8.3 p.62]")
        needed[free[0]] = needed.get(free[0], 0) + 1
        types_.append(free[0])
    return types_


def place_series_unit(s, u, type_name, place, card_id, package, pk, pc_old, prot):
    """series rules packages: one enemy unit on its card, with cover marker and fire at the trigger card [8.3, 8.4.3]."""
    values_ = dict(u)
    values_.update(u.get("variants", {}).get(type_name, {}))
    fname = commands.new_name(s, type_name, reuse_removed=True)
    cid = None
    if values_.get("cover"):
        cid = commands.new_cover_marker(s, place, values_["cover"], values_.get("cover_value", 1))
        cv = next(x for x in state.card(s, place)["cover"] if x["id"] == cid)
        if values_.get("cover_capacity"):
            cv["capacity"] = values_["cover_capacity"]
        if values_["cover"] in rules.STRUCTURES and place != card_id:
            cv["direction"] = list(geometry.direction(s, place, card_id))
        prot.append(f"{values_['cover']} marker {cid} (+{values_.get('cover_value', 1)}) on {place}")
    e = {
        "type": values_.get("type", "Weapons Team"),
        "type_name": type_name,
        "side": "Enemy",
        "experience": values_.get("experience", "Line"),
        "card": place,
        "area": cid or "open",
        "status": [],
        "steps": values_.get("steps", 1),
        "vof_rating": values_["vof_rating"],
        "range": values_.get("range", "L"),
        "spotted": bool(pk.get("spotted", values_.get("spotted"))),
        "package": package,
        "pc_origin": pc_old,
        "fire_team_side": values_.get("fire_team_side", values_.get("steps", 1) == 1),
        "ft_vof": values_.get("ft_vof", "S"),
        "last_step": values_.get("last_step"),
        "target": None,
        "no_point_blank": values_.get("cover") in rules.STRUCTURES,
    }
    if values_.get("breakdown_note"):
        e["breakdown_note"] = values_["breakdown_note"]
    s["units"][fname] = e
    if values_.get("cover") in rules.STRUCTURES:
        e["bunker_direction"] = card_id
        prot.append(
            f"Point the bunker arrow at {card_id}; fires only in this direction, never Point Blank; redraw Shift Fire results [5.3.2]"
        )
    prot.append(
        f"Enemy {fname} ({type_name}, VOF {values_['vof_rating']}, {values_.get('steps', 1)} steps) on {place}"
        + (f" under {cid}" if cid else " without cover")
        + (", Spotted" if e["spotted"] else ", place an Unspotted marker")
    )
    tc = tunnel_target(s, e, place, card_id)
    e["target"] = tc
    prot.append(
        f"{fname} opens fire on {tc}"
        + ("" if place == tc else f", PDF from {place} to {tc}" + fire.pdf_note(s, place, tc, fname))
        + (TUNNEL_NOTE if tc != card_id else "")
        + " [8.4.3]"
    )
    return fname


TUNNEL_NOTE = " (Tunnels: it fires at the units on its own card, not at the triggering card, CSR 5)"


def tunnel_target(s, e, place, card_id):
    """[Vietnam CSR 5 p.14] Tunnels: enemy units may appear on a card held by US units other than the ones that
    triggered them, and then open fire on that card. Units that cannot fire at Point Blank (in a Bunker, mortars) keep
    the triggering card."""
    if (
        s.get("tunnels")
        and place != card_id
        and state.units_on(s, place, "US")
        and not e.get("no_point_blank")
        and not state.is_mortar(e)
    ):
        return place
    return card_id


def contact_tail(s, new_units, prot, pdf_needs_vof=True):
    """After the units of a package are placed:
    PC markers their PDFs fire over are removed [RULE 8.4.4], friendly units on a placement card with a Spotted enemy shift
    to Point Blank [RULE 6.1.2] and return fire opens [RULE 6.1.1]; Unspotted enemies draw no fire [RULE 8.5].
    pdf_needs_vof=False keeps the series rules reading: every placed PDF counts, also one without a VOF (G! unit, Deep Bunker)."""
    for fname in new_units:
        e = s["units"][fname]
        if fire.is_firing(e) if pdf_needs_vof else e.get("target") is not None:
            fire.clear_fired_over(s, e, prot)
    for fname in new_units:
        e = s["units"][fname]
        if not e["spotted"]:
            continue
        for m, f in s["units"].items():
            if (
                f["side"] == "US"
                and f["card"] == e["card"]
                and fire.is_firing(f)
                and f["target"] != e["card"]
                and not geometry.no_point_blank(s, f)
            ):
                # the old PDF ceases (the campaign copy kept the Concentrated Fire flag and the other
                # fire fields of the old target), then the unit fires Point Blank
                fire.cease_fire(f)
                f["target"] = e["card"]
                prot.append(f"{m} shifts fire to its own card (Point Blank), the old PDF lapses [6.1.2]")
    if any(s["units"][f]["spotted"] for f in new_units):
        fire.open_fire(s, prot)
    elif new_units:
        prot.append("Enemy Unspotted: no return fire, spot it first [8.5, 6.1.1]")


def cmd_external(s, args):
    rules.need(
        args, 2, "external <card> <Incoming|Mines|AirStrike|Smoke|Pending> <value> [<source>] | external <card> remove"
    )
    card_id = args[0]
    c = state.card(s, card_id)
    prot = []
    if args[1] in ("remove", "away"):  # the words the usage and the CLI name
        c["external"] = []
        prot.append(f"external VOF on {card_id} removed")
    else:
        rules.need(args, 3, "external <card> <type> <value> [<source>]")
        type_, value = args[1], rules.int_value(args[2], "VOF value")
        if type_ not in ("Incoming", "Mines", "AirStrike", "Smoke", "Pending"):
            raise rules.Violation("Type: Incoming | Mines | AirStrike | Smoke | Pending")
        c.setdefault("external", []).append(
            {"type": type_, "value": value, "source": args[3] if len(args) > 3 else type_}
        )
        prot.append(f"{type_} {value} on {card_id}")
        if type_ in ("Incoming", "AirStrike", "Smoke"):
            fire.cease_fire_on_los_loss(s, prot)  # also fire THROUGH the card (5.4)
    activity_note = fire.update_activity(s)
    if activity_note:
        prot.append(activity_note)
    state.save_state(s, "; ".join(prot), "5.4 p.38")
    briefing.print_board(prot, s)


def cmd_enemy(s, args):
    rules.need(args, 1, "enemy <unit> spotted|unspotted|pinned|unpinned|remove|card=<card>|cover=<id>|steps=<n>")
    name = args[0]
    f = state.unit(s, name)
    if f["side"] != "Enemy":
        raise rules.Violation(f"{name} is not an enemy unit")
    prot = []
    for a in args[1:]:
        a = (
            "remove"
            if a in ("remove", "away", *migrate.german("remove"))
            else ("card=" + a.partition("=")[2] if a.partition("=")[0] in migrate.german("card") else a)
        )
        if a == "spotted":
            for m in state.units_on(s, f["card"], "Enemy"):
                s["units"][m]["spotted"] = True
            prot.append(f"Enemies on {f['card']} Spotted (per card) [8.5]")
            fire.open_fire(s, prot)
        elif a == "unspotted":
            if f.get("type_name") != "Sniper" and not f.get("out_of_ammo"):
                prot.append("WARNING: only snipers and Out-of-Ammo Fire Teams become Unspotted again [8.8, 8.11.1]")
            for m in state.units_on(s, f["card"], "Enemy"):
                s["units"][m]["spotted"] = False
            prot.append(f"Enemies on {f['card']} Unspotted")
        elif a == "pinned":
            commands.mark(f, rules.PINNED)
            prot.append(f"{name} Pinned (its VOF becomes 'All Pinned' +2)")
        elif a == "unpinned":
            f["status"] = [x for x in f["status"] if x != rules.PINNED]
            prot.append(f"{name} Pinned removed")
        elif a == "remove":
            enemy.remove_enemy(s, name, prot, reason="correction/removal")
            break
        elif a.startswith("card="):
            state.card(s, a[5:])
            # the one enemy move path (ammo surplus, Deep Bunker left, fire after move, mine check); the
            # correction command leaves the unit in the open, cover= sets the marker explicitly
            enemy.move_enemy(s, name, a[5:], prot, cover=False)
        elif a.startswith("cover="):
            grenades.grenade_expires(s, f, name, prot)
            commands.set_area(s, f, a[6:])
            prot.append(f"{name} under {a[6:]}")
        elif a.startswith("steps="):
            f["steps"] = rules.int_value(a[6:], "steps")
            prot.append(f"{name} {f['steps']} steps")
        else:
            raise rules.Violation(f"Unknown entry {a}")
    activity_note = fire.update_activity(s)
    if activity_note:
        prot.append(activity_note)
    state.save_state(s, "; ".join(prot), None)
    briefing.print_board(prot, s)


def mines_on(s, card_id):
    return [x for x in state.card(s, card_id).get("external", []) if x["type"] == "Mines"]


def engineers_clear(s, e):
    """[Normandy CSR 10 p.16]: Good Order Engineers with 2 or 3 steps clear paths (1 card after a successful infiltration)."""
    return bool(e.get("engineer")) and state.good_order(e) and state.steps(e) >= 2


def request_mine_check(s, names, card_id, prot, reason, cards=3, path_=False):
    if not mines_on(s, card_id):
        return
    names = [n for n in names if n in s["units"] and s["units"][n]["type"] not in ("Casualty",)]
    if not names:
        return
    s.setdefault("mine_checks", [])
    info = s.setdefault("mine_check_info", {})
    for n in names:
        if n not in s["mine_checks"]:
            s["mine_checks"].append(n)
        info[n] = {"cards": cards, "path": path_}
    if path_:
        prot.append(
            f"mine check on {card_id} ({reason}) for {', '.join(names)}: {cards} action card(s), hit on a Burst icon; without a hit the path is marked and the Mines marker comes off; then fof.py mine <unit> yes|no [CSR 10 p.16, 7.9.1 p.54]"
        )
    else:
        prot.append(
            f"mine check on {card_id} ({reason}) for {', '.join(names)}: {cards} action card(s) per unit, hit on a Burst icon (also multi-burst and Short); then fof.py mine <unit> yes|no [7.9.1 p.54]"
        )


def cmd_mine(s, args):
    rules.need(args, 2, "mine <unit> yes|no")
    n, result = args[0], args[1]
    if n not in s.get("mine_checks", []):
        raise rules.Violation(f"No mine check pending for {n}")
    e = state.unit(s, n)
    s["mine_checks"].remove(n)
    info = s.get("mine_check_info", {}).pop(n, {})
    prot = []
    if result == "yes":
        e["mine_hit"] = True
        for x in mines_on(s, e["card"]):
            x["active"] = True
        prot.append(
            f"{n} hit by a mine: flip the Mines marker to its explosion side, {n} under it; Mines! VOF -4 in 3.7.4; may not move within the card or to an adjacent card this turn [7.9.1 p.54]"
            + ("; path marking failed, the mines stay [CSR 10 p.16]" if info.get("path") else "")
        )
    elif result == "no":
        if info.get("path"):
            k = state.card(s, e["card"])
            k["external"] = [x for x in k.get("external", []) if x["type"] != "Mines"]
            prot.append(f"{n}: no mine hit, path marked: remove the Mines marker from {e['card']} [CSR 10 p.16]")
        else:
            prot.append(f"{n}: no mine hit")
    else:
        raise rules.Violation("yes | no")
    if s["phase"] == "3.6" and s.get("at36"):
        from . import vehicles  # the vehicle action continues after the mine check

        vehicles.resume(s, prot)  # purge, advance and name the next step
    activity_note = fire.update_activity(s)
    if activity_note:
        prot.append(activity_note)
    state.save_state(s, "; ".join(prot), "7.9.1 p.54")
    briefing.print_board(prot, s)


def mine_lock(s):
    reveal_lock(s)
    if s.get("heat_open"):
        raise rules.Violation(
            "First the Heat Casualties draws: "
            + ", ".join(s["heat_open"])
            + " (fof.py heat <unit> <R#/4 value>, only 1 is a loss) [Naktong M1 p.17]"
        )
    if s.get("mine_checks"):
        raise rules.Violation(
            "First resolve the pending mine checks: "
            + ", ".join(s["mine_checks"])
            + " (fof.py mine <unit> yes|no) [7.9.1 p.54, 8.7.1 p.67]"
        )


def reveal_lock(s):
    """[RULE 5.2 p.34]: the next step waits until the face-down cards in LOS are flipped (terrain entered)."""
    open_ = geometry.reveal_candidates(s)
    if open_:
        dep = geometry.reveal_dependencies(s, open_)
        now = sorted(k for k in open_ if k not in dep) or sorted(open_)
        raise rules.Violation(
            "First reveal the face-down cards in LOS: "
            + ", ".join(now)
            + (f" (then check again: {', '.join(sorted(dep))})" if dep and now != sorted(open_) else "")
            + " (fof.py terrain <card> <type>) [RULE 5.2 p.34, 5.2.2 p.35]"
        )


def cmd_pc_campaign(s, args):
    if args[0] == "reveal":
        rules.need(args, 3, "pc reveal <card> <A|B|C>")
        card_id, b = args[1], args[2]
        c = state.card(s, card_id)
        if b not in ("A", "B", "C"):
            raise rules.Violation("Letter A|B|C")
        prot = []
        if c.get("pc") == "?":
            c["pc"] = b
        elif c.get("pc2") == "?":
            c["pc2"] = b
        else:
            raise rules.Violation(f"{card_id} has no face-down PC marker")
        prot.append(f"PC marker on {card_id} revealed: {b}")
        if c.get("pc2") and c["pc"] != "?" and c["pc2"] != "?":
            high, deep = min(c["pc"], c["pc2"]), max(c["pc"], c["pc2"])
            c["pc"] = high
            c.pop("pc2")
            prot.append(f"two PC markers on {card_id}: the lower one ({deep}) is removed, {high} stays [8.2.3 p.62]")
        state.save_state(s, "; ".join(prot), "8.2.3 p.62")
        briefing.print_board(prot, s)
        return True
    if args[0] == "set":
        rules.need(args, 3, "pc set <card> <A|B|C|?>")
        card_id, b = args[1], args[2]
        c = state.card(s, card_id)
        if b not in ("A", "B", "C", "?"):
            raise rules.Violation("A|B|C|?")
        prot = [f"PC marker {b} on {card_id} (correction/event)"]
        if c.get("pc") and c["pc"] != "?" and b != "?":
            # two face-up markers on one card at once: 8.2.3 applies now, the lower one goes
            high, deep = min(c["pc"], b), max(c["pc"], b)
            c["pc"] = high
            prot.append(f"two PC markers on {card_id}: the lower one ({deep}) is removed, {high} stays [8.2.3 p.62]")
        elif c.get("pc"):
            c["pc2"] = b
        else:
            c["pc"] = b
        state.save_state(s, "; ".join(prot), "8.2.3 p.62")
        briefing.print_board(prot, s)
        return True
    return False


# (row step, column step) seen from the player [RULE 8.4.2 p.63: Front = one row up the map]; the
# side and rear directions belong to maps the enemy surrounds (Vietnam 'Unit Placement' tables, R# column 8)
DIRECTION = {
    "Front": (1, 0),
    "Left Front": (1, -1),
    "Right Front": (1, 1),
    "Left": (1, -1),
    "Right": (1, 1),
    "Right Side": (0, 1),
    "Right Rear": (-1, 1),
    "Rear": (-1, 0),
    "Left Rear": (-1, -1),
    "Left Side": (0, -1),
}


def check_placement(s, u, k, card_id, pk):
    """Placement restrictions 8.4.3 for a package unit on card k (trigger card_id)."""
    if pk.get("place_vof", True) and state.aircraft_on(s, card_id) and not state.units_on(s, card_id, "US"):
        # L839 [RULE 8.4.3 p.64, mission note]: a package that opens fire has no effect on an aircraft out of reach
        return f"{k}: no effect, the marker on {card_id} was triggered by an aircraft alone (8.4.3 no effect contacts)"
    if state.units_on(s, k, "Enemy") and not u.get("_same_card_ok"):
        return f"{k}: enemies already there (8.4.3 'Other Enemy Units')"
    if u.get("vehicle"):
        from . import vehicles  # local: vehicles imports contact

        if vehicles.traffic(s, k) is False:
            return f"{k}: vehicles may not enter this terrain (NO), no vehicle placed there [5.2.4]"
    without_pb = (u.get("cover") in rules.STRUCTURES) or state.is_mortar(u)
    no_pdf = u.get("place") == "max_los" or not pk.get("place_vof", True) or not u.get("vof_rating")
    if k != card_id and state.units_on(s, k, "US") and not without_pb and not no_pdf and not s.get("tunnels"):
        return (
            f"{k}: friendly units there (8.4.3)"  # only units that place a PDF (8.4.3 example 2: Spotter with US units)
        )
    if k != card_id and not no_pdf and not state.is_mortar(u):
        between = geometry.line_between(s, k, card_id) or []
        overhead = (u.get("vof_rating") == "H" or u.get("tripod")) and all(
            fire.overhead_possible(s, k, b, card_id) for b in between if state.units_on(s, b)
        )
        grazing = u.get("tripod") and all(
            state.card(s, b).get("elevation", 1) == state.card(s, k).get("elevation", 1) for b in between + [card_id]
        )
        if any(state.units_on(s, b, "US") for b in between) and not (overhead or grazing):
            return f"{k}: friendly units between {k} and {card_id} (8.4.3, no Grazing/Overhead Fire)"
        through_own = s.get("enemy_grazing_through_own") and grazing  # L708 [Heartbreak Ridge CSR 4 p.13]
        if any(state.units_on(s, b, "Enemy") for b in between) and not overhead and not through_own:
            return f"{k}: own enemy units between {k} and {card_id} (8.4.3 example 1: only with Overhead Fire)"
    if enemy_pdf_or_vof(s, k):
        return f"{k}: {enemy_pdf_or_vof(s, k)} (8.4.3)"
    there = [s["units"][m] for m in state.units_on(s, card_id, "US")]
    if u.get("vof_rating") == "G" and not no_pdf and there and all(x.get("vehicle") for x in there):
        # L865 [RULE 8.4.3 p.64]: a G! unit opens with a Grenade Attack, which needs a target that is no vehicle
        return f"{k}: a G! unit cannot open fire on a vehicle alone, redraw (8.4.3)"
    if state.is_mortar(u) and pk.get("place_vof", True) and fire.mortar_terrain_ban(s, k):
        # L826 [RULE 8.4.3 p.63, E87]: a unit that places a PDF needs a card it can open fire from
        return f"{k}: {fire.mortar_terrain_ban(s, k)}, the package could not open fire (8.4.3)"
    return None


def range_of(u):
    if u.get("place") == "max_los":
        return 3  # [RULE 8.4.3 p.63] Spotter/Patrol: Max LOS up to Very Long
    r = u.get("range") or "V"
    return rules.RANGE_CARDS.get(r.split("-")[-1], 3)


def group_range(units, u):
    """L748 (K100) Max LOS/Range of a unit and the armed units placed on its card with it ('+' in the package list):
    the longest weapon range of the group counts, the rest waits until the target is in its own range."""
    hi = range_of(u)
    i = next((j for j, x in enumerate(units) if x is u), None)
    if i is None or u.get("place") != "max":
        return hi
    for x in units[i + 1 :]:
        if x.get("place") != "with_previous":
            break
        if x.get("vof_rating"):
            hi = max(hi, range_of(x))
    return hi


def building_table_ref(s, place):
    """R# column and source of the campaign's building table (Normandy CSR 8 p.15 column 8, Naktong CSR 6 p.14
    column 5), taken from the table itself instead of a fixed Normandy text."""
    tab = s.get("building_table", {}).get(state.card(s, place).get("building_table"), {})
    col = max((int(str(b).split("-")[-1]) for b in tab if str(b).split("-")[-1].isdigit()), default=8)
    ref = (s.get("building_table", {}).get("_source") or "CSR 8 S.15").split(",")[0].replace(" S.", " p.")
    return col, ref


def building_cover(s, place, r8, value_opt):
    """[CSR 8 p.15 Normandy, CSR 6 p.14 Naktong] Package in cover on Village/Farm/Cemetery/Church: R# on the building table; if the
    building value is equal to or better than the package cover, the unit goes inside; a worse result stays behind as a marker (E21)."""
    tab = s.get("building_table", {}).get(state.card(s, place).get("building_table"), {})
    col, ref = building_table_ref(s, place)
    r8 = rules.int_value(r8, f"--building (R# column {col})")
    type_ = next((t for b, t in tab.items() if events.r_matches(b, r8)), None)
    if type_ is None:
        raise rules.Violation(f"R# {r8} not in the building table (column {col}) [{ref}]")
    upper_ = type_.endswith("*")
    type_ = type_.rstrip("*")
    w = s.get("cover_values", {}).get(type_)
    if w is None:
        if value_opt is None:
            raise rules.Violation(
                f"{type_}: cover value not recorded (UNVERIFIED); read it from the marker and give --building-value=<n> [{ref}]"
            )
        w = rules.int_value(value_opt, "--building-value")
    return type_, w, upper_


MORTAR_NO_FIRE_COVER = ("Light Building", "Strong Building", "Building", "Upper Story", "Church Tower")  # 7.3.1


def _building_table_cover(s, u, place, pk, o, building_list, cover_type, cover_value, prot):
    """Package in cover on a card with a building table: the building replaces the package cover if it is at least
    as good and the unit can fire from it; otherwise its marker stays on the card [CSR 8 p.15]. Returns the cover."""
    t = u["type_name"]
    if not building_list:
        col, ref = building_table_ref(s, place)
        raise rules.Violation(
            f"{t} in cover on {state.card(s, place)['terrain']}: R# column {col} on the building table, --building=<R#>[,..] [{ref}]"
        )
    ref = building_table_ref(s, place)[1]
    building_type, building_value, upper_ = building_cover(s, place, building_list.pop(0), o.get("--building-value"))
    # L825 [RULE 7.4 p.54]: a recoilless rifle fires from building cover as little as a mortar does
    no_fire = (
        (u.get("mortar") or fire.is_rcl(u)) and pk.get("place_vof", True) and building_type in MORTAR_NO_FIRE_COVER
    )
    if building_value >= cover_value and no_fire:
        # E87/ [8.4.3 p.63, 7.3.1 p.52, rules forum]: the package must be able to Open Fire on the trigger;
        # a mortar may not fire from building cover, so it keeps the cover of the package list
        prot.append(
            f"Building table gives {building_type} (+{building_value}), but a {'mortar' if u.get('mortar') else 'recoilless rifle'} may not fire from it ({'7.3.1' if u.get('mortar') else '7.4'}): stays in {u['cover']} (8.4.3, E87)"
        )
        gid = commands.new_cover_marker(s, place, building_type, building_value)
        prot.append(f"{building_type} marker {gid} (+{building_value}) stays empty on {place} [{ref}]")
    elif building_value >= cover_value:
        cover_type, cover_value = building_type, building_value
        prot.append(
            f"Building cover {building_type} (+{building_value}) instead of {u['cover']} [{ref}]"
            + (
                " (Upper Story/Church Tower for Sniper/Spotter)"
                if upper_ and u["type"] in ("Sniper", "Spotter")
                else ""
            )
        )
    else:
        gid = commands.new_cover_marker(s, place, building_type, building_value)
        prot.append(
            f"Building {building_type} (+{building_value}) worse than {u['cover']}: marker {gid} stays on {place} (E21)"
        )
    return cover_type, cover_value


def package_cover(s, u, idx, place, card_id, pk, o, building_list, cid_before, prot):
    """Cover marker of one package unit: with the previous/random squad, the package cover (building table, an existing
    free marker of the same kind), or none [8.4.3, CSR 8, E58]."""
    t = u["type_name"]
    cid = None
    if u["place"] == "with_previous" and cid_before.get(idx - 1) and not u.get("own_cover"):
        cid = cid_before[idx - 1]
    elif u["place"] == "with_random" and cid_before.get(u.get("_ref")) and not u.get("own_cover"):
        cid = cid_before[u["_ref"]]
    elif u.get("cover") and not u.get("no_cover") and not u.get("infiltration"):
        cover_type = u["cover"]
        cover_value = u.get("cover_value")
        if cover_value is None:  # take the value from the setup table instead of a silent +1 (audit C3)
            cover_value = s.get("cover_values", {}).get(cover_type)
        if cover_value is None:
            raise rules.Violation(
                f"Package unit {u.get('unit') or u.get('unit_choice')}: no value for cover marker {cover_type} (cover_value in the package or cover_values table)"
            )
        if state.card(s, place).get("building_table") and cover_type not in rules.STRUCTURES:
            cover_type, cover_value = _building_table_cover(
                s, u, place, pk, o, building_list, cover_type, cover_value, prot
            )
        # (E58): the same building/cover marker already lies free on the card: move in instead of a duplicate marker (5.3.3 Cover Potential)
        free = [
            x
            for x in state.free_cover(s, place, side="Enemy")
            if x["type"] == cover_type and x["value"] == cover_value and cover_type not in rules.STRUCTURES
        ]
        if free:
            cid = free[0]["id"]
            prot.append(
                f"{t} into the existing {cover_type} {cid} (+{cover_value}) on {place} (no second marker) [E58]"
            )
        else:
            cid = commands.new_cover_marker(s, place, cover_type, cover_value)
        cv = next(x for x in state.card(s, place)["cover"] if x["id"] == cid)
        if u.get("cover_capacity"):
            cv["capacity"] = u["cover_capacity"]
        if cover_type in rules.STRUCTURES and place != card_id:
            cv["direction"] = list(geometry.direction(s, place, card_id))
        if not free:
            prot.append(f"{cover_type} marker {cid} (+{cover_value}) on {place}")
    return cid


def package_unit(s, u, c, place, card_id, package, pk, cid, var, o, prot):
    """The unit record of one package unit: values of the package, attempt experience and ammo, spotter, infiltration
    attempt, Exposed [8.3, 8.4.3]."""
    t = u["type_name"]
    spotted = bool(u.get("spotted", pk.get("spotted")))
    e = {
        "type": u.get("type", "Weapons Team"),
        "type_name": t,
        "side": "Enemy",
        # the attempt plan may set the enemy experience (Naktong M1 p.15: Veteran, Veteran, Line, Green)
        "experience": s.get("enemy_experience_attempt") or u.get("experience", "Line"),
        "card": place,
        "area": cid or "open",
        "status": [],
        "steps": u.get("steps", 1),
        "vof_rating": u.get("vof_rating"),
        "range": u.get("range") or "L",
        "spotted": spotted,
        "package": package,
        "pc_origin": c.get("pc"),
        "fire_team_side": u.get("fire_team_side", u.get("steps", 1) == 1),
        "ft_vof": u.get("ft_vof") or "S",
        "last_step": u.get("last_step"),
        "target": None,
        "no_point_blank": u.get("cover") in rules.STRUCTURES,
    }
    if pk.get("human_wave"):
        e["human_wave"] = True  # [RULE 8.14 p.68]
    for f in (
        "ammo",
        "last_step_values",
        "ft_range",
        "mortar",
        "grenade_ranged",
        "tripod",
        "leader",
        "immobile",
        "breakdown_note",
        "spotter",
        "fj_breakdown",
        "breakdown",
        "rifle_grenades",
        "target_key",  # its own Target marker (event Spotter, L712)
        "at_weapon",  # AT weapon (Vehicle and AT Weapons Chart) and Panzerfaust shots (Normandy M6 p.40)
        "panzerfaust",
        "vehicle",  # enemy tank (Naktong M1 package 10)
        "ambush",
        "asset_weapon",  # B40/RPG shots (Vietnam packages)
        "lat_vof",
    ):
        if u.get(f) is not None:
            e[f] = copy.deepcopy(u[f])
    from . import campaign  # local: campaign imports setup, which needs contact at import time

    _pm = (s.get("package_ammo") or {}).get(campaign.package_ammo_key(e))
    if _pm is not None and e.get("ammo"):  # package ammo per attempt (Naktong M1 p.18)
        e["ammo"]["points"] = e["ammo"]["start"] = _pm
    if e.get("spotter") or u.get("type") == "Spotter":
        e["spotter"] = True
        e["missions"] = (var or {}).get("missions", 2) - 1  # [E19] the automatic first mission counts
        e["card_sequence"] = (var or {}).get("card_sequence", 3)
        e["fm_value"] = (var or {}).get("value", -3)
        tk = u.get("target_key") or t
        old_target = s.setdefault("enemy_target", {}).get(tk)
        s["enemy_target"][tk] = card_id
        # [RULE 8.10 p.68 'and Target marker if applicable as per 7.16.5']: announce the marker on the board too;
        # one marker per firing unit: a second package of the same type moves it (L673)
        if old_target and old_target != card_id:
            prot.append(f"Move the enemy Target marker ({tk}) from {old_target} to {card_id} [8.10 p.68, 7.16.5]")
        else:
            prot.append(f"Place the enemy Target marker ({tk}) on {card_id} [8.10 p.68, 7.16.5]")
    if u.get("infiltration"):
        # base 2 cards adjusted for Experience (4.2: Veteran +1, Green -1); source per campaign
        # (Normandy CSR 6 p.14, Naktong CSR 3 p.13: 'drawing two cards (adjusted for Experience)')
        ref = pk.get("infiltration_rule") or "CSR 6 p.14"
        n_inf = 2 + {"Green": -1, "Veteran": 1}.get(e.get("experience"), 0)
        if o.get("--success") not in ("yes", "no"):
            raise rules.Violation(
                f"Infiltrate Attempt of the package: {n_inf} Action cards (2, experience {e['experience']}), success on the "
                f"Infiltrate symbol; --success=yes|no [{ref}, 4.2 p.21]"
            )
        if o["--success"] == "yes":
            free = state.free_cover(s, place, side="Enemy", steps=state.steps(e))
            if free:
                e["area"] = max(free, key=lambda x: x["value"])["id"]
            prot.append(
                "Infiltrate Attempt successful: not Exposed"
                + (f", under {e['area']}" if e["area"] != "open" else ", no free cover marker on the card")
                + f" [{ref}]"
            )
        else:
            commands.mark(e, rules.EXPOSED)
            prot.append(f"Infiltrate Attempt failed: without cover and Exposed [{ref}]")
    if u.get("exposed"):
        commands.mark(e, rules.EXPOSED)
        prot.append(f"{t}: Exposed, without cover [8.3, mission package table 'out of cover, marked Exposed']")
    elif pk.get("human_wave") and u.get("type") == "HQ":
        # [E166] the Leader joins a squad that is out of cover and Exposed, so it is Exposed as well
        commands.mark(e, rules.EXPOSED)
        prot.append(f"{t}: Exposed with its Human Wave squad [8.14, mission package table, E166]")
    return e


def package_structure(s, e, fname, cid, place, card_id, prot):
    """Deep Bunker (no VOF until it leaves) and Bunker/Pillbox fire arc of a placed unit [5.3.2]."""
    if cid and next(x for x in state.card(s, place)["cover"] if x["id"] == cid)["type"] == "Deep Bunker":
        e["deep_bunker"] = cid
        prot.append(
            f"{fname} in Deep Bunker {cid}: no VOF, no spotting, no Pyro, no grenades; leaves it on Fall Back or Grenade Attack in 3.4.2 (then --area=open) [{rules.DEEP_BUNKER_REF}]"
        )
    if cid and next(x for x in state.card(s, place)["cover"] if x["id"] == cid)["type"] in rules.STRUCTURES:
        # L713 [RULE 12.1 p.81 'A "Cleared" card area is one that was occupied by enemy units at some point']
        next(x for x in state.card(s, place)["cover"] if x["id"] == cid)["enemy_held"] = True
        e["bunker_direction"] = card_id
        prot.append(
            f"Arrow toward {card_id}; fires only in this direction, never Point Blank; redraw Shift results [5.3.2]"
        )


def package_open_fire(s, e, fname, place, card_id, pk, o, c, trigger, prot):
    """Place PDF/VOF of a placed unit [8.3, 8.4.3]: Place VOF No, Deep Bunker, forbidden position, the G! opening Grenade
    Attack, or fire at the trigger card. False if the weapon jammed (the unit left play)."""
    # Place PDF/VOF
    if not e.get("vof_rating") and e.get("vehicle"):
        pass  # a vehicle without a VOF (truck) never fires; its passengers do [10.8.1]
    elif not pk.get("place_vof", True):
        e["no_fire_until_clean_up"] = True
        prot.append(f"{fname}: Place PDF/VOF No, opens fire only in Clean Up [8.3 p.63]")
    elif e.get("deep_bunker"):  # no VOF and no target until it leaves the Deep Bunker
        prot.append(
            f"{fname} does not open fire from the Deep Bunker; it opens fire when it leaves [{rules.DEEP_BUNKER_REF}]"
        )
    elif fire.fire_position_forbidden(s, e):  # e.g. mortar placed in building cover (7.3.1)
        prot.append(f"{fname} does not open fire: {fire.fire_position_forbidden(s, e)}")
    elif e.get("vof_rating") == "G":
        g = o.get("--grenade")
        if g not in ("yes", "no"):
            n_cards = max(1, 2 + {"Green": -1, "Veteran": 1}.get(e.get("experience"), 0))  # 4.2 base 2 +/- experience
            raise rules.Violation(
                f"{fname} (G!) opens with a Grenade Attack on {card_id}: draw {n_cards} cards (base 2, experience {e.get('experience')}), Grenade symbol (watch for Jam); --grenade=yes|no [--unit=<target>] [--critical=yes] [--jam=yes] [8.4.3 p.63, 7.3.2]"
            )
        e["target"], e["pdf_only"] = card_id, True
        combat.ammo_use(s, fname, e, 1, "Grenade Attack at range", prot)
        if o.get("--jam") == "yes" and grenades.jam_prone(e):  # Jam as in the Activity Check path
            grenades.jam(s, fname, prot)
            return False  # jammed: the weapon is out of play, its steps became Fire Teams
        if g == "yes":
            target_unit_name = o.get("--unit") or (trigger[0] if len(trigger) == 1 else None)
            if not target_unit_name:
                raise rules.Violation(
                    "--unit=<target of the Grenade Attack> (stack under cover or random unit without cover)"
                )
            target_unit = enemy.grenade_target_check(s, card_id, target_unit_name, e)
            prot.append(f"{fname}: PDF to {card_id} [7.3.2 p.53]")
            # the whole stack under the cover marker, Critical Hit and 7.10.5 notes, as enemyaction
            enemy._apply_grenade_hit(
                s, types.SimpleNamespace(o=o, n=fname, e=e, prot=prot), target_unit_name, target_unit
            )
        else:
            c["grenade_miss"] = True
            prot.append(f"{fname}: PDF to {card_id}, Grenade Miss (-1) on {card_id} [7.10.4]")
    elif e.get("vof_rating") and place != card_id and not geometry.in_range(s, e, card_id):
        # L748 (K100): placed by the longer range of a unit on its card; it opens fire once a target is in its range
        prot.append(
            f"{fname} does not open fire yet: {card_id} is beyond its range ({e.get('range')}); it opens fire when "
            f"a target comes into its range [6.1.1 p.39]"
        )
    elif e.get("vof_rating"):
        tc = tunnel_target(s, e, place, card_id)
        e["target"] = tc
        prot.append(
            f"{fname} opens fire on {tc}"
            + ("" if place == tc else f", PDF from {place} to {tc}" + fire.pdf_note(s, place, tc, fname))
            + (" (Small Arms on the card, Sniper VOF -3 on one target in 3.7.4)" if enemy.is_sniper(e) else "")
            + (TUNNEL_NOTE if tc != card_id else "")
            + " [8.4.3]"
        )
        if (e.get("grenade_ranged") or e.get("grenade_launcher")) and geometry.adjacent(s, place, tc):
            _launcher_opening_attack(s, e, fname, tc, o, c, trigger, prot)
    return True


def _launcher_opening_attack(s, e, fname, card_id, o, c, trigger, prot):
    """L779 [RULE 8.4.3 p.63, 7.7 p.53] A squad with a grenade launcher that is placed at Close Range opens with its
    Basic VOF and attempts a Grenade Attack as well. The launcher needs no ammunition and does not jam."""
    g = o.get("--grenade")
    if g not in ("yes", "no"):
        n_cards = max(1, 2 + {"Green": -1, "Veteran": 1}.get(e.get("experience"), 0))  # 4.2 base 2 +/- experience
        raise rules.Violation(
            f"{fname} (grenade launcher, Close Range) also attempts a Grenade Attack on {card_id}: draw {n_cards} "
            f"cards (base 2, experience {e.get('experience')}), Grenade symbol; --grenade=yes|no [--unit=<target>] "
            "[--critical=yes] [8.4.3 p.63, 7.7 p.53]"
        )
    if g == "yes":
        target_unit_name = o.get("--unit") or (trigger[0] if len(trigger) == 1 else None)
        if not target_unit_name:
            raise rules.Violation(
                "--unit=<target of the Grenade Attack> (stack under cover or random unit without cover)"
            )
        target_unit = enemy.grenade_target_check(s, card_id, target_unit_name, e)
        enemy._apply_grenade_hit(s, types.SimpleNamespace(o=o, n=fname, e=e, prot=prot), target_unit_name, target_unit)
    else:
        c["grenade_miss"] = True
        prot.append(f"{fname}: Grenade Miss (-1) on {card_id} [7.10.4]")


def spot_mixed_card(s, side, card, prot):
    """L724 [RULE 8.5 p.65] 'A card can never contain both Spotted and Unspotted enemy units ... the Unspotted units
    immediately become Spotted' (an event unit can join enemies on their card, e.g. the Sniper event)."""
    units = [x for x in s["units"].values() if x.get("side") == side and x.get("card") == card]
    if any(x.get("spotted") for x in units) and not all(x.get("spotted") for x in units):
        for x in units:
            x["spotted"] = True
        prot.append(f"{card}: Spotted enemies already there, all enemies on {card} are Spotted [8.5 p.65]")


def place_event_unit(s, u, place, toward, source, o, prot, *, cover_id=None, var=None, ref="mission event", aim=True):
    """L712: one enemy unit placed by a Higher HQ event (no PC marker, no package draw): the unit record, cover
    marker and open-fire path of a package unit [8.3, 8.4.3]. u: a package-style unit record; place: its card;
    toward: the US card it relates to; cover_id: an existing cover marker it goes under; aim=False: it opens fire by
    6.1.1 instead of on `toward`. Unspotted unless the record says 'spotted'. Returns the unit name, or None if its
    weapon jammed."""
    u = copy.deepcopy(u)
    u.setdefault("place", "max")
    pk = {"name": source, "place_vof": True, "spotted": bool(u.get("spotted")), "infiltration_rule": ref}
    package_counter_types(s, source, o, [u], prot)
    c = state.card(s, toward)
    cid = cover_id or package_cover(s, u, 0, place, toward, pk, o, options.list_option(o, "--building"), {}, prot)
    e = package_unit(s, u, c, place, toward, f"event {source}", pk, cid, var, o, prot)
    e["pc_origin"] = None  # no PC marker stood for it
    fname = commands.new_name(s, u["type_name"], reuse_removed=True)
    s["units"][fname] = e
    package_structure(s, e, fname, cid, place, toward, prot)
    spot_mixed_card(s, e["side"], place, prot)
    prot.append(
        f"Enemy {fname} ({u['type_name']}, VOF {e['vof_rating']}, {e['steps']} step(s)"
        + (f", {e['ammo']['points']} {e['ammo']['type']}" if e.get("ammo") else "")
        + f") on {place}"
        + (f" under {e['area']}" if e["area"] != "open" else " without cover")
        + (", Spotted" if e["spotted"] else ", place Unspotted marker")
    )
    if not aim or (e.get("vof_rating") and place != toward and not geometry.los(s, place, toward)[0]):
        fire.open_fire(s, prot, only=[fname])  # [RULE 6.1.1 p.39]
        return fname
    return (
        fname
        if package_open_fire(s, e, fname, place, toward, pk, o, c, state.units_on(s, toward, "US"), prot)
        else None
    )


def contact_place_units(s, c, units, card_id, o, package, pk, places, prot, trigger, var):
    """Part of pc_contact_campaign (extracted)."""
    new_units, cid_before, names = [], {}, []
    building_list = options.list_option(o, "--building")
    drawn = cup_draw(s, units, o)
    for idx, (u, place) in enumerate(zip(units, places)):
        t = u["type_name"]
        cid = package_cover(s, u, idx, place, card_id, pk, o, building_list, cid_before, prot)
        cid_before[idx] = cid
        e = package_unit(s, u, c, place, card_id, package, pk, cid, var, o, prot)
        fname = commands.new_name(s, t, reuse_removed=True)
        if idx in drawn:
            fname = drawn[idx]["name"]
            e.update({k: v for k, v in drawn[idx].items() if k != "name"})
            prot.append(f"{fname} drawn from the cup [mission, Enemy]")
        s["units"][fname] = e
        names.append(fname)
        if u.get("mounted") and idx:
            e["on_board"] = names[idx - 1]  # [Naktong M4 package 8] squad mounted in the truck before it
            e["area"] = "open"
            prot.append(f"{fname} is mounted in {names[idx - 1]} [10.8.1]")
        package_structure(s, e, fname, cid, place, card_id, prot)
        prot.append(
            f"Enemy {fname} ({t}, VOF {e['vof_rating']}, {e['steps']} step(s)"
            + (f", {e['ammo']['points']} {e['ammo']['type']}" if e.get("ammo") else "")
            + f") on {place}"
            + (f" under {e['area']}" if e["area"] != "open" else " without cover")
            + (", Spotted" if e["spotted"] else ", place Unspotted marker")
        )
        if package_open_fire(s, e, fname, place, card_id, pk, o, c, trigger, prot):
            new_units.append(fname)
    return new_units


def cup_draw(s, units, o):
    """[Vietnam M1 p.16] The nine VC 3-step squads sit in a cup and each placed squad is drawn from it at random.
    The counters differ (S, A/S, S G!), so the drawn numbers come with --cup, in the order of the package.
    Returns {index of the package unit: counter record}."""
    cup = s.get("squad_cup")
    idxs = [i for i, u in enumerate(units) if cup and u["type_name"] == cup["type"]]
    if not idxs:
        return {}
    free = {k: v for k, v in cup["counters"].items() if v["name"] not in s["units"]}
    picks = options.list_option(o, "--cup")
    if len(picks) != len(idxs) or len(set(picks)) != len(picks) or any(p not in free for p in picks):
        raise rules.Violation(
            f"Draw {len(idxs)} {cup['type']} counter{'s' if len(idxs) > 1 else ''} from the cup (in it: "
            + ", ".join(v["name"] for v in free.values())
            + ") and repeat with --cup=<no>[,<no>] in the order of the package [mission, Enemy]"
        )
    return {i: cup["counters"][p] for i, p in zip(idxs, picks)}


def contact_place_markers(s, c, card_id, o, pk, prot, var):
    """Part of pc_contact_campaign (extracted)."""
    for mk in pk.get("marker", []):
        if mk["type"] == "Illum":
            # [Normandy M3 p.27, 9.2 p.70] Mortar Illumination on the trigger card
            iv = (s.get("illum_values") or {}).get(mk.get("source", "Mortar Illum"))
            if o.get("--illum"):
                top_value, _, un = o["--illum"].partition("/")
                iv = {
                    "top": rules.int_value(top_value, "--illum top value"),
                    "bottom": rules.int_value(un, "--illum bottom value") if un else None,
                }
            if not iv:
                raise rules.Violation(
                    "Read the illumination values (Mortar Illumination) from the marker: --illum=<top>/<bottom> [9.2]"
                )
            c.setdefault("illum", []).append(
                {"top": iv["top"], "bottom": iv.get("bottom"), "source": f"Enemy {mk.get('source', 'Mortar Illum')}"}
            )
            prot.append(
                f"Illumination marker {iv['top']:+d}"
                + (f"/{iv['bottom']:+d}" if iv.get("bottom") is not None else "")
                + f" on {card_id} (enemy, Mortar Illumination) [9.2]"
            )
            continue
        if mk["type"] == "BoobyTrap":
            # L709 [RULE 8.7.2 p.67] 'place its -4 VOF marker on the triggering unit. If multiple units occupy the
            # card, determine randomly which one to attack. Remove the Booby Trap marker in the Clean Up Phase.'
            targets = [n for n in state.units_on(s, card_id, "US") if not s["units"][n].get("vehicle")]
            if not targets:
                raise rules.Violation(
                    f"Booby Trap on {card_id}: no unit it could attack (vehicles only): redraw the package [8.7.2, 8.4.3]"
                )
            who = o.get("--unit") or (targets[0] if len(targets) == 1 else None)
            if who not in targets:
                raise rules.Violation(
                    f"Booby Trap on {card_id}: draw the attacked unit by R# (column {len(targets)}) from "
                    f"{', '.join(targets)} and repeat with --unit=<unit> [RULE 8.7.2 p.67]"
                )
            s["units"][who]["booby_trap"] = mk["value"]
            prot.append(
                f"Booby Trap: VOF marker {mk['value']} on {who}; attacks once in this Combat Effects Segment, removed "
                "in the Clean Up Phase [8.7.2 p.67]"
            )
            continue
        value = mk["value"] if mk["value"] is not None else (var or {}).get("value", -3)
        c.setdefault("external", []).append(
            {"type": mk["type"], "value": value, "source": pk["name"], "side": "Enemy", "active": mk["type"] != "Mines"}
        )
        if mk["type"] == "Mines":
            prot.append(
                f"Mines! marker (Draw 3 side, VOF {value}) on {card_id}; every unit on {card_id} checks immediately [8.7.1 p.67]"
            )
        else:
            prot.append(
                f"Incoming! marker (active, VOF {value}) on {card_id}; first fire mission automatic, blocks LOS out of {card_id} [8.10 p.68, 5.4]"
            )
            fire.cease_fire_on_los_loss(s, prot)  # also fire THROUGH the card (5.4)


def _is_spotter(u):
    return bool(u.get("spotter") or u.get("type") == "Spotter")


def _point_blank(u):
    """A package unit that is placed on the trigger card itself."""
    return u.get("place") in ("pb", "trigger") and not u.get("optional_r") and not u.get("_same_card_ok")


def trigger_card_blocked(s, card_id, pk=None):
    """L718 [RULE 8.4.3 p.64 'Other Enemy Units': 'You cannot place an enemy package on a card that already contains
    enemy units'; Charts & Tables 2, Drawing and Placing Enemy Packages 5]: the reason why no package unit may be
    placed at Point Blank on the trigger card, else None. Markers of a package (Mines, Incoming) are no units."""
    if state.units_on(s, card_id, "Enemy"):
        return f"{card_id}: enemies already there (8.4.3 'Other Enemy Units')"
    if pk and pk.get("place_vof", True) and state.aircraft_on(s, card_id) and not state.units_on(s, card_id, "US"):
        # L839, L860: a package that opens fire has no effect on an aircraft out of reach
        return f"{card_id}: no effect, the marker was triggered by an aircraft alone (8.4.3 no effect contacts)"
    return None


def edge_row_units(units, edge):
    """L710, L719 [Heartbreak Ridge M1 p.17 'Place all Close Range contacts triggered on Row 5 at Point Blank Range';
    'No Spotter is placed if triggered on Row 5']: the units of a package as they are placed from an edge row (copies)."""
    if not edge:
        return list(units)
    return [dict(u, place="pb") if u.get("place") == "close" else u for u in units if not u.get("spotter")]


def _joined_place(units, idx, u, card_id, places, o):
    """Place of a unit that needs no direction: on the trigger card or with another unit of the package; else None."""
    m = u["place"]
    if m in ("pb", "trigger"):
        return card_id
    if m == "with_random":
        # [Naktong S.18 'place Leader with one random squad'] the Leader joins a squad drawn by R#
        squads = [i for i in range(idx) if units[i].get("type") == "Squad"]
        if not squads:
            raise rules.Violation(f"{u.get('unit')}: no squad in the package to join")
        pick = o.get("--leader-squad")
        if len(squads) == 1:
            u["_ref"] = squads[0]
        elif pick and pick.isdigit() and 1 <= int(pick) <= len(squads):
            u["_ref"] = squads[int(pick) - 1]
        else:
            raise rules.Violation(
                f"{u.get('unit')} joins a random squad: draw R# column {len(squads)} "
                f"(1-{len(squads)} = squad in the order of --direction); --leader-squad=<n>"
            )
        return places[u["_ref"]]
    if m == "with_squad":
        if o.get("--at") not in ("1", "2"):
            raise rules.Violation("HMG in bunker on the card of a squad: --at=1|2 (random) [Normandy M1 p.19]")
        return places[int(o["--at"]) - 1]
    if m == "with_previous":
        return places[idx - 1]
    return None


def _given_place(s, u, k, card_id, dir_name, hi):
    """Check a card named with --place. Never True: a package with a direction is not placed on the trigger card
    [RULE 8.4.1 p.63 'Packages with a distance of "Max LOS" or "Max LOS/Range" cannot be placed at Point Blank
    range'; rules forum: Close Range means Close, not Point Blank] (L672, replaces the fallback of 28.09.2026)."""
    m = u["place"]
    state.card(s, k)
    if k == card_id:
        raise rules.Violation(
            f"{u['unit']}: no Point Blank placement on the trigger card {card_id}: Max LOS, Max LOS/Range and Close "
            "Range packages are never placed at Point Blank; redraw the direction, if none is possible the package "
            "[RULE 8.4.1 p.63, 8.4.3 p.64]"
        )
    if (
        geometry.direction(s, card_id, k) != DIRECTION[dir_name]
        or geometry.distance(s, card_id, k) > hi
        or (m == "close" and geometry.distance(s, card_id, k) != 1)
        or not geometry.los(s, k, card_id, hb=geometry.card_height_bonus(s, card_id, "US"))[0]
    ):
        raise rules.Violation(f"{k} is not in direction {dir_name} within LOS/range of {card_id} [8.4.2/8.4.3 p.63]")
    return False


def _units_between_extension(s, u, card_id, dr, dc, d, pk):
    """[RULE 8.4.3 p.63-64, example 1] A new card behind occupied cards is no valid placement for a unit that places
    a PDF: it does not fire through units of either side. An H-rated or tripod weapon could fire over them from a
    Hill, so its card is still drawn (L686)."""
    no_pdf = u.get("place") == "max_los" or not pk.get("place_vof", True) or not u.get("vof_rating")
    if d == 1 or no_pdf or state.is_mortar(u) or u.get("vof_rating") == "H" or u.get("tripod"):
        return None
    t = state.card(s, card_id)
    for i in range(1, d):
        b = geometry.card_at(s, t["row"] + dr * i, t["column"] + dc * i)
        if b and state.units_on(s, b):
            side = "friendly" if state.units_on(s, b, "US") else "own enemy"
            return f"{side} units on {b} lie in between (8.4.3)"
    return None


def _fixed_level_blocks(s, card_id, row, col, no_pdf, us_height):
    """L738: reading a of 8.4.5 (K75) draws on for the chance of a Hill. Where the mission map fixes the level of the
    missing card (setup key card_elevation, Heartbreak Ridge), there is no such chance: test the LOS to a card of that
    level now and return the reason when it is blocked [5.2.2], else None."""
    level = (s.get("card_elevation") or {}).get(state.card_id(row, col))
    if level is None:
        return None
    k = state.card_id(row, col)
    s["cards"][k] = {
        "terrain": "Open", "row": row, "column": col, "elevation": level, "edges": "green" if level > 1 else "white",
        "cc": 0, "cover": [], "external": [], "outside": True,
    }  # fmt: skip
    try:
        ok, why = geometry.los(s, card_id, k, ha=us_height) if no_pdf else geometry.los(s, k, card_id, hb=us_height)
    finally:
        del s["cards"][k]
    if ok:
        return None
    return f"row {row} column {col}: no map extension, the mission map fixes level {level} there and the LOS is blocked ({why}) [5.2.2, 8.4.5]"


def _scan_direction(s, u, card_id, dir_name, hi, pk):
    """Walk the cards of one direction from the trigger card [8.4.2, 8.4.3]. Returns (candidates, missing, reasons):
    the valid cards in order, the (row, column) of a card a map extension could add [8.4.5], and for every other card
    the reason it is not valid (L680)."""
    m = u["place"]
    candidates, missing, reasons = [], None, []
    dr, dc = DIRECTION[dir_name]
    trigger_card = state.card(s, card_id)
    us_height = geometry.card_height_bonus(s, card_id, "US")
    no_pdf = not pk.get("place_vof", True) and not _is_spotter(u)
    # LOS still open up to the last existing card? A package without PDF needs the trigger's view: out of its own
    # Incoming/Smoke there is none, so no card is added for it either (K70)
    blind = no_pdf and geometry.blocks_los(trigger_card, False, s)
    # [RULE 8.4.5 p.65 'Keep drawing out to max range if there is a chance that hills ... could provide LOS'; rules
    # forum, K75] reading a: a card that blocks the view ends neither the walk nor the extension (L686)
    to_range = state.option(s, "U19_extend_to_range")
    los_ok, last, smoked = not blind, card_id, None
    for d in [1] if m == "close" else range(1, hi + 1):
        row, col = trigger_card["row"] + dr * d, trigger_card["column"] + dc * d
        place_id = geometry.card_at(s, row, col)
        if place_id is None:
            # extension only if a new card there could have LOS: (reading a: always, Hill possible) or (reading b:
            # chain so far in LOS and the last card lets LOS pass through it) [8.4.5, U19]
            # L639: at Limited Visibility a new, unlit card beyond 1 card is never in LOS [5.4, 8.4.5]
            # L827 [RULE 9.2.1 p.70]: with illumination it can be: a package without PDF is seen on a card that would
            # be Illuminated itself, a unit that opens fire or spots sees an Illuminated trigger card from any range
            lit = (
                d == 1
                or s.get("sight") != "limited"
                or (geometry.lit_position(s, row, col) if no_pdf else geometry.is_illuminated(s, card_id))
            )
            between = _units_between_extension(s, u, card_id, dr, dc, d, pk)
            limit = s.get("extend_front_rows")
            if limit is not None and (dc != 0 or row > state.top_row(s) + limit or row < 1):
                # L703 [Heartbreak Ridge CSR 3 p.13] 'The maps do not expand to the left or right ... The map may
                # expand up to one row beyond the top row'
                reasons.append(f"row {row} column {col}: no map extension there (front only, {limit} row) [CSR 3]")
            elif between:
                reasons.append(f"row {row} column {col}: no map extension, {between}")
            elif smoked:
                # L735 [RULE 5.4 p.38, 5.2.2]: Smoke or Incoming! on a card of the line blocks every LOS through
                # it, a Hill beyond does not help (reading a of 8.4.5 covers terrain only)
                reasons.append(
                    f"row {row} column {col}: no map extension (Smoke/Incoming! on {smoked} blocks the LOS beyond it) [5.4]"
                )
            elif (fixed := _fixed_level_blocks(s, card_id, row, col, no_pdf, us_height)) is not None:
                reasons.append(fixed)
            elif (
                (not blind if to_range else los_ok)
                and lit
                and (d == 1 or to_range or geometry.see_through(state.card(s, last), (-dr, -dc), (dr, dc)) is not False)
            ):
                missing = (row, col)
            else:
                reasons.append(f"row {row} column {col}: no card, no map extension (LOS does not reach it)")
            break
        last = place_id
        if geometry.blocks_los(state.card(s, place_id), False, s):
            smoked = smoked or place_id
        if no_pdf:
            # [RULE 8.4.3 p.63 'Max LOS for these units refers to the LOS of the triggering unit', 5.4]
            # a package without PDF counts only the trigger's view: INTO a card with Incoming/Smoke it sees, out of
            # its own smoked card it does not, so there is no valid card (rules forum, K70; L676)
            los_ok, why = geometry.los(s, card_id, place_id, ha=us_height)
        else:
            los_ok, why = geometry.los(s, place_id, card_id, hb=us_height)
        if not los_ok:
            reasons.append(f"{place_id}: no LOS ({why})")
            if d > 1 and not to_range:
                break
            continue
        reason = check_placement(s, u, place_id, card_id, pk)
        if reason:
            reasons.append(reason)
        elif state.card(s, place_id).get("staging"):
            reasons.append(f"{place_id}: Staging Area")
        else:
            candidates.append(place_id)
    return candidates, missing, reasons


def _place_in_direction(s, u, card_id, dir_name, hi, pk):
    """The farthest valid card in the direction (Close Range: the adjacent one) [8.4.2, 8.4.3]; a missing card that
    could have LOS asks for a map extension [8.4.5]."""
    m = u["place"]
    candidates, missing, reasons = _scan_direction(s, u, card_id, dir_name, hi, pk)
    if missing and (m == "close" or not candidates or state.option(s, "U19_extend_to_range")):
        raise rules.Violation(
            f"Direction {dir_name}: card row {missing[0]} column {missing[1]} missing; draw a terrain card and fof.py extend {missing[0]} {missing[1]} <type>, then repeat the contact"
            + ("" if m == "close" else state.open_reading(s, "U19_extend_to_range"))
            + " [8.4.5 p.65]"
        )
    if not candidates:
        raise rules.Violation(
            f"Direction {dir_name}: no valid card (LOS/range/8.4.3): {'; '.join(reasons) or 'no card in range'}. "
            "Redraw the direction, if none is possible, redraw the package [8.4.3 p.64]"
        )
    return candidates[-1]


PLACE_WORD = {"close": "Close Range", "max": "Max LOS/Range"}


def direction_table(s, card_id):
    """The direction table for a trigger card: one table, or one per column band (by_column: {"1": {..}, "2-3": {..}})
    [8.4.2, Naktong M4 'Unit Placement' by column]."""
    rt = s.get("direction_table", {})
    if card_id in rt.get("by_card", {}):  # L803: one table per card of a perimeter (its own R# column if it has one)
        return {"column": rt.get("column", 10), **rt["by_card"][card_id]}
    if "by_column" not in rt:
        return rt
    col = state.card(s, card_id)["column"]
    for band, tab in rt["by_column"].items():
        lo, _, hi = band.partition("-")
        if int(lo) <= col <= int(hi or lo):
            return {"column": rt.get("column", 5), **tab}
    return {"column": rt.get("column", 5)}


def contact_choose_places(s, own, units, card_id, o, pk, places, place_list, prot, direction_list, rt):
    """The card of every unit of the package, in order: joined units first, then by direction (--direction, --place)."""
    for idx, u in enumerate(units):
        joined = _joined_place(units, idx, u, card_id, places, o)
        if joined is not None:
            blocked = trigger_card_blocked(s, card_id, pk) if _point_blank(u) else None
            if blocked:
                raise rules.Violation(
                    f"{u.get('unit') or u.get('type_name') or 'unit'}: no Point Blank placement, {blocked}; redraw the "
                    "placement R# if the package has one, otherwise the package; if none can be placed the PC marker "
                    "is discarded [RULE 8.4.3 p.64]"
                )
            places.append(joined)
            continue
        j = next(i for i, x in enumerate(own) if x is u)  # by identity, two equal units differ
        only = list(dict.fromkeys(v for b, v in rt.items() if b != "column"))
        if j >= len(direction_list) and len(only) == 1:
            # L710 [Heartbreak Ridge 'Placement direction is always straight ahead']: one direction, no draw
            direction_list.append(only[0])
        if j >= len(direction_list):
            raise rules.Violation(
                f"Direction per unit on its own card by R# column {rt.get('column', 8)} ({', '.join(f'{b} {v}' for b, v in rt.items() if b != 'column')}): --direction={'<name from the list>' if len(rt) > 6 else 'Front|Left|Right'}[,..] [8.4.2 p.63]"
            )
        dir_name = direction_list[j]
        if dir_name not in DIRECTION:
            raise rules.Violation("Direction " + " | ".join(d for d in DIRECTION if d not in ("Left", "Right")))
        hi = 3 if _is_spotter(u) else group_range(units, u)
        if place_list and j < len(place_list):
            k = place_list[j]
            if _given_place(s, u, k, card_id, dir_name, hi):
                places.append(k)
                continue
        else:
            k = _place_in_direction(s, u, card_id, dir_name, hi, pk)
        reason = check_placement(s, u, k, card_id, pk) if k not in places else None
        if reason:
            raise rules.Violation(reason + "; redraw the direction or the package [8.4.3 p.64]")
        places.append(k)
        prot.append(
            f"{u['type_name']}: direction {dir_name}, {PLACE_WORD.get(u['place'], 'Max LOS')} = card {k} [8.4.1-8.4.3 p.63]"
        )


def _package_extra(package, pk, units, o, prot):
    """The optional extra of a package (a unit or a marker on an R# band): --extra=yes|no. Returns (units, pk)."""
    opt_units = [u for u in units if u.get("optional_r")]
    opt_markers = [mk for mk in pk.get("marker", []) if mk.get("optional_r")]  # e.g. Sniper 'On R#1/3 also place Mines'
    if opt_units or opt_markers:
        extra_choice = o.get("--extra")
        extra = opt_units[0]["unit"] if opt_units else opt_markers[0]["type"]
        band = (opt_units or opt_markers)[0]["optional_r"]
        if extra_choice not in ("yes", "no"):
            raise rules.Violation(
                f"Package {package}: extra {extra} on R# {band} (random number column {band.rsplit('/', 1)[-1] if '/' in band else 2}, B4): --extra=yes|no"
            )
        if extra_choice == "no":
            units = [u for u in units if not u.get("optional_r")]
            pk = dict(pk, marker=[mk for mk in pk.get("marker", []) if not mk.get("optional_r")])
        else:
            prot.append(f"R# {band}: {extra} added [8.3 p.62]")
    return units, pk


def _package_r_placement(package, pk, units, o, prot):
    """Placement mode of the units placed by R# (--r) [Normandy M1 p.19]."""
    rp = pk["r_place"]
    r = o.get("--r")
    if not r:
        raise rules.Violation(
            f"Package {package}: placement by R# column {rp.get('column', 10)} ({', '.join(f'{b}: {m}' for b, m in rp.items() if b != 'column')}); --r=<R#>"
        )
    r = rules.int_value(r, "--r")
    mode = next((m for b, m in rp.items() if b != "column" and events.r_matches(b, r)), None)
    if mode is None:
        raise rules.Violation(
            f"R# {r} is outside every band of the placement table ({', '.join(b for b in rp if b != 'column')})"
        )
    for u in units:
        if u.get("place") == "r":
            u["place"] = mode
    prot.append(f"R# {r}: placement {mode} [8.3, mission package table]")


def package_for_pc(pk, letter):
    """The package as it applies to a PC marker of this letter: an optional unit with 'optional_pc' and a variant
    with 'pc' exist only for the letters listed (Naktong M2 p.23: 'PC A marker: Add one Leader', 'PC B marker:
    Replace with Artillery')."""

    def keep(x):
        return letter in (x.get("optional_pc") or x.get("pc") or [letter])

    pk = copy.deepcopy(pk)
    if pk.get("units"):
        pk["units"] = [u for u in pk["units"] if keep(u)]
    for name, opt in (pk.get("choice") or {}).items():
        pk["choice"][name] = [u for u in opt if keep(u)]
    if pk.get("variants"):
        pk["variants"] = {n: v for n, v in pk["variants"].items() if keep(v)}
    return pk


def resolve_package_units(s, package, pk, o, prot):
    """Units of a package: random choice (--choice), optional extra on an R# band (--extra), only-if-available units,
    R#-dependent placement (--r) [8.3, Normandy M1 p.19]. Returns (units, pk); pk loses an optional marker on --extra=no."""
    if pk.get("choice"):
        w = o.get("--choice")
        if w not in pk["choice"]:
            raise rules.Violation(
                f"Package {package}: choice by R# ({' or '.join(pk['choice'])}) and --choice=<{'|'.join(pk['choice'])}> [8.3 p.62]"
            )
        units = copy.deepcopy(pk["choice"][w])
        prot.append(f"Random package choice: {w} [8.3 p.62]")
    else:
        units = copy.deepcopy(pk.get("units", []))
    units, pk = _package_extra(package, pk, units, o, prot)
    # only if available (leader)
    kept = {}  # counters of the same type the package itself already takes (Human Wave: 1 to 3 squads)
    for u in list(units):
        if "unit" not in u:
            continue
        if u.get("only_if_available") and in_play_count(s, u["unit"]) + kept.get(
            u["unit"], 0
        ) >= state.countermix_count(s, u["unit"]):
            units.remove(u)
            prot.append(f"{u['unit']} not available, omitted (p.19 'only if available')")
        else:
            kept[u["unit"]] = kept.get(u["unit"], 0) + 1
    if any(u.get("place") == "r" for u in units):
        _package_r_placement(package, pk, units, o, prot)
    return units, pk


def package_variant(s, package, pk, o, units, prot):
    """Variant of an Incoming package (Artillery/Mortar, --variant; R# bands of the mission table). Returns
    (variant or None, units)."""
    var = None
    if pk.get("variants"):
        variant = o.get("--variant")
        if variant is None and len(pk["variants"]) == 1:
            variant = next(
                iter(pk["variants"])
            )  # a single variant needs no draw (Normandy M7: Incoming only as Mortar)
        if variant not in pk["variants"]:
            names = list(pk["variants"])
            bands = [pk["variants"][x].get("r") for x in names]
            if all(bands):
                # the mission table gives R# bands (Naktong S.18: R#1-4/10 Artillery, R#5-10/10 Mortar)
                hint = ", ".join(f"R# {b} = {x}" for x, b in zip(names, bands))
                raise rules.Violation(
                    f"Package {package}: draw an Action card, {hint} (mission table); --variant=<{'|'.join(names)}>"
                )
            raise rules.Violation(
                f"Package {package}: draw a card, 1 = {names[0]}, 2 = {names[1]} (B4); --variant=<{'|'.join(names)}>"
            )
        var = pk["variants"][variant]
        prot.append(f"Variant {variant} (Incoming {var['value']:+d}) [8.3, mission package table]")
        # (E60): count spotter counters per firing agency (Arty Spotter / Mortar Spotter)
        if "Arty Spotter" in s.get("countermix", {}):  # only if the game keeps separate spotter counters (M4+)
            units = [
                dict(u, unit=("Arty Spotter" if variant == "Artillery" else "Mortar Spotter"))
                if u.get("spotter") or u.get("unit") == "Spotter"
                else u
                for u in units
            ]
        if var.get("no_units"):
            units = []
            prot.append("without Spotter (Normandy M2 p.23: 'Artillery -4 with no Spotter')")
    return var, units


def package_counter_types(s, package, o, units, prot):
    """Counter of each unit from the countermix (8.3; several free: --type), VOF and range read from the counter where
    the setup does not know them (--vof, --range), A-rated ammo and FJ last steps [Normandy p.48]. Changes units."""
    needed, types_ = {}, []
    type_list, vof_list, range_list = (
        options.list_option(o, "--type"),
        options.list_option(o, "--vof"),
        options.list_option(o, "--range"),
    )
    for u in units:
        names = u.get("unit_choice") or [u["unit"]]
        free = [x for x in names if in_play_count(s, x) + needed.get(x, 0) < state.countermix_count(s, x)]
        if not free:
            raise rules.Violation(
                f"Package {package} cannot be placed: no free counter for {'/'.join(names)}; redraw the package (8.3 p.62, Normandy p.19 'Redraw', E6)"
            )
        if len(free) > 1:
            if not type_list:
                raise rules.Violation(
                    f"Choose the counter randomly (R#/{len(free)}) from {', '.join(free)}; --type=<name>[,<name> for further squads] [Normandy M1 p.16]"
                )
            w = type_list.pop(0)
            if w not in free:
                raise rules.Violation(f"{w} not free; free: {', '.join(free)}")
            free = [w]
        needed[free[0]] = needed.get(free[0], 0) + 1
        types_.append(free[0])
    for u, t in zip(units, types_):
        u.update(u.get("variants", {}).get(t, {}))
        u["type_name"] = t
        if u.get("vof_rating", "x") is None and u["type"] not in ("Spotter", "HQ") and not u.get("no_vof"):
            known = (s.get("counter_vof") or {}).get(t)
            if known:
                u["vof_rating"] = known
                prot.append(f"{t}: VOF {known} per counter (recorded)")
            else:
                if not vof_list:
                    raise rules.Violation(
                        f"{t}: VOF rating not recorded (UNVERIFIED); read it from the counter: --vof=<A|S|H..>[,...] [Normandy p.48]"
                    )
                u["vof_rating"] = vof_list.pop(0)
                s.setdefault("counter_vof", {})[t] = u["vof_rating"]
                prot.append(f"{t}: VOF {u['vof_rating']} per counter (recorded for future contacts)")
        if u.get("vof_rating") == "A" and u.get("ammo_if_a") and not u.get("ammo"):
            u["ammo"] = copy.deepcopy(u["ammo_if_a"])
            u["last_step_values"] = {"vof_rating": "A", "range": "C"}
        if u.get("vof_rating") == "A/S" and u.get("fj_breakdown") and not u.get("last_step_values"):
            u["last_step_values"] = {
                "vof_rating": "A/S",
                "range": "C",
            }  # [Normandy p.48] A/S FJ: last step Fire Team A/S • C
        if u.get("range", "x") is None:
            if not range_list:
                raise rules.Violation(
                    f"{t}: range not recorded (UNVERIFIED); read it from the counter: --range=<C|L|V>[,...]"
                )
            u["range"] = range_list.pop(0)
            prot.append(f"{t}: range {u['range']} per counter")


def package_places(s, units, card_id, o, pk, prot):
    """Cards of the units: direction per unit (--direction, Unit Placement Table) and Max LOS / Close / Point Blank
    placement [8.4.2, 8.4.3]."""
    direction_list = [
        {"Left": "Left Front", "Right": "Right Front"}.get(x, x) for x in options.list_option(o, "--direction")
    ]
    place_list = options.list_option(o, "--place")
    places = []
    own = [u for u in units if u["place"] in ("max", "close", "max_los")]
    if len(set(direction_list)) < len(direction_list) and not pk.get("human_wave"):
        raise rules.Violation(
            "Duplicate direction: redraw (FM2 p.10, 8.4.3 'Redraw if an invalid Direction is chosen')"
        )
    rt = direction_table(s, card_id)
    contact_choose_places(s, own, units, card_id, o, pk, places, place_list, prot, direction_list, rt)
    return places


def package_mine_check(s, card_id, pk, prot):
    """Mines package: mine check for the units on the trigger card; Engineers draw only one card [Normandy CSR 10]."""
    if any(mk["type"] == "Mines" for mk in pk.get("marker", [])):
        request_mine_check(s, state.units_on(s, card_id), card_id, prot, "Mines package")
        _eng = [
            n
            for n in state.units_on(s, card_id)
            if s["units"][n].get("engineer") and state.good_order(s["units"][n]) and state.steps(s["units"][n]) >= 2
        ]
        if _eng:
            prot.append(
                f"{', '.join(_eng)}: Engineers draw only 1 action card instead of 3 for this mine check [Normandy CSR 10 'Mine Detection'] (L74)"
            )


def pc_contact_campaign(s, card_id, package, pk, o):
    """[RULE 8.3 p.62, 8.4 p.63-65, Normandy M1 p.19] Package with direction (Unit Placement Table), distance, cover, Place PDF/VOF, Spotted."""
    c = state.card(s, card_id)
    prot = []
    trigger = state.units_on(s, card_id, "US")
    if pk.get("mine_redraw") and mines_on(s, card_id):
        raise rules.Violation(
            f"Mines! package on {card_id}, mines already lie there: redraw the package [Normandy M4 MSR 1 p.30]"
        )
    pk = package_for_pc(pk, c.get("pc"))
    units, pk = resolve_package_units(s, package, pk, o, prot)  # one function per step
    var, units = package_variant(s, package, pk, o, units, prot)
    if c["row"] in s.get("edge_rows", []):
        # L710 [Heartbreak Ridge M1 p.17] 'Place all Close Range contacts triggered on Row 5 at Point Blank Range';
        # 'No Spotter is placed if triggered on Row 5 - only a single fire mission occurs'
        for u in units:
            if u.get("place") == "close":
                u["place"] = "pb"
        if any(u.get("spotter") for u in units):
            units = [u for u in units if not u.get("spotter")]
            prot.append(f"Row {c['row']}: no Spotter, a single fire mission only [mission package table]")
    package_counter_types(s, package, o, units, prot)
    try:
        places = package_places(s, units, card_id, o, pk, prot)
    except rules.Violation as v:
        if pk.get("fallback_package"):
            # e.g. Vietnam package 7, which becomes package 8 without two free Close Range cards
            raise rules.Violation(
                f"{v}; if {pk.get('fallback_if') or 'this package cannot be placed'}: play it as package "
                f"{pk['fallback_package']} (pc contact {card_id} {pk['fallback_package']}) [mission package table]"
            ) from None
        raise
    # ---- markers (Mines, Incoming) onto the trigger card
    contact_place_markers(s, c, card_id, o, pk, prot, var)
    # ---- place units
    new_units = contact_place_units(s, c, units, card_id, o, package, pk, places, prot, trigger, var)
    contact_tail(s, new_units, prot)  # fired-over PC markers (8.4.4), Point Blank shift, return fire
    package_mine_check(s, card_id, pk, prot)
    state.clear_pc(c)  # campaign: availability only via the countermix (8.3); a second marker stays
    prot.append(f"Remove PC marker from {card_id} [8.2.4]")
    activity_note = fire.update_activity(s)
    if activity_note:
        prot.append(activity_note)
    state.save_state(
        s, f"Contact on {card_id}: package {package} {pk['name']}; " + "; ".join(prot), "8.3 p.62, 8.4 p.63"
    )
    print("CONTACT [RULE 8.3 p.62, 8.4.3 p.63]")
    briefing.print_board(prot, s)
