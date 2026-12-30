"""Transport helicopters and the pre-planned helicopter assault [RULE 11.1 p.77, 11.2 p.79].

The four Staging Areas of the Helicopter Control Card are cards without a place on the map (PZ, IN, LOITER, OUT,
card key heli_area): no straight line leads to them, so nothing sees, fires or walks there (11.1.4). Helicopters are
kept in s["helicopters"] by name with the area or map card they are on; a passenger stands on that card with the
unit key aboard. The planned assault moves by itself when the AT Combat & Vehicle Movement Phase begins (11.2):
Outbound to the Pick-Up Zone, Landing Zone to Outbound, Inbound and Loiter to the Landing Zone, Pick-Up Zone to
Inbound. AT fire at landing helicopters is not automated: the engine prints a WATCH line (11.1.5)."""

from . import briefing, combat, fire, geometry, options, rules, state

AREAS = {"PZ": "Pick-Up Zone", "IN": "Inbound", "LOITER": "Loiter", "OUT": "Outbound"}
LZ_VEHICLES = 4  # [RULE 11.1.3 p.78] at most four vehicles, ground or air, on a Landing Zone card
CARD_STEPS = 16  # [RULE 5.1.5 p.32, 11.2.1 p.80] at most 16 infantry steps on a card
USAGE = (
    "heli [status] | load <unit> <helicopter> | unload <unit> | leave <unit> | detach <squad> [--team=assault|fire]"
    " | depart <flight> <turn> | loiter <flight> | abort <flight> | land <flight> [--lz=<card>]"
    " | activate <helicopter> [--lz=<card>] | result <helicopter> ok|undamaged|damaged|autorotate|crashed"
    " [--shooter=<enemy unit>[,..]]"
)
RESULTS = ("ok", "undamaged", "damaged", "autorotate", "crashed")


def active(s):
    return bool(s.get("helicopters"))


def ordered(s, names=None):
    """Helicopters by flight and number ('UH-1 9' before 'UH-1 10')."""
    hs = s["helicopters"]

    def key(n):
        kind, _, tail = n.rpartition(" ")
        digits = "".join(ch for ch in tail if ch.isdigit())
        return hs[n]["flight"], kind, int(digits or 0), n

    return sorted(hs if names is None else names, key=key)


def on_map(s, area):
    return area in s["cards"] and not s["cards"][area].get("heli_area")


def passengers(s, name):
    return [n for n, e in s["units"].items() if e.get("aboard") == name]


def load(s, name):
    return sum(state.steps(s["units"][n]) for n in passengers(s, name))


def lz_card(s):
    return (s.get("objectives") or {}).get("lz") or (s.get("air_assault") or {}).get("lz")


def flight(s, number):
    names = ordered(s, [n for n, h in s["helicopters"].items() if str(h["flight"]) == str(number)])
    if not names:
        raise rules.Violation(
            f"No flight {number}; flights: " + ", ".join(sorted({str(h["flight"]) for h in s["helicopters"].values()}))
        )
    return names


def depart_turn(s, h):
    """Turn in whose Vehicle Movement Phase the flight leaves the Pick-Up Zone: flight n in turn n-1 unless a delay
    was planned: the plan sets the departure turn of every wave [RULE 11.2.1 p.80]."""
    return int((s.get("heli_depart") or {}).get(str(h["flight"]), h["flight"] - 1))


def place(s, n, card_id):
    """The one place a passenger's card is written: a Control Card area, or the Landing Zone when it disembarks
    (a placement like a setup, not a move: no move path effects apply inside a helicopter)."""
    s["units"][n]["card"] = card_id
    s["units"][n]["area"] = "open"


def check_communication(s, hq_name, target_name):
    """[RULE 11.1.4 p.79] Passengers of a helicopter are never in communication."""
    for n in (hq_name, target_name):
        if hq_name != target_name and s["units"][n].get("aboard"):
            raise rules.Violation(
                f"{n} is on board {s['units'][n]['aboard']}: passengers on helicopters are out of communication [RULE 11.1.4 p.79]"
            )


