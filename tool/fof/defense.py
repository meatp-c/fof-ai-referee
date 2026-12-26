"""Defensive missions: scheduled PC markers (8.2.2), the MLR (2.4.1B) and its events, Final Protective Fires (7.16.2D)
and Final Protective Lines (7.2.4), the mission objective and the defensive Experience Points."""

from __future__ import annotations

from . import fire, geometry, rules, state

FPL_DIAGONALS = {"left": (1, -1), "right": (1, 1)}  # towards the enemy edge (higher rows), always a diagonal (7.2.4)


def defensive(s):
    return s.get("type") == "defensive" and s.get("mlr_row") is not None


def behind_mlr(s, k):
    """Cards on the friendly side of the MLR (it lies between row mlr_row and mlr_row + 1)."""
    c = state.card(s, k)
    return c["row"] <= s["mlr_row"] and not c.get("outside") and not c.get("staging")


# ---- 8.2.2 scheduled PC markers


def place_scheduled_pcs(s, prot):
    """[RULE 8.2.2 p.62] 'In the Enemy Activity Check Segment, place PC markers on all of the cards on the rows
    indicated.' The letters per turn and row come from the mission's Attack Timing Table (attack_timing)."""
    rows = (s.get("attack_timing") or {}).get(str(s["turn"])) or {}
    for r, letter in sorted(rows.items(), key=lambda x: -int(x[0])):
        ks = sorted(
            k for k, c in s["cards"].items() if c["row"] == int(r) and not c.get("outside") and not c.get("staging")
        )
        if not letter or not ks:
            continue
        for k in ks:
            s["cards"][k]["pc"] = letter
            s.setdefault("pc_start", {}).setdefault(k, letter)  # 'scheduled PC marker' counts for Cleared (1.2.7)
        prot.append(f"Row {r}: place PC {letter} on {', '.join(ks)} [8.2.2 p.62, Attack Timing Table]")


# ---- FPF 7.16.2D


def fpf_place(s, card_id, agency, prot):
    """[RULE 7.16.2D p.58] before the mission 'on any card not occupied by friendly forces and within LOS of an
    observer'; the LOS is a pre-registered daylight LOS (rules forum: set up at the beginning, no LOS later)."""
    if agency not in (s.get("fpf_values") or {}):
        raise rules.Violation(f"No FPF for {agency}; available: {', '.join(s.get('fpf_values') or {}) or 'none'}")
    state.card(s, card_id)
    for group, members in (s.get("fpf_groups") or {}).items():
        # L749: the mission gives one FPF marker per kind (Artillery, Mortar); the player names its firing agency
        taken = [a for a in members if a != agency and a in (s.get("fpf") or {})]
        if agency in members and taken:
            raise rules.Violation(
                f"The {group} FPF marker already stands for {taken[0]} (on {s['fpf'][taken[0]]['card']}); one "
                f"{group} FPF in this mission: {', '.join(members)} [7.16.2D p.58, mission instructions]"
            )
    if state.units_on(s, card_id, "US"):
        raise rules.Violation(f"{card_id} is occupied by friendly forces [7.16.2D p.58]")
    seen = [
        n
        for n in s.get("cff_observers") or {}
        if n in s["units"]
        and s["units"][n].get("card")
        and geometry.los(s, s["units"][n]["card"], card_id, daylight=True, ha=geometry.height_bonus(s, s["units"][n]))[
            0
        ]
    ]
    if not seen:
        raise rules.Violation(
            f"No observer ({', '.join(s.get('cff_observers') or {})}) has LOS to {card_id} [7.16.2D p.58]"
        )
    s.setdefault("fpf", {})[agency] = {"card": card_id}
    prot.append(f"FPF marker {agency} on {card_id} (LOS from {', '.join(seen)}) [7.16.2D p.58]")


