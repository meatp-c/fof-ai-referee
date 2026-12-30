"""Higher HQ events, friendly and enemy (3.1, 3.4.1)."""

import copy

from . import briefing, campaign, combat, commands, comms, defense, enemy, fire, geometry, options, rules, state


def r_matches(area, r):
    if "-" in area:
        a, b = area.split("-")
        return int(a) <= r <= int(b)
    return r == int(area)


def find_event(s, item_list, r):
    for ev in item_list:
        for turns, rb in ev["r"].items():
            za, zb = (turns.split("-") + [turns])[:2]
            if int(za) <= s["turn"] <= int(zb) and r_matches(rb, r):
                return ev
    return None


def has_column(s, friend):
    """L836: does the mission's event table of that side have a column for the current turn? A table that ends
    before the last turn leaves the later turns without an event and without a draw."""
    tab = (s.get("event_tables") or {}).get("friendly" if friend else "enemy") or []
    return any(int((t.split("-") + [t])[0]) <= s["turn"] <= int((t.split("-") + [t])[1]) for ev in tab for t in ev["r"])


def cmd_heat(s, args):
    """[Naktong M1 p.17] heat <unit> yes|no: the Heat Casualties draw (R#1/4) of a unit just marked Exposed.
    also heat <unit> <R#/4 value 1-4>; 1 is the loss, 2-4 none (a read-off value was once taken for yes)."""
    if len(args) >= 2 and args[1] in ("1", "2", "3", "4"):
        args = [args[0], "yes" if args[1] == "1" else "no", *args[2:]]
    if len(args) < 2 or args[1] not in ("yes", "no"):
        raise rules.Violation('heat "<unit>" <R#/4 value 1-4>|yes|no (only R#/4 = 1 is a loss)')
    n = args[0]
    if n not in (s.get("heat_open") or []):
        raise rules.Violation(f"No Heat Casualties draw open for {n}")
    s["heat_open"].remove(n)
    if not s["heat_open"]:
        s.pop("heat_open")
    prot = []
    if args[1] == "yes" and n in s["units"]:
        combat.reduce_unit(s, n, "C", prot)
        if n in s["units"]:
            combat.last_step_conversion(s, n, prot, pin=False)  # a 2-step squad ends as a generic Fire Team
        fire.open_fire(s, prot)  # [RULE 6.1.1 p.39]: a new team (or a freed target) opens fire at once
        prot.insert(0, f"Heat Casualties: {n} loses one step (R#1/4) [Naktong M1 p.17]")
    else:
        prot.append(f"Heat Casualties: {n} without loss")
    state.save_state(s, "; ".join(prot), "Naktong M1 p.17")
    briefing.print_board(prot, s)


def planned_counter_attack(s):
    """(attempt, turn) if the attempt plan has a planned counter attack in this turn (attempt_plan.planned_counterattack)."""
    p = campaign.attempt_plan(s)
    t = p.get("planned_counterattack")
    if t and t == s["turn"]:
        return (s.get("campaign", {}).get("attempt", 1), t)
    return None


def bn_leader(s):
    return [n for n, e in s["units"].items() if e.get("level") == "BN" and e["side"] == "US"]


def cmd_event(s, args):
    """[RULE 3.1 p.15, 3.4.1 p.16] Action card: HQ radio symbol? Then a second card, R# on the mission's event table."""
    tab = s.get("event_tables")
    if not tab:
        raise rules.Violation("This mission has no event tables")
    event_seg = enemy.enemy_segments(s)[0]  # 3.4.1 offensive, 3.2.1 defensive
    if s["phase"] not in ("3.1", event_seg) or s["turn"] < 2:
        raise rules.Violation(
            f"Events only in 3.1 (Friendly) and {event_seg} (Enemy), from turn 2 on [RULE 3.1 p.15, 3.4.1 p.16]"
        )
    if s.get("events_done") == [s["turn"], s["phase"]]:
        raise rules.Violation("The event of this segment has already been resolved")
    friend = s["phase"] == "3.1"
    if not has_column(s, friend) and not (not friend and planned_counter_attack(s)):
        raise rules.Violation(
            f"The {'Friendly' if friend else 'Enemy'} Higher HQ Event table of this mission has no column for turn "
            f"{s['turn']}: no event, no draw; go on with 'phase next'"
        )
    if len(args) < 2:  # short input ('event no') gave a traceback
        raise rules.Violation("event <card no> yes <R#> [--who=..] | event <card no> no (card no unknown: ?)")
    num, icon = args[0], args[1]
    o = options.parse_opts(args[2:])
    prot = []
    planned = planned_counter_attack(s)
    if not friend and planned:
        # [Naktong M1 MSR 1 p.19] 'do not draw for an Enemy Higher HQ Event on Turn 7; it is automatically a Counter Attack'
        ev = next((x for x in tab["enemy"] if x["id"] == "counter_attack"), None)
        if ev is None:
            raise rules.Violation("Planned Counter Attack, but the enemy event table has no counter_attack entry")
        prot.append(f"No draw: Planned Counter Attack in attempt {planned[0]}, turn {planned[1]} [MSR 1]")
        enemy_event(s, ev, o, prot)
        icon = "planned"
    if icon == "planned":
        pass
    elif icon == "no":
        prot.append(
            f"Action card #{num} without HQ radio symbol: no {'Friendly' if friend else 'Enemy'} Higher HQ Event"
        )
    elif icon == "yes":
        if len(args) < 3 or args[2].startswith("--"):
            raise rules.Violation(
                f"HQ symbol: draw a second Action card, give R# column {tab.get('column', 10)}: event {num} yes <R#>"
            )
        r = rules.int_value(args[2], "R#")
        ev = find_event(s, tab["friendly" if friend else "enemy"], r)
        if ev is None:
            raise rules.Violation(f"R# {r} in turn {s['turn']} not in the table")
        prot.append(f"Action card #{num} with HQ symbol, R# {r}: {ev['text']}")
        (friendly_event if friend else enemy_event)(s, ev, o, prot)
    else:
        raise rules.Violation("event <cardno> yes <R#> | event <cardno> no")
    s["events_done"] = [s["turn"], s["phase"]]
    activity_note = fire.update_activity(s)
    if activity_note:
        prot.append(activity_note)
    state.save_state(s, "Event: " + "; ".join(prot), "3.1 p.15" if friend else f"{event_seg} p.16")
    briefing.print_board(prot, s)


def _friendly_situation_report(s, ev, o, prot, i):
    co = s.get("co_hq")
    n = ev.get("commands") or (3 if i == "situation_report" else 2)  # Heartbreak Ridge 'Comm Failure': 3 (L711)
    s["event_task"] = {"id": i, "commands": n, "turn": s["turn"], "star": ev.get("star")}
    if i == "comm_trouble":
        s["bn_unavailable"] = s["turn"]
        prot.append(f"BN HQ does not activate {co} this turn; {co} draws Initiative in 3.3.2a [4.1.1 p.19]")
    prot.append(
        f"{co} must spend its first {n} Commands on it; the tool deducts them at {co}'s first card draw"
        + state.open_reading(s, "U16_first_commands_with_saved")
        + "; no penalty if Commands are short [Normandy M1 p.18]"
    )


def _friendly_tank_support(s, ev, o, prot, i):
    # [Normandy M6 p.39] 'Enter a tank platoon (4 tanks + tank HQ) of M5s on to any cards of your choice on Row 1. Each has 5 ammo.'
    pool = s.get("event_supply", {}).get("tank_support", {})
    if not pool:
        prot.append("Tank Support: no tank platoon defined for this mission, event lapses")
        return
    cards = [x.strip() for x in (o.get("--place") or "").split(",") if x.strip()]
    row1 = geometry.first_card_row(s)
    if len(cards) == 1:
        cards = cards * len(pool)
    if len(cards) != len(pool):
        raise rules.Violation(
            f"Tank Support: --place=<card>[,<card>..] on row {row1}, one card for all or one per vehicle in this order: {', '.join(pool)} [Normandy M6 p.39]"
        )
    for k in cards:
        if state.card(s, k)["row"] != row1 or state.card(s, k).get("staging"):
            raise rules.Violation(f"{k} is not on row {row1} [Normandy M6 p.39]")
    for (n, d), k in zip(pool.items(), cards):
        e = copy.deepcopy(d)
        e.update(card=k, area="open", status=[], target=None)
        s["units"][n] = e
        if state.is_hq(e):
            s["commands"][n] = {"available": 0, "saved": 0, "activated": False, "done": False}
        prot.append(f"Tank Support: {n} ({e.get('vehicle')}, ammo {(e.get('ammo') or {}).get('points')}) enters on {k}")
    s["event_supply"]["tank_support"] = {}
    fire.open_fire(s, prot)


def _friendly_displacing(s, ev, o, prot, i):
    # artillery_displacing, cannon_displacing, mortar_displacing: the firing agency of the event is unavailable
    group = ev.get("groups") or ev.get("group", "15th FA")  # L737: one event may block several firing units
    s["fm_blocked"] = {"turn": s["turn"], "group": group}
    names = ", ".join(group) if isinstance(group, list) else group
    prot.append(f"{names} not available this turn (no Call for Fire)")