def setup_open(s):
    """Open points before turn 1 of a mission with a planned assault: every unit is on a helicopter or left behind."""
    if not s.get("air_assault"):
        return []
    loose = [
        n
        for n, e in s["units"].items()
        if e.get("side") == "US" and not e.get("aboard") and not e.get("left_behind") and not e.get("vehicle")
    ]
    return (
        ["not on a helicopter: " + ", ".join(loose) + " (heli load <unit> <helicopter> | heli leave <unit>) [11.2.1]"]
        if loose
        else []
    )


def status_lines(s):
    out = []
    lz = lz_card(s)
    extra = sorted({h["area"] for h in s["helicopters"].values() if on_map(s, h["area"]) and h["area"] != lz})
    for area in (*AREAS, lz, *extra):
        names = ordered(s, [n for n, h in s["helicopters"].items() if h["area"] == area])
        if not names:
            continue
        parts = []
        for n in names:
            p = passengers(s, n)
            cap = s["helicopters"][n]["capacity"]
            if s["helicopters"][n].get("damaged"):
                parts.append(f"{n} [damaged]" + (": " + ", ".join(p) if p else ""))
                continue
            parts.append(f"{n} [{load(s, n)}/{cap}]" + (": " + ", ".join(p) if p else ""))
        out.append(f"{AREAS.get(area, 'Landing Zone ' + str(area))}: " + "; ".join(parts))
    loose = sorted(n for n, e in s["units"].items() if e.get("card") == "PZ" and not e.get("aboard"))
    if loose and not state.in_setup(s):
        out.append("In the Pick-Up Zone without a helicopter: " + ", ".join(loose) + " (heli load <unit> <helicopter>)")
    waiting = {
        n: h
        for n, h in s["helicopters"].items()
        if h["area"] == "PZ" and not h.get("returned") and (state.in_setup(s) or passengers(s, n))
    }
    plan = sorted({h["flight"] for h in waiting.values()})
    if plan:
        ref = {f: next(h for h in waiting.values() if h["flight"] == f) for f in plan}
        out.append("Plan: " + ", ".join(f"flight {f} leaves the PZ in turn {depart_turn(s, ref[f])}" for f in plan))
    return out


def _load(s, args, prot):
    rules.need(args, 2, USAGE)
    n, name = args[0], args[1]
    e, h = state.unit(s, n), _heli(s, name)
    if e["side"] != "US":
        raise rules.Violation("Friendly units only")
    if h["area"] not in ("PZ", "IN"):
        raise rules.Violation(f"{name} is not in the Pick-Up Zone or Inbound")
    free = h["capacity"] - load(s, name) + (state.steps(e) if e.get("aboard") == name else 0)
    if state.steps(e) > free:
        raise rules.Violation(
            f"{name} carries {h['capacity']} steps, {max(free, 0)} free; {n} has {state.steps(e)}"
            " (heli detach <squad> splits off a team) [RULE 11.2.1 p.79, Vehicle chart]"
        )
    place(s, n, h["area"])
    e["aboard"] = name
    e.pop("left_behind", None)
    prot.append(f"{n} on board {name} ({AREAS[h['area']]}, {load(s, name)}/{h['capacity']} steps)")


def _heli(s, name):
    if name not in s["helicopters"]:
        raise rules.Violation(f"No helicopter {name}; helicopters: " + ", ".join(sorted(s["helicopters"])))
    return s["helicopters"][name]


def _unload(s, args, prot, leave):
    rules.need(args, 1, USAGE)
    e = state.unit(s, args[0])
    e.pop("aboard", None)
    place(s, args[0], "PZ")
    if leave:
        e["left_behind"] = True
        prot.append(f"{args[0]} stays behind in the Pick-Up Zone and takes no part in the mission [11.2.1, CSR 4]")
    else:
        e.pop("left_behind", None)
        prot.append(f"{args[0]} off the helicopter, in the Pick-Up Zone")


def _detach(s, args, prot):
    """[RULE 11.2.1 p.79] The load plan may split a squad: one step leaves it as an Assault or Fire Team."""
    from . import commands

    rules.need(args, 1, USAGE)
    n = args[0]
    e = state.unit(s, n)
    o = options.parse_opts(args[1:])
    if e["type"] != "Squad" or state.steps(e) < 2:
        raise rules.Violation("heli detach: a squad with at least 2 steps [RULE 11.2.1 p.79]")
    team = commands.team_option(o, "Fire") + " Team"
    e["steps"] = state.steps(e) - 1
    new = commands.new_name(s, team, side="US", card=e.get("card"))
    s["units"][new] = combat.new_lat(e, team, n)
    s["units"][new]["status"] = []
    s["units"][new].pop("aboard", None)
    place(s, new, "PZ")
    if e.get("step_levels"):  # L777: pool bookkeeping only; the team has the level of its type, the squad keeps its own
        s["units"][new]["step_levels"] = [e["step_levels"].pop()]
    prot.append(f"{n} down to {e['steps']} steps, {new} detached for the load plan [11.2.1]")