def fpf_fire(s, prot, agency=None):
    """[RULE 4.2.4m p.26] 'For an FPF, place a Pending Fire Mission marker on the FPF marker's card' (each FPF uses
    one HE Fire Mission of its agency, rules forum 'Only HE')."""
    chosen = [agency] if agency else list(s.get("fpf") or {})
    if not chosen or any(a not in (s.get("fpf") or {}) for a in chosen):
        raise rules.Violation(f"No FPF marker placed for {agency or 'any agency'} [7.16.2D p.58]")
    for a in chosen:
        f = s["fpf"][a]
        if f.get("state"):
            prot.append(f"FPF {a} on {f['card']} is already firing")
        elif s["fire_missions"].get(a, 0) <= 0:
            prot.append(f"FPF {a}: no HE Fire Mission left [7.16.2D]")
        else:
            s["fire_missions"][a] -= 1
            f["state"] = "pending"
            state.card(s, f["card"]).setdefault("external", []).append(
                {"type": "Pending", "value": s["fpf_values"][a], "source": f"FPF {a}", "agency": a, "side": "US"}
            )
            prot.append(
                f"FPF {a}: Pending Fire Mission marker ({s['fpf_values'][a]:+d}) on {f['card']}, active in 3.7.1; fires every turn until the HE Fire Missions are used up ({s['fire_missions'][a]} left) or an observer stops it [7.16.2D p.58, 4.2.4m]"
            )


def fpf_renew(s, prot):
    """3.7.1: a firing FPF keeps firing 'at rapid-fire until it either runs out of ammo ... or until told to stop'
    [7.16.2D p.58]: each turn a new active marker and one HE Fire Mission. Returns True when a marker was placed."""
    placed = False
    for a, f in (s.get("fpf") or {}).items():
        if f.get("state") == "pending":
            f["state"] = "firing"  # flipped by the Pending loop of 3.7.1
        elif f.get("state") == "firing":
            if s["fire_missions"].get(a, 0) <= 0:
                f.pop("state")
                prot.append(f"FPF {a} on {f['card']} ends: no HE Fire Mission left [7.16.2D p.58]")
                continue
            s["fire_missions"][a] -= 1
            state.card(s, f["card"]).setdefault("external", []).append(
                {"type": "Incoming", "value": s["fpf_values"][a], "source": f"FPF {a}", "agency": a, "side": "US"}
            )
            placed = True
            prot.append(
                f"{f['card']}: FPF {a} fires on, place Incoming {s['fpf_values'][a]:+d} ({s['fire_missions'][a]} HE left) [7.16.2D p.58]"
            )
    return placed


def fpf_stop(s, agency, prot):
    f = (s.get("fpf") or {}).get(agency)
    if not f or not f.get("state"):
        raise rules.Violation(f"FPF {agency} is not firing")
    f.pop("state")
    prot.append(f"FPF {agency} stops; the marker on {f['card']} goes in the next 3.7.1 [7.16.2D p.58]")


# ---- FPL 7.2.4


def fpl_set(s, n, e, direction, prot):
    """[RULE 7.2.4 p.52] FPL markers on tripod-mounted machine guns in Defensive Missions, limited by the counter mix
    (fpl_markers: per direction, Naktong four, rules forum)."""
    if not defensive(s) or not e.get("tripod"):
        raise rules.Violation("FPL markers only on tripod-mounted machine guns in a Defensive Mission [7.2.4 p.52]")
    if direction not in FPL_DIAGONALS:
        raise rules.Violation("--fpl=left|right (diagonal towards the enemy) [7.2.4 p.52]")
    used = sum(1 for m, x in s["units"].items() if m != n and x.get("fpl") == direction)
    if used >= (s.get("fpl_markers") or {}).get(direction, 0):
        raise rules.Violation(f"No FPL marker '{direction}' left (counter mix) [7.2.4 p.52]")
    fpl_arc_check(s, n, e, direction)
    e["fpl"] = direction
    prot.append(
        f"FPL marker on {n}, direction front {direction}: fires only on the CO HQ's order, may not move [7.2.4 p.52]"
    )
    if e.get("card") in s["cards"] and fpl_first_card(s, e, direction) is None:
        prot.append(
            f"WATCH: no map card front {direction} of {e['card']}, this FPL would hit nothing; choose the other "
            "diagonal or another card [7.2.4 p.52]"
        )


def fpl_first_card(s, e, direction):
    """First card of the FPL diagonal from the gun's card, None off the map."""
    c, (dr, dc) = state.card(s, e["card"]), FPL_DIAGONALS[direction]
    return geometry.card_at(s, c["row"] + dr, c["column"] + dc)


def fpl_arc_check(s, n, e, direction):
    """L752: an FPL always runs along a diagonal (7.2.4), and a gun in a Bunker/Pillbox fires only in the direction of
    its arrow (5.3.2): both hold only when the arrow points along the same diagonal."""
    arc = geometry.arc_direction(s, e)
    if arc and arc != FPL_DIAGONALS[direction]:
        raise rules.Violation(
            f"{n} is in {geometry.cover_marker(s, e)['type']} {e['area']}, which fires only in the direction of its "
            f"arrow; an FPL front {direction} needs the arrow on that diagonal, or the gun out of the marker "
            "[RULE 5.3.2 p.37, 7.2.4 p.52]"
        )