def _friendly_no_tank_support(s, ev, o, prot, i):
    """L737: Higher HQ Event 'No tank support this turn' (Tank Support Area, setup key tank_support)."""
    s["tank_support_blocked"] = s["turn"]
    prot.append("No tank support this turn: the tanks in the Tank Support Area do not answer a smoke signal")


def _friendly_checking_up(s, ev, o, prot, i):
    co = s.get("co_hq")
    who = {"Bde": "Rgt"}.get(o.get("--who"), o.get("--who"))  # one counter: Rgt/Bde Commander
    staff = {"Rgt": "Rgt Cmdr", "Bn": "Bn Cmdr", **(ev.get("staff") or {})}  # Vietnam: the brigade commander
    if who not in ("Rgt", "Bn"):
        raise rules.Violation(
            f"Checking Up: choose Higher HQ Staff by R#/2 ({staff['Rgt']} or {staff['Bn']}) and --who={staff['Rgt'].split()[0]}|Bn "
            "[mission event Checking Up, 4.1.1 p.18]"
        )
    if co not in s["units"]:
        prot.append(f"{co} not in play: event not possible, no event [3.1 p.15]")
        return
    name = staff[who]
    c = s["units"][co]
    s["units"][name] = {
        "type": "HQ",
        "level": "BN",
        "platoon": None,
        "side": "US",
        "experience": "Line",
        "card": c["card"],
        "area": c.get("area", "open"),
        "status": [],
        "steps": 1,
        "vof_rating": None,
        "range": "L",
        "target": None,
        "fire_team_side": True,
        "ft_vof": "S",
        "radio": [],
        "until_turn": s["turn"] + 1,
        "note": "Higher HQ Staff (Line, 4.1.1); no radio, activates the CO HQ only by Visual-Verbal (rules forum: 'BN HQ isn't equipped with a radio')",
    }
    s["commands"][name] = {"available": 0, "saved": 0, "activated": False, "done": False}
    prot.append(
        f"{name} on {c['card']} (with {co}) through turn {s['turn'] + 1}; BN HQ counts as 'on the map': in the BN HQ impulse {name} receives "
        f"{rules.MAX_PER_IMPULSE[s['sight']]} Commands and must activate {co} itself (communication required) [4.1.1 p.18/19]"
    )


def _friendly_trouble_flank(s, ev, o, prot, i):
    s["event_flank"] = {"id": i, "turn": s["turn"]}
    prot.append(
        f"No unit may move this turn onto a new row ahead of the foremost US unit (now row {state.us_front(s)})"
    )


def _friendly_company_ahead(s, ev, o, prot, i):
    if state.us_front(s) >= state.top_row(s):
        prot.append(f"already on row {state.top_row(s)}: event lapses [Normandy M1 p.18]")
        return
    if i == "screaming" and not any(c.get("pc") for c in s["cards"].values() if c["row"] == state.us_front(s) + 1):
        s.setdefault("_hints", []).append(
            "Screaming for Action: check whether a PC marker in the next row is reachable; otherwise the event lapses"
        )
    s["event_flank"] = {
        "id": i,
        "turn": s["turn"],
        "row": state.us_front(s),
        "star": ev.get("star"),
        "fulfilled": False,
    }
    prot.append(
        f"Mandatory (if Commands suffice): at least one unit onto a new row {state.us_front(s) + 1}"
        + (" with a PC marker" if i == "screaming" else "")
        + "; fulfilled = 1 Experience Point [Normandy M1 p.18]"
    )


def _friendly_hold_up(s, ev, o, prot, i):
    s["hold_up"] = s["turn"]
    prot.append("Hold up!: no friendly unit may move onto an unoccupied card this turn [Normandy M3 p.26]")


def _friendly_raining(s, ev, o, prot, i):
    s["weather"], s["weather_this_turn_only"] = 2, True
    geometry.update_visibility(s)
    prot.append(
        f"Rain marker: visibility +2 this turn (total {sum(geometry.light_weather(s)):+d}), Limited Visibility; no card counts as illuminated (9.2.1); remove in Clean Up [Normandy M3 p.26]"
    )


def _friendly_lost_dark(s, ev, o, prot, i):
    who, to_ = o.get("--who"), o.get("--to")
    with_ = campaign.patrol_units(s)
    if not who or not to_:
        raise rules.Violation(
            f"Lost in the Dark: choose a patrol unit by R# ({', '.join(with_)}), direction by R#8, --who=<unit> --to=<card> "
            "(if the card lies outside: first extend <row> <column> <type> and pc set <card> <letter of the row, row 5 = A>) [Normandy M3 p.26]"
        )
    if who not in with_:
        raise rules.Violation(f"{who} is not part of the patrol")
    state.card(s, to_)
    if not geometry.adjacent(s, s["units"][who]["card"], to_):
        raise rules.Violation(f"{to_} is not adjacent to {s['units'][who]['card']}")
    commands.move_unit(s, who, to_, "open", True, prot)
    prot.append("Lost in the Dark: unit moved one card in a random direction and Exposed [Normandy M3 p.26]")


def _friendly_screaming_route(s, ev, o, prot, i):
    objectives = s.get("objectives", {})
    idx = campaign.patrol(s).get("route_index", 0)
    if idx >= 4:
        prot.append("All four Route Points visited: event lapses [Normandy M3 p.26]")
        return
    s["event_route"] = {
        "turn": s["turn"],
        "target": objectives.get("route", {}).get(str(idx + 1)),
        "star": ev.get("star"),
        "fulfilled": False,
    }
    prot.append(
        f"Mandatory (if Commands suffice): at least one unit toward Route Point {idx + 1} ({s['event_route']['target']}); fulfilled = 1 Experience Point [Normandy M3 p.26]"
    )


def cleared_cards(s):
    return sorted(
        k for k, c in s["cards"].items() if not c.get("staging") and not c.get("outside") and campaign.is_cleared(s, k)
    )


def _friendly_wants_progress(s, ev, o, prot, i):
    """[Vietnam M1 p.18] The two battalion events that demand one or two newly cleared cards in this turn. Checked in
    Clean Up (progress_end)."""
    need = int(ev.get("clear_cards", 1))
    s["event_progress"] = {"turn": s["turn"], "need": need, "before": cleared_cards(s), "star": bool(ev.get("star"))}
    prot.append(
        f"Mandatory: clear {need} new card{'s' if need > 1 else ''} this turn; fulfilled = 1 Experience Point, no "
        "penalty otherwise [mission Higher HQ Events]"
    )


def progress_end(s, prot):
    """Clean Up: the cards newly Cleared this turn against the Battalion's demand."""
    ep = s.pop("event_progress", None)
    if not isinstance(ep, dict) or ep.get("turn") != s["turn"]:
        return
    new = [k for k in cleared_cards(s) if k not in ep["before"]]
    if len(new) >= ep["need"]:
        prot.append(f"Battalion's demand met ({', '.join(new)} cleared this turn)")
        if ep.get("star"):
            campaign.book_xp(
                s, campaign.xp_table(s, "hq_event_star") or 1, "HQ event completed (new cards cleared)", prot
            )
    else:
        prot.append(f"Battalion's demand not met ({len(new)} of {ep['need']} new cards cleared): no Experience Point")


def _friendly_resupply_helicopter(s, ev, o, prot, i):
    from . import helicopter

    helicopter.resupply(s, ev, o, prot)


def _friendly_heat(s, ev, o, prot, i):
    # [Naktong M1 p.17] 'Until the end of next turn, each time a unit is marked Exposed, draw a card; on R#1/4,
    # remove 1 step from the unit as a casualty. Ignore during Rain.'
    if (s.get("weather") or 0) >= 2:
        prot.append("Heat Casualties: ignored during Rain [Naktong M1 p.17]")
        return
    s["heat"] = {"until_turn": s["turn"] + 1}
    prot.append(
        f"Heat Casualties through turn {s['turn'] + 1}: every time a friendly unit is marked Exposed, draw a card, R#/4 = 1 (only 1) = 1 step Casualty (fof.py heat <unit> <R#/4>) [Naktong M1 p.17]"
    )


def _friendly_units_enter(s, ev, o, prot, i):
    # [Naktong M1 p.17] '.50 cal HMG Team: Place a .50 cal HMG team with 6 ammo in the Staging Area under the
    # command of the HMG HQ. It remains until the end of the current Attempt'
    pool = s.get("event_supply", {}).get(ev["supply"], {})
    if not pool:
        prot.append(f"{ev['text'].split(':')[0]}: unit already in play or not available, event lapses")
        return
    k = o.get("--place")
    if not k or not state.card(s, k).get(ev.get("place", "staging")):
        raise rules.Violation(f"--place=<card of the Staging Area> [{ev.get('source', 'mission event')}]")
    for n, d in pool.items():
        e = copy.deepcopy(d)
        e.update(card=k, area="open", status=[], target=None, attempt_only=ev["supply"])
        s["units"][n] = e
        prot.append(
            f"{n} enters on {k}" + (f" ({e['ammo']['points']} {e['ammo']['type']} ammo)" if e.get("ammo") else "")
        )
    s["event_supply"][ev["supply"]] = {}
    fire.open_fire(s, prot)