def _plan(s, args, prot):
    rules.need(args, 2, USAGE)
    names = flight(s, args[0])
    if not args[1].isdigit() or int(args[1]) < 1:
        raise rules.Violation("heli depart <flight> <turn>")
    if any(s["helicopters"][n]["area"] != "PZ" for n in names):
        raise rules.Violation(f"Flight {args[0]} has left the Pick-Up Zone")
    s.setdefault("heli_depart", {})[str(args[0])] = int(args[1])
    prot.append(f"Flight {args[0]} leaves the Pick-Up Zone in turn {args[1]} [RULE 11.2.1 p.80]")


def secondary_lz(s, card_id, what):
    """[RULE 11.1.3 p.78, 4.2.1l] a Landing Zone other than the planned one: helicopter icon and coloured smoke."""
    c = state.card(s, card_id)
    if c.get("helicopter") and s.get("lz_without_smoke"):
        return  # L803: the mission asks for a Landing Zone but for no coloured smoke
    if not c.get("helicopter") or not set(c.get("pyro") or []) & set(rules.PYRO_COLOR):
        raise rules.Violation(
            f"{what}: {card_id} needs a helicopter icon and coloured smoke this turn (pyro <unit> <colour>, order "
            "4.2.1l) [RULE 11.1.3 p.78]"
        )


def _order(s, args, prot, what):
    rules.need(args, 1, USAGE)
    o = options.parse_opts(args[1:])
    need = {"loiter": {"IN"}, "abort": {"LOITER"}, "land": {"IN", "LOITER"}}[what]
    names = [n for n in flight(s, args[0]) if s["helicopters"][n]["area"] in need]  # the part of it in the air
    if not names:
        raise rules.Violation(
            f"heli {what}: no helicopter of flight {args[0]} is in " + " or ".join(AREAS[a] for a in sorted(need))
            + " [RULE 11.1.2 p.78]"
        )  # fmt: skip
    dest = o.get("--lz") if what == "land" else None
    if dest and dest != lz_card(s):
        secondary_lz(s, dest, f"heli land {args[0]} --lz={dest}")
    for n in names:
        h = s["helicopters"][n]
        h.pop("lz", None)
        if what == "land":
            h.pop("order", None)
            if dest and dest != lz_card(s):
                h["lz"] = dest
        else:
            h["order"] = what
    text = {
        "loiter": "to the Loiter box instead of the Landing Zone",
        "abort": "from Loiter to Outbound",
        "land": f"lands on the Secondary LZ {dest}" if dest and dest != lz_card(s) else "lands as planned",
    }[what]
    prot.append(f"Flight {args[0]}: {text} in the next Vehicle Movement Phase [RULE 11.1.2 p.78]")


def cmd_heli(s, args):
    if not active(s):
        raise rules.Violation("This mission has no transport helicopters")
    sub = args[0] if args else "status"
    if sub == "status":
        for line in status_lines(s):
            print("- " + line)
        return
    prot = []
    if sub in ("load", "unload", "leave", "detach", "depart"):
        reload = sub == "load" and len(args) > 2 and s["units"].get(args[1], {}).get("card") == "PZ"
        if not state.in_setup(s) and sub != "depart" and not reload:
            raise rules.Violation(f"heli {sub}: only before turn 1 starts [RULE 11.2.1 p.79]")
        if reload and not state.in_setup(s) and _heli(s, args[2])["area"] != "PZ":
            raise rules.Violation(f"{args[2]} is not in the Pick-Up Zone: during the mission troops board only there")
        {
            "load": _load,
            "unload": lambda s, a, p: _unload(s, a, p, False),
            "leave": lambda s, a, p: _unload(s, a, p, True),
            "detach": _detach,
            "depart": _plan,
        }[sub](s, args[1:], prot)
    elif sub in ("loiter", "abort", "land"):
        _order(s, args[1:], prot, sub)
    elif sub == "activate":
        _activate(s, args[1:], prot)
    elif sub == "result":
        _result(s, args[1:], prot)
    else:
        raise rules.Violation(USAGE)
    state.save_state(s, "Helicopters: " + "; ".join(prot), "11.1 p.77, 11.2 p.79")
    briefing.print_board(prot, s)