def fpl_fire(s, n, prot):
    """[RULE 7.2.4 p.52] the FPL starts: Heavy Weapons VOF along the diagonal (Grazing Fire cards, no Limited Visibility)."""
    e = s["units"][n]
    if not e.get("fpl") or e.get("fpl_firing"):
        raise rules.Violation(f"{n} has no FPL marker or already fires its FPL")
    if not state.good_order(e):
        raise rules.Violation("FPL: Good Order unit with FPL marker [4.2.4m p.26]")
    fpl_arc_check(s, n, e, e["fpl"])
    first = fpl_first_card(s, e, e["fpl"])
    if first is None:
        raise rules.Violation(f"{n}: no card in direction front {e['fpl']}")
    fire.cease_fire(e)
    e["fpl_firing"] = True
    e["target"] = first
    cards = fire.grazing_cards(s, n) or [first]
    prot.append(
        f"{n} fires its FPL front {e['fpl']}: PDF marker on {e['card']} towards {first}; Heavy Weapons VOF -3 on {', '.join(cards)}, 2 ammo per turn, no Limited Visibility modifiers [7.2.4 p.52]"
    )


def fpl_lift(s, card_id, prot, firing_only=False):
    """Cease Fire or Shift Fire to the card: the FPL marker goes, the gun is a regular tripod MG again [7.2.4 p.52].
    firing_only (Cease Fire, L641): a gun still waiting on its FPL keeps the marker, 7.2.4 names only Shift Fire
    for it. Returns the names of the guns concerned."""
    lifted = []
    for n, e in s["units"].items():
        if firing_only and not e.get("fpl_firing"):
            continue
        if e["side"] == "US" and e.get("card") == card_id and e.pop("fpl", None):
            if e.pop("fpl_firing", None):
                fire.cease_fire(e)
            lifted.append(n)
            prot.append(f"{n}: remove the FPL marker, regular tripod machine gun again [7.2.4 p.52]")
    return lifted


def order_fpf_fpl(s, ctx):
    """Order handler 4.2.4m 'Fire FPF/FPL' (CO HQ only): Recipient the CO HQ itself fires the FPF (--agency or all),
    a Good Order unit with FPL marker its FPL."""
    if ctx.recipient.get("fpl"):
        fpl_fire(s, ctx.target_name, ctx.prot)
    elif ctx.target_name == s.get("co_hq"):
        fpf_fire(s, ctx.prot, ctx.o.get("--agency"))
    else:
        raise rules.Violation("Fire FPF/FPL: Recipient the CO HQ (FPF) or a unit with FPL marker [4.2.4m p.26]")
    fire.open_fire(s, ctx.prot)


def signal(s, code, prot):
    """[RULE 4.4.1 p.30] Defensive signals '(CO HQ only) Fire the FPF / Fire the FPL'."""
    if code == "FPF":
        fpf_fire(s, prot)
    else:
        guns = [n for n, e in s["units"].items() if e.get("fpl") and not e.get("fpl_firing") and state.good_order(e)]
        for n in guns:
            fpl_fire(s, n, prot)
        if not guns:
            prot.append("no gun with an FPL marker ready")
    fire.open_fire(s, prot)


# ---- MLR (2.4.1B) and the events that move it


def mlr_move_check(s, e, n, target_card, action_id):
    """[RULE 2.4.1B p.10] Assault Teams may scout one row in front of the MLR (Move/Infiltrate); others stay behind."""
    if not defensive(s) or e["side"] != "US" or behind_mlr(s, target_card):
        return
    if state.card(s, target_card).get("staging"):  # L640: the Staging Area lies behind the MLR [2.5A]
        return
    if e["type"] != "Assault Team" or state.card(s, target_card)["row"] > s["mlr_row"] + 1:
        raise rules.Violation(
            f"{target_card} lies in front of the MLR; only Assault Teams scout up to one row ahead [RULE 2.4.1B p.10]"
        )


