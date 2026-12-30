"""Mission setup: terrain, map extension, objectives, unit setup, assets, radios, notes."""

import copy
import re

from . import (
    briefing,
    campaign,
    carddb,
    combat,
    commands,
    comms,
    defense,
    fire,
    fire_support,
    geometry,
    messages,
    migrate,
    options,
    rules,
    state,
)


def check_new_game(s):
    """validate a freshly built game state before 'new' switches .current_game or writes anything:
    unknown rules options of the setup and the consistency check (a Violation instead of a half-created game)."""
    unknown = [k for k in s.get("options", {}) if k not in rules.DEFAULT_OPTIONS]
    if unknown:
        raise rules.Violation("Unknown options in setup: " + ", ".join(unknown))
    errors = briefing.consistency_check(s)
    if errors:
        raise rules.Violation("Setup fails the consistency check: " + "; ".join(errors))


def _usage(command):
    from . import cli  # lazy: the usage texts live in the command table

    return cli.usage(command)


def cmd_setup(s, args):
    """[RULE 2.3.5 p.10] Offensive mission: setup in the Staging Area; [RULE 2.3.3 p.10] attachments before the game starts, fixed afterwards."""
    if not state.in_setup(s):
        raise rules.Violation(
            "Setup and attachments only before turn 1 starts (phase 3.1); no regrouping afterwards [RULE 2.3.3 p.10]"
        )
    rules.need([a for a in args[:1] if not a.startswith("--")], 1, _usage("setup"))
    n = args[0]
    e = state.unit(s, n)
    if e["side"] != "US":
        raise rules.Violation("Friendly units only")
    o = options.parse_opts(args[1:])
    prot = []
    if "--platoon" in o:
        assign_platoon(s, n, e, options.text_opt(o, "--platoon", _usage("setup")), prot)
    if state.is_campaign(s):
        setup_campaign_options(s, n, e, o, prot)
        e = s["units"].get(n, e)
    positional = [a for a in args[1:] if not a.startswith("--")]
    if positional:
        k = positional[0]
        if place_mortar_teams(s, n, k, prot):
            state.save_state(s, "Setup: " + "; ".join(prot), "2.3.3 p.10, 2.3.5 p.10")
            briefing.print_board(prot, s)
            return
        if n not in s["units"]:
            raise rules.Violation(f"{n} is no longer in play")
        if s.get("patrol_mission"):
            check_patrol_setup(s, n, e, k, o)
        elif s.get("setup_field") and not s.get("reattempt_setup"):
            check_field_setup(s, n, e, k, o)
        elif not state.card(s, k).get("staging") and not (
            s.get("reattempt_setup") and campaign.secured_for_reattempt(s, k)
        ):
            raise rules.Violation(
                f"{k} is not a staging card; offensive mission: setup in the Staging Area [RULE 2.3.5 p.10]"
                + ("; in a reattempt also secured cards (3.9 step 5)" if s.get("reattempt_setup") else "")
            )
        place_unit(s, n, e, k, o, prot)
    if not prot:
        raise rules.Violation(
            "setup <unit> <staging card> and/or --platoon=<no>|none"
            + (" | --net= --mortar= --jeep= --asset= --lines= --pyro= --device=" if state.is_campaign(s) else "")
        )
    if positional and (s.get("reattempt_setup") or s.get("patrol_mission")):
        # only after a placement; handing out assets/pyro/platoons moves nobody, fire waits for 3.9 step 14
        # [6.1.1, 6.1.2, 8.1]: after repositioning, fire and the Activity level follow the new positions
        fire.cease_fire_on_los_loss(s, prot)
        fire.enemy_cease_fire(s, prot)
        fire.open_fire(s, prot)
        msg = fire.update_activity(s)
        if msg:
            prot.append(msg)
    state.save_state(s, "Setup: " + "; ".join(prot), "2.3.3 p.10, 2.3.5 p.10")
    briefing.print_board(prot, s)


def assign_platoon(s, n, e, p, prot):
    """--platoon=<no>|none: attachments and company units to a platoon for the whole mission [RULE 2.3.2/2.3.3 p.10]."""
    if e["type"] == "Staff":
        raise rules.Violation(
            f"{n}: CO Staff is not assigned to a platoon; it joins a Combat Patrol with patrol start|next <plt> --with={n} [2.3.3 p.10]"
        )
    if (state.is_hq(e) or e["type"] == "Squad") and not e.get("attachment"):  # Engineers are a squad attachment (2.3.2)
        raise rules.Violation(
            f"{n} belongs permanently to its platoon; attachments and company units can be assigned [RULE 2.3.2 p.10]"
        )
    hqs = {x.get("platoon"): m for m, x in s["units"].items() if x.get("level") == "PLT"}
    # a team of a weapons platoon with its own PLT HQ (e.g. the HMG Platoon, Naktong S.17: the HMG PLT HQ
    # commands all HMG teams, also when attached to other platoons) keeps its platoon; the attachment adds the
    # rifle platoon's HQ in attached_to, so both HQs can order it (comms: same platoon or listed in attached_to)
    home = e.get("platoon")
    keeps = home is not None and home in hqs and not str(home).isdigit()
    if p == "none":
        if keeps:
            e["attached_to"] = []
            prot.append(f"{n} attached to no rifle platoon; orders from {hqs[home]} [RULE 2.3.3 p.10]")
            return
        e["platoon"], e["attached_to"] = None, []
        prot.append(
            f"{n} assigned to no platoon; orders from the CO HQ and CO Staff (XO, 1st Sgt) [RULE 2.3.3 p.10, 4.0 p.18]"
        )
    else:
        if p not in hqs:
            raise rules.Violation(f"Platoon {p} unknown; available: {', '.join(sorted(k for k in hqs if k))}")
        if keeps and p != home and e.get("vehicle"):
            raise rules.Violation(
                f"{n} belongs to a vehicle platoon: it takes orders only from {hqs[home]} and the CO HQ and is not "
                "attached to another platoon [RULE 10.1.2 p.71 'can only be given orders by its Vehicle Platoon HQ "
                "and the CO HQ']"
            )
        if keeps and p != home:
            e["attached_to"] = [hqs[p]]
            prot.append(
                f"{n} attached to {hqs[p]} for the whole mission; {hqs[home]} keeps command as well [RULE 2.3.3 p.10]"
            )
            return
        e["platoon"], e["attached_to"] = p, [hqs[p]]
        prot.append(f"{n} assigned to {hqs[p]} for the whole mission [RULE 2.3.3 p.10]")


def place_mortar_teams(s, n, k, prot):
    """CSR 2: 'setup "Mtr Sec" <staging card>' after choosing teams moves the three Mortar Teams; True if it applied."""
    if not (
        n not in s["units"] and n == "Mtr Sec" and s.get("mortar_choice") == "teams" and state.card(s, k).get("staging")
    ):
        return False
    for team_name in s.get("reserve_units", {}):
        if team_name in s["units"]:
            s["units"][team_name]["card"] = k
    prot.append(f"Mortar Teams into the Staging Area {k}")
    return True


def check_patrol_setup(s, n, e, k, o):
    """Combat Patrol setup: the patrol on row 1, the others into the fortifications of row 1 or the COP [MSR 1, 2.6.1]."""
    card = state.card(s, k)
    plan = campaign.patrol_plan(s)
    cop = s.get("objectives", {}).get("cop") if plan["cop"] else None
    rear = ", ".join(str(r) for r in plan["rear_rows"])
    if e.get("stationary"):
        if card["row"] not in plan["rear_rows"] and k != cop:
            raise rules.Violation(
                f"{n} is not on patrol: only on row {rear}"
                + (" or into the Combat Outpost" if plan["cop"] else "")
                + " [MSR 1]"
            )
        if k == cop:
            platoons = {
                x.get("platoon") for m, x in s["units"].items() if x["side"] == "US" and x.get("card") == cop and m != n
            }
            if e.get("platoon") and platoons - {None, e.get("platoon")}:
                raise rules.Violation("Units of at most one platoon in the Combat Outpost [MSR 1]")
        if card.get("cover") and not o.get("--area"):  # "Place any others in the fortifications on Row 1"
            raise rules.Violation(
                f"{n} is not on patrol: set it up in the fortifications, --area="
                + "|".join(c["id"] for c in card["cover"])
                + " [Normandy M3 p.26 MSR 1: 'Place any others in the fortifications on Row 1']"
            )
    elif card["row"] != plan["start_row"]:
        raise rules.Violation(f"The patrol sets up on row {plan['start_row']} [2.6.1, {plan['source']}]")


def spec_card(spec, k, c):
    """L803: a setup rule names its cards by 'rows' or, for a perimeter position, by a list 'cards'."""
    if c.get("outside") or c.get("staging"):
        return False
    return k in spec["cards"] if spec.get("cards") else c["row"] in spec.get("rows", [1])


def spec_where(spec):
    return (
        f"on {', '.join(spec['cards'])}"
        if spec.get("cards")
        else f"on rows {', '.join(map(str, spec.get('rows', [1])))}"
    )