def under_fire(s, lz):
    """(VOF on the card, AT capable enemy units with LOS): a landing there is 'under fire' (11.1.5)."""
    from . import vehicles

    shooters = sorted(
        n
        for n, e in s["units"].items()
        if e.get("side") == "Enemy"
        and e.get("card")
        and vehicles.at_capable(e)
        and not state.in_deep_bunker(e)  # no fire from a Deep Bunker (CSR 6)
        and not vehicles.exposed_no_fire(e)
        and vehicles.line_of_fire(s, e, lz) is not None  # L782: LOS and a gunnery value at that range
    )
    return bool(fire.any_vof(s, lz)), shooters


def check_held(s):
    """Helicopters that landed under fire block the phase until their result is booked (11.1.5)."""
    held = [n for n, h in (s.get("helicopters") or {}).items() if h.get("holding") or h.get("leaving")]
    if held:
        raise rules.Violation(
            "First book the fire on the helicopters on the Landing Zone: heli result <helicopter> "
            + "|".join(RESULTS)
            + " for "
            + ", ".join(ordered(s, held))
            + " [RULE 11.1.5 p.79]"
        )
    crew = [n for n, e in s["units"].items() if e.get("crew_hit_open")]
    if crew:
        raise rules.Violation(
            "The teams from the crash-landed helicopter still need their HIT: "
            + ", ".join(f'fof.py hit "{n}" HIT <letters>' for n in crew)
            + " [RULE 10.7 p.74]"
        )


def _shooter_text(s, n, lz):
    from . import vehicles

    e = s["units"][n]
    w = vehicles.weapon(e)
    return f"{n}: {w} {vehicles.gunnery(w, geometry.distance(s, e['card'], lz)):+d}"


def _watch_landing(s, lz, prot):
    """[RULE 11.1.5 p.79] landing under fire is resolved by hand; the line names the steps and the values."""
    vof, shooters = under_fire(s, lz)
    if vof or shooters:
        prot.append(
            f"WATCH helicopters under fire on {lz} [RULE 11.1.5 p.79]: (1) resolve the VOF on the card against each "
            "helicopter (10.5.3); (2) Reaction Fire of each AT capable unit in LOS"
            + (" (" + ", ".join(_shooter_text(s, n, lz) for n in shooters) + ")" if shooters else " (none now)")
            + ": gunnery value of the weapon at its range, defensive value UH-1 +0 / CH-47 -2, +1 for a moving "
            "target, G! weapons by 10.6.2; (3) book each helicopter: heli result <helicopter> "
            + "|".join(RESULTS)
            + " (ok = Missed; results for aircraft 10.7)"
        )


def _activate(s, args, prot):
    """[RULE 11.1.1 p.78] a helicopter in direct support moves on an Activate order of the CO HQ in each Command
    Phase; to land it needs a Landing Zone marked with coloured smoke (11.1.3)."""
    from . import commands

    rules.need(args, 1, USAGE)
    h = _heli(s, args[0])
    o = options.parse_opts(args[1:])
    co = s.get("co_hq")
    if not h.get("direct"):
        raise rules.Violation(f"{args[0]} flies the planned assault, it needs no Activate order [RULE 11.2 p.79]")
    if s.get("active_hq") != co:
        raise rules.Violation("Only the CO HQ activates a transport helicopter, in its own impulse [RULE 11.1.1 p.78]")
    if h.get("activated") == s["turn"]:
        raise rules.Violation(f"{args[0]} is already activated this turn")
    lz = o.get("--lz")
    if h["area"] in ("IN", "LOITER"):
        if not lz:
            raise rules.Violation(
                f"{args[0]} is about to land: --lz=<card with a helicopter icon"
                + ("" if s.get("lz_without_smoke") else " that shows coloured smoke this turn")
                + "> [RULE 11.1.1 p.78, 11.1.3 p.78]"
            )
        secondary_lz(s, lz, f"heli activate {args[0]} --lz={lz}")
        h["lz"] = lz
    commands.pay_commands(s, co, 1, "11.1.1 p.78")
    h["activated"] = s["turn"]
    prot.append(
        f"{co} activates {args[0]} (1 Command): "
        + {"PZ": "it loads and flies to Inbound", "IN": f"it lands on {lz}", "LOITER": f"it lands on {lz}"}.get(
            h["area"], "it takes off to Outbound"
        )
        + " in the Vehicle Movement Phase [RULE 11.1.1 p.78]"
    )