def _friendly_flank_pinned(s, ev, o, prot, i):
    """L697 [Naktong M6 p.38] 'Flank Company Pinned Down: Randomly add a column to the left or right and shift your
    boundary on that side to include the new column. Add PC markers appropriate to each row. (These count towards
    the mission objectives to clear rows 1 & 2).'"""
    side = str(o.get("--side") or "").lower()
    if side not in ("left", "right"):
        raise rules.Violation(
            "Flank Company Pinned Down: draw the side, R# column 2 (1 = left, 2 = right), and repeat with "
            "--side=left|right [Naktong M6 p.38]"
        )
    inside = {k: c for k, c in s["cards"].items() if not c.get("staging") and not c.get("outside")}
    cols = [c["column"] for c in inside.values()]
    col = (min(cols) - 1) if side == "left" else (max(cols) + 1)
    if not 0 <= col <= 9:
        raise rules.Violation(f"Column {col}: card ids are not unique beyond columns 0 to 9; not supported")
    start = s.setdefault("pc_start", {})
    new, kept = [], []
    for r in sorted({c["row"] for c in inside.values()}):
        row = [k for k, c in inside.items() if c["row"] == r]
        letters = [start[k] for k in row if start.get(k)]
        letter = max(set(letters), key=letters.count) if letters else None  # the PC letter of the row, if it has one
        k = state.card_id(r, col)
        if k in s["cards"]:  # a card placed there for an enemy package comes inside the boundary
            s["cards"][k].pop("outside", None)
            kept.append(k)
        else:
            s["cards"][k] = {
                "terrain": None, "cc": None, "cover_max": None, "cover_draw": None, "edges": None,
                "elevation": inside[min(row, key=lambda x: abs(inside[x]["column"] - col))].get("elevation", 1),
                "cover": [], "external": [], "assets": [], "ammo": {}, "pc": None, "row": r, "column": col,
            }  # fmt: skip
            new.append(k)
        if letter:  # counts for Cleared even where an enemy unit already sits and no marker goes down [1.2.7]
            start[k] = letter
            if not state.units_on(s, k):
                s["cards"][k]["pc"] = letter
    staging = [c for c in s["cards"].values() if c.get("staging")]
    if staging:
        s["cards"][f"S{col}"] = {
            "terrain": "Staging Area", "row": staging[0]["row"], "column": col, "staging": True, "cc": 0,
            "cover": [], "external": [], "assets": [], "ammo": {}, "pc": None,
        }  # fmt: skip
    prot.append(
        f"New column {col} on the {side}, the {side} boundary now includes it: cards "
        + ", ".join(f"{k} (PC {s['cards'][k]['pc']})" if s["cards"][k].get("pc") else k for k in new + kept)
        + (f"; {', '.join(kept)} lay there already" if kept else "")
        + (f"; Staging Area card S{col}" if staging else "")
        + "; these cards count for the rows to clear"
    )
    if new:
        prot.append(
            "Draw a Terrain card for each new card and book it: "
            + ", ".join(f"fof.py terrain {k} #<card number>" for k in new)
            + " (a row that lies on Hill cards by the map setup: add --hill=1)"
        )


def occupation(s):
    """(US-occupied, enemy-occupied, jointly-occupied) map cards [RULE 1.2 'the card can be friendly-occupied,
    enemy-occupied or jointly-occupied']; the event texts of Heartbreak Ridge use these terms (rules forum, K85:
    a jointly-occupied card is not a US-occupied card). Staging Area cards are not map cards (reading U17)."""
    us = {e["card"] for e in s["units"].values() if e["side"] == "US" and e.get("card") in s["cards"]}
    en = {e["card"] for e in s["units"].values() if e["side"] == "Enemy" and e.get("card") in s["cards"]}
    us = {k for k in us if not s["cards"][k].get("staging")}
    return sorted(us - en), sorted(en - us), sorted(us & en)


def _friendly_ammo_drop(s, ev, o, prot, i):
    """L711 [Heartbreak Ridge M1 p.16] 'Machine Gun Ammo: 4 MG Ammo are dropped in the Staging Area. Place on a card
    of your choice.' / 'RCL/Bazooka Ammo: 2 RCL and 2 Rocket Ammo are dropped in the Staging Area. Place on any cards
    of your choice.' ev['drop'] = {ammo type: points}."""
    drop = ev["drop"]
    cards = options.list_option(o, "--place")
    if len(cards) == 1:
        cards = cards * len(drop)
    if len(cards) != len(drop) or any(k not in s["cards"] or not s["cards"][k].get("staging") for k in cards):
        raise rules.Violation(
            f"{ev['text'].split(':')[0]}: --place=<Staging Area card>"
            + (f"[,<card>] (one card for all, or one per type in the order {', '.join(drop)})" if len(drop) > 1 else "")
            + f" [{ev.get('source', 'mission event')}]"
        )
    for (type_, n), k in zip(drop.items(), cards):
        depot = state.card(s, k).setdefault("ammo", {})
        depot[type_] = depot.get(type_, 0) + n
        prot.append(f"{n} {type_} ammo dropped on {k}: ammo marker on the card, pick it up with 4.2.2h [7.18.3 p.61]")


def _friendly_hot_coffee(s, ev, o, prot, i):
    """L711 [Heartbreak Ridge M1 p.16] 'Hot Coffee!: Any 2 or 3 LAT Steps in the Staging Area reform into a squad, if a
    squad is available to reform.' The squad comes back as in 6.5.2 (its own counter, experience from the teams)."""
    lats = [
        n
        for n, e in s["units"].items()
        if e["side"] == "US"
        and state.is_lat(e)
        and e.get("card") in s["cards"]
        and s["cards"][e["card"]].get("staging")
    ]
    squads = [
        n for n in s.get("removed_from_play", []) if (s.get("setup_units", {}).get(n) or {}).get("type") == "Squad"
    ]
    if len(lats) < 2 or not squads:
        prot.append(
            f"Hot Coffee: no effect ({len(lats)} LAT step(s) in the Staging Area, "
            f"{len(squads)} squad(s) available to reform)"
        )
        return
    sq = options.text_opt(o, "--squad") if o.get("--squad") else None
    teams = options.list_option(o, "--from")
    most = min(3, (s.get("setup_units", {}).get(sq) or {}).get("steps", 3)) if sq else 3
    if (
        sq not in squads
        or not 2 <= len(teams) <= most
        or len(set(teams)) != len(teams)
        or any(t not in lats for t in teams)
    ):
        raise rules.Violation(
            f"Hot Coffee: --squad=<{'|'.join(squads)}> --from=<2 or 3 of: {', '.join(lats)}> "
            f"[{ev.get('source', 'mission event')}]"
        )
    kat = bool(s["setup_units"][sq].get("katusa"))
    if any(bool(s["units"][t].get("katusa")) != kat for t in teams):
        raise rules.Violation(f"Hot Coffee {sq}: {rules.KATUSA_MIX} [{rules.KATUSA_REF}]")
    level = (
        campaign.experience_from_steps([rules.lat_experience(s["units"][t]["type"], s["units"][t]) for t in teams])
        or "Green"
    )
    first = s["units"][teams[0]]
    orig = copy.deepcopy(s["setup_units"][sq])
    for k in ("assets", "radio", "ammo", "skills", "grenade", "concentrated"):
        orig.pop(k, None)
    s["removed_from_play"].remove(sq)
    s["units"][sq] = {
        **orig, "experience": level, "card": first["card"], "area": "open", "status": [], "steps": len(teams),
        "target": None,
    }  # fmt: skip
    for t in teams:
        combat.remove_from_play(s, t, prot, f"reformed into {sq} (Hot Coffee)", successor=sq)
    prot.append(
        f"{sq} back in play on {first['card']} with {len(teams)} steps, experience {level} (Multi-Step Unit Experience "
        "Chart from the teams) [6.5.2 p.49]"
    )