def check_field_setup(s, n, e, k, o):
    """[Normandy M4 p.28]: "Place 2 Foxholes per card in Row 1 ... any one card in Row 2; some units from one
    platoon of your choice may be placed on this card. All other units start on Row 1." """
    af = s["setup_field"]
    card = state.card(s, k)
    if card.get("detachment"):  # L803: units the mission sets aside (e.g. squads away on patrol) wait off the map
        spec = card["detachment"]
        there = [m for m, x in s["units"].items() if x.get("card") == k and m != n]
        if e["type"] != spec.get("type", "Squad") or len(there) >= spec["count"]:
            raise rules.Violation(
                f"{k} takes {spec['count']} units of type {spec.get('type', 'Squad')}; there already: {', '.join(there) or 'none'} [{spec['rule']}]"
            )
        return
    if k == af.get("extra_card"):
        if not e.get("platoon"):
            raise rules.Violation(
                f"Only units of one platoon on {k}; {n} belongs to no platoon (first setup <unit> --platoon=..) [{af.get('rule', 'Normandy M4 p.28')}]"
            )
        platoons = {
            x.get("platoon") for m, x in s["units"].items() if x["side"] == "US" and x.get("card") == k and m != n
        }
        if platoons - {e.get("platoon")}:
            raise rules.Violation(
                f"Units of platoon {', '.join(sorted(str(p) for p in platoons))} already stand on {k}; one platoon only [{af.get('rule', 'Normandy M4 p.28')}]"
            )
    elif not spec_card(af, k, card) and not (card.get("staging") and af.get("staging")):
        raise rules.Violation(
            f"Setup only {spec_where(af)}"
            + (f" or on {af['extra_card']} (units of one platoon)" if af.get("extra_card") else "")
            + f" [{af.get('rule', 'Normandy M4 p.28')}]"
        )
    _st = sum(
        state.steps(x)
        for m, x in s["units"].items()
        if x["side"] == "US" and x.get("card") == k and m != n and not x.get("vehicle")
    ) + (0 if e.get("vehicle") else state.steps(e))
    if _st > 16:
        raise rules.Violation(f"Stacking: {k} would hold {_st} US steps, at most 16 per card [RULE 5.1.5 p.32]")
    if card.get("cover") and not o.get("--area") and not e.get("vehicle"):  # vehicles never use cover markers
        raise rules.Violation(
            f"{k} has cover ({', '.join(c['id'] + ' ' + c['type'] for c in card['cover'])}): give --area=open|"
            + "|".join(c["id"] for c in card["cover"])
        )


def place_unit(s, n, e, k, o, prot):
    """Put the unit on card k (checks done), optionally under a cover marker (reattempt, patrol, field setup)."""
    if e.get("card") != k:
        # a unit placed on another card during reattempt/patrol setup no longer fires at its old target
        e["target"] = None
        e.pop("target_open", None)
        e.pop("concentrated", None)
    e["card"], e["area"] = k, "open"
    for m, x in s["units"].items():  # the Arty Jeep and the Arty FO on board are set up together
        if x is not e and (e.get("on_board") == m or x.get("on_board") == n):
            x["card"] = k
            prot.append(
                f"{m} {'carries' if (x.get('arty_jeep') or x.get('company_jeep')) else 'on board of'} {n}: also on {k}"
            )
    if o.get("--area") and (s.get("reattempt_setup") or s.get("patrol_mission") or s.get("setup_field")):
        commands.set_area(s, e, options.text_opt(o, "--area", _usage("setup")))
    prot.append(
        f"{n} {'into the Tank Support Area' if state.card(s, k).get('support') else 'into the Staging Area' if state.card(s, k).get('staging') else 'on card' if (s.get('patrol_mission') or s.get('setup_field')) else 'on the secured card'} {k}"
        + (f" under {e['area']}" if e["area"] != "open" else "")
    )


def cmd_radio(s, args):
    """Radio overview, single check, R# 1/2 on radio damage."""
    if not args:
        if not state.company(s):
            print("No CO HQ on the board; communication as specified by the mission.")
            return
        for t in briefing.radio_overview(s):
            print("- " + t)
        return
    if args[0] == "check":
        rules.need(args, 2, _usage("radio"))
    if args[0] == "check" and len(args) == 2:
        # every unit <HQ> can reach
        a = args[1]
        state.unit(s, a)
        ok, no_ = [], []
        for n, e in s["units"].items():
            if n == a or e["side"] != "US":
                continue
            try:
                comms.communication(s, a, n)
                ok.append(n)
            except rules.Violation:
                no_.append(n)
        s.pop("_hints", None)
        print(f"{a} reaches: " + (", ".join(ok) if ok else "nobody") + " [RULE 4.3 p.27]")
        print(f"{a} does not reach: " + (", ".join(no_) if no_ else "-"))
        return
    if args[0] == "check":
        a, b = args[1], args[2]
        state.unit(s, a), state.unit(s, b)
        try:
            comms.communication(s, a, b)
            print(f"{messages.ALLOWED}: {a} and {b} in communication {messages.rule('4.3 p.27')}")
        except rules.Violation as v:
            print(f"{messages.VIOLATION}: {v}")
        for h in dict.fromkeys(s.pop("_hints", [])):
            print(f"{messages.NOTE}: " + h)
        return
    if args[0] == "damage":
        rules.need(args, 4, _usage("radio"))
        card_id, type_, result = args[1], args[2], args[3]
        c = state.card(s, card_id)
        g = [x for x in c.get("assets", []) if x["type"] == type_ and x.get("damage_open")]
        if not g:
            raise rules.Violation(f"On {card_id} there is no {type_} with a pending damage draw")
        if result == "destroyed":
            c["assets"].remove(g[0])
            s.setdefault("radio_destroyed", []).append(f"{g[0]['type']} {g[0]['net']}")
            prot = [f"{type_} {g[0]['net']} on {card_id} destroyed, removed from play [RULE 4.3.5 p.30]"]
        elif result == "intact":
            g[0]["damage_open"] = False
            prot = [
                f"{type_} {g[0]['net']} lies on {card_id}, can be picked up with 4.2.2h (--what={type_}) [RULE 4.3.5 p.30]"
            ]
        else:
            raise rules.Violation(f"intact (intact) | destroyed (destroyed); usage: {_usage('radio')}")
        state.save_state(s, "; ".join(prot), "4.3.5 p.30")
        briefing.print_board(prot, s)
        return
    raise rules.Violation(f"Usage: {_usage('radio')}")


def cmd_drop(s, args):
    """[RULE 5.1.6B p.33] Drop without spending a command, at any time."""
    rules.need(args, 2, _usage("drop"))
    n, what = args[0], args[1]
    e = state.unit(s, n)
    c = state.card(s, e["card"])
    if what.lower() == "casualty":
        if not e.get("carries_casualties"):
            raise rules.Violation(f"{n} is not carrying a casualty")
        e["carries_casualties"] -= 1
        c["casualties"] = c.get("casualties", 0) + 1
        prot = [
            f"{n} drops a casualty on {e['card']}"
            + (" (CCP: evacuation in Clean Up)" if s.get("ccp") == e["card"] else "")
        ]
    elif ":" in what and what.split(":")[0].upper() == "AMMO":  # name the ammo types
        raise rules.Violation(f"Ammo by type: drop <unit> <{'|'.join(rules.AMMO_CAPACITY)}>:<n>")
    elif ":" in what and what.split(":")[0] in rules.AMMO_CAPACITY:
        rules.int_value(what.partition(":")[2], "drop <ammo type>:<n>")  # 'MG:x' was a ValueError in ammo_drop
        prot = []
        combat.ammo_drop(s, e, n, what, prot)
    elif what in (e.get("assets") or []):
        # [RULE 5.1.6B p.33]: put an asset counter (smoke, rifle grenade, pyro ...) on the card (assets_ground, Pick Up 4.2.2h)
        e["assets"].remove(what)
        c.setdefault("assets_ground", []).append(what)
        prot = [f"{n} drops asset {what} on {e['card']} (Pick Up 4.2.2h) [5.1.6B p.33]"]
    elif what.split(":", 1)[0].lower() in ("line", *migrate.german("line")):  # German alias
        number = rules.int_value(what.split(":", 1)[1], "drop Line:<n>") if ":" in what else 1
        if number < 1:
            raise rules.Violation(f"drop Line:<n>: at least 1 Phone Line, got {number}")
        if e.get("lines", 0) < number:
            raise rules.Violation(f"{n} is not carrying {number} Phone Line(s)")
        e["lines"] -= number
        c["line_assets"] = c.get("line_assets", 0) + number
        prot = [f"{n} drops {number} Phone Line(s) as an asset on {e['card']} (no phone line marker) [5.1.6B, D3]"]
    else:
        g = [x for x in comms.radios_of(e) if what in (x["type"], f"{x['type']} {x['net']}")]
        if not g:
            raise rules.Violation(f"{n} is not carrying '{what}'")
        e["radio"].remove(g[0])
        c.setdefault("assets", []).append({"type": g[0]["type"], "net": g[0]["net"], "damage_open": False})
        prot = [f"{n} drops {g[0]['type']} {g[0]['net']} on {e['card']}"]
    state.save_state(s, "; ".join(prot), "5.1.6B p.33")
    briefing.print_board(prot, s)


def cmd_options(s, args):
    if "options" not in s:
        print("This mission has no open rules questions (no field 'options' in the setup).")
        return
    for k, (std, txt) in rules.DEFAULT_OPTIONS.items():
        if not state.is_campaign(s) and int(re.match(r"U(\d+)", k).group(1)) > 13:
            continue
        value = state.option(s, k)
        print(
            f"- {k.split('_')[0]} {k}: {value}"
            + (" (default)" if value == std else f" (default {std})")
            + f"; default reading: {txt}"
        )
    print(
        "Change only by the player's decision (E entry in data/klarstellungen.md) and by adjusting 'options' in the setup or game state."
    )


def cmd_multistory(s, args):
    """[RULE 5.3.3 p.38, 5.2.2B p.36] card carries the Multi-Story symbol: set the flag; if a building cover without
    Upper Story already lies there, add the Upper Story marker with the same value."""
    rules.need(args, 1, _usage("multistory"))
    card_id = args[0]
    c = state.card(s, card_id)
    c["multistory"] = True
    prot = [f"card {card_id}: Multi-Story symbol recorded [5.3.3 p.38]"]
    has_upper_story = any(x["type"] == "Upper Story" for x in c.get("cover", []))
    building = [x for x in c.get("cover", []) if x["type"] in ("Light Building", "Strong Building")]
    if building and not has_upper_story:
        uid = commands.new_cover_marker(s, card_id, "Upper Story", building[0]["value"])
        next(x for x in c["cover"] if x["id"] == uid)["field"] = True  # new_cover_marker just added uid to the card
        prot.append(
            f"Upper Story marker {uid} (+{building[0]['value']}) on {card_id} with the {building[0]['type']} {building[0]['id']}; does not count towards the Cover Potential [5.3.3 p.38]"
        )
    state.save_state(s, "; ".join(prot), "5.3.3 p.38")
    briefing.print_board(prot, s)