def resupply(s, ev, o, prot):
    """[Vietnam M1 MSR 2 p.19] Ammo Resupply: a UH-1 with four ammo points of one kind the player picks waits in
    the Pick-Up Zone; it flies once the CO HQ activates it."""
    kinds = sorted({e["ammo"]["type"] for e in s["units"].values() if e.get("side") == "US" and e.get("ammo")})
    kind = o.get("--ammo")
    if kind not in kinds:
        raise rules.Violation(f"Ammo Resupply: {ev.get('ammo', 4)} ammo of one type, --ammo={'|'.join(kinds)}")
    name = next(f"UH-1 R{i}" for i in range(1, 99) if f"UH-1 R{i}" not in s["helicopters"])
    s["helicopters"][name] = {
        "type": "UH-1", "flight": 0, "capacity": 3, "area": "PZ", "direct": True, "cargo": {kind: ev.get("ammo", 4)},
    }  # fmt: skip
    prot.append(
        f"Ammo Resupply: {name} with {ev.get('ammo', 4)} {kind} ammo in the Pick-Up Zone; each move needs an Activate "
        f'order of the CO HQ (heli activate "{name}"), the landing a Landing Zone '
        + ("with a helicopter icon, no smoke needed" if s.get("lz_without_smoke") else "under coloured smoke")
        + " [mission special rule, 11.1.1]"
    )


def _advance_direct(s, n, h, prot):
    """One step of a helicopter in direct support (11.1.1): in the air it has to move every turn."""
    active = h.get("activated") == s["turn"]
    if h["area"] == "OUT":
        h["area"] = "PZ"
        prot.append(f"{n}: Outbound to the Pick-Up Zone")
    elif h["area"] == "PZ":
        if active:
            h["area"] = "IN"
            prot.append(f"{n}: Pick-Up Zone to Inbound" + (", loaded" if h.get("cargo") else ""))
    elif h["area"] in ("IN", "LOITER"):
        if active and h.get("lz"):
            lz = h.pop("lz")
            h["area"] = lz
            if any(under_fire(s, lz)):  # L884 [RULE 11.1.5 p.79]: first the fire on it, then it unloads
                _watch_landing(s, lz, prot)
                h["holding"] = True
                prot.append(
                    f"{n} lands on {lz} under fire: its load stays on board until 'heli result \"{n}\" <result>'"
                )
            else:
                _drop_load(s, n, h, prot)
        else:
            h["area"] = "LOITER" if h["area"] == "IN" else "OUT"
            prot.append(f"{n}: no Landing Zone, to {AREAS[h['area']]} [RULE 11.1.1 p.78, 11.1.2 p.78]")
    elif fire.any_vof(s, h["area"]):  # L884 [RULE 11.1.5 p.79]: the VOF on the card once more at the take-off
        h["leaving"] = True
        prot.append(
            f"WATCH {n} takes off from {h['area']} under VOF [RULE 11.1.5 p.79]: resolve the VOF on the card against it "
            f'(10.5.3, defensive value UH-1 +0), then heli result "{n}" ' + "|".join(RESULTS)
        )
    else:
        _fly_out(s, n, h, prot)


def _drop_load(s, n, h, prot):
    """The load of a helicopter in direct support becomes an ammo marker on its card (11.1.1, 7.18.3)."""
    depot = state.card(s, h["area"]).setdefault("ammo", {})
    for kind, pts in (h.pop("cargo", None) or {}).items():
        depot[kind] = depot.get(kind, 0) + pts
        prot.append(f"{n} lands on {h['area']}: {pts} {kind} ammo dropped, ammo marker on the card [11.1.1, 7.18.3]")