def _friendly_working_party(s, ev, o, prot, i):
    """L711 [Heartbreak Ridge M1 p.16] 'Working Party: Detach 2 non-paralyzed steps from the company for the rest of
    the mission. Place them on the Command Display. They can be used for reconstitution at their original Experience
    Level at the end of the mission.' Kept like guard steps (8.15): they return between missions."""
    who = options.list_option(o, "--who")
    pool = [
        n
        for n, e in s["units"].items()
        if e["side"] == "US" and e["type"] != "Paralyzed Team" and not e.get("vehicle") and not e.get("attachment")
    ]
    n_steps = ev.get("steps", 2)
    counts = {n: who.count(n) for n in who}
    if len(who) != n_steps or any(n not in pool or c > state.steps(s["units"][n]) for n, c in counts.items()):
        raise rules.Violation(
            f"Working Party: --who=<unit>,<unit> ({n_steps} steps of the company, no Paralyzed Team; a unit named twice "
            f"gives two steps) [{ev.get('source', 'mission event')}]"
        )
    team = {"fire": "Fire", "assault": "Assault"}.get(str(o.get("--team") or "fire").lower())
    if team is None:
        raise rules.Violation("--team=fire|assault (what the last step of a reduced squad becomes) [6.5.2 p.49]")
    level = {n: s["units"][n].get("experience") for n in counts}  # the original level, before a squad breaks down
    for orig in who:
        n = orig
        if n not in s["units"]:  # its last step became a team under a new name
            n = next(m for m, e in s["units"].items() if e.get("origin") == orig)
        e = s["units"][n]
        s.setdefault("guards", []).append(
            {
                "unit": orig,
                "experience": level[orig],
                "card": e["card"],
                "turn": s["turn"],
                "prisoners": [],
                "reason": "Working Party",
            }  # fmt: skip
        )
        prot.append(
            f"{n}: one step ({level[orig]}) to the Working Party, on the Command Display until the end of the "
            "mission; returns at this Experience Level"
        )
        if state.steps(e) > 1:
            commands.hand_over_step(s, n, prot, team)
        else:
            combat.remove_from_play(s, n, prot, "detached to the Working Party")
    fire.open_fire(s, prot)


def _friendly_keep_pushing(s, ev, o, prot, i):
    """L711 [Heartbreak Ridge M1 p.16] 'Keep Pushing: Move LOA up 1 row, extending the map at the same elevation,
    place PC A markers in the new row. Add a Secondary Objective (worth 5 Experience Points if Secured) to Column 2.
    Redraw if this event has already occurred.'"""
    if s.get("keep_pushing"):
        raise rules.Violation(
            f"Keep Pushing has already occurred (turn {s['keep_pushing']}): redraw the event, a new R# "
            f"[{ev.get('source', 'mission event')}]"
        )
    inside = {k: c for k, c in s["cards"].items() if not c.get("staging") and not c.get("outside")}
    sec_col = ev.get("secondary_column", 2)
    if sec_col == "random":
        # L746 [Heartbreak Ridge M5 p.32]: the Secondary Objective goes to a random column
        cols = sorted({c["column"] for c in inside.values()})
        sec_col = options.int_opt(o, "--column", "Keep Pushing --column")
        if sec_col not in cols:
            raise rules.Violation(
                f"Keep Pushing: the Secondary Objective goes to one random column: draw an R# in column {len(cols)} "
                f"and add --column=<{'|'.join(str(c) for c in cols)}> [{ev.get('source', 'mission event')}]"
            )
    r = max(c["row"] for c in inside.values()) + 1
    start = s.setdefault("pc_start", {})
    new, kept = [], []
    for col in sorted({c["column"] for c in inside.values()}):
        k = state.card_id(r, col)
        if k in s["cards"]:  # a card placed there for an enemy package comes inside the boundary
            s["cards"][k].pop("outside", None)
            kept.append(k)
        else:
            below = geometry.card_at(s, r - 1, col)
            s["cards"][k] = {
                "terrain": None, "cc": None, "cover_max": None, "cover_draw": None, "edges": None,
                "elevation": (s.get("card_elevation") or {}).get(k) or s["cards"][below].get("elevation", 1),
                "cover": [], "external": [], "assets": [], "ammo": {}, "pc": None, "row": r, "column": col,
            }  # fmt: skip
            new.append(k)
        start[k] = "A"
        if not state.units_on(s, k):  # no marker where an enemy unit already sits [1.2.7]; the card still counts
            s["cards"][k]["pc"] = "A"
    sec = None  # L721: the event of Mission 2 (p.20) adds the row without a Secondary Objective ("secondary_column": null)
    if sec_col is not None:
        sec = state.card_id(r, sec_col)
        s.setdefault("objectives", {})["secondary"] = sec
    s["keep_pushing"] = s["turn"]
    s["loa"] = f"above row {r}"
    if s.get("extend_front_rows") is not None:
        s["extend_front_rows"] = 0  # the one row of CSR 3 is now part of the map
    prot.append(
        f"LOA up one row: new row {r} with PC A markers: "
        + ", ".join(f"{k} (PC A)" if s["cards"][k].get("pc") else f"{k} (enemy there, no marker)" for k in new + kept)
        + (f"; {', '.join(kept)} lay there already" if kept else "")
        + (
            f"; Secondary Objective on {sec} ({campaign.xp_table(s, 'secondary') or 5} Experience Points if Secured)"
            if sec
            else ""
        )
    )
    if new:
        prot.append(
            "Draw a Terrain card for each new card (same elevation as the row below) and book it: "
            + ", ".join(f"fof.py terrain {k} #<card number>" for k in new)
            + (f" ({ev['terrain_note']})" if ev.get("terrain_note") else "")
        )


def _friendly_counter_battery(s, ev, o, prot, i):
    """L711 [Heartbreak Ridge M1 p.16] 'Counter Battery Fire: Remove all NKPA Arty Spotters and Heavy Mortar
    Spotters.'"""
    types_ = ev.get("types", ["Arty Spotter", "Hvy Mtr Spotter"])
    gone = [
        n for n, e in s["units"].items() if e["side"] == "Enemy" and e.get("type_name") in types_ and e.get("spotter")
    ]
    for n in gone:
        enemy.remove_spotter(s, n, prot, "Counter Battery Fire")
    if not gone:
        prot.append("Counter Battery Fire: no Arty Spotter or Heavy Mortar Spotter on the map")
    fire.open_fire(s, prot)


def _friendly_ammo_resupply(s, ev, o, prot, i):
    s["event_ammo"] = s["turn"]
    prot.append(
        "Four ammo of one type onto a card of mission row 1 of your choice: fof.py ammo depot <card> MG|MTR|RKT 4 [Normandy M1 p.18]"
    )


def _friendly_attack_helicopters(s, ev, o, prot, i):
    """L803 [RULE 10.8.5 p.76]: one flight of Attack Helicopters becomes available for a Call for Fire like an Air
    Strike (mark needed)."""
    agency = ev.get("agency", "Attack Helicopters")
    s.setdefault("fire_missions", {})[agency] = s["fire_missions"].get(agency, 0) + ev.get("missions", 1)
    prot.append(
        f"{agency}: one flight is available; call it like an Air Strike (mark first, 7.16.2 G), a successful call may "
        "name one adjacent card with --second=<card>; the flight attacks again next turn and leaves. By hand: Reaction "
        "Fire against the helicopters and their loss (10.5.4, 10.7) [10.8.5 p.76]"
    )


FRIENDLY_EVENTS = (
    (lambda i, ev: i in ("situation_report", "comm_trouble"), _friendly_situation_report),
    (lambda i, ev: i == "tank_support", _friendly_tank_support),
    (lambda i, ev: i.endswith("_displacing"), _friendly_displacing),
    (lambda i, ev: i == "no_tank_support", _friendly_no_tank_support),
    (lambda i, ev: i == "checking_up", _friendly_checking_up),
    (lambda i, ev: i == "trouble_flank", _friendly_trouble_flank),
    (lambda i, ev: i == "flank_pinned", _friendly_flank_pinned),
    (lambda i, ev: i in ("company_ahead", "screaming"), _friendly_company_ahead),
    (lambda i, ev: i == "hold_up", _friendly_hold_up),
    (lambda i, ev: i == "raining", _friendly_raining),
    (lambda i, ev: i == "lost_dark", _friendly_lost_dark),
    (lambda i, ev: i == "screaming_route", _friendly_screaming_route),
    (lambda i, ev: i == "heat", _friendly_heat),
    (lambda i, ev: ev.get("supply"), _friendly_units_enter),
    (lambda i, ev: ev.get("drop"), _friendly_ammo_drop),
    (lambda i, ev: i == "hot_coffee", _friendly_hot_coffee),
    (lambda i, ev: i == "working_party", _friendly_working_party),
    (lambda i, ev: i == "keep_pushing", _friendly_keep_pushing),
    (lambda i, ev: i == "counter_battery", _friendly_counter_battery),
    (lambda i, ev: i == "ammo_resupply", _friendly_ammo_resupply),
    (lambda i, ev: i == "flanks_open", lambda s, ev, o, prot, i: defense.flanks_open(s, prot)),
    (lambda i, ev: i == "wants_progress", _friendly_wants_progress),
    (lambda i, ev: i == "resupply_helicopter", _friendly_resupply_helicopter),
    (lambda i, ev: i == "attack_helicopters", _friendly_attack_helicopters),
)


def friendly_event(s, ev, o, prot):
    """Dispatch to the handler of the event id (FRIENDLY_EVENTS); one function per event."""
    i = ev["id"]
    for match, handler in FRIENDLY_EVENTS:
        if match(i, ev):
            return handler(s, ev, o, prot, i)
    raise rules.Violation(f"Friendly event id '{i}' is not implemented; nothing booked (L277)")