def cmd_note(s, args):
    """Free text into the log (corrections, card numbers supplied later)."""
    rules.need(args, 1, _usage("note"))  # an empty note saved an entry 'NOTE: '
    text = " ".join(args)
    state.save_state(s, "NOTE: " + text, None)
    briefing.print_board([text], s)


def _random_column(cards, pick, column, drawn):
    """One R# of the given column; pick() draws one card number (the virtual deck, L762). Columns above 12 are not
    printed: two cards, R7 and R2, value (R2 - 1) * 7 + R7, redrawn while it exceeds the column."""
    while True:
        if column <= 12:
            no = pick()
            drawn.append(f"#{no} R{column}")
            return cards[no]["random"][str(column)]
        a, b = pick(), pick()
        value = (cards[b]["random"]["2"] - 1) * 7 + cards[a]["random"]["7"]
        drawn.append(f"#{a} R7 + #{b} R2 = {value}")
        if value <= column:
            return value


def cmd_sequence(s, args):
    """sequence <item,item,..> [<R#> ..] [--draw]: a random order from R# draws. Scheme: the first number is read in
    the column of the list length and picks from the whole list, the next one in the column one lower picks from the
    rest, and so on; the last item follows. --draw takes the numbers from the virtual Action Deck (deck.py: discard
    pile, reshuffle card); without it the player's draws are given. The result is noted in the log (L681)."""
    from . import deck, vehicles

    words = [a for a in args if not a.startswith("--")]
    rules.need(words, 1, _usage("sequence"))
    items = [x.strip() for x in words[0].split(",") if x.strip()]
    if len(items) < 2 or len(set(items)) != len(items):
        raise rules.Violation("sequence needs at least two different items, separated by commas")
    columns = list(range(len(items), 1, -1))
    drawn = []
    if "--draw" in args:
        cards = vehicles._cards()
        if not cards:
            raise rules.Violation(
                "sequence --draw needs the action card data (data/action_cards.json); give the R# instead"
            )
        numbers = [_random_column(cards, lambda: deck.draw(1, cards)[0][0], col, drawn) for col in columns]
    else:
        numbers = [rules.int_value(x, "sequence <R#>") for x in words[1:]]
        if len(numbers) != len(columns):
            raise rules.Violation(
                f"{len(items)} items: draw {len(columns)} R#, in the columns {', '.join(str(c) for c in columns)} "
                f"(the last item follows), then fof.py sequence {words[0]} <R#> .."
            )
    rest, order = list(items), []
    for col, v in zip(columns, numbers):
        if not 1 <= v <= col:
            raise rules.Violation(f"R# {v} does not exist in column {col} (1 to {col})")
        order.append(rest.pop(v - 1))
    order += rest
    text = f"Order by R# ({', '.join(f'R{c}={v}' for c, v in zip(columns, numbers))}): {', '.join(order)}" + (
        f"; drawn from the virtual deck: {', '.join(drawn)}" if drawn else ""
    )
    state.save_state(s, "NOTE: " + text, None)
    briefing.print_board([text], s)


def cmd_names(s, args):
    """names lat card|numbered: name the generic team counters by type and card, or leave them numbered."""
    if len(args) != 2 or args[0] != "lat" or args[1] not in ("card", "numbered"):
        raise rules.Violation(f"Usage: {_usage('names')}")
    if args[1] == "card":
        s["lat_names"] = "card"
    else:
        s.pop("lat_names", None)
    text = f"Generic team counters are named {'by counter type and card' if args[1] == 'card' else 'by number'}"
    state.save_state(s, text, None)
    briefing.print_board([text], s)


def cmd_visibility(s, args):
    """visibility <light> [<weather>] [--this-turn-only=yes]: [RULE 9.0 p.69] set Light Level and Weather."""
    if not args:
        l, w = geometry.light_weather(s)
        print(
            f"Light {l:+d}, weather {w:+d}, total {l + w:+d}: {'Limited Visibility (9.1)' if l + w >= 2 else 'normal visibility'}"
        )
        return
    o = options.parse_opts(args[1:])
    s["light"] = rules.int_value(args[0], "visibility <light>")
    s.pop("visibility", None)
    if len(args) > 1 and not args[1].startswith("--"):
        s["weather"] = rules.int_value(args[1], "visibility <light> <weather>")
        if o.get("--this-turn-only") == "yes":
            s["weather_this_turn_only"] = True
        else:
            s.pop("weather_this_turn_only", None)  # weather set for good is not reset in Clean Up
    elif o.get("--this-turn-only") == "yes":
        raise rules.Violation(
            "--this-turn-only=yes needs a weather value: visibility <light> <weather> --this-turn-only=yes"
        )
    geometry.update_visibility(s)
    l, w = geometry.light_weather(s)
    txt = f"Visibility: light {l:+d}, weather {w:+d}, total {l + w:+d}" + (
        ": Limited Visibility, 4 Commands per impulse, saving G2/L4/V6, LOS Close Range [9.1]" if l + w >= 2 else ""
    )
    prot = [txt]
    fire.sight_changed(s, prot)
    state.save_state(s, "; ".join(prot), "9.0 p.69")
    briefing.print_board(prot, s)


def cmd_illum(s, args):
    """illum <card> <top> [<bottom>] [--origin=..] | illum <card> remove: [RULE 9.2 p.70] immediately, no Pending, removed in Clean Up."""
    rules.need(args, 2, _usage("illum"))
    card_id = args[0]
    c = state.card(s, card_id)
    if args[1] == "remove":
        c["illum"] = []
        txt = f"Illumination on {card_id} removed"
    else:
        o = options.parse_opts(args[1:])
        remainder = [a for a in args[1:] if not a.startswith("--")]
        rules.need(remainder, 1, _usage("illum"))
        m = {
            "top": rules.int_value(remainder[0], "illum <card> <top>"),
            "bottom": rules.int_value(remainder[1], "illum <card> <top> <bottom>") if len(remainder) > 1 else None,
            "source": options.text_opt(o, "--origin", _usage("illum"), "?"),
        }
        c.setdefault("illum", []).append(m)
        txt = (
            f"Illumination marker {m['top']:+d}"
            + (f"/{m['bottom']:+d}" if m["bottom"] is not None else "")
            + f" ({m['source']}) on {card_id}: "
            f"top value for {card_id}"
            + (", bottom value for the adjacent cards" if m["bottom"] is not None else "")
            + "; not cumulative, light plus illum never better than +0 [9.2]"
        )
        if geometry.light_weather(s)[1] >= 2:
            txt += "; weather +2 or more: cards do not count as illuminated (9.2.1)"
    prot = [txt]
    fire.sight_changed(s, prot)
    state.save_state(s, "; ".join(prot), "9.2 p.70")
    briefing.print_board(prot, s)


def parse_edges(txt):
    if not txt:
        return None
    txt = options.english_value("--edges", txt)  # German edge words (oben, weiss, ...) as aliases
    if txt in ("white", "green"):
        return txt
    r = {}
    for part in txt.split(","):
        k, _, v = part.partition(":")  # 'top' without ':<colour>' was a ValueError
        if k not in ("top", "bottom", "left", "right", "diagonal") or v not in ("white", "green"):
            raise rules.Violation(
                "--edges=top:white|green,bottom:..,left:..,right:..,diagonal:.. (top = toward the enemy)"
            )
        r[k] = v
    for k in ("top", "bottom", "left", "right", "diagonal"):
        r.setdefault(k, "green")
    return r


VEHICLE_PASSAGE = {"yes": True, "normal": True, "slow": "SLOW", "no": False}


def _vehicle_passage(o):
    """--vehicles=normal|slow|no as the card value."""
    if o["--vehicles"] not in VEHICLE_PASSAGE:
        raise rules.Violation("--vehicles=normal|slow|no")
    return VEHICLE_PASSAGE[o["--vehicles"]]


def _record_terrain_type(s, catalog, type_, o):
    """[RULE 2.2.1 p.9] a terrain type of a new deck (e.g. Naktong) is recorded from the card on the board once and
    then reused for every further card of that type."""
    new = {"source": "read from the card on the board when revealed (L482)"}
    for k in ("cc", "cc2", "burst", "cover_max", "cover_draw", "elevation_plus"):
        if o.get("--" + k) is not None:
            new[k] = options.int_opt(o, "--" + k, "--" + k)
    if o.get("--edges"):
        new["edges"] = parse_edges(options.text_opt(o, "--edges", "--edges=top:white,.."))
    if o.get("--vehicles") is not None:
        new["vehicles"] = _vehicle_passage(o)
    catalog[type_] = new
    s.setdefault("_hints", []).append(f"New terrain type {type_} recorded in the catalog: {new}")


def _set_elevation(s, c, card_id, type_, o, plus):
    """Elevation of the card and the dark edges of a Hill card underneath [RULE 2.2.1 p.9, 5.2.2A p.35]."""
    hills = options.int_opt(o, "--hill", "--hill", 0)
    preset = (s.get("card_elevation") or {}).get(card_id)
    if preset and o.get("--hill") is None:
        # L715 [Heartbreak Ridge CSR 5 p.13, map diagrams]: the mission fixes the elevation level of every card (one
        # Hill +n elevation card underneath)
        hills = max(0, preset - 1 - plus)
    # [RULE 2.2.1 p.9, 5.2.2A p.35] each Hill card +1; [Naktong CSR 8 p.14] an Embankment card itself is one level up
    c["elevation"] = 1 + hills + plus
    c.pop("face_down", None)  # entering the terrain of a face-down card flips it
    if hills:
        c["terrain"] = f"{type_} on {hills} Hill"
        if c.get("edges") != "green" and o.get("--edges"):
            s.setdefault("_hints", []).append(
                f"{card_id}: white edges of the {type_} card ignored, the Hill card underneath has dark edges [5.2.2A p.35, rules forum]"
            )
        # [RULE 5.2.2A p.35] "The dark LOS borders on the Hill card supersede any light borders on the non-Hill Terrain card"
        # (rules forum: "There is no white border if you a using terrain on top of a Hill card"); E9
        c["edges"] = "green"