def _fly_out(s, n, h, prot):
    """A helicopter in direct support picks up the casualties of its card and leaves."""
    from . import campaign

    c = state.card(s, h["area"])
    if c.get("casualties"):
        cas = c["casualties"]
        s["evacuated"] = s.get("evacuated", 0) + cas
        campaign.book_xp(s, cas * (campaign.xp_table(s, "evacuated") or 1), f"{cas} casualties flown out", prot)
        c["casualties"] = 0
        prot.append(f"{n} takes {cas} casualties from {h['area']}: evacuated [MSR 2]")
    prot.append(f"{n}: takes off from {h['area']} to Outbound")
    h.update(area="OUT", moved=s["turn"])


def _result(s, args, prot):
    """The AT Combat Result against a landed transport helicopter [RULE 10.7 p.74, the results for aircraft],
    resolved by hand with the WATCH line (10.5.4, 10.6); 'ok' = Missed or no fire: the troops unload."""
    from . import commands, vehicles

    rules.need(args, 2, USAGE)
    name, res = args[0], args[1]
    h = _heli(s, name)
    if res not in RESULTS:
        raise rules.Violation("heli result <helicopter> " + "|".join(RESULTS))
    lz = h["area"]
    if lz not in s["cards"] or state.card(s, lz).get("heli_area"):
        raise rules.Violation(f"{name} is not on a Landing Zone")
    # L789 [RULE 10.5.4 p.73, 10.6.2 p.74]: the units that made the Reaction Fire drawn by hand spend their shot
    # (ammunition is expended even when the grenade attempt fails) and are Moved/Fired
    for shooter in options.list_option(options.parse_opts(args[2:]), "--shooter"):
        e = state.unit(s, shooter)
        if e["side"] == "US" or not vehicles.at_capable(e):
            raise rules.Violation(f"--shooter={shooter}: not an AT-capable enemy unit")
        if not vehicles.moved_fired(e):
            vehicles.use_shot(s, shooter, e, prot)
            vehicles.finish_shooter(s, shooter, prot)
    if not (h.get("holding") or h.get("leaving")):
        raise rules.Violation(f"{name}: no fire to book (it neither landed nor takes off under fire)")
    h.pop("holding", None)
    leaving = h.pop("leaving", None)
    riders = passengers(s, name)
    if res == "ok" and h.get("direct"):
        (_fly_out if leaving else _drop_load)(s, name, h, prot)
    elif res == "ok" and leaving:
        _take_off(s, name)
        prot.append(f"{name}: takes off from {lz} to Outbound")
    elif res == "ok":
        landed = _disembark(s, name, lz, prot)
        fire.open_fire(s, prot, only=landed)
    elif res == "undamaged":
        h.update(area="LOITER", moved=s["turn"])
        for p in riders:
            place(s, p, "LOITER")
        if leaving and not riders:
            h["order"] = "abort"  # nothing to unload: from Loiter it flies on to Outbound
        prot.append(
            f"{name}: Aborted - Undamaged, to the Loiter box"
            + (" with its passengers" if riders else "; empty, it flies on to Outbound next turn")
            + " [RULE 10.7 p.75]"
        )
    elif res == "damaged":
        h.update(area="OUT", damaged=True, moved=s["turn"])
        for p in riders:
            place(s, p, "OUT")
        prot.append(
            f"{name}: Aborted - Damaged, to Outbound; next turn it lands in the Pick-Up Zone and stays, its "
            "passengers may fly in on another helicopter [RULE 10.7 p.74]"
        )
    else:
        c = state.card(s, lz)
        c["heli_wrecks"] = c.get("heli_wrecks", 0) + 1
        del s["helicopters"][name]
        if res == "crashed":
            smoke = (s.get("vehicle_values") or {}).get("burning_wreck_smoke", 1)
            c.setdefault("external", []).append(
                {"type": "Smoke", "value": smoke, "source": "Burning Wreck", "wreck": True}
            )
            steps = 0
            for p in riders:
                e = s["units"][p]
                e.pop("aboard")
                place(s, p, lz)
                combat.lose_items(e)  # L856: everything it carried is lost
                for _ in range(state.steps(e)):
                    combat.make_casualty(s, e, prot, p)
                    steps += 1
                combat.remove_from_play(s, p, prot, f"on board {name} when it crashed", as_casualty=True)
            c["casualties"] = c.get("casualties", 0) + h.get("crew", 1)  # the crew: a marker, not a company loss
            prot.append(
                f"{name}: Shot Down - Crashed: Burning Wreck marker on {lz} (smoke +{smoke}), {steps} passenger "
                f"step(s) and {h.get('crew', 1)} crew step(s) become Casualties; everything it carried is lost "
                "[RULE 10.7 p.74]"
            )
        else:
            cid = vehicles.add_wreck_cover(s, c, (s.get("vehicle_values") or {}).get("wreck_cover", 1))
            teams = []

            def team(template, origin, level=None):
                fn = commands.new_name(s, "Fire Team", side="US", card=lz)
                ft = combat.new_lat(template, "Fire Team", origin)
                ft.update(area=cid, status=[rules.EXPOSED], crew_hit_open=True)  # card: the template's, the LZ
                if level:
                    ft["experience"] = level
                s["units"][fn] = ft
                teams.append(fn)

            for p in riders:
                e = s["units"][p]
                e.pop("aboard")
                place(s, p, lz)
                levels = e.get("step_levels") or []
                for i in range(state.steps(e)):
                    team(e, p, levels[i] if i < len(levels) else None)
                combat.remove_from_play(s, p, prot, f"on board {name} when it crash-landed, now Fire Teams")
            crew = {"side": "US", "platoon": None, "experience": "Line", "card": lz, "vof_rating": "S", "range": "C"}
            for _ in range(h.get("crew", 1)):
                team(crew, name)
            prot.append(
                f"{name}: Shot Down - Auto Rotate/Crash Land: Wreck marker {cid} (cover) on {lz}; every crew and "
                f"passenger step is a generic Fire Team under the Wreck, Exposed: {', '.join(teams)}. Each takes a "
                "HIT now: draw one card per team and "
                + ", ".join(f'fof.py hit "{x}" HIT <letters>' for x in teams)
                + "; assets and carried Casualties lie on the card, ammunition is lost [RULE 10.7 p.74]"
            )
    if leaving and not any(x.get("leaving") for x in s["helicopters"].values()):
        _arrive(s, prot)  # the take-offs are settled: now the other helicopters move