def _enemy_evacuate(s, ev, o, prot, i, without_us):
    cards = list(without_us)
    if ev.get("joint"):
        # L712 [Heartbreak Ridge M1 p.16 'All casualties in non-US occupied cards are removed'; rules forum, K85]: a
        # jointly-occupied card is not a US-occupied card, its casualties go as well
        cards += occupation(s)[2]
    for k in cards:
        c = s["cards"][k]
        if c.get("casualties_enemy"):
            prot.append(f"{k}: {c['casualties_enemy']} enemy Casualties removed")
            campaign.xp_uncaptured(s, c["casualties_enemy"], k, prot)
            c["casualties_enemy"] = 0


def _enemy_displace(s, ev, o, prot, i, without_us):
    test = {
        "displace_mortars": state.is_mortar,
        "displace_leaders": lambda e: bool(e.get("leader")),
        # L851: the mission may name the counter types (Vietnam 'VC MG Team'); otherwise German HMG, NKPA HMG
        "displace_hmgs": lambda e: (
            e.get("type_name") in ev["types"] if ev.get("types") else "HMG" in (e.get("type_name") or "")
        ),
    }[i]
    for n, e in list(s["units"].items()):
        if e["side"] == "Enemy" and e["card"] in without_us and test(e):
            enemy.remove_enemy(s, n, prot, reason=ev["text"].split(":")[0])
    if len(prot) == 1:
        prot.append("no affected unit on a card without US troops")


def _enemy_displace_tanks(s, ev, o, prot, i, without_us):
    # [Naktong M1 p.18] 'Displace Tanks: Remove all tanks.'
    for n, e in list(s["units"].items()):
        if e["side"] == "Enemy" and e.get("vehicle"):
            enemy.remove_enemy(s, n, prot, reason="Displace Tanks")
    if len(prot) == 1:
        prot.append("no enemy tank on the map")


def _enemy_rally(s, ev, o, prot, i, without_us):
    for n, e in s["units"].items():
        if e["side"] != "Enemy" or not (state.pinned(e) or state.is_lat(e) or state.fire_team_side(e)):
            continue
        if e.get("on_board"):  # [Naktong M4 MSR 2] no actions from Events while mounted in a truck
            continue
        # L859 [RULE 8.6.2 p.66]: only a unit that acts or attempts something loses its Activity Check
        if not state.pinned(e) and (e["type"] == "Assault Team" or (state.fire_team_side(e) and e.get("ooa_flip"))):
            prot.append(
                f"{n}: Assault Team is already the highest LAT, no upgrade [6.5.1 'Rallying Generic LATs', L165]"
                if e["type"] == "Assault Team"
                else f"{n} stays on its Fire Team side: Out of Ammo, only resupply flips it back [7.18.2, L228]"
            )
            continue
        s["event_units"].append(n)  # no Activity Check in the check segment (prepare_enemy_check)
        if fire.vof_against(s, e["card"], "Enemy") is None:
            if state.pinned(e):
                e["status"].remove(rules.PINNED)
                prot.append(f"{n}: Pinned removed (no VOF, automatic) [6.5.1]")
            elif state.is_lat(e) and e["type"] in ("Paralyzed Team", "Litter Team", "Fire Team"):
                nearest = {
                    "Paralyzed Team": "Litter Team",
                    "Litter Team": "Fire Team",
                    "Fire Team": "Assault Team",
                }[e["type"]]
                e["type"] = nearest
                combat.set_lat_values(e, nearest)
                prot.append(f"{n} becomes {nearest} (no VOF, automatic) [6.5.1]")
            elif state.fire_team_side(e):
                e["status"].remove(rules.FIRE_TEAM_SIDE)
                prot.append(f"{n}: back to the front side (no VOF) [4.2.3f]")
        else:
            s.setdefault("rally_open", []).append(n)
            lead = enemy.leader_cards(s, e)
            prot.append(
                f'{n}: Rally under VOF: {comms.enemy_rally_cards(e)[0] + lead} cards (base 2, experience {e.get("experience")}{", Leader +1" if lead else ""}), word Rally; fof.py enemyaction "{n}" Rally --success=yes|no'
            )
    prot.append(f"These units make no further Activity Check in {enemy.enemy_segments(s)[1]} [3.4.1 p.16]")


def edge_fall_back(s, e, us_cards):
    """[Vietnam M1 p.18] Fall Back event: every unpinned unit heads for the nearest map edge, away from the US units. One card
    straight towards a map edge; only directions that lead away from the closest US-occupied card count, of those
    the closest edge, then the larger distance to the US units. Returns (candidate cards, reason to stay)."""
    c = state.card(s, e["card"])
    if c.get("outside"):
        return [], "is already beyond the map edge"

    def near_us(row, column):
        return min(
            ((state.card(s, k)["row"] - row) ** 2 + (state.card(s, k)["column"] - column) ** 2) for k in us_cards
        )

    here = near_us(c["row"], c["column"]) if us_cards else 0
    found = []
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        dist = 0
        while True:
            k = geometry.card_at(s, c["row"] + dr * (dist + 1), c["column"] + dc * (dist + 1))
            if k is None or state.card(s, k).get("outside") or state.card(s, k).get("staging"):
                break
            dist += 1
        gain = near_us(c["row"] + dr, c["column"] + dc) - here if us_cards else 1
        if gain > 0:
            found.append((dist, -gain, geometry.card_at(s, c["row"] + dr, c["column"] + dc) if dist else None))
    if not found:
        return [], "has no card that leads away from the US units"
    best = min(x[:2] for x in found)
    cands = [x[2] for x in found if x[:2] == best]
    if best[0] == 0:
        return [], "is at the map edge"
    return sorted(cands), None


def away_fall_back(s, e):
    """L833, setup key away: a Fall Back event that leads away from the closest US unit towards the best terrain. The
    cards on the far side of the closest US-occupied card(s) (enemy.fall_back_sides, K120) that hold no US unit, of
    those the highest printed C&C value. Returns (candidate cards, reason to stay)."""
    sides = enemy.fall_back_sides(s, e)
    if not sides:
        return [], "has no US unit to fall back from"

    def open_step(k):
        if k is None or not geometry.step_ok(s, e["card"], k) or state.units_on(s, k, "US"):
            return False
        if enemy.restricted_mover(e) and fire.vof_against(s, k, "Enemy") is not None:
            return False  # E90 [RULE 4.2.5 p.26]
        try:
            commands.diagonal_pdf_check(s, e, k)  # [RULE 5.1.2 p.32]
        except rules.Violation:
            return False
        return True

    cards = sorted({k for p in sides.values() for r, c in p if open_step(k := enemy._map_card_at(s, r, c))})
    if not cards:
        return [], "has no card that leads away from the US units"
    best = max(state.card(s, k).get("cc") or 0 for k in cards)
    return [k for k in cards if (state.card(s, k).get("cc") or 0) == best], None


def _enemy_fall_back(s, ev, o, prot, i, without_us):
    # L737, setup key near_us: 'All non-paralyzed units on or adjacent to a US-occupied card move straight back'
    near = ev.get("near_us")
    us_cards = {
        u["card"]
        for u in s["units"].values()
        if u["side"] == "US" and u.get("card") in s["cards"] and not s["cards"][u["card"]].get("staging")
    }
    picks = (
        dict(x.rsplit(":", 1) for x in options.list_option(o, "--to") if ":" in x)
        if ev.get("edge") or ev.get("away")
        else {}
    )
    for n, e in list(s["units"].items()):
        if e["side"] != "Enemy" or e.get("card") not in s["cards"]:
            continue
        if near:
            if e.get("type") == "Paralyzed Team":
                continue
            if e["card"] not in us_cards and not any(geometry.adjacent(s, e["card"], k) for k in us_cards):
                continue
        elif state.pinned(e):
            continue
        if e.get("vehicle") or e.get("on_board"):  # 'infantry units'; passengers take no Event actions (M4 MSR 2)
            continue
        if e.get("immobile"):
            prot.append(f"{n} is immobile (AT gun), stays [8.12 p.68]")
            continue
        c = state.card(s, e["card"])
        how, rule = "falls straight back", "8.6.1C, Normandy M1 p.18"
        s["event_units"].append(n)  # no Activity Check in the check segment (prepare_enemy_check)
        if ev.get("edge") or ev.get("away"):
            cands, stay = away_fall_back(s, e) if ev.get("away") else edge_fall_back(s, e, us_cards)
            if stay:
                s["event_units"].remove(n)  # L859: it does not act, so it keeps its Activity Check
                prot.append(f"{n} {stay}, stays [mission event Fall Back]")
                continue
            target = cands[0] if len(cands) == 1 else picks.get(n)
            if target not in cands:
                equal = (
                    "lead away from the closest US unit with the same Cover & Concealment value"
                    if ev.get("away")
                    else "are equally close to a map edge and equally far from the US units"
                )
                raise rules.Violation(
                    f"Fall Back of {n}: {', '.join(cands)} {equal}, draw R# (column {len(cands)}) and book the event "
                    f'with --to="{n}:<card>"[,<unit>:<card>..] [mission event Fall Back]'
                )
            how = (
                "falls back away from the closest US unit"
                if ev.get("away")
                else "falls back towards the closest map edge"
            )
            rule = "8.6.1C, mission event Fall Back"
        else:
            target = geometry.card_at(s, c["row"] + 1, c["column"])
        if target is None:
            if state.option(s, "U18_fall_back_edge_offmap"):
                enemy.remove_enemy(
                    s,
                    n,
                    prot,
                    reason="Fall Back over the map edge" + state.open_reading(s, "U18_fall_back_edge_offmap"),
                )
            else:
                s["event_units"].remove(n)
                prot.append(f"{n}: no card behind {e['card']}, stays (map edge) [8.6.3]")
            continue
        if enemy.restricted_mover(e) and fire.vof_against(s, target, "Enemy") is not None:
            # = E90 [RULE 4.2.5 p.26]: Paralyzed/Litter Teams only onto a card without VOF
            s["event_units"].remove(n)
            prot.append(f"{n} ({e['type']}): VOF on {target}, no Fall Back possible, stays [RULE 4.2.5 p.26, E90]")
            continue
        # the one enemy move path (ammo surplus, Deep Bunker left, best free cover, Exposed, mine check)
        enemy.move_enemy(s, n, target, prot, how=how, rule=rule)
    if defense.defensive(s) and ev.get("mlr_advance"):
        if o.get("--who"):
            defense.fall_back_advance(s, o["--who"], o.get("--to"), prot)
        else:
            prot.append(
                'Free Platoon Move over the MLR possible now (MLR one row forward): book the event with --who="<PLT HQ>" --to=<card> [Naktong M3]'
            )