def set_terrain(s, card_id, type_, o):
    catalog = s.setdefault("terrain_catalog", {})
    number = options.text_opt(o, "--no", "--no=<card number>") if o.get("--no") else None
    if type_.startswith("#"):  # 'terrain 23 #48': the card number alone, the type comes from the card database
        number = type_[1:]
    entry = carddb.lookup(s, number)
    if type_.startswith("#"):
        if not entry:
            raise rules.Violation(
                f"Card #{number} is not in the terrain card database of this deck; give the terrain type: terrain <card> <type> --no={number}"
            )
        type_ = entry["terrain"]
    elif entry:
        carddb.check_type(entry, type_, number)
    if type_ not in catalog and entry:
        catalog[type_] = carddb.catalog_entry(entry)
        s.setdefault("_hints", []).append(f"New terrain type {type_} recorded in the catalog from card #{number}")
    if type_ not in catalog and o.get("--new-type") == "yes":
        _record_terrain_type(s, catalog, type_, o)
    if type_ not in catalog:
        raise rules.Violation(
            f"Terrain type '{type_}' not in the catalog: {', '.join(k for k in catalog if k != 'Hill')}; unknown types with all values: --new-type=yes --cc=.. [--cc2=..] --cover_max=.. --cover_draw=.. --edges=.. [--vehicles=normal|slow|no]"
        )
    c = state.card(s, card_id)
    w = {k: v for k, v in catalog[type_].items() if k not in ("source",)}
    c["terrain"] = type_
    for k in (
        "cc",
        "cc2",
        "burst",
        "cover_max",
        "cover_draw",
        "edges",
        "vehicles",
        "mortar_banned",
        "urban",
        "building_table",
        "op",
    ):
        if k in w:
            c[k] = w[k]
    if entry:
        carddb.apply(c, entry, o)  # the printed values of this very card (data/terrain_cards.json)
    for k in ("cc", "cc2", "burst", "cover_max", "cover_draw"):
        if k == "cc2" and o.get("--cc2") == "none":
            c["cc2"] = None  # a card printed without the second C&C value (e.g. a Hedgerow/Bocage with only +2)
        elif o.get("--" + k) is not None:
            c[k] = options.int_opt(o, "--" + k, "--" + k)
    # the edges printed on a card are kept by card number (cards of one type differ), so they are read off once
    printed = s.setdefault("card_edges", {})
    if o.get("--edges"):
        c["edges"] = parse_edges(options.text_opt(o, "--edges", "--edges=top:white,.."))
        if number:
            printed[number] = c["edges"]
    elif number in printed:
        c["edges"] = printed[number]
    elif entry and entry.get("edges"):
        c["edges"] = carddb.edges(entry, o.get("--rotated") == "yes")  # the database is the record, not card_edges
        if not carddb.symmetric(entry) and o.get("--rotated") is None:
            s.setdefault("_hints", []).append(
                f"{card_id}: card #{number} has different edges on opposite sides; taken as printed with the card number "
                f"top right from your side, --rotated=yes if it lies upside down"
            )
    if number:
        c["card_number"] = number
    _set_elevation(s, c, card_id, type_, o, w.get("elevation_plus") or (entry or {}).get("elevation_plus") or 0)
    if o.get("--vehicles") is not None and o.get("--new-type") != "yes":
        c["vehicles"] = _vehicle_passage(o)
    # values the catalog of a new deck did not know yet are kept for further cards of the type (not the edges,
    # which differ from card to card for some types)
    for k in ("cc", "cc2", "burst", "cover_max", "cover_draw", "vehicles"):
        if catalog[type_].get(k) is None and c.get(k) is not None and (o.get("--" + k) is not None or k == "vehicles"):
            catalog[type_][k] = c[k]
    missing = [k for k in ("cc", "cover_max", "cover_draw", "edges") if c.get(k) is None]
    if missing:
        raise rules.Violation(
            f"{type_}: values not recorded ({', '.join(missing)}); read them from the board and give them with --{' --'.join(missing)} (UNVERIFIED in the catalog)"
        )
    available = carddb.hill_cards(s)
    used = sum(
        int(m.group(1)) for c2 in s["cards"].values() if (m := re.search(r" on (\d+) Hill", c2.get("terrain") or ""))
    )
    if available is not None and used > available and not s.get("card_elevation"):
        s.setdefault("_hints", []).append(
            f"{used} Hill cards on the map, the deck has only {available} [2.2.1 p.9]; check the hills entered"
        )
    if "UNVERIFIED" in catalog[type_].get("source", ""):
        s.setdefault("_hints", []).append(
            f"{type_}: catalog values partly UNVERIFIED ({catalog[type_]['source']}); check on the board"
        )
    c.pop("note", None)


def cmd_terrain(s, args):
    """[RULE 2.2.1 p.9] Enter a randomly drawn terrain card: before turn 1 for all cards, later only for cards without terrain."""
    rules.need(args, 2, _usage("terrain"))
    card_id, type_ = args[0], args[1]
    o = options.parse_opts(args[2:])
    c = state.card(s, card_id)
    if c.get("staging"):
        raise rules.Violation("Staging cards stay face down (2.2.1)")
    if c.get("terrain") and not state.in_setup(s) and not geometry.face_down(c):
        raise rules.Violation(f"{card_id} already has terrain ({c['terrain']}); change only before turn 1")
    set_terrain(s, card_id, type_, o)
    rt = c["edges"] if isinstance(c["edges"], str) else ", ".join(f"{a} {b}" for a, b in c["edges"].items())
    prot = [
        f"{card_id}: {c['terrain']} (C&C +{c['cc']}"
        + (f"/+{c['cc2']}" if c.get("cc2") is not None else "")
        + f", Cover {c['cover_max']}/{c['cover_draw']}, edges {rt}"
        + (f", Elevation {c['elevation']}" if c.get("elevation", 1) > 1 else "")
        + "".join(
            f", {label}"
            for k, label in (("multistory", "Multi-Story"), ("op", "OP"), ("helicopter", "helicopter icon (LZ)"))
            if c.get(k)
        )
        + ")"
    ]
    if not state.in_setup(s):
        fire.sight_changed(s, prot)
    state.save_state(s, "Terrain: " + "; ".join(prot), "2.2.1 p.9")
    briefing.print_board(prot, s)


def cmd_extend(s, args):
    """[RULE 8.4.5 p.65] Create a card for placing an enemy package; outside the mission boundaries it is off-limits to US (2.4.1)."""
    rules.need(args, 3, _usage("extend"))
    r, c, type_ = rules.int_value(args[0], "extend <row>"), rules.int_value(args[1], "extend <row> <column>"), args[2]
    o = options.parse_opts(args[3:])
    if r >= 10 or c >= 10:  # '210' would be row 2 column 10 and row 21 column 0 at once
        raise rules.Violation(f"Row {r} column {c}: card ids are not unique from row or column 10 on; not supported")
    card_id = state.card_id(r, c)
    if card_id in s["cards"] or any(
        v["row"] == r and v["column"] == c and not v.get("staging") for v in s["cards"].values()
    ):  # a Staging Area card in the way moves down below the new row (defensive missions, see below)
        raise rules.Violation(f"Card at row {r} column {c} already exists")
    staging_rows = [v["row"] for v in s["cards"].values() if v.get("staging") and not v.get("heli_area")]
    shift = 0
    if r < -3 or c < -3 or (r < 0 and not s.get("no_staging")):
        # L787, L796: three rings to the left and, on a map without Staging Area, below (ids '6m1', 'm15')
        raise rules.Violation(f"Row {r} column {c}: rows below -3 and columns left of -3 are not supported")
    if defense.defensive(s) and r < geometry.first_card_row(s):
        # Naktong M3 'Flanks are Open': 'add a new row below Row 1'; the Staging Area stays below the map (2.5)
        if r < geometry.first_card_row(s) - 1:
            raise rules.Violation(f"New rows below the map one at a time: next is row {geometry.first_card_row(s) - 1}")
        shift = max(staging_rows) - r + 1 if staging_rows and max(staging_rows) >= r else 0
    elif not s.get("no_staging") and r <= (max(staging_rows) if staging_rows else 1):
        raise rules.Violation("No extension behind the Staging Area")
    if not any(
        abs(v["row"] - r) <= 1 and abs(v["column"] - c) <= 1 for v in s["cards"].values() if not v.get("staging")
    ):
        raise rules.Violation("Extension only adjacent to existing cards")
    columns = [v["column"] for v in s["cards"].values() if not v.get("outside") and not v.get("staging")]  # L744
    outside = (
        r > state.top_row(s)
        or c < min(columns)
        or c > max(columns)
        or (bool(s.get("no_staging")) and r < geometry.first_card_row(s))
    )
    limit = s.get("extend_front_rows")
    if limit is not None and (c < min(columns) or c > max(columns) or r > state.top_row(s) + limit or r < 1):
        raise rules.Violation(
            f"No card at row {r} column {c}: the map does not expand to the left or right and at most {limit} row(s) "
            "beyond the top row [CSR 3]"
        )
    s["cards"][card_id] = {"terrain": None, "row": r, "column": c, "cover": [], "external": [], "outside": outside}
    try:
        set_terrain(s, card_id, type_, o)
    except rules.Violation:
        del s["cards"][card_id]
        raise
    for v in s["cards"].values():
        if shift and v.get("staging"):
            v["row"] -= shift
    prot = ([f"Staging Area moves {shift} row(s) down, below the new row {r}"] if shift else []) + [
        f"Card {card_id} (row {r}, column {c}) created: {s['cards'][card_id]['terrain']}"
        + (", outside the mission boundaries: off-limits to friendly units [2.4.1, 8.4.5]" if outside else "")
    ]
    state.save_state(s, "; ".join(prot), "8.4.5 p.65")
    briefing.print_board(prot, s)


OBJECTIVE_USAGE_ROUTE = "objective route <1-4> <card in the rows of the mission's Route Points> (Combat Patrol) [MSR 2]"
OBJECTIVE_USAGE_CONCENTRATION = "objective concentration <card> <fire asset, e.g. '105mm HE'> [RULE 7.16.5 p.59]"
OBJECTIVE_USAGE_PHASELINE = "objective phaseline <n> <row>"
OBJECTIVE_USAGE_FORTIFY = "objective fortify <secured card> foxholes|deepbunker (between attempts) [Naktong M1 p.15]"
OBJECTIVE_NAMES = {
    "primary": "Primary Objective",
    "secondary": "Secondary Objective",
    "ap": "Attack Position",
    "ccp": "Casualty Collection Point",
    "cop": "Combat Outpost",
}