def _new_row_needed(s, row):
    missing = [
        f"{row}{c}"
        for c in sorted({x["column"] for x in s["cards"].values() if not x.get("outside")})
        if geometry.card_at(s, row, c) is None
    ]
    if missing:
        raise rules.Violation(
            f"First add row {row}: extend {row} <column> <terrain> --no=<card no> for {', '.join(missing)}, then book the event again"
        )


def flanks_open(s, prot):
    """Naktong M3 event 'Flanks are Open: Move the MLR back 1 row. If it is now between rows 1 and 2, add a new row
    below Row 1. All Unpinned units fall back one row. Pinned units need to move behind the MLR at the first available
    opportunity.'"""
    from . import commands

    low = geometry.first_card_row(s)  # the Staging Area is no map row (2.5)
    if s["mlr_row"] - 1 <= low:
        _new_row_needed(s, low - 1)
    s["mlr_row"] -= 1
    prot.append(f"MLR marker one row back: now between row {s['mlr_row']} and {s['mlr_row'] + 1}")
    for n, e in sorted(s["units"].items(), key=lambda x: state.card(s, x[1]["card"])["row"] if x[1].get("card") else 0):
        if e["side"] != "US" or not e.get("card") or e.get("vehicle") or state.card(s, e["card"]).get("staging"):
            continue
        if state.pinned(e):
            prot.append(f"{n} is Pinned: moves behind the MLR at the first opportunity")
            continue
        c = state.card(s, e["card"])
        k = geometry.card_at(s, c["row"] - 1, c["column"])
        if e.pop("fpl", None):
            e.pop("fpl_firing", None)
            prot.append(f"{n}: remove the FPL marker (forced to move)")
        commands.move_unit(s, n, k, "open", True, prot)


def fall_back_advance(s, hq, target_card, prot):
    """Naktong M3 enemy Fall Back: 'The Player may make one free Platoon Move over the MLR immediately to move the MLR
    forwards 1 row. If this means the MLR is now between rows 3 and 4, add a new row above Row 4. No more than 4 rows
    can be behind the MLR.'"""
    from . import commands

    e = state.unit(s, hq)
    if e.get("type") != "HQ" or e.get("level") != "PLT":
        raise rules.Violation("--who=<PLT HQ>: the free Platoon Move over the MLR")
    c = state.card(s, e["card"])
    if (
        c["row"] != s["mlr_row"]
        or not geometry.adjacent(s, e["card"], target_card)
        or state.card(s, target_card)["row"] != s["mlr_row"] + 1
    ):
        raise rules.Violation(f"--to=<card adjacent to {e['card']} on row {s['mlr_row'] + 1}> (over the MLR)")
    rows = sorted({x["row"] for x in s["cards"].values()})
    if s["mlr_row"] + 1 - rows[0] + 1 > 4:
        raise rules.Violation("No more than 4 rows can be behind the MLR")
    if s["mlr_row"] + 2 > rows[-1]:
        _new_row_needed(s, rows[-1] + 1)
    for m in commands.platoon_move_members(s, hq, e, "4.2.2b"):
        commands.move_unit(s, m, target_card, None, True, prot)
    s["mlr_row"] += 1
    prot.append(
        f"Free Platoon Move over the MLR; MLR marker one row forward: now between row {s['mlr_row']} and {s['mlr_row'] + 1}"
    )


# ---- objective and Experience


def objective_status(s):
    """'Have <n> out of 16 cards behind the MLR Secured at the end of the mission' (Secured 1.2.7: Cleared and friendly-occupied)."""
    from . import campaign

    need = (s.get("objective_rules") or {}).get("defend_secure", 0)
    ks = [k for k in s["cards"] if behind_mlr(s, k) and campaign.is_secured(s, k)]
    return len(ks) >= need, f"{len(ks)} of {need} cards behind the MLR secured ({', '.join(sorted(ks)) or 'none'})"


def xp_mission_end(s, prot):
    """Naktong p.12 Defensive Missions: each Secured card at the end 1, each Cleared card on rows 1 and 2 1 more."""
    from . import campaign

    tab = s["campaign"].get("xp_table", {})
    for k in sorted(s["cards"]):
        c = s["cards"][k]
        if c.get("outside") or c.get("staging") or not campaign.is_cleared(s, k):
            continue
        if campaign.is_secured(s, k):
            campaign.book_xp(s, tab.get("def_secured", 1), f"Card {k} secured", prot)
        if c["row"] in (1, 2):
            campaign.book_xp(s, tab.get("def_cleared_row12", 1), f"Card {k} on rows 1-2 cleared", prot)