def _enemy_shifting_lines(s, ev, o, prot, i, without_us):
    top = state.top_row(s)
    ks = sorted(k for k, c in s["cards"].items() if c["row"] == top and c.get("pc") and not c.get("outside"))
    for k in ks:
        s["cards"][k]["pc"] = "?"
    prot.append(
        f"Shifting Lines: remove unresolved PC markers of row 4 ({', '.join(ks) or 'none'}), redraw randomly from A, B and C, '?' side up; "
        "letter when revealed: pc reveal <card> <A|B|C> [Normandy M3 p.26]"
    )


def _counter_attack_cards(s, ga, us_cards):
    """The US-occupied cards that get a PC A marker, by the mission's rule: (cards, source text)."""
    pc_cards = [k for k, c in s["cards"].items() if c.get("pc")]

    def next_to_pc(k):
        return any(geometry.distance(s, k, u) == 1 for u in pc_cards)

    if ga.get("mode") == "naktong":
        # [Naktong CSR 5 p.13] PC A on all US-occupied cards that are a) adjacent to a card with a PC marker
        # (rules forum: any PC marker), b) adjacent to a card not occupied by US forces, or c) in the top row; all cards
        # are determined first and get their marker at the same time (rules forum)
        occupied = {e["card"] for e in s["units"].values() if e["side"] == "US" and e.get("card")}
        top = state.top_row(s)
        cards = [
            k
            for k in us_cards
            if state.card(s, k)["row"] == top
            or next_to_pc(k)
            or any(
                geometry.distance(s, k, u) == 1 and u not in occupied and not state.card(s, u).get("staging")
                for u in s["cards"]
            )
        ]
        return cards, (
            "(US cards next to a PC marker, next to a card without US troops, or on the top row) [Naktong CSR 5 p.13]"
        )
    # [Normandy M4 MSR 4 p.30] PC A on US cards next to a card with an unrevealed PC or on Row 4
    # 'unrevealed PC' = a PC marker still on the board: its package is not drawn until a friendly unit
    # resolves it [RULE 8.2.4]; the '?' side and the letter side both count
    last_row = ga.get("row", 4)  # last mission row from the setup (M6: card row 6)
    cards = [k for k in us_cards if state.card(s, k)["row"] == last_row or next_to_pc(k)]
    return cards, "(US cards next to an unrevealed PC or on Row 4) [Normandy M4 MSR 4 p.30]"


def _place_pc_a(s, cards, prot):
    """A PC A marker on each card; an existing marker is compared with it [RULE 8.2.3 p.62]."""
    replaced = []
    for k in cards:
        c = s["cards"][k]
        if c.get("pc") == "?":
            c["pc2"] = "A"  # face down: compare only when revealed
        elif c.get("pc") != "A":  # a second A would be the lower one of the same level, nothing changes
            if c.get("pc"):
                replaced.append(f"{k} ({c['pc']} removed)")  # both face up: the lower letter is removed at once
            c["pc"] = "A"
    if replaced:
        prot.append("two face-up PC markers: the lower one is removed on " + ", ".join(replaced) + " [RULE 8.2.3 p.62]")


def _enemy_counter_attack(s, ev, o, prot, i, without_us):
    ga = s.get("special_rules", {}).get("counterattack", {})
    us_cards = sorted(
        {
            e["card"]
            for e in s["units"].values()
            if e["side"] == "US"
            and e.get("card") in s["cards"]
            and (state.option(s, "U17_counterattack_staging") or not state.card(s, e["card"]).get("staging"))
        }
    )
    if ga.get("mode") in ("naktong", "m4"):
        cards, source = _counter_attack_cards(s, ga, us_cards)
        _place_pc_a(s, cards, prot)
        until = start_counter_attack(s, dict(ga, mode="m4"))  # the same counter attack in both modes
        prot.append(f"PC marker A on {', '.join(cards) or 'no card'} {source}")
        prot.append(
            f"enemy tactic Offensive Assault up to and including turn {until}; 'Counter Attack Ends' marker on turn {until + 1}; PC A with the Counter Attack list [MSR 4]"
        )
        return
    for k in us_cards:
        c = s["cards"][k]
        if c.get("pc"):
            c["pc2"] = "?"
        else:
            c["pc"] = "?"
    until = start_counter_attack(s, ga)
    prot.append(
        f"Draw PC markers randomly from all not yet placed, '?' side up, onto {', '.join(us_cards) or 'no card'}"
        + ("" if state.option(s, "U17_counterattack_staging") else state.open_reading(s, "U17_counterattack_staging"))
        + "; if one is already there, the lower one is removed after revealing (8.2.3 p.62)"
    )
    prot.append(
        f"Enemy tactic Offensive Assault through turn {until}; 'Counter Attack Ends' marker on turn {until + 1}; PC A with the Counter Attack list"
        + state.open_reading(s, "U28_counterattack_all_pc_a")
        + " [Normandy M1 MSR 1 p.19]"
    )


def _event_unit(ev, key="unit"):
    u = ev.get(key)
    if not u:
        raise rules.Violation(f"Event '{ev['id']}': the setup gives no '{key}' record for the unit to place")
    return copy.deepcopy(u)


def _enemy_reinforcements(s, ev, o, prot, i, without_us):
    """L712 [Heartbreak Ridge M1 p.16] 'Reinforcements: Add one squad to all NKPA-occupied cards adjacent to
    US-occupied cards. Place unexposed in Trenches if available. If not, they make Infiltration Attempts on the cards
    they are reinforcing (CSR 6).'"""
    from . import contact  # local: contact imports events

    us, en, _joint = occupation(s)
    cards = [k for k in en if any(geometry.distance(s, k, u) == 1 for u in us)]
    if not cards:
        prot.append("Reinforcements: no NKPA-occupied card adjacent to a US-occupied card")
        return
    tpl = _event_unit(ev)
    steps = tpl.get("steps", 3)
    trench = {
        k: next((cv for cv in state.free_cover(s, k, side="Enemy", steps=steps) if cv["type"] == "Trench"), None)
        for k in cards
    }
    attempt = [k for k in cards if not trench[k]]
    results = options.list_option(o, "--success")
    level = s.get("enemy_experience_attempt") or tpl.get("experience", "Line")
    n_cards = 2 + {"Green": -1, "Veteran": 1}.get(level, 0)
    if len(results) != len(attempt) or any(x not in ("yes", "no") for x in results):
        raise rules.Violation(
            f"Reinforcements: a squad onto {', '.join(cards)}"
            + (
                f"; into a free Trench on {', '.join(k for k in cards if trench[k])}"
                if len(attempt) < len(cards)
                else ""
            )
            + (
                f"; Infiltration Attempt on {', '.join(attempt)} in this order: {n_cards} cards each (2, experience "
                f"{level}), Infiltrate symbol; --success=yes|no[,..] [CSR 6]"
                if attempt
                else ""
            )
        )
    new = []
    for k in cards:
        u = copy.deepcopy(tpl)
        if not contact.type_free(s, u):
            prot.append(f"{k}: no squad counter left in the counter mix, no reinforcement there [8.3 p.62]")
            if not trench[k]:
                results.pop(0)
            continue
        toward = min(us, key=lambda x: (geometry.distance(s, k, x), x))
        if trench[k]:
            name = contact.place_event_unit(
                s, u, k, toward, "Reinforcements", o, prot, cover_id=trench[k]["id"], ref="CSR 6", aim=False
            )
        else:
            u["infiltration"] = True
            name = contact.place_event_unit(
                s,
                u,
                k,
                toward,
                "Reinforcements",
                dict(o, **{"--success": results.pop(0)}),
                prot,
                ref="CSR 6",
                aim=False,
            )
        if name:
            new.append(name)
    s["event_units"] += new  # placed this segment: no Activity Check in the check segment [3.4.1 p.16]
    contact.contact_tail(s, new, prot)