def cmd_objective(s, args):
    """[RULE 2.4.1 p.10, Normandy M1 p.16] Primary/Secondary on row 3 (tool 4), Attack Position on row 2 (tool 3) next to an
    Objective; CCP anywhere before the mission starts (Normandy p.13, 5.1.7); Phase Lines between rows."""
    if not state.is_campaign(s):
        raise rules.Violation("Tactical Controls only in campaign missions")
    if not state.in_setup(s):
        raise rules.Violation("Tactical Controls only before turn 1; later only CCP via 4.2.1l [RULE 2.4.1 p.10]")
    objectives = s.setdefault("objectives", {})
    # every form needs at least two words (route and concentration were exempted and crashed with one)
    rules.need(args, 2, _usage("objective"))
    kind = args[0]
    prot = []
    handler = OBJECTIVE_KINDS.get(kind)
    if handler is not None:
        handler(s, objectives, args, prot)
    elif kind in OBJECTIVE_NAMES:
        objective_card(s, objectives, kind, args[1], prot)
    else:
        raise rules.Violation(f"Usage: {_usage('objective')}")
    state.save_state(s, "Tactical Control: " + "; ".join(prot), "2.4.1 p.10")
    briefing.print_board(prot, s)


def objective_phaseline(s, objectives, args, prot):
    rules.need(args, 3, OBJECTIVE_USAGE_PHASELINE)
    n, row = args[1], rules.int_value(args[2], OBJECTIVE_USAGE_PHASELINE)
    objectives.setdefault("phaselines", {})[n] = row
    prot.append(f"Phase Line {n} between row {row} and {row + 1}")


def objective_route(s, objectives, args, prot):
    rules.need(args, 3, OBJECTIVE_USAGE_ROUTE)
    num, card_id = rules.int_value(args[1], OBJECTIVE_USAGE_ROUTE), args[2]
    c = state.card(s, card_id)
    if (
        not s.get("patrol_mission")
        or num not in (1, 2, 3, 4)
        or not campaign.patrol_plan(s)["route_rows"][0] <= c["row"] <= campaign.patrol_plan(s)["route_rows"][1]
        or c.get("outside")
    ):
        raise rules.Violation(OBJECTIVE_USAGE_ROUTE)
    r = objectives.setdefault("route", {})
    if card_id in [v for k_, v in r.items() if int(k_) != num]:
        raise rules.Violation("Route Points on four different cards [MSR 2]")
    r[str(num)] = card_id
    prot.append(f"Route Point {num} on {card_id}; enter in order 1-4, remove the marker on entering [MSR 2]")


def objective_concentration(s, objectives, args, prot):
    # Artillery Concentration before the mission starts or before each patrol (7.16.5, Normandy M3 p.24)
    rules.need(args, 3, OBJECTIVE_USAGE_CONCENTRATION)
    card_id, ag = args[1], " ".join(args[2:])
    state.card(s, card_id)
    if ag not in (s.get("fm_values") or {}):
        raise rules.Violation(f"Unknown fire asset: {ag}; available: {', '.join(s.get('fm_values', {}))}")
    s.setdefault("target_marker", {})[fire_support.target_marker_key(s, ag)] = card_id
    s["concentrations_placed"] = True
    prot.append(
        f"Artillery Concentration: Target marker {fire_support.target_marker_key(s, ag)} on {card_id}; Call for Fire of this fire asset on {card_id} +1 card [RULE 7.16.5 p.59, Normandy M3 p.24]"
    )


def objective_fortify(s, objectives, args, prot):
    """[Naktong M1 p.15 Tactical Controls]: 'In between attempts, select two secured cards and place 2 new Foxholes
    (if available) on one and 1 Deep Bunker (CSR 7) on the other' (attempt_plan.fortify in the setup)."""
    spec = s.get("fortify_between_attempts")
    if not spec or not s.get("reattempt_setup"):
        raise rules.Violation("Fortifications only between attempts when the mission allows them [Naktong M1 p.15]")
    rules.need(args, 3, OBJECTIVE_USAGE_FORTIFY)
    card_id, what = args[1], args[2].lower()
    if what not in ("foxholes", "deepbunker"):
        raise rules.Violation(OBJECTIVE_USAGE_FORTIFY)
    from . import campaign

    if not campaign.secured_for_reattempt(s, card_id):
        raise rules.Violation(f"{card_id} is not a secured card [Naktong M1 p.15]")
    done = s.setdefault("fortifications_placed", {})
    if what in done:
        raise rules.Violation(f"{what} already placed on {done[what]} in this break")
    other = done.get("deepbunker" if what == "foxholes" else "foxholes")
    if other == card_id:
        raise rules.Violation("Foxholes and Deep Bunker go on two different secured cards [Naktong M1 p.15]")
    if what == "foxholes":
        for _ in range(spec.get("foxholes", 2)):
            prot.append(f"Foxholes marker {commands.new_cover_marker(s, card_id, 'Foxholes', 1)} (+1) on {card_id}")
    else:
        v = s.get("cover_values", {}).get("Deep Bunker", 5)
        prot.append(
            f"Deep Bunker marker {commands.new_cover_marker(s, card_id, 'Deep Bunker', v)} (+{v}) on {card_id} [CSR 7]"
        )
    done[what] = card_id


def objective_fpf(s, objectives, args, prot):
    """objective fpf <card> <fire asset>: FPF marker before the mission [RULE 7.16.2D p.58]."""
    rules.need(args, 3, "objective fpf <card> <fire asset, e.g. '105mm HE'>")
    defense.fpf_place(s, args[1], " ".join(args[2:]), prot)


def objective_foxholes(s, objectives, args, prot):
    """objective foxholes <card> <n>: Foxholes of a Defensive Mission before turn 1 (foxhole_setup: rows, total, per
    card; Foxholes already on the map count, Naktong M3 MSR 1 keeps those of Mission 2)."""
    spec = s.get("foxhole_setup")
    if not spec:
        raise rules.Violation("This mission places no Foxholes")
    rules.need(args, 3, "objective foxholes <card> <n>")
    card_id, k = args[1], rules.int_value(args[2], "objective foxholes <card> <n>")
    c = state.card(s, card_id)

    def foxholes(cards):
        return sum(1 for x in cards for cv in x.get("cover", []) if cv["type"] == "Foxholes")

    if not spec_card(spec, card_id, c):
        raise rules.Violation(f"Foxholes only {spec_where(spec)} [{spec['rule']}]")
    if spec.get("occupied"):  # L749: one Foxholes marker on each US-occupied card, set the units up first
        if not state.units_on(s, card_id, "US"):
            raise rules.Violation(f"Foxholes only on US-occupied cards; {card_id} holds no unit yet [{spec['rule']}]")
        if foxholes([c]) + k > spec["per_card"]:
            raise rules.Violation(f"At most {spec['per_card']} Foxholes per card [{spec['rule']}]")
        for _ in range(k):
            prot.append(f"Foxholes marker {commands.new_cover_marker(s, card_id, 'Foxholes', 1)} (+1) on {card_id}")
        return
    if foxholes([c]) + k > spec["per_card"]:
        raise rules.Violation(
            f"At most {spec['per_card']} Foxholes per card; {card_id} has {foxholes([c])} [{spec['rule']}]"
        )
    total = foxholes(x for kk, x in s["cards"].items() if spec_card(spec, kk, x))
    if spec.get("total") is not None and total + k > spec["total"]:
        raise rules.Violation(f"{spec['total']} Foxholes in all; {total} already {spec_where(spec)} [{spec['rule']}]")
    for _ in range(k):
        prot.append(f"Foxholes marker {commands.new_cover_marker(s, card_id, 'Foxholes', 1)} (+1) on {card_id}")
    prot.append(f"Foxholes {spec_where(spec)}: {total + k}" + (f" of {spec['total']}" if spec.get("total") else ""))


def objective_bunker(s, objectives, args, prot):
    """objective bunker <card> <card it faces>: the Bunker of a Defensive Mission before turn 1 (bunker_setup: rows,
    total, value, capacity). [RULE 5.3.2 p.37]: the marker holds a limited number of steps and its arrow, set when it
    is placed, is the only direction its occupants fire in."""
    spec = s.get("bunker_setup")
    usage = "objective bunker <card> <card the arrow points to>"
    if not spec:
        raise rules.Violation("This mission places no Bunker")
    rules.need(args, 3, usage)
    card_id, toward = args[1], args[2]
    c = state.card(s, card_id)
    state.card(s, toward)
    if not spec_card(spec, card_id, c):
        raise rules.Violation(f"Bunker only {spec_where(spec)} [{spec['rule']}]")
    placed = [k for k, x in s["cards"].items() for cv in x.get("cover", []) if cv.get("setup_bunker")]
    if len(placed) >= spec.get("total", 1):
        raise rules.Violation(f"Bunker already placed on {', '.join(placed)} [{spec['rule']}]")
    for lim in spec.get("limits", []):  # L803: e.g. two Bunkers on the perimeter cards and one on the centre card
        if card_id in lim["cards"] and sum(1 for k in placed if k in lim["cards"]) >= lim["total"]:
            raise rules.Violation(f"At most {lim['total']} Bunker on {', '.join(lim['cards'])} [{spec['rule']}]")
    d = geometry.direction(s, card_id, toward)
    if d == (0, 0):
        raise rules.Violation(f"{usage}: the arrow points to another card [5.3.2 p.37]")
    v = spec.get("value", s.get("cover_values", {}).get("Bunker", 3))
    cv = commands.add_cover_marker(s, card_id, "Bunker", v)
    cv.update(capacity=spec.get("capacity", 4), direction=list(d), setup_bunker=True)
    prot.append(
        f"Bunker marker {cv['id']} (+{v}, {cv['capacity']} steps) on {card_id}, arrow towards {toward}: units inside "
        f"fire only in this direction and not at Point Blank [5.3.2 p.37, {spec['rule']}]"
    )