def _disembark(s, name, lz, prot):
    """[RULE 10.2.2 p.71] Passengers that disembark are marked Exposed; what would exceed 16 steps on the card stays
    on board (11.2.1)."""
    landed, kept = [], []
    for n in passengers(s, name):
        e = s["units"][n]
        on_card = sum(state.steps(s["units"][x]) for x in state.units_on(s, lz, "US"))
        if on_card + state.steps(e) > CARD_STEPS:
            kept.append(n)
            continue
        e.pop("aboard")
        place(s, n, lz)
        e["target"] = None
        if rules.EXPOSED not in e["status"]:
            e["status"].append(rules.EXPOSED)
        landed.append(n)
    if landed:
        prot.append(f"{name} lands on {lz}: " + ", ".join(landed) + " disembark, each Exposed [RULE 10.2.2 p.71]")
    if kept:
        prot.append(
            f"{name}: " + ", ".join(kept) + f" stay on board, {lz} would exceed {CARD_STEPS} steps [RULE 11.2.1 p.80]"
        )
    return landed


def advance(s, prot):
    """The automatic helicopter movement at the start of the AT Combat & Vehicle Movement Phase (11.1.1, 11.2.2).
    Every helicopter moves once: the areas are emptied from the far end of the loop. A take-off under VOF holds the
    arrivals until its result is booked (11.1.5: the VOF on the card is resolved once more when the transports leave)."""
    if not active(s):
        return
    hs = s["helicopters"]
    check_held(s)
    turn, landed = s["turn"], []
    for n in ordered(s):
        if hs[n].get("direct"):
            _advance_direct(s, n, hs[n], prot)
            hs[n]["moved"] = turn
    for n in ordered(s):  # Outbound -> Pick-Up Zone: automatic, no activation needed
        if hs[n]["area"] == "OUT" and hs[n].get("moved") != turn:
            hs[n]["area"] = "PZ"
            hs[n]["returned"] = True
            for p in passengers(s, n):
                place(s, p, "PZ")
                if hs[n].get("damaged"):
                    s["units"][p].pop("aboard")  # its passengers get off there and may board another helicopter
            if hs[n].get("damaged"):
                hs[n]["capacity"] = 0
            hs[n]["moved"] = turn
            prot.append(f"{n}: Outbound to the Pick-Up Zone" + (" (troops stay on board)" if passengers(s, n) else ""))
    departing = ordered(s, [n for n in hs if on_map(s, hs[n]["area"]) and hs[n].get("moved") != turn])
    for n in departing:  # troops kept on board by the 16-step limit get off in the following Vehicle
        if passengers(s, n):  # Movement Phase (11.2.1), before the helicopter takes off
            landed += _disembark(s, n, hs[n]["area"], prot)
    # helicopters standing on a Landing Zone when the phase begins take off first (11.2.1)
    for k in sorted({hs[n]["area"] for n in departing}):
        names = [n for n in departing if hs[n]["area"] == k]
        if fire.any_vof(s, k):
            for n in names:
                hs[n]["leaving"] = True
            prot.append(
                f"WATCH {', '.join(names)} take off from {k} under VOF [RULE 11.1.5 p.79]: resolve the VOF on the "
                "card against each (10.5.3, defensive value UH-1 +0 / CH-47 -2), then book each one: heli result "
                "<helicopter> " + "|".join(RESULTS) + " (ok = Missed, it flies to Outbound). The other "
                "helicopters wait for these results"
            )
            continue
        for n in names:
            _take_off(s, n)
        prot.append(", ".join(names) + f": take off from {k} to Outbound")
    if landed:
        fire.open_fire(s, prot, only=landed)
    if not any(h.get("leaving") for h in hs.values()):
        _arrive(s, prot)