def _enemy_counter_attack_hr(s, ev, o, prot, i, without_us):
    """L712 [Heartbreak Ridge M1 p.16] 'Counter Attack: Enemy tactics change to Assault for 3 turns (including the
    current turn). Place PC A markers on all US-occupied cards adjacent to NKPA-occupied cards. Use the Counter
    Attack Package Chart for contact resolution of all PC A markers during the counter attack.'"""
    ga = s.get("special_rules", {}).get("counterattack", {})
    us, en, _joint = occupation(s)
    cards = [k for k in us if any(geometry.distance(s, k, x) == 1 for x in en)]
    _place_pc_a(s, cards, prot)
    until = start_counter_attack(s, ga)
    prot.append(f"PC marker A on {', '.join(cards) or 'no card'} (US-occupied cards adjacent to NKPA-occupied cards)")
    prot.append(
        f"enemy tactic {s['enemy_tactic']} up to and including turn {until}; 'Counter Attack Ends' marker on turn "
        f"{until + 1}; all PC A markers use the Counter Attack Package Chart"
    )


def _enemy_charge(s, ev, o, prot, i, without_us):
    """L712 [Heartbreak Ridge M1 p.16] 'Charge!: All NKPA squads and Assault Teams adjacent to US-occupied cards move,
    Exposed, into the US-occupied card directly along the column they occupy.'"""
    us, _en, _joint = occupation(s)
    moved = []
    for n, e in list(s["units"].items()):
        if e["side"] != "Enemy" or e["type"] not in ("Squad", "Assault Team") or e.get("on_board"):
            continue
        if e["type"] == "Squad" and state.fire_team_side(e):
            continue
        c = state.card(s, e["card"])
        if c.get("staging"):
            continue
        # toward the Staging Area first: the enemy charges down at the company
        target = next(
            (
                k
                for k in (
                    geometry.card_at(s, c["row"] - 1, c["column"]),
                    geometry.card_at(s, c["row"] + 1, c["column"]),
                )
                if k in us
            ),
            None,
        )
        if target is None:
            continue
        enemy.move_enemy(s, n, target, prot, cover=False, how="charges", rule="mission event Charge!")
        moved.append(n)
    s["event_units"] += moved
    if not moved:
        prot.append("Charge!: no NKPA squad or Assault Team next to a US-occupied card of its column")
    else:
        prot.append(f"These units make no further Activity Check in {enemy.enemy_segments(s)[1]} [3.4.1 p.16]")


def _enemy_comm_failure(s, ev, o, prot, i, without_us):
    """L712 [Heartbreak Ridge M1 p.16] 'Comm Failure: Remove all spotters.'"""
    gone = [n for n, e in s["units"].items() if e["side"] == "Enemy" and e.get("spotter")]
    for n in gone:
        enemy.remove_spotter(s, n, prot, "Comm Failure")
    if not gone:
        prot.append("Comm Failure: no Spotter on the map")
    fire.open_fire(s, prot)


def _enemy_ammo_resupply(s, ev, o, prot, i, without_us):
    """L712 [Heartbreak Ridge M1 p.16] 'Ammo Resupply: All HMGs receive 4 Ammo.'"""
    n_ammo = ev.get("ammo", 4)
    done = False
    for n, e in s["units"].items():
        m = e.get("ammo")
        if e["side"] != "Enemy" or not m or not (e.get("tripod") or "HMG" in (e.get("type_name") or "")):
            continue
        if state.fire_team_side(e) and not e.get("ooa_flip"):
            continue  # reduced to its Fire Team side by a Hit: no longer an HMG
        m["points"] += n_ammo
        done = True
        prot.append(f"{n}: +{n_ammo} {m.get('type', 'MG')} ammo (now {m['points']})")
        if e.get("out_of_ammo") or e.pop("ooa_flip", None):
            e.pop("out_of_ammo", None)
            e.pop("ooa_fallback", None)
            e.pop("ammo_empty", None)
            if state.fire_team_side(e):
                e["status"].remove(rules.FIRE_TEAM_SIDE)
            prot.append(f"{n}: resupplied, back to its HMG side / Out of Ammo marker removed [7.18.3 p.61]")
    if not done:
        prot.append("Ammo Resupply: no HMG on the map")
    fire.open_fire(s, prot)


def _enemy_sniper(s, ev, o, prot, i, without_us):
    """L712 [Heartbreak Ridge M1 p.16] 'Sniper: Randomly select a US-occupied card and place an Unspotted Sniper at
    the maximum possible range it can open fire on the selected card from (including Point Blank). Place under best
    available cover or in Basic +1 Cover if there is nothing available.' Direction: straight ahead, as for the
    packages of the campaign ('Placement direction is always straight ahead')."""
    from . import contact  # local: contact imports events

    us, _en, _joint = occupation(s)
    if not us:
        prot.append("Sniper: no US-occupied card on the map, no effect")
        return
    k = o.get("--card")
    if len(us) == 1:
        k = us[0]
    if k not in us:
        raise rules.Violation(
            f"Sniper: select the US-occupied card at random, R# column {len(us)}: "
            + ", ".join(f"{n + 1} = {x}" for n, x in enumerate(us))
            + "; --card=<card>"
        )
    u = _event_unit(ev)
    if not contact.type_free(s, u):
        prot.append("Sniper: no Sniper counter left in the counter mix, no effect [8.3 p.62]")
        return
    u.update(place="max", _same_card_ok=True)
    pk = {"name": "Sniper", "place_vof": True, "spotted": False}
    hi = contact.range_of(u)
    candidates, missing, _reasons = contact._scan_direction(s, u, k, "Front", hi, pk)
    if missing and (not candidates or state.option(s, "U19_extend_to_range")):
        raise rules.Violation(
            f"Sniper on {k}: card row {missing[0]} column {missing[1]} missing; draw a terrain card and fof.py extend "
            f"{missing[0]} {missing[1]} <type>, then repeat the event [8.4.5 p.65]"
        )
    place = candidates[-1] if candidates else k
    best = enemy.best_free_cover(s, place, 1)
    best = enemy.pick_cover(best, o.get("--cover"))
    if best:
        u.pop("cover", None)
        prot.append(
            f"Sniper on {place} (selected card {k}"
            + (", Point Blank" if place == k else "")
            + f"): under the best free cover {best[0]['id']} ({best[0]['type']} +{best[0]['value']})"
            + (
                f" (tie with {', '.join(c['id'] for c in best[1:])}: choose by R#, --cover=<id>)"
                if len(best) > 1
                else ""
            )
        )
    else:
        u.update(cover="Basic Cover", cover_value=1)
        prot.append(f"Sniper on {place} (selected card {k}" + (", Point Blank" if place == k else "") + ")")
    name = contact.place_event_unit(s, u, place, k, "Sniper", o, prot, cover_id=best[0]["id"] if best else None)
    if name:
        s["event_units"].append(name)
        contact.contact_tail(s, [name], prot)