def objective_claymore(s, objectives, args, prot):
    """objective claymore <card>: a Claymore of a Defensive Mission before turn 1 (claymore_setup: total, cards,
    value, rule) [RULE 7.9.2 p.54]."""
    spec = s.get("claymore_setup")
    if not spec:
        raise rules.Violation("This mission places no Claymores")
    rules.need(args, 2, "objective claymore <card>")
    card_id = args[1]
    c = state.card(s, card_id)
    if spec.get("cards") and card_id not in spec["cards"]:
        raise rules.Violation(f"Claymores only on {', '.join(spec['cards'])} [{spec['rule']}]")
    placed = sum(x.get("claymore", 0) for x in s["cards"].values())
    if placed >= spec["total"]:
        raise rules.Violation(f"All {spec['total']} Claymores are placed [{spec['rule']}]")
    c["claymore"] = c.get("claymore", 0) + 1
    prot.append(f"Claymore marker on {card_id} ({placed + 1} of {spec['total']}) [7.9.2 p.54, {spec['rule']}]")


OBJECTIVE_KINDS = {
    "claymore": objective_claymore,
    "fpf": objective_fpf,
    "foxholes": objective_foxholes,
    "bunker": objective_bunker,
    "fortify": objective_fortify,
    "phaseline": objective_phaseline,
    "route": objective_route,
    "concentration": objective_concentration,
}


def objective_card(s, objectives, kind, card_id, prot):
    """Primary/Secondary, Attack Position, CCP or Combat Outpost on card card_id."""
    c = state.card(s, card_id)
    top = state.top_row(s)
    # the mission may name other rows (objective_rows, tool rows) and the objective the Attack Position must touch
    # (ap_neighbours), e.g. Normandy M7 p.42: Primary row 6, Secondary row 5, Attack Position row 4 next to the Secondary
    rows = s.get("objective_rows") or {}
    src = s.get("objectives_source", "Normandy M1 p.16, M2 p.20")
    if kind in ("primary", "secondary"):
        row = rows.get(kind, top)
        if c["row"] != row or c.get("staging"):
            name = "Primary" if kind == "primary" else "Secondary"
            raise rules.Violation(
                f"{name} only on tool row {row}" + (" (top mission row)" if row == top else "") + f" [{src}]"
            )
        other = objectives.get("secondary" if kind == "primary" else "primary")
        if other == card_id:
            raise rules.Violation("Primary and Secondary on different cards")
    elif kind == "ap":
        row = rows.get("ap", top - 1)
        if c["row"] != row:
            raise rules.Violation(f"Attack Position only on tool row {row} [{src}]")
        neighbours = s.get("ap_neighbours") or ["primary", "secondary"]
        objs = [objectives.get(k) for k in neighbours]
        if not any(o_ and geometry.adjacent(s, card_id, o_) for o_ in objs):
            names = " or ".join({"primary": "Primary", "secondary": "Secondary"}[k] for k in neighbours)
            raise rules.Violation(
                f"Attack Position must be adjacent to the {names}; place the Objectives first [{src}]"
            )
    elif kind == "ccp":
        if s.get("medevac") and not c.get("helicopter"):  # L823: the MEDEVAC LZ needs a card helicopters can land on
            raise rules.Violation(f"MEDEVAC LZ only on a card with a helicopter icon, {card_id} has none [11.1.3 p.78]")
        s["ccp"] = card_id
    elif kind == "cop":
        if c["row"] != 2 or not s.get("patrol_mission"):
            raise rules.Violation("Combat Outpost on a card in row 2 (Combat Patrol mission) [Normandy M3 p.24, 2.6.1]")
        if c.get("pc"):
            state.clear_pc(c, promote=False)
            s.get("pc_start", {}).pop(card_id, None)
            prot.append(f"PC marker removed from {card_id} (no PC on the COP) [Normandy M3 p.24, 2.6.1]")
        n_fh = sum(1 for cv in c.get("cover", []) if cv["type"] == "Foxholes")
        for _ in range(max(0, 2 - n_fh)):
            prot.append(f"Foxholes marker {commands.new_cover_marker(s, card_id, 'Foxholes', 1)} (+1) on {card_id}")
    if kind != "ccp":
        objectives[kind] = card_id
    name = "MEDEVAC LZ" if kind == "ccp" and s.get("medevac") else OBJECTIVE_NAMES[kind]
    prot.append(f"{name} on {card_id}")


VALUE_FIELDS = ("vof_rating", "range", "ft_vof", "ft_range", "experience", "steps", "lat_vof")


def cmd_values(s, args):
    """Enter unverified counter values from the components. Every entry is logged. During play only with --reason
    (a counter photo shows a value the setup data had wrong; the board is the master)."""
    o = options.parse_opts([a for a in args if a.startswith("--")])
    args = [a for a in args if not a.startswith("--")]
    if not state.in_setup(s) and not o.get("--reason"):
        raise rules.Violation(
            "During play counter values change only with a reason: set <unit> field=value --reason=<counter photo ...>"
        )
    rules.need(args, 2, _usage("set"))
    n = args[0]
    e = state.unit(s, n)
    reason = options.text_opt(o, "--reason", _usage("set"))
    prot = [f"counter correction during play ({reason})"] if reason else []
    for a in args[1:]:
        k, eq, v = a.partition("=")
        k = migrate.WORDS.get(k, k)  # German field names (reichweite=, erfahrung=, ...) as aliases
        if not eq:  # 'set <unit> vof_rating A' (no '=') was a ValueError
            raise rules.Violation(f"'{a}': field=value expected; usage: {_usage('set')}")
        if k not in VALUE_FIELDS:
            raise rules.Violation(f"Field {k} cannot be changed; allowed: {', '.join(VALUE_FIELDS)}")
        if v in ("null", "-") and k == "steps":  # steps=None crashed every step sum later
            raise rules.Violation("steps cannot be cleared; give the number of steps (at least 1)")
        if v in ("null", "-"):
            v2 = None
        elif k == "steps":
            v2 = rules.int_value(v, "set <unit> steps=<n>")
            if v2 < 1:
                raise rules.Violation(f"steps={v2}: at least 1 step")
        elif k == "lat_vof":  # L795: VOF of the generic Fire Team the unit turns into (campaign breakdown chart)
            v2 = {"Fire Team": v}
        else:
            v2 = v
        e[k] = v2
        prot.append(f"{n}: {k} = {v2} (from the counter)")
    state.save_state(s, "; ".join(prot), None)
    briefing.print_board(prot, s)


def setup_campaign_options(s, n, e, o, prot):
    """Extra options of 'setup' for the campaign (CSR 1, CSR 2, 2.3.4, 4.4.1), applied in this order."""
    for key, step in CAMPAIGN_SETUP_STEPS:
        if key in o:
            step(s, n, e, o, prot)


def setup_net(s, n, e, o, prot):
    """--net=radio|phone: CO TAC Net with SCR536 radios or EE8 field phones and Phone Lines [CSR 1 p.13]."""
    if n != s.get("co_hq"):
        raise rules.Violation('give --net with the CO HQ: setup "CO HQ" --net=radio|phone')
    if o["--net"] not in ("radio", "phone"):
        raise rules.Violation("--net=radio|phone")
    old = s.get("co_tac_medium")
    s["co_tac_medium"] = o["--net"]
    type_new, type_old = ("EE8", "SCR536") if o["--net"] == "phone" else ("SCR536", "EE8")
    for g in [g for x in s["units"].values() for g in x.get("radio", [])] + s.get("radio_free", []):
        if g["net"] == "CO TAC" and g["type"] == type_old:
            g["type"] = type_new  # the free pool device follows the CSR 1 choice too
    if o["--net"] == "phone":
        s["lines_pool"] = s.get("phone_lines", 4) - sum(x.get("lines", 0) for x in s["units"].values())
    else:
        for x in s["units"].values():
            x.pop("lines", None)
        s.pop("lines_pool", None)
    prot.append(
        f"CO TAC Net with {'EE8 Field Phones, ' + str(s.get('phone_lines', 4)) + ' Phone Lines' if o['--net'] == 'phone' else 'SCR536 radio'}"
        + (f" (previously {old})" if old and old != o["--net"] else "")
        + "; BN TAC and FD nets stay radio [CSR 1 p.13, 4.3.3 p.27]"
    )


def setup_mortar_option(s, o, prot):
    """[Vietnam CSR 2 p.14] Before each mission the player picks the 81mm mortar section or the 4th Platoon: the
    units of the choice come from the setup key mortar_options, those of the other choice leave."""
    choice = o["--mortar"]
    if choice not in s["mortar_options"]:
        raise rules.Violation("--mortar=" + "|".join(s["mortar_options"]))
    for other, units in s["mortar_options"].items():
        for name in units:
            if other != choice:
                s["units"].pop(name, None)  # a setup choice, not a removal from play
            elif name not in s["units"]:
                s["units"][name] = copy.deepcopy(units[name])
    s["mortar_choice"] = choice
    prot.append(f"CSR 2: {', '.join(s['mortar_options'][choice])} take part in this mission [CSR 2 p.14]")