def _take_off(s, n):
    h = s["helicopters"][n]
    h.update(area="OUT", moved=s["turn"])
    for p in passengers(s, n):
        place(s, p, "OUT")


def _arrive(s, prot):
    """Second half of the helicopter movement: Inbound and Loiter to the Landing Zone, Pick-Up Zone to Inbound."""
    hs, lz, turn, landed = s["helicopters"], lz_card(s), s["turn"], []
    arriving = ordered(s, [n for n in hs if hs[n]["area"] in ("IN", "LOITER") and hs[n].get("moved") != turn])
    on_card = {}

    def stacked(k):  # vehicles and helicopter wrecks on a Landing Zone card (11.1.3, 10.7)
        if k not in on_card:
            on_card[k] = sum(1 for e in s["units"].values() if e.get("card") == k and e.get("vehicle"))
            on_card[k] += state.card(s, k).get("heli_wrecks", 0)
        return on_card[k]

    watched = set()
    for n in arriving:
        h = hs[n]
        order = h.pop("order", None)
        dest = h.pop("lz", None) or lz  # a flight sent to a Secondary LZ under coloured smoke (CSR 4, 11.1.3)
        if order == "abort" or (h["area"] == "LOITER" and (order == "loiter" or stacked(dest) >= LZ_VEHICLES)):
            target = "OUT"  # from Loiter only the LZ or Outbound (11.1.2)
        elif order == "loiter" or stacked(dest) >= LZ_VEHICLES:
            target = "LOITER"  # no room: the helicopters over the limit break off their landing (11.2.1)
        else:
            target = dest
        h.update(area=target, moved=turn)
        if target == dest:
            on_card[dest] += 1
            if any(under_fire(s, dest)):
                # [RULE 11.1.5 p.79] first the VOF on the card, then Reaction Fire, and only then the troops get off
                if dest not in watched:
                    _watch_landing(s, dest, prot)
                    watched.add(dest)
                h["holding"] = True
                prot.append(
                    f"{n} lands on {dest} under fire: troops stay on board until 'heli result \"{n}\" <result>'"
                )
            else:
                landed += _disembark(s, n, dest, prot)
        else:
            for p in passengers(s, n):
                place(s, p, target)
            prot.append(f"{n}: to {AREAS[target]}")
    for n in ordered(s):  # Pick-Up Zone -> Inbound: by plan, or again with troops still on board
        h = hs[n]
        if h["area"] != "PZ" or h.get("moved") == turn or not passengers(s, n):
            continue
        if h.get("returned") or turn >= depart_turn(s, h):
            h.update(area="IN", moved=turn)
            for p in passengers(s, n):
                place(s, p, "IN")
            prot.append(f"{n}: Pick-Up Zone to Inbound")
    if landed:
        fire.open_fire(s, prot, only=landed)