def _enemy_heavy_fire(s, ev, o, prot, i, without_us):
    """L712 [Heartbreak Ridge M1 p.16] '120mm Mortar (-4 VOF): Place a Pending Fire Mission on the lead US-occupied
    card in Column 2. Place an Unspotted Heavy Mtr Spotter with two fire missions at max LOS in Basic +1 Cover, and a
    Heavy Mortar Target marker. The Spotter draws 2 cards for their 2nd fire mission.' / '122mm Artillery (-6 VOF)'
    with an Arty Spotter; '* No Spotter or Target marker is placed if lead US card is on Row 5.'"""
    from . import contact  # local: contact imports events

    title = ev["text"].split(":")[0]
    us, _en, _joint = occupation(s)
    value = ev["fire"]["value"]
    if ev.get("random_card"):
        # L749: a single fire mission on one random US-occupied card, no Spotter and no Target marker
        if not us:
            prot.append(f"{title}: no US-occupied card on the map, no effect")
            return
        lead = us[0] if len(us) == 1 else o.get("--card")
        if lead not in us:
            raise rules.Violation(
                f"{title}: select the US-occupied card at random, R# column {len(us)}: "
                + ", ".join(f"{n + 1} = {x}" for n, x in enumerate(us))
                + "; --card=<card>"
            )
        state.card(s, lead).setdefault("external", []).append(
            {"type": "Pending", "value": value, "source": title, "side": "Enemy"}
        )
        prot.append(
            f"Pending Fire Mission ({value:+d}) on {lead}, a single fire mission without Spotter and Target marker; "
            f"becomes active in 3.7.1 [mission event, 3.7.1]"
        )
        return
    col = ev.get("column", 2)
    lead = max((k for k in us if s["cards"][k]["column"] == col), key=lambda k: s["cards"][k]["row"], default=None)
    if lead is None:
        prot.append(f"{title}: no US-occupied card in column {col}, no effect")
        return
    u = _event_unit(ev)
    u.update(place="max_los", spotter=True)
    pk = {"name": title, "place_vof": True, "spotted": False}
    with_spotter = s["cards"][lead]["row"] not in s.get("edge_rows", [])
    place = None
    if with_spotter and not contact.type_free(s, u):
        prot.append(f"{title}: no {u['unit']} counter left in the counter mix, a single fire mission only [8.3 p.62]")
        with_spotter = False
    if with_spotter:
        candidates, missing, reasons = contact._scan_direction(s, u, lead, "Front", 3, pk)
        if missing and (not candidates or state.option(s, "U19_extend_to_range")):
            raise rules.Violation(
                f"{title}, Spotter from {lead}: card row {missing[0]} column {missing[1]} missing; draw a terrain card "
                f"and fof.py extend {missing[0]} {missing[1]} <type>, then repeat the event [8.4.5 p.65]"
            )
        if candidates:
            place = candidates[-1]
        else:
            prot.append(
                f"{title}: no valid card for the Spotter ahead of {lead} ({'; '.join(reasons) or 'no card in LOS'}), "
                "a single fire mission only"
            )
    elif s["cards"][lead]["row"] in s.get("edge_rows", []):
        prot.append(f"{title}: lead US card {lead} on row {s['cards'][lead]['row']}: no Spotter, no Target marker")
    source = title
    if place:
        var = {
            "missions": ev["fire"].get("missions", 2),
            "card_sequence": ev["fire"].get("card_sequence", 2),
            "value": value,
        }
        source = contact.place_event_unit(s, u, place, lead, title, o, prot, var=var) or title
        if source in s["units"]:
            s["event_units"].append(source)
    state.card(s, lead).setdefault("external", []).append(
        {"type": "Pending", "value": value, "source": source, "side": "Enemy"}
    )
    prot.append(f"Pending Fire Mission ({value:+d}) on {lead}; becomes active in 3.7.1 [8.10 p.68, 3.7.1]")


def _enemy_tunnels(s, ev, o, prot, i, without_us):
    """[Vietnam M1 p.18] Tunnels event: a new random PC marker, unknown side up, on every Cleared or Secured card
    except the centre LZ. The cards count as Cleared again only once the new marker is gone (12.1)."""
    skip = set(ev.get("except_cards") or [])
    cards = [k for k in cleared_cards(s) if k not in skip]
    for k in cards:
        s["cards"][k]["pc"] = "?"
    prot.append(
        "Tunnels: shuffle the unused PC markers and place one, question mark side up, on "
        + (", ".join(cards) if cards else "no card (none is Cleared)")
    )


ENEMY_EVENTS = (
    (lambda i, ev: i == "evacuate", _enemy_evacuate),
    (lambda i, ev: i == "reinforcements", _enemy_reinforcements),
    (lambda i, ev: i == "counter_attack" and ev.get("mode") == "adjacent", _enemy_counter_attack_hr),
    (lambda i, ev: i == "charge", _enemy_charge),
    (lambda i, ev: i == "comm_failure", _enemy_comm_failure),
    (lambda i, ev: i == "ammo_resupply", _enemy_ammo_resupply),
    (lambda i, ev: i == "sniper", _enemy_sniper),
    (lambda i, ev: bool(ev.get("fire")), _enemy_heavy_fire),
    (lambda i, ev: i in ("displace_mortars", "displace_leaders", "displace_hmgs"), _enemy_displace),
    (lambda i, ev: i == "displace_tanks", _enemy_displace_tanks),
    (lambda i, ev: i == "rally", _enemy_rally),
    (lambda i, ev: i == "fall_back", _enemy_fall_back),
    (lambda i, ev: i == "shifting_lines", _enemy_shifting_lines),
    (lambda i, ev: i == "counter_attack", _enemy_counter_attack),
    (lambda i, ev: i == "tunnels", _enemy_tunnels),
)


def enemy_event(s, ev, o, prot):
    """Dispatch to the handler of the event id (ENEMY_EVENTS); one function per event."""
    i = ev["id"]
    s["event_units"] = []
    without_us = [k for k in s["cards"] if not state.units_on(s, k, "US")]
    for match, handler in ENEMY_EVENTS:
        if match(i, ev):
            return handler(s, ev, o, prot, i, without_us)
    raise rules.Violation(f"Enemy event id '{i}' is not implemented; nothing booked (L277)")


def start_counter_attack(s, ga):
    """Counter-attack bookkeeping: the enemy tactic switches to the counter-attack tactic for
    ga['turns'] turns including this one; a running counter-attack is extended. Returns the last turn."""
    until = s["turn"] + ga.get("turns", 3) - 1
    if not s.get("counterattack"):
        s["counterattack"] = {"tactic_before": s.get("enemy_tactic"), "until_turn": until}
    else:
        s["counterattack"]["until_turn"] = until
    s["enemy_tactic"] = ga.get("tactic", "Offensive Assault")
    return until


def event_pay_commands(s, hq, prot):
    """Situation Report / Comm Trouble: the first N Commands of the CO HQ go to the event (Normandy M1 p.18) [open U16]."""
    ev = s.get("event_task")
    if not ev or ev["turn"] != s["turn"] or hq != s.get("co_hq") or ev.get("paid") is not None:
        return
    k = s["commands"][hq]
    pool = k["available"] + (k["saved"] if state.option(s, "U16_first_commands_with_saved") else 0)
    n = min(ev["commands"], pool)
    remainder = n
    ab = min(remainder, k["available"])
    k["available"] -= ab
    remainder -= ab
    k["saved"] -= remainder
    ev["paid"] = n
    s.setdefault("impulse_spent", {})[hq] = s["impulse_spent"].get(hq, 0) + n
    prot.append(
        f"{hq}: {n} Command(s) spent on '{ev['id'].replace('_', ' ')}'"
        + (" (fewer than required, no penalty)" if n < ev["commands"] else "")
        + f", remaining {k['available']}+{k['saved']}"
        + state.open_reading(s, "U16_first_commands_with_saved")
        + " [Normandy M1 p.18]"
    )
    if n == ev["commands"] and ev.get("star"):
        campaign.book_xp(s, campaign.xp_table(s, "hq_event_star") or 1, f"HQ event {ev['id']} fulfilled", prot)


def check_event_flank(s, prot):
    """At the end of the Friendly Command Phase: Company on the Flank / Screaming for Action fulfilled? (Normandy M1 p.18)"""
    ev = s.get("event_flank")
    if not ev or ev["turn"] != s["turn"] or ev["id"] == "trouble_flank" or ev.get("checked"):
        return
    ev["checked"] = True
    if ev.get("fulfilled"):
        prot.append(f"Event '{ev['id'].replace('_', ' ')}' fulfilled")
        if ev.get("star"):
            campaign.book_xp(s, campaign.xp_table(s, "hq_event_star") or 1, f"HQ event {ev['id']} fulfilled", prot)
    else:
        prot.append(
            f"Event '{ev['id'].replace('_', ' ')}' not fulfilled: mandatory if the Commands would have sufficed; no penalty for lack of Commands [3.1 p.15, Normandy M1 p.18]"
        )


def open_flank_note(s):
    """Reminder at the start of a Command impulse while 'Company ahead' / 'Screaming for Action' is not fulfilled."""
    ev = s.get("event_flank")
    if not ev or ev["turn"] != s["turn"] or ev["id"] not in ("company_ahead", "screaming") or ev.get("fulfilled"):
        return None
    return (
        f"Note: event '{ev['id'].replace('_', ' ')}' is still open: a unit has to enter a card beyond row {ev['row']}"
        + (" with a PC marker" if ev["id"] == "screaming" else "")
        + " if the Commands suffice [Normandy M1 p.18]"
    )


def event_move(s, e, target_card, prot):
    """Trouble on the Flank forbids, Company ahead/Screaming require the step onto a new row."""
    ev = s.get("event_flank")
    if not ev or ev["turn"] != s["turn"] or e["side"] != "US" or s["phase"] not in rules.IMPULSES:
        return
    zr = state.card(s, target_card)["row"]
    if ev["id"] == "trouble_flank" and zr > state.us_front(s):
        raise rules.Violation(
            f"Trouble on the Flank: no movement onto a new row ahead of row {state.us_front(s)} this turn [Normandy M1 p.18]"
        )
    if ev["id"] in ("company_ahead", "screaming") and zr > ev["row"] and not ev.get("fulfilled"):
        if ev["id"] == "company_ahead" or state.card(s, target_card).get("pc"):
            ev["fulfilled"] = True
            prot.append(
                f"Event '{ev['id'].replace('_', ' ')}' fulfilled (new row {zr}"
                + (", PC marker" if ev["id"] == "screaming" else "")
                + ")"
            )