def setup_mortar(s, n, e, o, prot):
    """--mortar=section|teams: the 60mm Mortar Section or three 1-step Mortar Teams [CSR 2 p.13]."""
    if s.get("mortar_options"):
        return setup_mortar_option(s, o, prot)
    if o["--mortar"] not in ("section", "teams"):
        raise rules.Violation("--mortar=section|teams")
    if s.get("mortar_choice") == o["--mortar"]:
        pass
    elif o["--mortar"] == "teams":
        section = s["units"].pop("Mtr Sec", None)  # CSR 2 setup choice, not a removal from play
        if section is None:
            raise rules.Violation("Mtr Sec no longer in play")
        for team_name, td in s.get("reserve_units", {}).items():
            team = copy.deepcopy(td)
            team.update(
                card=section["card"],
                platoon=section.get("platoon"),
                attached_to=list(section.get("attached_to", [])),
                area="open",
                status=[],
            )
            team["radio"] = []
            s["units"][team_name] = team
        s["mtr_sec_radio_free"] = section.get("radio", [])
        prot.append(
            "CSR 2: three 1-step Mortar Teams 1/Mtr, 2/Mtr, 3/Mtr (G!, 4 Mtr ammo each, each carries 2) instead of the Section; the Section radio "
            "can be assigned freely: setup <unit> --device=SCR536 [CSR 2 p.13]"
        )
    else:
        if "Mtr Sec" not in s["units"]:
            teams = [team_name for team_name in s.get("reserve_units", {}) if team_name in s["units"]]
            ref = s["units"][teams[0]] if teams else {}
            for team_name in teams:
                del s["units"][
                    team_name
                ]  # setup choice (CSR 2): the Section replaces the teams, not a removal from play
            section = copy.deepcopy(s["setup_units"]["Mtr Sec"])
            section.update(
                card=ref.get("card"), platoon=ref.get("platoon"), attached_to=list(ref.get("attached_to", []))
            )
            section["radio"] = s.pop("mtr_sec_radio_free", section.get("radio", []))
            s["units"]["Mtr Sec"] = section
        prot.append("CSR 2: 60mm Mortar Section (H, 3 steps, 4 Mtr ammo, abstracted carriers) [CSR 2 p.13]")
    s["mortar_choice"] = o["--mortar"]


def setup_jeep(s, n, e, o, prot):
    """--jeep=yes|no: mount the Arty FD Net SCR610 in the Arty Jeep (Normandy CSR 1 p.13, only in missions that offer it,
    field arty_jeep_possible). The jeep carries only the Arty FO; the radio cannot be a manpack until the next mission."""
    from . import vehicles

    if not s.get("arty_jeep_possible"):
        raise rules.Violation(
            "This mission offers no Arty Jeep (CSR 1: 'In some missions, the option ... may be available')"
        )
    if not any(g["net"] == "Arty FD" for g in e.get("radio", [])):
        raise rules.Violation('Give --jeep with the Arty FO: setup "Arty FO" --jeep=yes|no [Normandy CSR 1 p.13]')
    choice = o["--jeep"]
    if choice not in ("yes", "no"):
        raise rules.Violation("--jeep=yes|no")
    s["arty_jeep_choice"] = choice
    radios = [g for g in e.get("radio", []) if g["net"] == "Arty FD"]
    if choice == "yes":
        if vehicles.ARTY_JEEP not in s["units"]:
            s["units"][vehicles.ARTY_JEEP] = vehicles.arty_jeep_unit(e)
        s["units"][vehicles.ARTY_JEEP]["card"] = e.get("card")
        e["on_board"], e["area"] = vehicles.ARTY_JEEP, "open"
        for g in radios:
            g["mounted"] = vehicles.ARTY_JEEP
        prot.append(
            f"CSR 1: {n} with the SCR610 in the {vehicles.ARTY_JEEP} (carries only {n}; automatically Activated for Vehicle "
            "Movement while he is on board; the SCR610 works only on board, no manpack until the next mission) [Normandy CSR 1 p.13]"
        )
    else:
        s["units"].pop(vehicles.ARTY_JEEP, None)  # setup choice (CSR 1), not a removal from play
        e.pop("on_board", None)
        for g in radios:
            g.pop("mounted", None)
        prot.append(f"CSR 1: no Arty Jeep, {n} carries the SCR610 as a manpack [Normandy CSR 1 p.13]")


def setup_device(s, n, e, o, prot):
    """--device=<type>: a freely assignable radio to any unit: the Mortar Section's radio once teams were chosen
    [CSR 2 p.13], or a device from the mission's free pool 'radio_free' (Naktong p.12: 'SCR536 radios x6: one for
    each HQ, the rest to any other units as desired')."""
    for key, label in (("mtr_sec_radio_free", "Section device, CSR 2"), ("radio_free", "free device from the TO&E")):
        free = s.get(key, [])
        g = [x for x in free if x["type"] == o["--device"]]
        if g:
            if any(x["net"] == g[0]["net"] for x in e.get("radio", [])):
                raise rules.Violation(f"{n} already has a {g[0]['net']} device")
            free.remove(g[0])
            e.setdefault("radio", []).append(g[0])
            # the reattempt reset restores radios from setup_units; a device handed out here stays with the unit
            orig = s.get("setup_units", {}).get(n)
            if orig is not None:
                orig["radio"] = copy.deepcopy(e["radio"])
            prot.append(f"{n} receives {g[0]['type']} {g[0]['net']} ({label}) [2.3.4 p.10]")
            return
    pool = [x["type"] for k in ("mtr_sec_radio_free", "radio_free") for x in s.get(k, [])]
    raise rules.Violation(
        f"No free {o['--device']}: free devices {', '.join(pool) or 'none'} (Mortar Section radio only after teams were "
        "chosen, CSR 2 p.13; mission pool 'radio_free')"
    )


def setup_assets(s, n, e, o, prot):
    """--asset=<type>[,<type>..]: assets from the pool [RULE 2.3.4 p.10, Normandy p.13]."""
    pool = s.setdefault("assets_pool", {})
    for type_ in options.list_option(o, "--asset"):
        if pool.get(type_, 0) <= 0:
            raise rules.Violation(
                f"Asset {type_} not (or no longer) in the pool: {', '.join(f'{k} {v}' for k, v in pool.items() if v)} [Normandy p.13]"
            )
        if type_ == "Starlight Scope" and e["type"] != "Squad":
            raise rules.Violation(f"Starlight Scopes go to squads only; {n} is a {e['type']} [9.3, rules forum]")
        if type_ == "Rifle Grenade":
            if e["type"] != "Squad" and not state.is_lat(e):
                s.setdefault("_hints", []).append("Rifle Grenade: intended for Rifle Squads (Unit Guide p.11)")
            pl = e.get("platoon")
            # Normandy p.13 one 1-shot counter per platoon; Naktong p.12 one 2-shot counter per platoon
            # (setup key rifle_grenades_per_platoon = 2, one entry per shot, both on the unit holding the counter)
            limit = s.get("rifle_grenades_per_platoon", 1)
            already = [
                m
                for m, x in s["units"].items()
                for a in x.get("assets", [])
                if a == "Rifle Grenade" and x.get("platoon") == pl
            ]
            if pl and len(already) >= limit:
                raise rules.Violation(
                    f"Rifle Grenades: at most {limit} per platoon, platoon {pl} already has {len(already)} ({already[0]})"
                    + (" [Normandy p.13]" if limit == 1 else " [Naktong p.12: one 2-shot counter per platoon]")
                )
            if pl and limit > 1 and already and already[0] != n:
                raise rules.Violation(
                    f"Rifle Grenades: the {limit}-shot counter of platoon {pl} stays with one unit ({already[0]}) [Naktong p.12]"
                )
        pool[type_] -= 1
        e.setdefault("assets", []).append(type_)
        prot.append(f"{n} receives asset {type_} [2.3.4 p.10]")


def setup_lines(s, n, e, o, prot):
    """--lines=<n>: Phone Lines a unit carries, from the pool [CSR 1 p.13, 4.3.4 p.28]."""
    if s.get("co_tac_medium") != "phone":
        raise rules.Violation(
            'Phone Lines only if the CO TAC Net uses telephones: setup "CO HQ" --net=phone [CSR 1 p.13]'
        )
    k = options.int_opt(o, "--lines", "--lines")
    if k < 0:
        raise rules.Violation(f"--lines={k}: a number of Phone Lines (0 or more) is expected")
    free = s.get("lines_pool", 0) + e.get("lines", 0)
    if k > free:
        raise rules.Violation(f"Only {free} Phone Lines available [CSR 1 p.13]")
    s["lines_pool"] = free - k
    e["lines"] = k
    prot.append(f"{n} carries {k} Phone Line(s); lays one each time it leaves a card [4.3.4 p.28]")


def setup_pyro(s, n, e, o, prot):
    """--pyro=<type>:<code>: signal assignment in the Mission Log [RULE 4.4.1 p.30]."""
    type_, sep, code = options.text_opt(o, "--pyro", "--pyro=<type>:<code>").partition(":")
    if not sep or not code:  # '--pyro=RSP' without ':<code>' was a ValueError
        raise rules.Violation("--pyro=<type>:<code>, e.g. --pyro=RSP:CF [4.4.1 p.30]")
    if type_ not in rules.PYRO_AERIAL + rules.PYRO_COLOR:
        raise rules.Violation(f"Signal devices: {', '.join(rules.PYRO_AERIAL[:4] + rules.PYRO_COLOR)} [4.4.1 p.30]")
    if s.get("type") == "defensive":
        if code not in rules.PYRO_CODES_DEF:
            raise rules.Violation(f"Code from the defensive list: {', '.join(rules.PYRO_CODES_DEF)} [4.4.1 p.30]")
    elif s.get("patrol_mission"):
        # [RULE 4.4.1 p.30] Patrol Mission Pyrotechnic Signal Options
        if code not in rules.PYRO_CODES_PAT and not re.fullmatch(r"M2RP[1-4]", code):
            raise rules.Violation("code from the patrol list: CF, M2RP<1-4>, M2PO, M2S [4.4.1 p.30]")
    elif code not in rules.PYRO_CODES_OFF and not re.fullmatch(r"XPL\d+", code):
        raise rules.Violation(f"Code from the offensive list: {', '.join(rules.PYRO_CODES_OFF)}, XPL<n> [4.4.1 p.30]")
    s.setdefault("pyro_codes", {})[type_] = code
    prot.append(f"Mission Log: {type_} = {code} [4.4.1 p.30]")


LEVELS = {"G": "Green", "L": "Line", "V": "Veteran"}


def setup_levels(s, n, e, o, prot):
    """--levels=V,L,G: the experience of each step from the campaign's pool; the unit level follows table 12.6
    [Vietnam p.12: the player distributes the pool freely, RULE 12.6 p.82]."""
    if not s.get("experience_pool"):
        raise rules.Violation("--levels: this mission has no experience pool to distribute")
    if n in s["experience_pool"].get("fixed", []):
        raise rules.Violation(f"{n} starts at a fixed experience level, it takes no steps from the pool [TO&E]")
    levels = [LEVELS.get(x.strip().upper()[:1]) for x in options.list_option(o, "--levels")]
    if len(levels) != state.steps(e) or None in levels:
        raise rules.Violation(f"--levels: {state.steps(e)} level(s) for {n}, each G, L or V (e.g. --levels=V,L,G)")
    level = campaign.experience_from_steps(levels)
    if level is None:
        raise rules.Violation(f"{n}: the step mix {'+'.join(x[0] for x in levels)} is not in table 12.6")
    e["step_levels"], e["experience"] = levels, level
    prot.append(
        f"{n}: steps {'+'.join(x[0] for x in levels)}, experience {level} [RULE 12.6 p.82]; " + pool_status(s)[1]
    )


def pool_status(s):
    """(open, text): the steps taken from the experience pool against the pool of the chosen company option."""
    pool = s["experience_pool"]
    total = pool["pools"].get(s.get("mortar_choice") or "", {})
    units = {
        n: e
        for n, e in s["units"].items()
        if e.get("side") == "US" and not e.get("attachment") and n not in pool.get("fixed", [])
    }
    used = {k: sum((e.get("step_levels") or []).count(k) for e in units.values()) for k in LEVELS.values()}
    todo = [n for n, e in units.items() if len(e.get("step_levels") or []) != state.steps(e)]
    text = "experience pool: " + ", ".join(f"{k} {used[k]}/{total.get(k, '?')}" for k in LEVELS.values())
    return bool(todo) or (bool(total) and used != total), text + (
        f"; still without levels: {', '.join(todo)}" if todo else ""
    )


# order of the original if-chain: net before mortar before device before assets before lines before pyro
CAMPAIGN_SETUP_STEPS = (
    ("--net", setup_net),
    ("--mortar", setup_mortar),
    ("--levels", setup_levels),
    ("--device", setup_device),
    ("--jeep", setup_jeep),
    ("--asset", setup_assets),
    ("--lines", setup_lines),
    ("--pyro", setup_pyro),
    ("--fpl", lambda s, n, e, o, prot: defense.fpl_set(s, n, e, o["--fpl"], prot)),
)


def campaign_setup_notes(s):
    """[RULE 2.3.4 p.10]: assets not handed out, signal assets without an order, CCP missing (not blocking)."""
    h = []
    remainder = {k: v for k, v in (s.get("assets_pool") or {}).items() if v}
    if remainder:
        h.append(
            "assets still in the pool: "
            + ", ".join(f"{k} {v}" for k, v in remainder.items())
            + " (setup <unit> --asset=<type>)"
        )
    sig = {"RSP", "RSC", "GSP", "GSC", "Red Smoke", "Green Smoke", "Yellow Smoke", "Purple Smoke"}
    distributed = {a for e in s["units"].values() for a in e.get("assets", []) if a in sig}
    without = sorted(distributed - set(s.get("pyro_codes") or {}))
    if without:
        h.append("signals without an order: " + ", ".join(without) + " (setup <unit> --pyro=<type>:<code>, 4.4.1)")
    if s.get("radio_free"):
        h.append(
            "free radios: "
            + ", ".join(f"{g['type']} {g['net']}" for g in s["radio_free"])
            + " (setup <unit> --device=<type>, 2.3.4)"
        )
    spec = s.get("foxhole_setup")
    if spec:
        n = sum(
            1
            for kk, c in s["cards"].items()
            if spec_card(spec, kk, c)
            for x in c.get("cover", [])
            if x["type"] == "Foxholes"
        )
        if spec.get("occupied"):
            bare = sorted(
                k
                for k, c in s["cards"].items()
                if spec_card(spec, k, c)
                and state.units_on(s, k, "US")
                and not any(x["type"] == "Foxholes" for x in c.get("cover", []))
            )
            if bare:
                h.append(f"Foxholes missing on {', '.join(bare)}: objective foxholes <card> 1 [{spec['rule']}]")
        elif spec.get("total") is not None and n < spec["total"]:
            h.append(
                f"Foxholes {n} of {spec['total']} {spec_where(spec)}: objective foxholes <card> <n> [{spec['rule']}]"
            )
    if s.get("bunker_setup") and sum(
        1 for c in s["cards"].values() for cv in c.get("cover", []) if cv.get("setup_bunker")
    ) < s["bunker_setup"].get("total", 1):
        h.append(f"Bunker: objective bunker <card> <card the arrow points to> [{s['bunker_setup']['rule']}]")
    for k, c in s["cards"].items():
        spec = c.get("detachment")
        if spec and len(state.units_on(s, k, "US")) < spec["count"]:
            h.append(
                f"Set {spec['count']} units of type {spec.get('type', 'Squad')} aside: setup <unit> {k} [{spec['rule']}]"
            )
    cs = s.get("claymore_setup")
    if cs and sum(c.get("claymore", 0) for c in s["cards"].values()) < cs["total"]:
        h.append(f"Claymores: objective claymore <card>, {cs['total']} in all [{cs['rule']}]")
    if "ccp" in s.get("objectives", {}) and not (
        s.get("ccp") or s["objectives"].get("ccp")
    ):  # objective ccp writes s["ccp"]
        h.append("CCP: objective ccp <card> (5.1.7)")
    return h


def _patrol_setup_errors(s):
    """The mandatory choices of a Combat Patrol [Normandy M3 p.24, MSR 1, MSR 2]."""
    f = []
    plan = campaign.patrol_plan(s)
    if s.get("light") is None:
        f.append("Patrol visibility: draw R#4 (1=+2 ... 4=+5), fof.py visibility <light> [Normandy M3 p.24, M3-2]")
    objectives = s.get("objectives", {})
    if plan["cop"] and not objectives.get("cop"):
        f.append("Combat Outpost: objective cop <card in row 2> [p.24]")
    if not objectives.get("primary"):
        f.append(f"Primary Objective: objective primary <card in row {plan['primary_row']}> [{plan['source']}]")
    if len(objectives.get("route", {})) < 4:
        f.append(
            f"Route Points: objective route <1-4> <card in rows {plan['route_rows'][0]}-{plan['route_rows'][1]}> [MSR 2]"
        )
    if not (s.get("patrol") or {}).get("platoon"):
        f.append("Patrol: patrol start <1|2|3> [--with=..] [MSR 1]")
    return f


def _start_cards(s):
    """Where units set up: the rows of a field setup (defensive missions), else the Staging Area cards."""
    if (s.get("setup_field") or {}).get("cards"):
        return "one of " + ", ".join(s["setup_field"]["cards"])
    if s.get("setup_field"):
        return (
            "card in row "
            + "/".join(str(r) for r in s["setup_field"].get("rows", [1]))
            + (" or a Staging Area card" if s["setup_field"].get("staging") else "")
        )
    st = sorted(k for k, c in s["cards"].items() if c.get("staging"))
    return f"{st[0]}-{st[-1]}" if st else "card"


def check_campaign_setup(s):
    """Before the first 'phase next': mandatory mission choices done?"""
    f = []
    without = [
        n
        for n, e in s["units"].items()
        if e["side"] == "US"
        and not e.get("card")
        and (not s.get("patrol_mission") or n in (s.get("patrol") or {}).get("members", []))
    ]
    if without and not s.get("air_assault"):  # a planned assault: helicopter.setup_open names them
        f.append("no starting card: " + ", ".join(without) + f" (setup <unit> <{_start_cards(s)}>)")
    if s.get("co_tac_medium") is None and "phone_lines" in s:
        f.append('CSR 1: setup "CO HQ" --net=radio|phone')
    if s.get("arty_jeep_possible") and s.get("arty_jeep_choice") is None:
        f.append('CSR 1: setup "Arty FO" --jeep=yes|no (SCR610 in the Arty Jeep)')
    if s.get("mortar_choice") is None and s.get("mortar_options"):
        f.append('CSR 2: setup "CO HQ" --mortar=' + "|".join(s["mortar_options"]))
    elif s.get("mortar_choice") is None and s.get("reserve_units"):
        f.append('CSR 2: setup "Mtr Sec" --mortar=section|teams')
    from . import helicopter

    f += helicopter.setup_open(s)
    if s.get("experience_pool") and s.get("mortar_choice") and pool_status(s)[0]:
        f.append(pool_status(s)[1] + " (setup <unit> --levels=V,L,G)")
    objectives = s.get("objectives", {})
    for k, t in (("primary", "Primary Objective"), ("secondary", "Secondary Objective"), ("ap", "Attack Position")):
        if k in objectives and not objectives.get(k) and not (k == "primary" and s.get("patrol_mission")):
            f.append(f"{t}: objective {({'primary': 'primary', 'secondary': 'secondary'}).get(k, k)} <card>")
    if s.get("patrol_mission"):
        f += _patrol_setup_errors(s)
    grouped = {a for members in (s.get("fpf_groups") or {}).values() for a in members}
    f += [
        f"FPF: objective fpf <card> {a} [7.16.2D p.58]"
        for a in s.get("fpf_values") or {}
        if a not in (s.get("fpf") or {}) and a not in grouped
    ]
    f += [  # L749: one FPF marker per kind, the player names its firing agency
        f"{group} FPF: objective fpf <card> <{'|'.join(members)}> [7.16.2D p.58]"
        for group, members in (s.get("fpf_groups") or {}).items()
        if not any(a in (s.get("fpf") or {}) for a in members)
    ]
    oh = [k for k, c in s["cards"].items() if not c.get("staging") and not c.get("terrain") and not c.get("face_down")]
    if oh:
        f.append("Terrain missing: " + ", ".join(sorted(oh)) + " (terrain <card> <type>)")
    nv = [
        n
        for n, e in s["units"].items()
        if e["side"] == "US"
        and e["type"] in ("Squad", "Weapons Team")
        and e.get("vof_rating") is None
        and (e.get("card") or not s.get("patrol_mission"))
    ]
    if nv:
        f.append("VOF missing (from the counter): " + ", ".join(nv) + " (set <unit> vof_rating=.. range=..)")
    return f
