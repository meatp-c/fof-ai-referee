"""Enemy behaviour: activity check hierarchy, enemy actions, snipers, spotters, leaders (8.x)."""

import copy
import dataclasses
import functools
import math
import typing

from . import briefing, combat, commands, comms, contact, fire, geometry, grenades, migrate, options, rules, state


OFFENSIVE_TACTICS = ("Offensive Assault", "Assault", "Overrun")

# row ids of the Enemy Activity Check Hierarchy (a translated literal made the Leader rows unreachable)
ROW_NONE = "none"
ROW_Z4 = "Z4"
ROW_Z6 = "Z6"

MINE_CHECK_REASON = "enemy enters a mined card"
# chart result naming both alternatives; resolved by the situation in _grenade_mode
CHART_GRENADE_OR_CF = "grenade attack (or concentrate fire)"


def enemy_segments(s):
    """(Enemy Higher HQ Event segment, Enemy Activity Check segment) of the mission's sequence of play: offensive
    3.4.1/3.4.2, defensive 3.2.1/3.2.2 [RULE 3.0 p.15]. derived from state.sop, not hard-wired."""
    sop = state.sop(s)
    event_seg = next(i for i, name in sop if name.startswith("Enemy Higher HQ Event"))
    check_seg = next(i for i, name in sop if name.startswith("Enemy Activity Check"))
    return event_seg, check_seg


def series_rules(s):
    """True when the series rules apply instead of the FM1 PAC run-1 simplifications: a company game (CO HQ on the
    board) or a mission that records the open rules questions (setup 'options'). The Activity Check additionally counts special rules (_Situation.has_los)."""
    return state.company(s) or "options" in s


def under_fire(s, e):
    """[PLAYER AID Key 'Under Fire'] a VOF on the card without unactivated Mines and Pending (E35); a mine hit counts
    as an active VOF. a Grenade VOF marker on the unit (7.10, placed on the target, 6.2.1c) is an active VOF too."""
    return (
        fire.vof_against(s, e["card"], "Enemy", ignore_mines=True) is not None
        or bool(e.get("mine_hit"))
        or bool(e.get("booby_trap"))
        or bool(e.get("claymore"))
        or bool(e.get("grenade"))
    )


def fire_from_other_direction(s, card_id, own_target):
    """[Enemy Activity Chart Z7] opposing fire reaches card_id from a direction other than the own PDF (directions are compared, not cards; Point Blank fire on the own card has no direction)."""
    own = geometry.direction(s, card_id, own_target) if own_target != card_id else None
    return any(geometry.direction(s, card_id, k) != own for k in fire.pdfs_to(s, card_id, "Enemy"))


def best_free_cover(s, card_id, steps=0):
    """Cover markers on card_id an enemy may enter (no US unit under them, room for `steps`), highest value only;
    several = random choice by R# [RULE 8.6.1E p.66]. Empty list without a free marker."""
    free = state.free_cover(s, card_id, side="Enemy", steps=steps)
    if not free:
        return []
    top = max(c["value"] for c in free)
    return [c for c in free if c["value"] == top]


def leave_structure(e):
    """the placement flags of a Bunker/Pillbox or Deep Bunker (no Point Blank, fire arc, no VOF) end
    when the unit leaves the marker: by moving to another card or by leaving it on its card (5.3)."""
    for k in ("no_point_blank", "bunker_direction", "deep_bunker"):
        e.pop(k, None)


def pick_cover(best, pick):
    """L638: the tie between equally good cover markers is decided by R# at the table; --cover=<id> names the
    marker drawn and puts it first. Only a marker of the tie (same best value) can be picked [8.6.1E p.66]."""
    if not pick or not best:
        return best
    tied = [c for c in best if c["value"] == best[0]["value"]]
    hit = [c for c in tied if c["id"].upper() == str(pick).upper()]
    if not hit:
        raise rules.Violation(f"--cover={pick}: only one of the tied cover markers {', '.join(c['id'] for c in tied)}")
    return hit + [c for c in best if c is not hit[0]]


def move_enemy(s, n, target, prot, *, cover=True, exposed=True, how="moves", rule="8.6.1C", pick=None):
    """The one path for an enemy unit changing its card ( -M23, M26): ammo above capacity
    stays behind [RULE 8.11 p.68], a Grenade marker expires [RULE 7.10.4], Deep Bunker left, the highest free
    cover marker on the target card [RULE 8.6.1E p.66], Exposed [RULE 8.6.1C p.66] unless moving between fixed cover of
    adjacent cards [RULE 5.1.2 p.32], fire after the move [RULE 6.1.2] and the mine check of the target card [7.9.1,
    Normandy rules only, as before]. cover=False keeps the unit in the open (correction command, move towards a
    Casualty); exposed=False after a successful infiltration. pick=<cover id> resolves a tie between equal cover
    markers by the R# drawn at the table (L638). Returns the cover marker entered or None."""
    e = s["units"][n]
    origin = e["card"]
    combat.ammo_surplus(s, n, e, origin, prot)  # [RULE 8.11 p.68]
    grenades.grenade_expires(s, e, n, prot)  # [RULE 7.10.4] Grenade marker becomes a Grenade Miss on the origin card
    cv_from = geometry.cover_marker(s, e)
    e["card"], e["area"] = target, "open"
    leave_structure(e)  # cover ids are per card: the marker stays behind
    chosen, best = None, []
    if cover:
        best = pick_cover(best_free_cover(s, target, state.steps(e)), pick)  # a full Bunker/Foxholes is no choice
        if best:
            chosen = best[0]
            e["area"] = chosen["id"]
    fixed = bool(cv_from and chosen and cv_from["type"] in rules.FIXED_COVER and chosen["type"] in rules.FIXED_COVER)
    if exposed and not fixed:
        commands.mark(e, rules.EXPOSED)
    where = (
        f" under {chosen['id']} ({chosen['type']} +{chosen['value']})"
        + (f" (tie with {', '.join(c['id'] for c in best[1:])}: choose by R#)" if len(best) > 1 else "")
        if chosen
        else " (open)"
    )
    status = (
        f", from {cv_from['type']}: not Exposed [5.1.2]"
        if exposed and fixed
        else (", Exposed" if exposed else ", not Exposed (infiltrated)")
    )
    prot.append(f"{n} {how} to {target}{where}{status} [{rule}" + (", 8.6.1E]" if chosen else "]"))
    fire.fire_after_move(s, n, prot, origin=origin)
    if state.is_campaign(s):
        contact.request_mine_check(s, [n], target, prot, MINE_CHECK_REASON)
    return chosen


def stack_member(s, target_card, given, side):
    """--unit=<Cover id> (e.g. C1): the first opposing unit beneath that Cover marker stands for the stack, as for
    the friendly side (commands.named_target)."""
    if not given or given in s["units"]:
        return given
    foes = state.units_on(s, target_card, state.opponent_of_side(side))
    return next((m for m in foes if s["units"][m].get("area") == given), given)


def grenade_target_check(s, target_card, target_unit_name, attacker):
    """[RULE 7.10.1 p.54] the target of an enemy Grenade Attack is an opposing unit on the attacked card: an
    unvalidated --unit could put a -4 Grenade VOF on the attacker's own side."""
    target_unit = state.unit(s, target_unit_name)
    if target_unit["side"] == attacker["side"]:
        raise rules.Violation(
            f"{target_unit_name} is on the attacker's own side, no target of a Grenade Attack [7.10.1]"
        )
    if target_unit.get("card") != target_card:
        raise rules.Violation(
            f"{target_unit_name} is on {target_unit.get('card')}, the Grenade Attack hits {target_card} [7.10.1]"
        )
    if target_unit["type"] == "Casualty":
        raise rules.Violation(f"{target_unit_name} is a Casualty, not a valid target [6.1.1]")
    return target_unit


# ---- Enemy Activity Check Hierarchy as data
# CHART: row key -> Row(label, columns, results[, with_leader]). columns/results are indexed by the chart column set:
# the defensive tactic (tactic_index: Delay 0, Hasty 1, Deliberate 2), the offensive tactic (Assault 0, Overrun 1), or a
# single entry for the LAT/Pinned and campaign rows. A label may name situation facts as {field} (format_map on _Situation).
# The *_ROWS tuples hold the hierarchy order: the first row whose predicate holds applies.

NA, SC, FB = "No Action", "Move into or Seek Cover", "Fall Back"
GA, GCF = "Grenade Attack", "Grenade Attack (or Concentrate Fire)"
ACF, ADV, INF = "Attempt to Concentrate Fire", "Advance Straight Ahead", "Infiltrate towards closest opposing unit"
NO_SHIFT = "Shift PDF (not possible without a VOF: draw again)"  # L689 [RULE 8.6.2 p.66, K79]
REC = "Attempt to Reconstitute Squad"
VOF_RANK = {"S": 0, "A/S": 1, "A": 2}  # firepower order for 6.5.2
SNIPER_FORTIFICATIONS = ("Foxholes", "Trench", "Bunker", "Pillbox", "Deep Bunker", "Cave")


class Row(typing.NamedTuple):
    label: str
    columns: tuple
    results: tuple
    with_leader: typing.Optional[tuple] = None  # (column, result) with a Good Order Leader present [8.9 p.67]


def _auto(label, action=NA):
    return Row(label, ("Auto",), ({"Auto": action},))


CHART = {
    "GP": _auto("CSR 4 Grenade Preference: both sides on the card, Grenade Attack", GA),
    # LAT/Pinned hierarchy without Leader; with_leader = the 'With Leader' column [8.9]
    "P1": Row(
        "P1 Pinned, opponent on card, without cover",
        ("5",),
        ({"1": NA, "2": SC, "3": "Rally", "4-5": FB},),
        ("4", {"1-2": SC, "3": "Rally", "4": FB}),
    ),
    "P2": Row(
        "P2 Pinned, opponent on card, under cover",
        ("5",),
        ({"1-2": NA, "3": "Rally", "4-5": FB},),
        ("3", {"1": NA, "2-3": "Rally"}),
    ),
    "P3": Row(
        "P3 Pinned, without cover",
        ("5",),
        ({"1-2": NA, "3": SC, "4": "Rally", "5": FB},),
        ("3", {"1": NA, "2": SC, "3": "Rally"}),
    ),
    "P4": Row("P4 Pinned, under cover", ("4",), ({"1-2": NA, "3": "Rally", "4": FB},), ("Auto", {"Auto": "Rally"})),
    # 'With Leader' only (No Leader: NA, the next row applies); the predicate carries the Leader condition
    "P5": _auto("P5 two or more Assault/Fire Teams with a Leader, not on opponent's card", REC),
    "P6": Row("P6 Assault Team on opponent's card", ("2",), ({"1": NA, "2": GA},), ("Auto", {"Auto": GA})),
    "P7": Row(
        "P7 Assault Team not on opponent's card",
        ("2",),
        ({"1": NA, "2": "Infiltrate to nearest opponent"},),
        ("3", {"1": NA, "2-3": "Infiltrate to nearest opponent"}),
    ),
    "P8": Row(
        "P8 Fire Team without cover on opponent's card",
        ("5",),
        ({"1": NA, "2": SC, "3-5": FB},),
        ("4", {"1": NA, "2-3": SC, "4": FB}),
    ),
    "P9": Row(
        "P9 Fire Team under cover on opponent's card",
        ("5",),
        ({"1-2": NA, "3": GA, "4-5": FB},),
        ("3", {"1": NA, "2": GA, "3": FB}),
    ),
    "P10": Row("P10 Leader on Fire Team side", ("3",), ({"1": NA, "2-3": "Rally"},), ("Auto", {"Auto": "Rally"})),
    "P11": Row(
        "P11 Spotter/Sniper/Weapon Team on Fire Team side",
        ("2",),
        ({"1": NA, "2": "Rally"},),
        ("Auto", {"Auto": "Rally"}),
    ),
    "P12": Row(
        "P12 Litter Team with Casualty",
        ("3",),
        ({"1": NA, "2-3": "Fall Back with Casualty"},),
        ("Auto", {"Auto": "Fall Back with Casualty"}),
    ),
    "P13": Row(
        "P13 Litter Team with Casualty in LOS",
        ("3",),
        ({"1": NA, "2-3": "Move towards closest Casualty"},),
        ("2", {"1": NA, "2": "Move towards closest Casualty"}),
    ),
    "P14": Row(
        "P14 Litter Team without Casualty in LOS",
        ("3",),
        ({"1-2": NA, "3": "Rally"},),
        ("2", {"1": NA, "2": "Rally"}),
    ),
    "P15": Row("P15 Paralyzed Team", ("Auto",), ({"Auto": NA},), ("2", {"1": NA, "2": "Rally"})),
    "none_lat": _auto("none (no LAT row applies)"),
    # Defensive hierarchy, columns Delay / Hasty / Deliberate
    "Z1": Row(
        "Z1 opponent on card, without cover",
        ("5", "4", "3"),
        (
            {"1": NA, "2": SC, "3-4": FB, "5": GA},
            {"1": NA, "2": SC, "3": FB, "4": GA},
            {"1": SC, "2": FB, "3": GA},
        ),
    ),
    "Z2": Row(
        "Z2 opponent on card, under cover",
        ("4", "3", "3"),
        ({"1": NA, "2-3": FB, "4": GA}, {"1": NA, "2": FB, "3": GA}, {"1": NA, "2-3": GA}),
    ),
    "Z3": Row(
        "Z3 A/G!/H with Out of Ammo",
        ("Auto", "3", "2"),
        ({"Auto": FB}, {"1": NA, "2-3": FB}, {"1": NA, "2": FB}),
    ),
    # [FM1 p.36] Deliberate Defense: 'ignore a "Remove unit, place PC marker" action result and do "No Action" instead'
    "Z4_fm1": _auto("Z4 not under fire, no LOS to opponents (special rule FM1 p.36: No Action instead of Remove)"),
    "Z4_u1": _auto(
        "Z4 not under fire, no LOS to opponents (special rule FM1 p.36 also in Run 2/3: No Action){u1_note}"
    ),
    ROW_Z4: _auto("Z4 not under fire, no LOS to opponents", "Remove unit; place PC marker"),
    "Z5": Row(
        "Z5 not under fire, target along PDF",
        ("3", "2", "Auto"),
        ({"1-2": NA, "3": GCF}, {"1": NA, "2": GCF}, {"Auto": GCF}),
    ),
    ROW_Z6: Row(
        "Z6 under fire, without cover",
        ("5", "5", "3"),
        (
            {"1": NA, "2": SC, "3-4": FB, "5": GCF},
            {"1": NA, "2-3": SC, "4": FB, "5": GCF},
            {"1-2": SC, "3": GCF},
        ),
    ),
    "Z7": Row(
        "Z7 under fire from a direction other than own PDF",
        ("5", "5", "4"),
        (
            {"1": NA, "2": GCF, "3": "Shift PDF", "4-5": FB},
            {"1": NA, "2": GCF, "3-4": "Shift PDF", "5": FB},
            {"1": NA, "2": GCF, "3-4": "Shift PDF"},
        ),
    ),
    "Z8": Row(
        "Z8 A/H unit that has opened fire{u4_note}",
        ("3", "3", "Auto"),
        ({"1-2": NA, "3": ACF}, {"1": NA, "2-3": ACF}, {"Auto": ACF}),
    ),
    "Z9": Row(
        "Z9 Trading fire, own VOF better",
        ("3", "2", "3"),
        ({"1-2": NA, "3": GCF}, {"1": NA, "2": GCF}, {"1": NA, "2-3": GCF}),
    ),
    "Z10": Row(
        "Z10 Trading fire, own VOF equal or worse",
        ("3", "5", "2"),
        ({"1": NA, "2": GCF, "3": FB}, {"1-2": NA, "3-4": GCF, "5": FB}, {"1": NA, "2": GCF}),
    ),
    ROW_NONE: _auto("none (no row applies)"),
    # [PLAYER AID] 'Also applies to a G! rated unit on a card with no PDF, but with a target in LOS'
    "Z5_g": Row(
        "Z5 G! unit without PDF with target in LOS (player aid)",
        ("3", "2", "Auto"),
        ({"1-2": NA, "3": GCF}, {"1": NA, "2": GCF}, {"Auto": GCF}),
    ),
    # (K28) [RULE 8.9 p.67] Leader with Rifle Grenades as a G! unit along his card's PDF
    "Z5_leader": Row(
        "Z5 Leader with Rifle Grenade ({rounds} rounds) as G! along the PDF to {rifle_grenade_target} [8.9 p.67]",
        ("3", "2", "Auto"),
        ({"1-2": NA, "3": GA}, {"1": NA, "2": GA}, {"Auto": GA}),
    ),
    "Z6_leader": Row(
        "Z6 Leader with Rifle Grenade under fire, no cover (as G!, target {rifle_grenade_target}) [8.9 p.67, K28]",
        ("5", "5", "3"),
        (
            {"1": NA, "2": SC, "3-4": FB, "5": GA},
            {"1": NA, "2-3": SC, "4": FB, "5": GA},
            {"1-2": SC, "3": GA},
        ),
    ),
    "Z7_leader": Row(
        "Z7 Leader with Rifle Grenade under fire from a direction other than his card's PDF (as G!, target {rifle_grenade_target}; "
        "Shift PDF is not possible without a VOF: draw again, 8.6.2) [8.9 p.67, K28, K79]",
        ("5", "5", "4"),
        (
            {"1": NA, "2": GA, "3": NO_SHIFT, "4-5": FB},
            {"1": NA, "2": GA, "3-4": NO_SHIFT, "5": FB},
            {"1": NA, "2": GA, "3-4": NO_SHIFT},
        ),
    ),
    "Z10_leader": Row(
        "Z10 Leader with Rifle Grenade in a firefight (as G! -4, target {rifle_grenade_target}; compare with the best opposing VOF on "
        "the chart) [8.9 p.67, K28]",
        ("3", "2", "3"),
        ({"1-2": NA, "3": GA}, {"1": NA, "2": GA}, {"1": NA, "2-3": GA}),
    ),
    # [PLAYER AID Enemy Offensive Activity Check Hierarchy] columns Assault / Overrun
    "O1": Row(
        "O1 on a card with opposing units, without cover",
        ("5", "6"),
        ({"1": NA, "2-3": SC, "4": FB, "5": GA}, {"1": NA, "2": FB, "3-4": ADV, "5-6": GA}),
    ),
    "O2": Row(
        "O2 on a card with opposing units, under cover",
        ("5", "6"),
        ({"1": NA, "2": FB, "3-5": GA}, {"1": NA, "2": FB, "3-4": ADV, "5-6": GA}),
    ),
    "O3": Row("O3 A/G!/H with Out of Ammo", ("3", "2"), ({"1-2": NA, "3": FB}, {"1": NA, "2": ADV})),
    # [RULE 8.9 p.67] Leader with Rifle Grenade as a G! unit with a target along the card's PDF (table O4)
    "O4_leader": Row(
        "O4 Leader with Rifle Grenade ({rounds} rounds) as G! along the PDF to {rifle_grenade_target} [8.9 p.67]",
        ("Auto", "4"),
        ({"Auto": GA}, {"1": NA, "2-3": GA, "4": ADV}),
    ),
    # L828, player aid O4 by the column positions on the printed chart: Assault Auto Grenade Attack; Overrun 1/4 No
    # Action, 2-3/4 Grenade Attack, 4/4 Advance Straight Ahead (L89 had the two columns the wrong way round)
    "O4": Row(
        "O4 A/G!/H with a valid target along the PDF",
        ("Auto", "4"),
        ({"Auto": GCF}, {"1": NA, "2-3": GCF, "4": ADV}),
    ),
    "O5": Row("O5 all other cases", ("4", "3"), ({"1": NA, "2-3": INF, "4": ADV}, {"1": INF, "2-3": ADV})),
    # campaign rows the series chart does not know (8.8, 8.10, 8.11)
    "O-A": _auto("O-A Out-of-Ammo team on Fire Team side, Spotted: Fall Back instead of hierarchy [8.11 p.68]", FB),
    "S3": _auto("S3 Sniper in a field fortification stays put even when Spotted [8.8 Exception]"),
    "S1": _auto("S1 Sniper Spotted: Fall Back until out of LOS, then Unspotted again [8.8 p.67]", FB),
    "S2": _auto("S2 Sniper Unspotted: fires by target priority or does nothing [8.8 p.67]"),
    "SP0": _auto("SP0 Spotter without fire missions: remove [8.10 p.68]", "Remove (no fire missions left)"),
    "SP2": _auto("SP2 Spotter without target in LOS: nothing [8.10 p.68]"),
    "SP1": _auto(
        "SP1 Spotter: Call for Fire on {spotter_target} ({spotter_cards} cards{target_marker_note}, burst symbol; "
        "experience already included) [8.10 p.68]",
        "Call for Fire",
    ),
}


class _Situation:
    """Facts about one enemy unit for the chart predicates, each computed on first use (several need LOS checks)."""

    def __init__(self, s, n):
        self.s, self.n = s, n
        self.e = s["units"][n]
        self.card_id = self.e["card"]
        self.unit_type = self.e["type"]
        self.row_id = None  # id of the basic row, set by enemy_row

    def __getitem__(self, key):  # str.format_map on the chart labels
        return getattr(self, key)

    @functools.cached_property
    def opp(self):
        return bool(state.valid_target(self.s, self.card_id, "Enemy"))

    @functools.cached_property
    def cover(self):
        return self.e.get("area", "open") != "open"

    @functools.cached_property
    def under_fire(self):
        return under_fire(self.s, self.e)

    @functools.cached_property
    def firing(self):
        return fire.is_firing(self.e)

    @functools.cached_property
    def target_on_pdf(self):
        """[Enemy Activity Chart Z5 'has a valid target along its PDF'] firing at a card that still holds a visible
        opponent (an emptied card during the turn is no valid target; Cease Fire follows in 3.8)."""
        target_card = self.e.get("target")
        return self.firing and bool(target_card) and bool(state.valid_target(self.s, target_card, self.e["side"]))

    @functools.cached_property
    def pinned(self):
        return state.pinned(self.e)

    @functools.cached_property
    def ft_side(self):
        return state.fire_team_side(self.e)

    @functools.cached_property
    def lat_like(self):
        """Pinned, LAT or Fire Team side: the LAT/Pinned hierarchy applies."""
        return self.pinned or state.is_lat(self.e) or self.ft_side

    @functools.cached_property
    def out_of_ammo_agh(self):
        return bool(self.e.get("out_of_ammo")) and self.e.get("vof_rating") in ("A", "G", "H")

    @functools.cached_property
    def has_los(self):
        s, card_id = self.s, self.card_id
        los_ = bool(fire.fire_candidates(s, self.n))
        if series_rules(s) or s.get("special_rules"):
            # [PLAYER AID Enemy Activity Hierarchy] 'no LOS to an opposing unit' is pure LOS (5.2), independent of
            # weapon range and bunker fire arc [RULE 5.3.2 p.37 'Being in a Bunker ... does not affect a unit's LOS']
            los_ = los_ or any(
                geometry.los(
                    s,
                    card_id,
                    k,
                    ha=geometry.card_height_bonus(s, card_id, "Enemy"),
                    hb=geometry.card_height_bonus(s, k, "US"),
                )[0]
                for k in s["cards"]
                if k != card_id and state.units_on(s, k, "US")
            )
        return los_

    @functools.cached_property
    def quiet(self):
        """Z4: not under fire, no LOS to opponents, not firing."""
        return (
            not self.under_fire and not self.has_los and not self.target_on_pdf
        )  # fire at an emptied card does not count

    @functools.cached_property
    def casualty_in_los(self):
        s, card_id = self.s, self.card_id
        return any(
            c.get("casualties_enemy") and geometry.los(s, card_id, k)[0] for k, c in s["cards"].items() if k != card_id
        )

    @functools.cached_property
    def a_rating(self):
        s = self.s
        return ("A", "H", "A/S") if ("options" in s and state.option(s, "U4_as_counts_as_a")) else ("A", "H")

    @functools.cached_property
    def own_vof_better(self):
        """Z9: own VOF better than the opposing one (None with a mine hit but no active Mines marker)."""
        e, card_id = self.e, self.card_id
        own_unit = rules.VOF_VALUE.get(fire.current_vof_rating(e, e["target"] == card_id), 0)
        opposing = fire.vof_against(self.s, card_id, "Enemy")
        return opposing is not None and own_unit < opposing[1]

    @functools.cached_property
    def rifle_grenade_target(self):
        """Target card of a Leader's Rifle Grenade along his card's PDF (campaign), else None."""
        return leader_rg_target(self.s, self.n) if state.is_campaign(self.s) else None

    @functools.cached_property
    def leader_row(self):
        # A Leader (no VOF rating, never firing) falls through the chart to 'none' unless he is under fire without cover (Z6);
        # that generic Z6 is replaced by the Leader's Z6 (K28), the other cases come from 'none'.
        return bool(self.rifle_grenade_target) and self.row_id in (ROW_NONE, ROW_Z6)

    @functools.cached_property
    def spotter_target(self):
        return spotter_target(self.s, self.n)

    @property
    def spotter_cards(self):
        return (
            self.e.get("card_sequence", 3)
            + (1 if self._target_marker == self.spotter_target else 0)
            + leader_cards(self.s, self.e)  # L888 [RULE 8.9 p.67]
        )

    @property
    def target_marker_note(self):
        return " incl. +1 Target marker" if self._target_marker == self.spotter_target else ""

    @property
    def _target_marker(self):
        return self.s.get("enemy_target", {}).get(target_key(self.e))

    @property
    def rounds(self):
        return self.e.get("rifle_grenades")

    @property
    def u1_note(self):
        return state.open_reading(self.s, "U1_remove_pc_no_action")

    @property
    def u4_note(self):
        return state.open_reading(self.s, "U4_as_counts_as_a") if self.e.get("vof_rating") == "A/S" else ""


def seen_by_us(s, e):
    """A US unit on a map card is in LOS of the enemy unit e."""
    return any(
        geometry.los(s, e["card"], k, ha=geometry.height_bonus(s, e), hb=geometry.card_height_bonus(s, k, "US"))[0]
        for k in s["cards"]
        if state.units_on(s, k, "US") and not state.card(s, k).get("staging")
    )


def _is_sniper_row(c):
    return is_sniper(c.e)


CAMPAIGN_ROWS = (
    ("O-A", lambda c: c.e.get("ooa_fallback") and c.ft_side and c.e.get("spotted")),
    (None, lambda c: c.lat_like),  # the LAT/Pinned hierarchy applies
    (
        "S3",
        lambda c: _is_sniper_row(c) and (geometry.cover_marker(c.s, c.e) or {}).get("type") in SNIPER_FORTIFICATIONS,
    ),
    ("S1", lambda c: _is_sniper_row(c) and c.e.get("spotted") and seen_by_us(c.s, c.e)),
    ("S2", _is_sniper_row),
    ("SP0", lambda c: c.e.get("spotter") and c.e.get("missions", 0) <= 0),
    ("SP2", lambda c: c.e.get("spotter") and not c.spotter_target),
    ("SP1", lambda c: c.e.get("spotter")),
)

# L705 [Heartbreak Ridge CSR 4 p.13] 'If both sides occupy a card, any enemy good order units, Unpinned Assault Teams,
# or Unpinned Fire Teams will automatically attempt a Grenade Attack as their activity check.'
PREFERENCE_ROWS = (
    (
        "GP",
        lambda c: (
            c.s.get("grenade_preference")
            and c.opp
            and not c.pinned
            and not c.e.get("vehicle")
            and c.unit_type not in ("Litter Team", "Paralyzed Team")
            # L750 [RULE 7.10.1 p.54] only a unit with a printed VOF rating can make a Grenade Attack (not a Spotter)
            and c.e.get("vof_rating") not in (None, "", "None")
        ),
    ),
)

LAT_ROWS = (
    ("P1", lambda c: c.pinned and c.opp and not c.cover),
    ("P2", lambda c: c.pinned and c.opp),
    ("P3", lambda c: c.pinned and not c.cover),
    ("P4", lambda c: c.pinned),
    ("P5", lambda c: not c.opp and bool(reconstitute_choices(c.s, c.e))),
    ("P6", lambda c: c.unit_type == "Assault Team" and c.opp),
    ("P7", lambda c: c.unit_type == "Assault Team"),
    ("P8", lambda c: c.unit_type == "Fire Team" and c.opp and not c.cover),
    ("P9", lambda c: c.unit_type == "Fire Team" and c.opp),
    ("P10", lambda c: c.ft_side and state.is_hq(c.e)),
    ("P11", lambda c: c.ft_side),
    ("P12", lambda c: c.unit_type == "Litter Team" and state.card(c.s, c.card_id).get("casualties_enemy")),
    ("P13", lambda c: c.unit_type == "Litter Team" and c.casualty_in_los),
    ("P14", lambda c: c.unit_type == "Litter Team"),
    ("P15", lambda c: c.unit_type == "Paralyzed Team" and not c.opp),
    ("none_lat", lambda _c: True),
)

DEFENSIVE_ROWS = (
    ("Z1", lambda c: c.opp and not c.cover),
    ("Z2", lambda c: c.opp),
    ("Z3", lambda c: c.out_of_ammo_agh),
    ("Z4_fm1", lambda c: c.quiet and c.s.get("special_rules", {}).get("remove_pc_no_action")),
    ("Z4_u1", lambda c: c.quiet and "options" in c.s and state.option(c.s, "U1_remove_pc_no_action")),
    (ROW_Z4, lambda c: c.quiet),
    ("Z5", lambda c: not c.under_fire and c.target_on_pdf),
    (ROW_Z6, lambda c: c.under_fire and not c.cover),
    ("Z7", lambda c: c.under_fire and c.firing and fire_from_other_direction(c.s, c.card_id, c.e["target"])),
    (
        "Z8",
        lambda c: (
            c.firing
            and c.e.get("vof_rating") in c.a_rating
            and c.e["target"] != c.card_id
            and not c.e.get("concentrated")
        ),
    ),
    ("Z9", lambda c: c.under_fire and c.firing and c.own_vof_better),
    ("Z10", lambda c: c.under_fire and c.firing),
    (ROW_NONE, lambda _c: True),
)

# campaign additions to the defensive chart for Good Order units: a G! unit without PDF, a Leader with Rifle Grenades
SPECIAL_ROWS = (
    (
        "Z5_g",
        lambda c: (
            state.is_campaign(c.s)
            and c.e.get("vof_rating") == "G"
            and not c.firing
            and c.row_id in (ROW_Z4, ROW_NONE)
            and fire_candidates_g(c.s, c.n)
        ),
    ),
    ("Z5_leader", lambda c: c.leader_row and not c.under_fire),
    ("Z6_leader", lambda c: c.leader_row and not c.cover),
    ("Z7_leader", lambda c: c.leader_row and fire_from_other_direction(c.s, c.card_id, c.rifle_grenade_target)),
    ("Z10_leader", lambda c: c.leader_row),
)

OFFENSIVE_ROWS = (
    ("O1", lambda c: c.opp and not c.cover),
    ("O2", lambda c: c.opp),
    ("O3", lambda c: c.out_of_ammo_agh),
    ("O4_leader", lambda c: c.rifle_grenade_target),
    (
        "O4",
        lambda c: (
            c.e.get("vof_rating") in ("A", "G", "H")
            and (c.firing or (c.e.get("vof_rating") == "G" and fire_candidates_g(c.s, c.n)))
        ),
    ),
    ("O5", lambda _c: True),
)


def _first_row(rows, sit):
    """Key of the first row whose predicate holds (None: no row of this table applies)."""
    for key, holds in rows:
        if holds(sit):
            return key
    return None


def chart_row(sit, key, column=0):
    """(row text, R# column, results) of a chart row for the situation; column = index of the tactic column (a row
    with a single entry applies to every tactic)."""
    row = CHART[key]
    i = column if len(row.columns) > 1 else 0
    return row.label.format_map(sit), row.columns[i], dict(row.results[i])


def tactic_index(s):
    """Column index of the enemy tactic on the Enemy Activity Check Hierarchy: Delay 0, Hasty 1, Deliberate 2."""
    return {"Delay": 0, "Hasty": 1, "Deliberate": 2}.get(s.get("enemy_tactic", "Hasty"), 2)


def _basic(sit):
    """Key of the basic row: LAT/Pinned hierarchy or the defensive hierarchy."""
    sit.under_fire  # noqa: B018  the VOF check runs before the LOS check (their LOS notes keep that order)
    if sit.lat_like:
        return _first_row(LAT_ROWS, sit)
    sit.has_los  # noqa: B018
    return _first_row(DEFENSIVE_ROWS, sit)


def enemy_row(s, n):
    """Row of the Enemy Activity Check for unit n: campaign rows (Sniper 8.8, Spotter 8.10, Out of Ammo 8.11), the basic row,
    the With Leader column (8.9), the Offensive hierarchy (counterattack), G! unit without PDF, Leader with Rifle
    Grenades. Returns (row text, R# column, {R# band: action})."""
    sit = _Situation(s, n)
    if _first_row(PREFERENCE_ROWS, sit):
        return chart_row(sit, "GP")
    offensive = s.get("enemy_tactic") in OFFENSIVE_TACTICS
    if state.is_campaign(s) or offensive:
        key = _first_row(CAMPAIGN_ROWS, sit)
        if key:
            return chart_row(sit, key)
    key = _basic(sit)
    T = tactic_index(s)
    row_, column, result = chart_row(sit, key, 0 if sit.lat_like else T)
    sit.row_id = row_.split(" ")[0]
    with_leader = CHART[key].with_leader
    if with_leader and leader_present(s, sit.e):
        return row_ + " (With Leader, 8.9)", with_leader[0], dict(with_leader[1])
    if sit.lat_like:
        return row_, column, result
    if offensive:
        label, col, res = chart_row(sit, _first_row(OFFENSIVE_ROWS, sit), int(s["enemy_tactic"] == "Overrun"))
        return label + f" [Enemy Offensive Activity Check Hierarchy, {s['enemy_tactic']}]", col, res
    special = _first_row(SPECIAL_ROWS, sit)
    if special:
        return chart_row(sit, special, T)
    return row_, column, result


def prepare_enemy_check(s, prot):
    if state.is_campaign(s):
        for n, e in s["units"].items():
            if (
                e["side"] == "Enemy"
                and e.get("leader")
                and not state.fire_team_side(e)
                and not [m for m in state.units_on(s, e["card"], "Enemy") if m != n]
            ):
                commands.mark(e, rules.FIRE_TEAM_SIDE)
                prot.append(f"{n}: Leader alone on {e['card']}, flipped to Fire Team side [8.9 p.67]")
    enemies = [n for n, e in s["units"].items() if e["side"] == "Enemy"]
    tanks = [n for n in enemies if s["units"][n].get("vehicle")]
    riders = [n for n in enemies if s["units"][n].get("on_board")]
    if riders:
        # [Naktong M4 MSR 2] 'Units in the trucks ... take no actions (including those from Events)'
        enemies = [n for n in enemies if n not in riders]
        prot.append(f"no Activity Check for {', '.join(riders)} (mounted in a truck) [Naktong M4 MSR 2]")
    if tanks:
        # [Naktong CSR 9 p.14] 'They take no actions during the Enemy Action Phase (except to Shift and Cease fire in
        # line with other units on their card)'
        enemies = [n for n in enemies if n not in tanks]
        prot.append(f"no Activity Check for the vehicles {', '.join(tanks)} (they act in 3.6) [CSR 9]")
    for n in enemies:
        s["units"][n]["check_open"] = True
    # units from an Enemy Higher HQ Event this turn do not check again [RULE 3.4.1 p.16]
    without = (
        [n for n in s.get("event_units", []) if n in enemies]
        if s.get("events_done") == [s["turn"], enemy_segments(s)[0]]
        else []
    )
    for n in without:
        s["units"][n]["check_open"] = False  # the one place for it (events.py wrote it before, uselessly)
    if without:
        prot.append(
            f"no Activity Check for {', '.join(without)} (already affected by the Enemy Higher HQ Event) [3.4.1 p.16]"
        )
        enemies = [n for n in enemies if n not in without]
        if not enemies:
            prot.append("no further enemies to check")
            return
    cards = sorted({s["units"][n]["card"] for n in enemies})
    if not enemies:
        prot.append("no enemies on the board, Activity Check skipped")
    elif len(cards) > 1:
        prot.append(
            f"card order by R# (column {len(cards)}) for {', '.join(cards)}; per card first Pinned/LAT, then Good Order, then Leader; then fof.py enemycheck [8.6.2]"
        )
    else:
        prot.append(f"Activity Check for {', '.join(enemies)}: fof.py enemycheck [8.6.2]")


def auto_command(s, n, action):
    """Executable enemyaction line for an Auto result; a Spotter's Call for Fire carries its target as an option."""
    cmd = f'fof.py enemyaction "{n}" "{action}"'
    if action.lower().startswith("call for fire"):
        target_card = spotter_target(s, n)
        return cmd + (f" --target={target_card}" if target_card else " --target=<card>") + " --success=yes|no"
    return cmd + " ..."


def cmd_enemy_check(s, args):
    check_seg = enemy_segments(s)[1]
    if s["phase"] != check_seg:
        print(f"Note: Activity Check belongs in {check_seg}, currently {s['phase']}")
    for n, e in s["units"].items():
        if e["side"] != "Enemy":
            continue
        row_, column, result = enemy_row(s, n)
        print(
            f"{n} on {e['card']}"
            + ("" if e.get("check_open") else " (check done)")
            + f": {row_} [Enemy Activity Chart, {s.get('enemy_tactic', 'Hasty')}]"
        )
        if column == "Auto":
            action = next(iter(result.values()))  # an Auto row has exactly one result
            print(f"  Auto: {action}   {auto_command(s, n, action)}")
        else:
            print(f"  R# column {column}: " + "; ".join(f"{k} = {v}" for k, v in result.items()))
            print(f'  then fof.py enemyaction "{n}" "<action>" [--target=K] [--success=yes|no] [--unit=<target unit>]')


def cf_stack(s, target_unit_name):
    """[RULE 7.11.2 p.56] Target under a cover marker: CF affects all units under that marker."""
    target_unit = s["units"][target_unit_name]
    b = target_unit.get("area", "open")
    if b in (None, "open"):
        return [target_unit_name]
    return [
        n
        for n, e in s["units"].items()
        if e.get("card") == target_unit.get("card") and e.get("side") == target_unit.get("side") and e.get("area") == b
    ]


def _enemy_no_action(s, ctx):
    """cmd_feindaktion: a.startswith('no action')"""
    ctx.prot.append(f"{ctx.n}: No Action, fire continues [Chart]")


def _is_no_action(s, ctx):
    return ctx.a.startswith("no action")


def _enemy_call_for_fire(s, ctx):
    """cmd_feindaktion: a.startswith('call for fire')"""
    if not ctx.e.get("spotter") or ctx.e.get("missions", 0) <= 0:
        raise rules.Violation(f"{ctx.n} is not a Spotter with fire missions")
    target = ctx.o.get("--target")
    if not target:
        raise rules.Violation("--target=<card by priority (enemycheck)>")
    allowed = spotter_targets(s, ctx.n)
    if target not in allowed:  # L834: the chart names the card, the booking may not pick another
        raise rules.Violation(
            f"Call for Fire of {ctx.n}: by the priorities of 8.10 the target is {', '.join(allowed) or 'no card (no US unit in LOS)'}"
            + (" (tie: R#)" if len(allowed) > 1 else "")
            + f", not {target} [RULE 8.10 p.68]"
        )
    marker_card = s.get("enemy_target", {}).get(target_key(ctx.e))
    if ctx.o.get("--short") == "yes":
        # L717 [RULE 7.16.4 p.59 'The "Short" draw takes precedence over any other draw made in that call for fire
        # ... place the Pending Fire Mission marker one card closer to the observer along its LOS'; rules forum: a
        # Short is a failed call, no Target marker is placed or moved, the mission is fired and used up]
        from . import fire_support  # local: fire_support imports enemy

        place = fire_support.short_place(s, ctx.e, target, ctx.o)
        state.card(s, place).setdefault("external", []).append(
            {"type": "Pending", "value": ctx.e.get("fm_value", -3), "source": ctx.n, "side": "Enemy"}
        )
        ctx.e["missions"] -= 1
        hit = state.units_on(s, place)
        ctx.prot.append(
            f"{ctx.n}: Short! The Pending Fire Mission ({ctx.e.get('fm_value', -3):+d}) lands on {place} instead of "
            f"{target}"
            + (f", on {', '.join(hit)}" if hit else ", an empty card")
            + f"; the enemy Target marker stays where it is; becomes active in 3.7.1; {ctx.e['missions']} mission(s) "
            "left [7.16.4 p.59, 8.10 p.68, rules forum]"
        )
        return
    if ctx.o.get("--success") not in ("yes", "no"):
        raise rules.Violation(
            f"Call for Fire: {ctx.e.get('card_sequence', 3) + (1 if marker_card == target else 0) + leader_cards(s, ctx.e)} cards, Burst symbol; "
            "--success=yes|no, on 'Short' --short=yes [8.10 p.68, 7.16.4 p.59]"
        )
    if ctx.o["--success"] == "yes":
        state.card(s, target).setdefault("external", []).append(
            {"type": "Pending", "value": ctx.e.get("fm_value", -3), "source": ctx.n, "side": "Enemy"}
        )
        ctx.e["missions"] -= 1
        s.setdefault("enemy_target", {})[target_key(ctx.e)] = target
        ctx.prot.append(
            f"{ctx.n}: Pending Fire Mission ({ctx.e.get('fm_value', -3):+d}) on {target}, enemy Target marker moved there; becomes active in 3.7.1; {ctx.e['missions']} mission(s) left [8.10 p.68, 3.7.1]"
        )
    else:
        ctx.prot.append(f"{ctx.n}: Call for Fire failed, no mission used up (E19)")


def _is_call_for_fire(s, ctx):
    return ctx.a.startswith("call for fire")


def _enemy_no_fire_missions(s, ctx):
    """cmd_enemyaction: 'no fire missions' in a (or the same phrase of older notes, migrate.PHRASES)"""
    remove_enemy(s, ctx.n, ctx.prot, reason="Spotter without fire missions [8.10 p.68]")


def _is_no_fire_missions(s, ctx):
    return any(
        p in ctx.a for p in ("no fire missions", *[g for g, e in migrate.PHRASES.items() if e == "no fire missions"])
    )


def advance_to_entry(s, ctx, entry, name="the Landing Zone"):
    """Advance on a map without a Staging Area: the Enemy Activity chart sends the unit towards the player's point of
    entry, here the Landing Zone [rules forum: as straight a line as possible, a choice by R#, on the entry card
    itself the result is drawn again]. L803: towards a perimeter the unit first heads straight for the perimeter
    cards (along its row or column, diagonally only from beyond a corner), inside it for the centre card."""
    from . import defense

    here = ctx.e["card"]
    if here == entry:
        raise rules.Violation(
            f"{ctx.n} is on {name} {entry}: no card ahead, draw the activity result again [8.6.2 p.66]"
        )
    ce = state.card(s, entry)
    box = [state.card(s, k) for k in defense.perimeter_cards(s)]
    ch = state.card(s, here)
    if box and not defense.behind_mlr(s, here):
        tr = min(max(ch["row"], min(b["row"] for b in box)), max(b["row"] for b in box))
        tc = min(max(ch["column"], min(b["column"] for b in box)), max(b["column"] for b in box))
        ce = {"row": tr, "column": tc}

    def far(k):
        v = state.card(s, k)
        return (v["row"] - ce["row"]) ** 2 + (v["column"] - ce["column"]) ** 2

    def free(k):  # L831 [RULE 5.1.2 p.32]: a diagonal step across a PDF is no step, the unit takes the next best card
        try:
            commands.diagonal_pdf_check(s, ctx.e, k)
        except rules.Violation:
            return False
        return True

    steps = [k for k, v in s["cards"].items() if not v.get("staging") and geometry.step_ok(s, here, k) and free(k)]
    if not steps:
        raise rules.Violation(
            f"{ctx.n} on {here} has no card to advance to: draw the activity result again [8.6.2 p.66]"
        )
    best = sorted(k for k in steps if far(k) == min(far(x) for x in steps))
    target = best[0] if len(best) == 1 else ctx.o.get("--target")
    if target not in best:
        raise rules.Violation(
            f"Advance of {ctx.n} towards {name} {entry}: {', '.join(best)} are equally direct, draw R# "
            f"(column {len(best)}) and repeat with --target=<card> [8.6.2 p.66]"
        )
    commands.diagonal_pdf_check(s, ctx.e, target)
    move_enemy(
        s,
        ctx.n,
        target,
        ctx.prot,
        how=f"advances towards {name} {entry}",
        rule="Offensive Hierarchy, 8.6.1C",
        pick=ctx.o.get("--cover"),
    )


def _enemy_advance(s, ctx):
    """cmd_feindaktion: 'advance' in a"""
    c = state.card(s, ctx.e["card"])
    if s.get("perimeter"):
        return advance_to_entry(s, ctx, s["perimeter"]["center"], "the centre card")
    if s.get("no_staging"):
        from . import helicopter

        return advance_to_entry(s, ctx, helicopter.lz_card(s))
    target = geometry.card_at(s, c["row"] - 1, c["column"])
    if c["row"] == geometry.first_card_row(s):
        if s.get("enemy_tactic") == "Overrun":
            remove_enemy(s, ctx.n, ctx.prot, reason="Overrun: Advance from row 1 leaves the board", moved=True)
            return
        target = ctx.o.get("--target")
        if (
            not target
            or not geometry.step_ok(s, ctx.e["card"], target)
            or (state.card(s, target).get("staging") and not state.option(s, "U24_assault_in_staging"))
        ):
            raise rules.Violation(
                "Assault from row 1: --target=<adjacent card towards the nearest US unit>"
                + state.open_reading(s, "U24_assault_in_staging")
            )
        commands.diagonal_pdf_check(s, ctx.e, target)  # as every other enemy move
    if not target and c.get("outside"):
        # E162, L652 (rules forum): beyond a side boundary the way to the staging area is
        # diagonal; the enemy moves diagonally towards the map, no extension and no removal
        cols = [v["column"] for v in s["cards"].values() if not v.get("outside") and not v.get("staging")]
        step = 1 if c["column"] < min(cols) else -1
        target = geometry.card_at(s, c["row"] - 1, c["column"] + step)
        if target:
            commands.diagonal_pdf_check(s, ctx.e, target)
            ctx.prot.append(
                f"{ctx.n}: no card straight ahead beyond the side boundary, advances diagonally towards the staging "
                "area (E162, no map extension) [8.4.5]"
            )
    if not target:
        # no card straight ahead: name the missing card instead of closing the check silently
        missing = state.card_id(c["row"] - 1, c["column"])
        raise rules.Violation(
            f"Advance Straight Ahead of {ctx.n}: card {missing} (row {c['row'] - 1}, column {c['column']}) does not "
            f"exist; extend the map (fof.py extend {c['row'] - 1} {c['column']} <type>) or redraw the result "
            f"[8.4.5, 8.6.1]"
        )
    # [RULE 8.6.1E p.66] advancing enemies take the highest free cover marker on the target card
    move_enemy(
        s,
        ctx.n,
        target,
        ctx.prot,
        how="advances straight ahead",
        rule="Offensive Hierarchy, 8.6.1C",
        pick=ctx.o.get("--cover"),
    )


def _is_advance(s, ctx):
    return "advance" in ctx.a


def _seek_cover_mine_check(s, ctx):
    """option U20 (successful Seek Cover on a mine card triggers a mine check) for the enemy too."""
    if state.is_campaign(s) and state.option(s, "U20_mine_on_seek_cover"):
        contact.request_mine_check(
            s,
            [ctx.n],
            ctx.e["card"],
            ctx.prot,
            "movement under cover" + state.open_reading(s, "U20_mine_on_seek_cover"),
        )


def _enemy_seek_cover(s, ctx):
    """cmd_feindaktion: 'seek cover' in a or 'move into' in a"""
    card = state.card(s, ctx.e["card"])
    best = pick_cover(best_free_cover(s, ctx.e["card"], state.steps(ctx.e)), ctx.o.get("--cover"))
    if best and ctx.e.get("area", "open") == "open":
        grenades.grenade_expires(s, ctx.e, ctx.n, ctx.prot)  # [RULE 7.10.4] moving within the card
        ctx.e["area"] = best[0]["id"]
        commands.mark(ctx.e, rules.EXPOSED)
        ctx.prot.append(
            f"{ctx.n} moves under {best[0]['id']} ({best[0]['type']} +{best[0]['value']})"
            + (f" (tie with {', '.join(c['id'] for c in best[1:])}: choose by R#)" if len(best) > 1 else "")
            + ", Exposed [8.6.1C, 8.6.1E]"
        )
        _seek_cover_mine_check(s, ctx)
    else:
        if ctx.o.get("--success") not in ("yes", "no"):
            n_cards = (card.get("cover_draw") or 2) + {"Green": -1, "Veteran": 1}.get(comms.experience(ctx.e), 0)
            n_cards += leader_cards(s, ctx.e)  # [RULE 8.9 p.67]
            raise rules.Violation(
                f"Seek Cover: draw {n_cards} cards (cover draw of the card, experience {comms.experience(ctx.e)}{', Leader +1' if leader_cards(s, ctx.e) else ''}), word 'Cover'; --success=yes|no"
            )
        if ctx.o["--success"] == "yes":
            present = len([c for c in card.get("cover", []) if not c.get("field")])
            if card.get("cover_max") is not None and present >= card["cover_max"]:
                # [RULE 5.3 p.36] Cover Potential of the card also limits enemy Seek Cover
                ctx.prot.append(
                    f"{ctx.n}: Seek Cover drawn successfully, but {ctx.e['card']} has reached its Cover Potential ({card['cover_max']}): no new marker [5.3 p.36]"
                )
                return
            building_type, building_value = "Basic Cover", 1
            if card.get("building_table") and state.is_campaign(s):
                # [Normandy CSR 8 p.15 'When cover is found on Village, Farm, Cemetery and Church cards, it may be a
                # building or Basic +1 Cover']: building table also for enemy Seek Cover; enemies never take upper stories
                if not ctx.o.get("--building"):
                    col, ref = contact.building_table_ref(s, ctx.e["card"])
                    raise rules.Violation(
                        f"Enemy Seek Cover on Village/Farm/Cemetery/Church: R# column {col} on the building table, --building=<R#> [{ref}]"
                    )
                building_type, building_value, _upper = contact.building_cover(
                    s, ctx.e["card"], ctx.o["--building"], ctx.o.get("--building-value")
                )
            cid = commands.new_cover_marker(s, ctx.e["card"], building_type, building_value)
            if building_type != "Basic Cover":
                next(c_ for c_ in card["cover"] if c_["id"] == cid)["field"] = False
            grenades.grenade_expires(s, ctx.e, ctx.n, ctx.prot)  # [RULE 7.10.4] moving within the card
            ctx.e["area"] = cid
            commands.mark(ctx.e, rules.EXPOSED)
            ctx.prot.append(
                f"{ctx.n}: new cover marker {cid} ({building_type} +{building_value}) on {ctx.e['card']}, {ctx.n} under it, Exposed [4.2.2e, CSR 8]"
            )
            _seek_cover_mine_check(s, ctx)
        else:
            ctx.prot.append(f"{ctx.n}: Seek Cover failed")


def _is_seek_cover(s, ctx):
    return "seek cover" in ctx.a or "move into" in ctx.a


def _carry_casualty(s, ctx, target):
    """(P12 'Fall Back with Casualty'): the Litter Team takes one Casualty of its card along (3.7.4
    retreat wording: 'a Litter Team plus a Casualty'); off-map the Casualty leaves with it."""
    if "with casualty" not in ctx.a:
        return
    origin = state.card(s, ctx.e["card"])
    if not origin.get("casualties_enemy"):
        return
    origin["casualties_enemy"] -= 1
    if target:
        dest = state.card(s, target)
        dest["casualties_enemy"] = dest.get("casualties_enemy", 0) + 1
    ctx.prot.append(
        f"{ctx.n} carries one Casualty from {ctx.e['card']}"
        + (f" to {target}" if target else " off the map")
        + " [8.6.3]"
    )


def _enemy_fall_back(s, ctx):
    """cmd_feindaktion: 'fall back' in a"""
    target = ctx.o.get("--target")
    positions = _fall_back_positions(s, ctx)  # L783: None in a mission with an enemy side
    off = fall_back_offmap(s, ctx.e, positions)
    if target == "off-map":
        if not off:
            raise rules.Violation(
                f"{ctx.n} is neither at the enemy edge with an empty position behind it nor beyond the left/right boundary: no off-map Fall Back [8.6.3]"
            )
        _carry_casualty(s, ctx, None)
        grenades.grenade_expires(s, ctx.e, ctx.n, ctx.prot)  # [RULE 7.10.4] leaving the map is a move as well
        remove_enemy(s, ctx.n, ctx.prot, reason=f"Fall Back off-map ({off}) [8.6.3 priority 1, K26]", moved=True)
    else:
        if off:
            raise rules.Violation(
                f"Fall Back: off-map has priority 1 ({off}), before extension cards: --target=off-map [8.6.3, K26]"
            )
        best = fall_back_candidates(s, ctx.e, positions)  # [RULE 8.6.3 p.66] priorities 2 and 3
        towards = "towards the enemy edge" if positions is None else "away from the US units"
        if not best and restricted_mover(ctx.e):  # L832: said before a card is asked for
            raise rules.Violation(
                f"Fall Back of {ctx.n}: no adjacent card {towards} without VOF (Pinned/Paralyzed/Litter, 4.2.5, E90): "
                f"no movement possible: draw the activity R# again and book that result (L515, rules forum "
                f"'Redraw if a move isn't possible') [RULE 4.2.5 p.26, 8.6.1C p.66]"
            )
        if not target and len(best) == 1:
            target = best[0]  # the priorities leave one card: no choice to make
            ctx.prot.append(f"Fall Back of {ctx.n}: {target} is the only card by the priorities of 8.6.3")
        if not target:
            raise rules.Violation(
                (
                    f"Fall Back of {ctx.n}: tie between {', '.join(best)}, draw R# column {len(best)} and give --target=<card>"
                    if best
                    else "Fall Back: --target=<card>"
                )
                + " (priority: card outside every US LOS; highest cover value incl. available cover markers; random on a tie) [8.6.3]"
            )
        state.card(s, target)
        if not geometry.step_ok(s, ctx.e["card"], target):
            raise rules.Violation(f"{target} not adjacent to {ctx.e['card']}")
        commands.diagonal_pdf_check(s, ctx.e, target)  # [RULE 5.1.2 p.32]
        if best and target not in best:
            raise rules.Violation(
                f"Fall Back of {ctx.n}: by 8.6.3 to {', '.join(best)} ({towards}; first out of every US LOS, then highest cover value incl. free markers; tie: R#) [RULE 8.6.3 p.66]"
            )
        _carry_casualty(s, ctx, target)
        move_enemy(s, ctx.n, target, ctx.prot, how="falls back", rule="8.6.3", pick=ctx.o.get("--cover"))


_RING = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))


def fall_back_sides(s, e):
    """L783, K120 (setup key no_enemy_side): the enemy has no side of its own, so by the note to 8.6.3 (p.67) a Fall
    Back leads away from the opposing units. For every closest US-occupied map card the three positions on the far
    side: straight away from it and the two neighbours of that direction. US units on the card of the unit itself give
    no direction, the next closest card counts; with none, all eight positions. Several equally close US cards count
    together (L786) unless their directions cancel out. Returns {US card(s): [(row, column), ..]} or None when the
    mission has an enemy side."""
    if not s.get("no_enemy_side"):
        return None
    c = state.card(s, e["card"])
    us = sorted(
        {
            x["card"]
            for x in s["units"].values()
            if x["side"] == "US" and x.get("card") in s["cards"] and not state.card(s, x["card"]).get("staging")
        }
    )
    others = [k for k in us if k != e["card"]]
    if not others:
        return {e["card"]: [(c["row"] + dr, c["column"] + dc) for dr, dc in _RING]} if us else None
    near = min(geometry.distance(s, e["card"], k) for k in others)
    closest = [k for k in others if geometry.distance(s, e["card"], k) == near]
    sign = lambda v: (v > 0) - (v < 0)  # noqa: E731
    away = {
        k: (sign(c["row"] - state.card(s, k)["row"]), sign(c["column"] - state.card(s, k)["column"])) for k in closest
    }

    def far_side(i):
        return [(c["row"] + _RING[j % 8][0], c["column"] + _RING[j % 8][1]) for j in (i - 1, i, i + 1)]

    total = (sum(v[0] for v in away.values()), sum(v[1] for v in away.values()))
    if len(closest) > 1 and total != (0, 0):
        # L786, K120 addendum: several equally close US cards: the direction that leads away from all of them together,
        # the sum of the single directions rounded to the nearest of the eight; only a sum of zero leaves it open
        i = round(math.atan2(total[1], total[0]) / (math.pi / 4)) % 8
        return {", ".join(closest): far_side(i)}
    return {k: far_side(_RING.index(v)) for k, v in away.items()}


def _map_card_at(s, row, column):
    k = geometry.card_at(s, row, column)
    return k if k and not state.card(s, k).get("staging") and not state.card(s, k).get("outside") else None


def _fall_back_positions(s, ctx):
    """L783: the positions a Fall Back may lead to in a mission without an enemy side (fall_back_sides). Closest US
    cards that lead to different results leave the direction open: R# and --away=<US card> (note to 8.6.3)."""
    sides = fall_back_sides(s, ctx.e)
    if not sides:
        return None
    pick = ctx.o.get("--away")
    if pick:
        if pick not in sides:
            raise rules.Violation(f"--away={pick}: the closest US-occupied cards are {', '.join(sides)} [K120]")
        return sides[pick]
    results = {
        k: ("off-map",) if fall_back_offmap(s, ctx.e, p) else tuple(fall_back_candidates(s, ctx.e, p))
        for k, p in sides.items()
    }
    if len(set(results.values())) > 1:
        raise rules.Violation(
            f"Fall Back of {ctx.n}: no enemy side in this mission, the closest US-occupied cards lead to different "
            f"results ({'; '.join(f'away from {k}: {chr(44).join(v) or chr(45)}' for k, v in results.items())}): draw R# "
            f"column {len(sides)} and give --away=<US card> [RULE 8.6.3 note p.67, K120]"
        )
    ctx.prot.append(
        f"Fall Back of {ctx.n}: no enemy side in this mission, away from the US units on {', '.join(sides)} "
        "[RULE 8.6.3 note p.67, K120]"
    )
    return next(iter(sides.values()))


def fall_back_offmap(s, e, positions=None):
    """[RULE 8.6.3] Priority 1 'Off-map if unit is at their edge of the map or beyond the Left or Right boundaries'.
    K26 (rules forum): off-map comes before extension cards; it is possible as soon as one of the
    three positions towards the enemy edge has no card (also diagonally, also beyond a side boundary).
    L783: with positions (mission without an enemy side) every map edge can be that edge.
    Returns the reason or None."""
    c = state.card(s, e["card"])
    if positions is not None:
        empty = [f"row {r} column {col}" for r, col in positions if _map_card_at(s, r, col) is None]
        return f"away from the US units, no card at {', '.join(empty)}" if empty else None
    top = state.top_row(s)
    cols = [v["column"] for v in s["cards"].values() if not v.get("outside") and not v.get("staging")]  # L744
    if c["row"] <= top and (c["column"] < min(cols) or c["column"] > max(cols)):
        return "beyond the left/right mission boundary"
    if c["row"] < top:
        return None
    empty = [
        state.card_id(c["row"] + 1, column)
        for column in ((c["column"],) if s.get("no_diagonal") else (c["column"] - 1, c["column"], c["column"] + 1))
        if geometry.card_at(s, c["row"] + 1, column) is None
    ]  # L702: without diagonal movement only the card straight behind counts
    return f"at the enemy edge, no card at {', '.join(empty)}" if empty else None


def _is_fall_back(s, ctx):
    return "fall back" in ctx.a


def _grenade_mode(s, ctx):
    """Which of the two chart alternatives applies: 'grenade' (Point Blank target on the own card, G! unit, Leader with
    Rifle Grenades) or 'concentrate'. The chart result 'Grenade Attack (or Concentrate Fire)' names both; the engine
    prints it as the Auto command, so it is resolved by the situation instead of refused. Returns
    (mode, grenade_pb, g_without_pdf, rg)."""
    e = ctx.e
    has_grenade = "grenade" in ctx.a
    if has_grenade and "concentrate" in ctx.a and not ctx.a.startswith(CHART_GRENADE_OR_CF):
        # any other text naming both would run the prompt of one and the booking of the other
        raise rules.Violation(
            f"'{ctx.action}' names both Grenade Attack and Concentrate Fire: book the chart result "
            f"'Grenade Attack (or Concentrate Fire)' or one of the two [Enemy Activity Chart]"
        )
    grenade_pb = has_grenade and bool(state.valid_target(s, e["card"], "Enemy"))
    if grenade_pb and e.get("vof_rating") in (None, "", "None") and not state.fire_team_side(e):
        # L858 [RULE 7.10.1 p.54]: a Leader throws none
        if not e.get("rifle_grenades"):
            raise rules.Violation(
                f"{ctx.n} has no printed VOF rating, no Grenade Attack: draw the activity R# again and book that "
                "result [RULE 7.10.1 p.54, 8.6.2 p.66, K79]"
            )
    g_without_pdf = (
        has_grenade and state.is_campaign(s) and e.get("vof_rating") == "G" and not fire.is_firing(e) and not grenade_pb
    )
    rg = leader_rg_target(s, ctx.n) if (state.is_campaign(s) and has_grenade and not grenade_pb) else None  # [8.9]
    ctx.asset_shot = None
    if not rg and state.is_campaign(s) and has_grenade and not grenade_pb:
        rg = ctx.asset_shot = asset_weapon_target(s, ctx.n)
    g_firing = has_grenade and e.get("vof_rating") == "G" and fire.is_firing(e)  # Mortar Team with its own PDF
    # L704 [Heartbreak Ridge CSR 4 p.13] 'While firing downhill at Close Range, any activity check of "Grenade Attack
    # (or Concentrate Fire)" is carried out as a downhill Grenade Attack ... Exception: Machine Gun teams do not
    # attempt downhill grenade attacks unless they are out of ammunition.'
    mg = (combat.ammo(e) or {}).get("type") == "MG" and combat.ammo(e).get("points", 0) > 0
    ctx.downhill = bool(
        has_grenade
        and not grenade_pb
        and not g_firing
        and not mg
        and fire.is_firing(e)
        and grenades.downhill_hand_grenade(s, e, fire.effective_fire_target(s, ctx.n))
    )
    # L788 [RULE 7.7 p.54, 7.10.1 p.55]: a squad with grenade launchers (G! superscript) that fires along its PDF at a
    # Close Range target makes the Grenade Attack with them: no ammunition, no Jam
    target_now = fire.effective_fire_target(s, ctx.n) if fire.is_firing(e) else None
    ctx.launcher = bool(
        has_grenade
        and state.is_campaign(s)
        and not grenade_pb
        and not rg
        and grenades.grenade_launcher(e)
        and target_now not in (None, e["card"])
        and geometry.distance(s, e["card"], target_now) == 1
        and state.valid_target(s, target_now, e["side"])
    )
    grenade_ok = grenade_pb or g_without_pdf or bool(rg) or g_firing or ctx.downhill or ctx.launcher
    if has_grenade and "concentrate" not in ctx.a and not grenade_ok:
        raise rules.Violation(
            f"{ctx.n}: Grenade Attack only against a Point Blank target or as a G!/Rifle Grenade unit; at range the "
            f"chart alternative is 'Concentrate Fire' [7.10, 7.3.2, 8.9]"
        )
    mode = "grenade" if grenade_ok else "concentrate"
    return mode, grenade_pb, g_without_pdf, rg


def _grenade_prompt(s, ctx, mode, grenade_pb):
    """Draw prompt for the attempt (Violation) unless --success is given."""
    if ctx.o.get("--success") in ("yes", "no"):
        return
    concentrate = mode == "concentrate"
    raise rules.Violation(
        f"{'Attempt to Concentrate Fire' if concentrate else 'Grenade Attack (only Point Blank or G! rating)'}: draw "
        f"{enemy_attempt_cards(s, ctx.e, concentrate)} cards "
        f"(base 2, experience {comms.experience(ctx.e)}{', Leader +1' if leader_cards(s, ctx.e) else ''}{', tripod +1' if concentrate and state.tripod_mounted(ctx.e) else ''}), "
        f"{'Crosshairs' if concentrate else 'Grenade symbol'}; --success=yes|no --unit=<target unit or cover stack>{largest_target_note(s, ctx.e)} [7.10, 7.11, 8.9] "
        + grenades.draw_watch(
            s,
            "cf" if concentrate else "grenade",
            ctx.e,
            ranged=mode == "grenade" and not grenade_pb and not ctx.downhill,
        )
        + (" Downhill hand grenades at Close Range: target as at Point Blank [CSR 4]" if ctx.downhill else "")
    )


def _leave_deep_bunker(s, ctx):
    """[CSR Deep Bunkers] 'Enemy units will leave the Bunker upon drawing Fall Back or Grenade Attack actions'. The unit
    opens fire at once; a target tie is settled with --target."""
    cv0 = geometry.cover_marker(s, ctx.e)
    if not (cv0 and cv0["type"] == "Deep Bunker"):
        return
    ctx.e["area"] = "open"
    leave_structure(ctx.e)
    fire.cease_fire(ctx.e)  # a target stored before the unit could fire must not survive
    commands.mark(ctx.e, rules.EXPOSED)
    ctx.prot.append(
        f"{ctx.n} leaves Deep Bunker {cv0['id']} for the Grenade Attack, Exposed; VOF now active [{rules.DEEP_BUNKER_REF}, 5.3.2]"
    )
    fire.open_fire(s, ctx.prot, only=[ctx.n])
    if ctx.e.get("target_open"):
        target_card = ctx.o.get("--target")
        if target_card not in ctx.e["target_open"]:
            raise rules.Violation(
                f"{ctx.n} leaves the Deep Bunker and has several targets: R# from {', '.join(ctx.e['target_open'])}; "
                f"repeat with --target=<card> [6.1.1]"
            )
        ctx.e["target"] = target_card
        ctx.e.pop("target_open", None)
        ctx.prot.append(f"{ctx.n} opens fire on {target_card} (chosen by R#) [6.1.1]")


def _grenade_target_card(s, ctx, grenade_pb, g_without_pdf, rg):
    """The attacked card; a G! unit without PDF places its PDF first; a Leader fires a Rifle Grenade along the PDF."""
    if not fire.is_firing(ctx.e) and not grenade_pb and not g_without_pdf and not rg:
        raise rules.Violation(f"{ctx.n} is not firing, no Concentrate Fire possible [4.2.4b]")
    if g_without_pdf:
        zk_g = ctx.o.get("--target")
        if zk_g not in fire_candidates_g(s, ctx.n):
            raise rules.Violation(
                f"G! unit without PDF: --target=<card with target in LOS/range> from {', '.join(fire_candidates_g(s, ctx.n)) or 'none'}"
            )
        ctx.e["target"], ctx.e["pdf_only"] = zk_g, True
        ctx.prot.append(f"{ctx.n} places PDF towards {zk_g} [7.3.2 p.53]")
    target_card = ctx.e["card"] if grenade_pb else (rg or fire.effective_fire_target(s, ctx.n))
    if rg and ctx.asset_shot:
        w = ctx.e["asset_weapon"]
        w["shots"] -= 1
        ctx.prot.append(
            f"{ctx.n} fires its {w['type']} along the PDF to {rg}; {w['shots']} shot(s) left [RULE 8.4.3 p.64 asset "
            "weapons, mission package notes]"
        )
        if not w["shots"] and ctx.e.get("type") == "Weapons Team" and ctx.e.get("fire_team_side"):
            # rules forum: a weapons team that has used up its asset shots flips to its Fire Team side
            commands.mark(ctx.e, rules.FIRE_TEAM_SIDE)
            ctx.prot.append(f"{ctx.n}: out of shots, flip to the Fire Team side")
    elif rg:
        ctx.e["rifle_grenades"] -= 1
        ctx.prot.append(
            f"{ctx.n} fires a Rifle Grenade along the PDF to {rg}; {ctx.e['rifle_grenades']} round(s) left [8.9 p.67, Normandy p.23]"
        )
    return target_card


def _apply_grenade_hit(s, ctx, target_unit_name, target_unit):
    """[RULE 7.10.1 p.54] one unit out of cover or the whole stack under its Cover marker."""
    grenade_value = options.int_opt(
        ctx.o, "--value", "--value", s.get("grenade_vof", rules.GRENADE_VOF_DEFAULT)
    )  # (M27)
    stack = grenades.grenade_stack(s, target_unit_name)
    crit = ctx.o.get("--critical") == "yes"
    under = target_unit.get("area", "open") != "open"
    for m in stack:
        s["units"][m].setdefault("grenade", []).append(grenade_value)
        if crit and under:
            s["units"][m]["grenade_critical"] = True  # [RULE 7.10.3 p.55] also for enemy grenades
        elif crit:
            s["units"][m]["grenade"].append(grenade_value)
        grenades.note_crest(s, ctx.e["card"], s["units"][m], 2 if crit and not under else 1)
    where = f" (stack under {target_unit['area']})" if under else ""
    ctx.prot.append(f"{ctx.n}: Grenade VOF {grenade_value} on {', '.join(stack)}{where} [7.10.1]")
    if crit:
        ctx.prot.append(
            "Critical Hit: the CRITICAL HIT! marker instead of the plain Grenade! marker, the stack loses its cover benefit [7.10.3]"
            if under
            else f"Critical Hit: the CRITICAL HIT! marker and one Grenade! marker on {target_unit_name} (two Grenade VOF) [7.10.3]"
        )
    grenades.grenade_back_notes(s, ctx.e, stack, True, ctx.prot, ctx.n)


def _apply_concentrate_hit(s, ctx, target_card, target_unit_name):
    """[RULE 7.11 p.56] Concentrated Fire marker on the target (stack under a cover marker, 7.11.2)."""
    commands.cf_target_check(s, target_card, target_unit_name, ctx.e, side="US")  # [RULE 7.11.1, 5.2.2 Fig 3]
    cf_before = fire.cf_counts(s, target_card)
    for _m in cf_stack(s, target_unit_name):
        s["units"][_m]["cf"] = s["units"][_m].get("cf", 0) + 1
    ctx.e["concentrated"] = True
    ctx.prot.append(
        f"{ctx.n}: Concentrated Fire marker on {target_unit_name} (stack: {', '.join(cf_stack(s, target_unit_name))}; -1 NCM, cumulative) [7.11]"
    )
    commands.cf_critical(s, target_unit_name, ctx.o, ctx.prot)  # [RULE 7.11.4]
    fire.track_concentrated(s, ctx.e, cf_before)
    if combat.fire_ammo(ctx.e):
        combat.ammo_use(s, ctx.n, ctx.e, 1, "successful Concentrate Fire", ctx.prot)


def _enemy_grenade_concentrate(s, ctx):
    """cmd_feindaktion: 'grenade' in a or 'concentrate' in a (prompt, Deep Bunker exit, target, hit or miss)"""
    mode, grenade_pb, g_without_pdf, rg = _grenade_mode(s, ctx)
    if mode != "grenade" and state.is_campaign(s) and combat.cf_ammo_short(ctx.e):
        short = f"{ctx.n}: no Concentrate Fire, {combat.ammo(ctx.e)['points']} ammo is not enough for the turn"
        _row, column, results = enemy_row(s, ctx.n)
        if column != "Auto" and len(set(results.values())) > 1:
            # L747 (K79) [RULE 8.6.2 p.66]: a result the unit cannot legally perform is drawn again; without a
            # legal alternative the unit does nothing
            raise rules.Violation(
                f"{short} [7.18.4 p.61]: draw the activity R# again (column {column}) and book that result "
                f"[RULE 8.6.2 p.66, K79]"
            )
        ctx.prot.append(f"{short}; no other result in its row, no action [7.18.4 p.61, 8.6.2 p.66]")
        return
    _grenade_prompt(s, ctx, mode, grenade_pb)
    if "grenade" in ctx.a:
        # a drawn Grenade Attack result (also 'Grenade Attack (or Concentrate Fire)') leaves the Deep Bunker;
        # before the 'not firing' check, so a target tie can be settled with --target
        _leave_deep_bunker(s, ctx)
    target_card = _grenade_target_card(s, ctx, grenade_pb, g_without_pdf, rg)
    if (
        state.is_campaign(s)
        and mode == "grenade"
        and not grenade_pb
        and combat.ammo(ctx.e)
        and (ctx.e.get("vof_rating") == "G" or ctx.e.get("grenade_ranged"))
    ):
        combat.ammo_use(s, ctx.n, ctx.e, 1, "Grenade Attack at range", ctx.prot)
    jammed = (
        state.is_campaign(s)
        and ctx.o.get("--jam") == "yes"
        and not grenade_pb
        and not ctx.downhill  # K85: no Jam for hand grenades
        and grenades.jam_prone(ctx.e)
    )
    if jammed:
        grenades.jam(s, ctx.n, ctx.prot)
        ctx.o["--success"] = "no"
    cv = geometry.cover_marker(s, ctx.e)
    if grenade_pb and cv and cv["type"] in rules.STRUCTURES:
        # [RULE 5.3 p.37] Grenade Attack against a Point Blank opponent: unit leaves Bunker/Pillbox and becomes Exposed
        # L742: a Grenade marker on it expires (7.10.4 'moves ... within its current card'); its fire now belongs to
        # its own card (5.3 'engage in Point Blank combat', 6.2.1), no PDF out of the Bunker any more
        grenades.grenade_expires(s, ctx.e, ctx.n, ctx.prot)
        ctx.e["target"] = ctx.e["card"]
        ctx.e["area"] = "open"
        leave_structure(ctx.e)
        commands.mark(ctx.e, rules.EXPOSED)
        ctx.prot.append(f"{ctx.n} leaves {cv['type']} {cv['id']} for the Point Blank attack, Exposed [5.3 p.37]")
    # L730: the downhill hand grenade at Close Range (CSR 4) is a Grenade Attack too: Grenade marker or Grenade Miss
    grenade_hit = mode == "grenade" and (
        target_card == ctx.e["card"] or ctx.e.get("vof_rating") == "G" or rg or ctx.downhill or ctx.launcher
    )
    if ctx.o["--success"] == "yes":
        target_unit_name = stack_member(s, target_card, ctx.o.get("--unit"), ctx.e["side"])
        if not target_unit_name:
            raise rules.Violation(
                f"specify --unit=<target unit> (cover stack or random unit without cover on {target_card})"
            )
        target_unit = (
            grenade_target_check(s, target_card, target_unit_name, ctx.e)
            if grenade_hit
            else state.unit(s, target_unit_name)
        )  # (M11)
        if target_card == ctx.e["card"]:
            best = largest_targets(s, target_card)  # [RULE 8.6.1B p.66] largest target first on the own card
            if best and target_unit_name not in best:
                raise rules.Violation(
                    f"{ctx.n} targets the largest target on its card first: {', '.join(best)} (equal size: R#) [RULE 8.6.1B p.66]"
                )
        if grenade_hit:
            _apply_grenade_hit(s, ctx, target_unit_name, target_unit)
        else:
            _apply_concentrate_hit(s, ctx, target_card, target_unit_name)
    elif mode == "grenade" and target_card == ctx.e["card"]:
        state.card(s, target_card)["grenade_miss"] = True
        ctx.prot.append(f"{ctx.n}: Grenade Miss (-1) on {target_card} [7.10.4]")
        target_unit_name = ctx.o.get("--unit")
        grenades.grenade_back_notes(
            s,
            ctx.e,
            grenades.grenade_stack(s, target_unit_name) if target_unit_name else state.units_on(s, target_card, "US"),
            False,
            ctx.prot,
            ctx.n,
        )
    elif grenade_hit and not jammed:
        # [RULE 7.10.4 p.55 'If a Grenade Attack fails, place a Grenade Miss Modifier marker on the target card'] also
        # for a ranged enemy Grenade Attack (G!, mortar, rifle grenade); not after a Jam
        ctx.prot.append(f"{ctx.n}: attempt failed")
        ctx.prot.append(grenades.place_grenade_miss(s, target_card))
    else:
        ctx.prot.append(f"{ctx.n}: attempt failed")


def _is_grenade_concentrate(s, ctx):
    return "grenade" in ctx.a or "concentrate" in ctx.a


def _enemy_shift(s, ctx):
    """cmd_feindaktion: 'shift' in a"""
    target = ctx.o.get("--target")
    if geometry.arc_direction(s, ctx.e) or ctx.e.get("bunker_direction"):
        raise rules.Violation(f"{ctx.n} is in a Bunker/Pillbox: draw the 'Shift Fire' result again [RULE 5.3.2 p.37]")
    if not target:
        raise rules.Violation("Shift PDF: --target=<card the fire comes from> (random if several; Bunker: draw again)")
    state.card(s, target)
    # Chart 'Shift Fire if possible to place VOF on opposing units' - only with LOS, range and a valid target
    _los = geometry.los(
        s,
        ctx.e["card"],
        target,
        ha=geometry.height_bonus(s, ctx.e),
        hb=geometry.card_height_bonus(s, target, geometry.opponent_of(ctx.e)),
    )
    if not _los[0] or not geometry.in_range(s, ctx.e, target) or not state.valid_target(s, target, ctx.e["side"]):
        reason = (
            _los[1]
            if not _los[0]
            else ("out of range" if not geometry.in_range(s, ctx.e, target) else "no valid target")
        )
        # L689 (K79) [RULE 8.6.2 p.66] 'If a result is drawn ... that an enemy unit cannot legally perform, redraw'
        raise rules.Violation(
            f"{ctx.n}: Shift PDF to {target} not possible ({reason}): try another card the fire comes from; if none "
            f"works, draw the activity R# again and book that result [RULE 8.6.2 p.66, K79]"
        )
    ctx.e["target"] = target
    ctx.e.pop("concentrated", None)
    ctx.prot.append(f"{ctx.n} shifts its PDF to {target} [Chart, 6.3.3]")
    fire.clear_fired_over(s, ctx.e, ctx.prot)


def _is_shift(s, ctx):
    return "shift" in ctx.a


def lone_mortar_reaction(s):
    """[RULE 8.6.5 p.67] 'If a G!-rated enemy one-step mortar unit finds itself on a card by itself with opposing units
    that have VOF ratings, it will immediately flip to its Fire Team side and Open Fire. SG!-rated units are
    unaffected.' Checked at every save outside the Combat Effects Segment; returns the board lines."""
    lines = []
    if s.get("phase") == "3.7.4":
        return lines
    for n, e in s["units"].items():
        if not (
            e["side"] == "Enemy"
            and state.is_mortar(e)
            and e.get("vof_rating") == "G"
            and state.steps(e) == 1
            and e.get("fire_team_side")
            and not state.fire_team_side(e)
            and e.get("card") in s["cards"]
        ):
            continue
        here = [s["units"][m] for m in state.units_on(s, e["card"]) if m != n]
        alone = not any(x["side"] == "Enemy" and x["type"] != "Casualty" for x in here)
        if alone and any(x["side"] == "US" and (x.get("vof_rating") or state.fire_team_side(x)) for x in here):
            fire.cease_fire(e)
            commands.mark(e, rules.FIRE_TEAM_SIDE)
            lines.append(
                f"{n} is alone on {e['card']} with opposing units: flip it to its Fire Team side (VOF {e.get('ft_vof', 'S')}), it opens fire [8.6.5 p.67]"
            )
            fire.open_fire(s, lines, only=[n])
    return lines


def reconstitute_teams(s, e):
    """Unpinned Fire/Assault Teams of e's side under its cover marker or in the open with it, e first [4.2.3i p.24]."""
    if e["type"] not in ("Fire Team", "Assault Team") or state.pinned(e):
        return []
    return [e] + [
        x
        for x in s["units"].values()
        if x is not e
        and x["side"] == e["side"]
        and x["card"] == e["card"]
        and x.get("area", "open") == e.get("area", "open")
        and x["type"] in ("Fire Team", "Assault Team")
        and not state.pinned(x)
    ]


def squad_templates(s):
    """The enemy squad counters of the mission by counter type, read from its packages: {type name: unit values}."""
    out = {}

    def walk(x):
        if isinstance(x, dict):
            if x.get("type") == "Squad" and (x.get("unit") or x.get("unit_choice")):
                for t in x.get("unit_choice") or [x["unit"]]:
                    out.setdefault(t, {**x, **x.get("variants", {}).get(t, {})})
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(s.get("packages", {}))
    return out


def squad_vof(s, type_name, template):
    return (s.get("counter_vof") or {}).get(type_name) or template.get("vof_rating") or "S"


def reconstitute_choices(s, e):
    """[RULE 6.5.2 p.49, Enemy Activity Chart 'Reconstitute'] counter types of the squads the Fire/Assault Teams
    with e could become: a Good Order Leader with them, two or more teams, a free counter of the type (8.3), and no
    more firepower than the teams have ('An A-rated German Fire Team could join an S-rated Fire Team ... two S-rated
    German Fire Teams would only be able to Reconstitute as an S-rated squad'; an A-rated Assault Team with Point
    Blank range is not armed with a machine gun and counts as S)."""
    teams = reconstitute_teams(s, e)
    if len(teams) < 2 or e["side"] != "Enemy" or not leader_present(s, e):
        return []
    best = max(VOF_RANK.get(t.get("vof_rating"), 0) if t.get("range") != "P" else 0 for t in teams)
    return sorted(
        t
        for t, tpl in squad_templates(s).items()
        if VOF_RANK.get(squad_vof(s, t, tpl), 0) <= best and contact.in_play_count(s, t) < state.countermix_count(s, t)
    )


def _enemy_reconstitute(s, ctx):
    """cmd_enemy_action: 'reconstitute' in a. All teams present join, up to the squad's steps; the squad counter is
    picked at random among the eligible types (--type) [6.5.2 p.49]."""
    choices = reconstitute_choices(s, ctx.e)
    if not choices:
        raise rules.Violation(
            f"{ctx.n} cannot reconstitute: it takes two or more unpinned Fire/Assault Teams with a Good Order Leader "
            "and a free squad counter within their firepower [RULE 6.5.2 p.49, 8.3 p.62]"
        )
    leader = next(
        x for x in s["units"].values() if x.get("leader") and x["card"] == ctx.e["card"] and state.good_order(x)
    )
    cards, level = comms.enemy_rally_cards(leader)
    lead = leader_cards(s, ctx.e)  # L888 [8.9]
    if ctx.o.get("--success") not in ("yes", "no"):
        raise rules.Violation(
            f"Reconstitute Squad: {cards + lead} cards (base 2, experience {level} of the Leader{', Leader +1' if lead else ''}), word 'Rally'; --success=yes|no [4.2.3i p.24, 6.5.2 p.49]"
        )
    if ctx.o["--success"] == "no":
        ctx.prot.append(f"{ctx.n}: Reconstitute failed")
        return
    type_name = ctx.o.get("--type") or (choices[0] if len(choices) == 1 else None)
    if type_name not in choices:
        raise rules.Violation(
            f"Reconstitute Squad: pick the squad counter at random, R# column {len(choices)}: "
            + ", ".join(f"{i + 1} = {t}" for i, t in enumerate(choices))
            + "; then --type=<counter type> [RULE 6.5.2 p.49]"
        )
    from . import campaign  # local: campaign imports setup, which needs contact at import time

    tpl = squad_templates(s)[type_name]
    teams = reconstitute_teams(s, ctx.e)[: tpl.get("steps", 3)]
    names = [n for n, x in s["units"].items() if any(x is t for t in teams)]
    levels = [rules.LAT_EXPERIENCE[t["type"]] for t in teams]
    fname = commands.new_name(s, type_name, reuse_removed=True)
    squad = {
        "type": "Squad",
        "type_name": type_name,
        "side": "Enemy",
        "experience": campaign.experience_from_steps(levels) or "Green",  # [RULE 12.6 p.82]
        "card": ctx.e["card"],
        "area": ctx.e.get("area", "open"),
        "status": [],
        "steps": len(teams),
        "vof_rating": squad_vof(s, type_name, tpl),
        "range": tpl.get("range") or "L",
        "spotted": any(t.get("spotted") for t in teams),
        "fire_team_side": tpl.get("fire_team_side", False),
        "ft_vof": tpl.get("ft_vof") or "S",
        "last_step": tpl.get("last_step"),
        "target": None,
    }
    for f in ("ammo", "last_step_values", "ft_range", "grenade_ranged", "breakdown_note", "fj_breakdown", "breakdown"):
        if tpl.get(f) is not None:
            squad[f] = copy.deepcopy(tpl[f])
    for n in names:
        combat.remove_from_play(s, n, ctx.prot, f"reconstituted into {fname} [6.5.2 p.49]", successor=fname)
    s["units"][fname] = squad
    ctx.prot.append(
        f"{fname} ({type_name}, VOF {squad['vof_rating']}, {squad['steps']} step(s), {squad['experience']}) on "
        f"{squad['card']}: swap the teams {', '.join(names)} for the squad counter"
        + ("" if squad["spotted"] else ", Unspotted")
        + " [6.5.2 p.49]"
    )
    fire.open_fire(s, ctx.prot, only=[fname])


def _is_reconstitute(s, ctx):
    return "reconstitute" in ctx.a


def _enemy_rally(s, ctx):
    """cmd_feindaktion: a.startswith('rally')"""
    if state.pinned(ctx.e):
        if ctx.under_vof and ctx.o.get("--success") not in ("yes", "no"):
            cards, level = comms.enemy_rally_cards(ctx.e)
            lead = leader_cards(s, ctx.e)  # L649 [8.9]
            raise rules.Violation(
                f"Rally under VOF: {cards + lead} cards (base 2, experience {level}{', Leader +1' if lead else ''}), word 'Rally'; --success=yes|no [6.5.1]"
            )
        if not ctx.under_vof or ctx.o["--success"] == "yes":
            ctx.e["status"].remove(rules.PINNED)
            ctx.prot.append(f"{ctx.n}: Pinned marker removed, VOF Basic again [6.5.1]")
        else:
            ctx.prot.append(f"{ctx.n}: Rally failed")
    elif state.fire_team_side(ctx.e) and ctx.e.get("ooa_flip"):
        # on the Fire Team side because Out of Ammo; only resupply undoes that flip
        ctx.prot.append(f"{ctx.n} stays on its Fire Team side: Out of Ammo, only resupply flips it back [7.18.2, L228]")
    elif state.fire_team_side(ctx.e):
        if ctx.under_vof and ctx.o.get("--success") not in ("yes", "no"):
            cards, level = comms.enemy_rally_cards(ctx.e)
            lead = leader_cards(s, ctx.e)
            raise rules.Violation(
                f"Flip to Front under VOF: {cards + lead} cards (base 2, experience {level}{', Leader +1' if lead else ''}), word 'Rally'; --success=yes|no [4.2.3f]"
            )
        if not ctx.under_vof or ctx.o["--success"] == "yes":
            ctx.e["status"].remove(rules.FIRE_TEAM_SIDE)
            ctx.prot.append(f"{ctx.n}: back to the front side [4.2.3f]")
        else:
            ctx.prot.append(f"{ctx.n}: Rally failed")
    elif state.is_lat(ctx.e):
        nearest = {"Paralyzed Team": "Litter Team", "Litter Team": "Fire Team", "Fire Team": "Assault Team"}.get(
            ctx.e["type"]
        )
        if ctx.under_vof and ctx.o.get("--success") not in ("yes", "no"):
            cards, level = comms.enemy_rally_cards(ctx.e)
            lead = leader_cards(s, ctx.e)
            raise rules.Violation(
                f"LAT Rally under VOF: {cards + lead} cards (base 2, experience {level}{', Leader +1' if lead else ''}), word 'Rally'; --success=yes|no [6.5.1]"
            )
        if nearest and (not ctx.under_vof or ctx.o["--success"] == "yes"):
            ctx.e["type"] = nearest
            combat.set_lat_values(ctx.e, nearest)
            ctx.prot.append(f"{ctx.n} becomes {nearest} [6.5.1]")
        else:
            ctx.prot.append(f"{ctx.n}: Rally failed")


def _is_rally(s, ctx):
    return ctx.a.startswith("rally")


def _enemy_remove(s, ctx):
    """cmd_feindaktion: 'remove' in a"""
    remove_enemy(s, ctx.n, ctx.prot, reason="Z4: no LOS, no fire", pc=True)


def _is_remove(s, ctx):
    return "remove" in ctx.a


def _enemy_move_towards(s, ctx):
    """cmd_feindaktion: 'move towards' in a"""
    target = ctx.o.get("--target")
    if not target or not geometry.step_ok(s, ctx.e["card"], target):
        raise rules.Violation(
            "Move towards closest Casualty: --target=<adjacent card towards the closest Casualty> [LAT/Pinned Hierarchy]"
        )
    commands.diagonal_pdf_check(s, ctx.e, target)  # [RULE 5.1.2 p.32]
    if restricted_mover(ctx.e) and fire.vof_against(s, target, "Enemy") is not None:
        # the same 4.2.5/E90 limit as Fall Back (fall_back_candidates) and the event Fall Back
        raise rules.Violation(
            f"{ctx.n} (Pinned/Paralyzed/Litter) may not enter {target}: it has a VOF against it; draw the activity R# again "
            "and book that result (L515) [RULE 4.2.5 p.26, E90]"
        )
    move_enemy(s, ctx.n, target, ctx.prot, cover=False, how="moves towards the Casualty")  # in the open, as before


def _is_move_towards(s, ctx):
    return "move towards" in ctx.a


def _diagonal_free(s, e, target):
    try:
        commands.diagonal_pdf_check(s, e, target)
        return True
    except rules.Violation:
        return False


def closest_opponent_cards(s, e):
    """[Enemy Activity Chart 'Infiltrate towards closest opposing unit'; rules forum '"Closest" means
    closest ... equally distant you have to randomize', 'draw a R#']: nearest opponent-occupied cards
    and, per card, the adjacent cards that bring the unit closer."""
    opp = state.opponent_of_side(e["side"])
    occ = sorted(
        k
        for k, c in s["cards"].items()
        if not c.get("staging") and any(s["units"][m]["type"] != "Casualty" for m in state.units_on(s, k, opp))
    )
    if not occ:
        return []
    d0 = min(geometry.distance(s, e["card"], k) for k in occ)
    out = []
    for k in occ:
        if geometry.distance(s, e["card"], k) != d0:
            continue
        steps = sorted(
            a
            for a in s["cards"]
            if geometry.step_ok(s, e["card"], a)
            and not s["cards"][a].get("outside")
            and geometry.distance(s, a, k) < d0
            and _diagonal_free(s, e, a)  # [RULE 5.1.2 p.32] no diagonal step across a PDF
        )
        out.append((k, steps))
    return out


def _enemy_infiltrate(s, ctx):
    """cmd_feindaktion: 'infiltrate' in a. L829 [Enemy Activity chart, key of the actions; RULE 5.1.4 p.32, 7.3.1 p.53]:
    a unit that may not infiltrate at all, or that has no VOF marker on its card or the card it would go to, plays the
    result as Advance Straight Ahead."""
    e = ctx.e
    here_lit = commands.infiltration_marker(s, e["card"], e["card"])
    never = (
        "tripod/H VOF"
        if e.get("tripod") or e.get("vof_rating") == "H"
        else "mortar"
        if state.is_mortar(e) and not state.fire_team_side(e)
        else "Exposed"
        if rules.EXPOSED in e["status"]
        else None
    )
    target = ctx.o.get("--target")
    steps_all = {st for _k, sts in closest_opponent_cards(s, e) for st in sts}
    no_marker = not here_lit and not any(
        commands.infiltration_marker(s, e["card"], k) for k in ([target] if target in steps_all else steps_all)
    )
    if never or (no_marker and (target in steps_all or not target)):
        why = (
            f"{never} units do not infiltrate"
            if never
            else f"no VOF marker on {e['card']} or the card towards the opponent"
        )
        ctx.prot.append(
            f"{ctx.n}: Infiltrate is not possible ({why}), played as Advance Straight Ahead [chart key, 5.1.4]"
        )
        if target is not None and never is None:
            ctx.o.pop("--target")  # that card was the step towards the opponent, the advance finds its own
        return _enemy_advance(s, ctx)
    if not target:
        cands = closest_opponent_cards(s, ctx.e)
        # L734 [RULE 8.6.2 p.66 'cannot legally perform, redraw']: a closest card without a step card (no
        # diagonal step, CSR 3) is not offered as long as another one can be reached
        cands = [c for c in cands if c[1]] or cands
        lines = [f"{k} (step to {', '.join(st) or '-'})" for k, st in cands]
        raise rules.Violation(
            "Infiltrate towards closest opposing unit: closest opponent card(s) "
            + "; ".join(f"{i + 1}. {x}" for i, x in enumerate(lines))
            + (f" - choose by R# column {len(cands)}" if len(cands) > 1 else "")
            + "; then the step card (R# if several); give --target=<card> [Chart, rules forum, L168]"
        )
    if not geometry.step_ok(s, ctx.e["card"], target):
        raise rules.Violation(f"{target} is not adjacent to {ctx.e['card']} [RULE 5.1.2 p.31]")
    steps = {st for _k, sts in closest_opponent_cards(s, ctx.e) for st in sts}
    if steps and target not in steps:  # the step towards the closest opponent, as Fall Back checks
        raise rules.Violation(
            f"{target} does not bring {ctx.n} closer to the closest opposing unit; step cards: {', '.join(sorted(steps))} [Chart, L168]"
        )

    if ctx.o.get("--success") not in ("yes", "no"):
        raise rules.Violation(
            f"Infiltrate: --target=<card towards nearest opponent> --success=yes|no ({enemy_attempt_cards(s, ctx.e)} cards: base 2, experience {comms.experience(ctx.e)}{', Leader +1' if leader_cards(s, ctx.e) else ''}, Infiltrate symbol); failure = normal move with Exposed [8.6, 5.1.4, 8.9]"
        )
    state.card(s, target)
    commands.diagonal_pdf_check(s, ctx.e, target)
    # the Grenade marker now expires here as well (move_enemy)
    move_enemy(
        s,
        ctx.n,
        target,
        ctx.prot,
        exposed=ctx.o["--success"] == "no",
        how="infiltrates",
        rule="8.6, 5.1.4",
        pick=ctx.o.get("--cover"),
    )


def _is_infiltrate(s, ctx):
    return "infiltrate" in ctx.a


@dataclasses.dataclass
class EnemyActionCtx:
    """The working record of one enemy action (cmd_enemy_action; a dataclass instead of a
    SimpleNamespace). The handlers of ENEMY_ACTION_HANDLERS read it and append to prot."""

    a: str  # the drawn result, lower case (the handler tests match on it)
    action: str  # the result as given
    e: dict  # the enemy unit
    n: str  # its name
    o: dict  # parsed options
    prot: list = dataclasses.field(default_factory=list)  # protocol lines
    under_vof: bool = False  # the unit's card is under friendly VOF
    origin_card: typing.Optional[str] = None  # card before the action
    downhill: bool = False  # hand grenades downhill at Close Range (L704)
    launcher: bool = False  # grenade launchers of a squad along its PDF at Close Range (L788)
    asset_shot: typing.Optional[str] = None  # card an asset weapon (B40/RPG) is fired at with this Grenade Attack


ENEMY_ACTION_HANDLERS = [
    (_is_no_action, _enemy_no_action),
    (_is_reconstitute, _enemy_reconstitute),
    (_is_call_for_fire, _enemy_call_for_fire),
    (_is_no_fire_missions, _enemy_no_fire_missions),
    (_is_advance, _enemy_advance),
    (_is_seek_cover, _enemy_seek_cover),
    (_is_fall_back, _enemy_fall_back),
    (_is_grenade_concentrate, _enemy_grenade_concentrate),
    (_is_shift, _enemy_shift),
    (_is_rally, _enemy_rally),
    (_is_remove, _enemy_remove),
    (_is_move_towards, _enemy_move_towards),
    (_is_infiltrate, _enemy_infiltrate),
]


ENEMY_ACTION_USAGE = 'enemyaction <enemy> "<result>" [--target=K] [--success=yes|no] [--unit=<target>]'


def cmd_enemy_action(s, args):
    rules.need(args, 2, ENEMY_ACTION_USAGE)
    n = args[0]
    e = state.unit(s, n)
    if e["side"] != "Enemy":
        raise rules.Violation(f"{n} is not an enemy")
    action = args[1]
    event_seg, check_seg = enemy_segments(s)  # defensive missions use 3.2.1/3.2.2
    event_rally = s["phase"] == event_seg and n in s.get("rally_open", []) and action.lower().startswith("rally")
    if s["phase"] != check_seg and not event_rally:
        raise rules.Violation(
            f"Enemy actions only in the Enemy Activity Check segment {check_seg}, currently {s['phase']}"
        )
    o = options.parse_opts(args[2:])
    prot = []
    a = action.lower()
    if event_rally:
        s["rally_open"].remove(n)
    elif e.get("check_open") is False and "check_open" in e and options.parse_opts(args[2:]).get("--again") != "yes":
        # L866 [RULE 8.6.2 p.66]
        raise rules.Violation(
            f"{n} has already made its Activity Check this turn (or acted by an event); --again=yes for a correction "
            "[RULE 8.6.2 p.66, 3.4.1 p.16]"
        )
    # 'move' alone also matched 'Move into or Seek Cover', which an immobile AT gun may do
    if e.get("immobile") and any(w in a for w in ("fall back", "move towards", "infiltrate", "advance")):
        raise rules.Violation(f"{n} is an immobile AT gun: draw the result again [RULE 8.12 p.68]")
    origin_card = e["card"]
    under_vof = fire.vof_against(s, e["card"], "Enemy") is not None
    if a.startswith(NO_SHIFT.lower()):
        raise rules.Violation(
            f"{n} has no VOF to shift: draw the activity R# again and book that result [RULE 8.6.2 p.66, K79]"
        )
    flipped_before = bool(e.get("ooa_flip"))
    ctx = EnemyActionCtx(a=a, action=action, e=e, n=n, o=o, prot=prot, under_vof=under_vof, origin_card=origin_card)
    for test, handler in ENEMY_ACTION_HANDLERS:
        if test(s, ctx):
            handler(s, ctx)
            break
    else:
        raise rules.Violation(f"Action '{ctx.action}' unknown")
    if n in s["units"]:
        s["units"][n]["check_open"] = False
        e2 = s["units"][n]
        if state.is_campaign(s) and e2["card"] != origin_card:
            # the mine check of the new card is requested by move_enemy
            ooa_team = bool(e2.get("ooa_fallback")) and state.fire_team_side(e2)
            if (is_sniper(e2) or ooa_team) and not seen_by_us(s, e2):
                others = [m for m in state.units_on(s, e2["card"], "Enemy") if m != n and s["units"][m].get("spotted")]
                if others:
                    # L840 [RULE 8.5 p.65]: a card never holds Spotted and Unspotted enemies; next to a Spotted unit
                    # the team is Spotted at once and stays in play
                    prot.append(
                        f"{n}{' (Out of Ammo)' if ooa_team else ''} fell back out of LOS, but {', '.join(others)} on {e2['card']} "
                        f"{'is' if len(others) == 1 else 'are'} Spotted: it stays Spotted{' and in play' if ooa_team else ''} [8.5 p.65, 8.11.1]"
                    )
                elif ooa_team:
                    # [Errata May 2025 no.2 to 8.11] 'Mark Out of Ammo fire teams ... Unspotted if they Fall Back out
                    # of LOS'; the team is then removed in the Clean Up Phase (8.11.1)
                    e2["spotted"] = False
                    prot.append(
                        f"{n} (Out of Ammo) fell back out of LOS of all US units: place an Unspotted marker; it "
                        "leaves play in the Clean Up Phase [8.11.1 p.68, Errata 2]"
                    )
                else:
                    e2["spotted"] = False
                    prot.append(f"{n} out of LOS of all US units: Unspotted again [8.8 p.67]")
        if e2.get("ooa_flip") and not flipped_before:
            # L810 [RULE 6.1.1 p.39, 7.18.2 p.61]: the last shot turned the team to its Fire Team side; with small arms
            # it opens fire at once, like a team of the player (L693)
            fire.open_fire(s, prot, only=[n])
    activity_note = fire.update_activity(s)
    if activity_note:
        prot.append(activity_note)
    state.save_state(s, f"Activity Check {n}: {action}; " + "; ".join(prot), "8.6.2 p.66, Enemy Activity Chart")
    briefing.print_board(prot, s)


def remove_enemy(s, n, prot, reason="", pc=False, moved=False):
    """Enemy counter off the board, back to the pool [8.3] (Fall Back off the map edge, Sniper/Spotter removal, PC
    return). Not routed through combat.remove_from_play: the counter returns to the counter mix at once, so it is
    not listed as Removed from Play; package and ammo marker are handled here."""
    e = s["units"][n]
    card_id = e["card"]
    if pc and not state.card(s, card_id).get("pc"):
        state.card(s, card_id)["pc"] = e.get("pc_origin") or "A"
        if not e.get("pc_origin"):  # L867 [RULE 8.6.1E p.66]
            prot.append(f"{n} came by an event, no PC letter noted: draw R# 1-3 for A, B, C and correct the marker")
        prot.append(f"Place PC marker {state.card(s, card_id)['pc']} on {card_id} [8.6.1]")
    pk = s.get("packages", {}).get(str(e.get("package")))
    if pk:
        pk["in_play"] = False
    ammo_lost(e, n, prot)
    del s["units"][n]
    state.forget_pending(s, n)
    prot.append(f"{n} off the board ({reason}), counter back to the pool [8.3]")
    if moved:  # L644 [6.3.4]: the last Point Blank target moved off the map, the fire cannot follow
        for m, f in s["units"].items():
            if f["side"] != "Enemy" and f.get("card") == card_id and f.get("target") == card_id:
                if not state.valid_target(s, card_id, f["side"]):
                    prot.append(fire.fires_on(s, m, card_id))
        fire.open_fire(s, prot)


def target_key(e):
    """Key of the enemy Target marker of a Spotter in s['enemy_target']: its counter type, or the marker named by
    the setup ('target_key', e.g. the Heavy Artillery Target marker of an event Spotter, L712)."""
    return e.get("target_key") or e.get("type_name")


def remove_spotter(s, n, prot, reason):
    """A Spotter leaves the map by an event. Its Target marker belongs to the firing agency and stays for a new Spotter
    of the same kind (K50, L868); a fire mission already called stays."""
    remove_enemy(s, n, prot, reason=reason)


def ammo_lost(e, name, prot):
    """(the player 09.10.2026): remove the ammo marker of a counter removed from the board; 5.1.6E only drops Assets and
    Casualties, enemy ammo is not captured (rules forum)."""
    m = e.get("ammo")
    if m and m.get("points"):
        prot.append(
            f"Remove ammo marker of {name} ({m['points']} {m.get('type', '')}) from {e.get('card')}: ammo lost, "
            f"no capture [5.1.6E, rules forum]"
        )


def is_sniper(e):
    return e.get("vof_rating") == "S!" and not state.fire_team_side(e) and not state.is_lat(e)


def sniper_on_card(s, card_id):
    """Firing, non-pinned snipers whose VOF lies on card_id (7.15: HQs there -3 Command draw)."""
    return [
        n
        for n, e in s["units"].items()
        if is_sniper(e) and fire.is_firing(e) and not state.pinned(e) and fire.effective_fire_target(s, n) == card_id
    ]


def choose_sniper_targets(s, prot):
    """[RULE 7.15 p.57] At the start of 3.7.4: random target on the card, Exposed first."""
    s["sniper_targets"] = {}
    s["sniper_open"] = {}
    for n in [m for m, e in s["units"].items() if is_sniper(e) and fire.is_firing(e) and not state.pinned(e)]:
        card_id = fire.effective_fire_target(s, n)
        candidate = state.units_on(s, card_id, state.opponent_of_side(s["units"][n]["side"]))
        exp = [m for m in candidate if rules.EXPOSED in s["units"][m]["status"]]
        if exp:
            candidate = exp
        if len(candidate) == 1:
            s["sniper_targets"][n] = candidate[0]
            prot.append(f"Sniper VOF (-3) from {n} on {candidate[0]}; rest of the card Small Arms only [7.15 p.57]")
        elif candidate:
            s["sniper_open"][n] = candidate
            prot.append(
                f"Sniper {n}: target by R# (column {len(candidate)}) from {', '.join(candidate)}"
                + (" (Exposed only)" if exp else "")
                + f'; then fof.py sniper "{n}" <target> [7.15 p.57]'
            )


def cmd_sniper(s, args):
    rules.need(args, 2, "sniper <sniper> <target unit>")
    n, target_name = args[0], args[1]
    candidate = s.get("sniper_open", {}).get(n)
    if not candidate:
        raise rules.Violation(f"No target choice pending for {n}")
    if target_name not in candidate:
        raise rules.Violation(f"{target_name} not among {', '.join(candidate)}")
    s["sniper_open"].pop(n)
    s.setdefault("sniper_targets", {})[n] = target_name
    if target_name in s.get("combat_ncm", {}) or target_name in s.get("combat_open", []):
        s.setdefault("combat_ncm", {})[target_name] = [list(x) for x in combat.ncm_rows(s, target_name)]
    prot = [f"Sniper VOF (-3) from {n} on {target_name} [7.15 p.57]"]
    state.save_state(s, "; ".join(prot), "7.15 p.57")
    briefing.print_board(prot, s)


def spotter_targets(s, n):
    """[RULE 8.10 p.68] Priority: Target Marker card, vehicle, most steps, nearest card, random. The cards left by the
    priorities: more than one is a tie for R#."""
    e = s["units"][n]
    candidate = [
        k
        for k in s["cards"]
        if state.units_on(s, k, "US")
        and not state.card(s, k).get("staging")
        and (
            k == e["card"]
            or geometry.los(s, e["card"], k, ha=geometry.height_bonus(s, e), hb=geometry.card_height_bonus(s, k, "US"))[
                0
            ]
        )
    ]
    if not candidate:
        return []
    marker_card = s.get("enemy_target", {}).get(target_key(e))
    if marker_card in candidate:
        return [marker_card]
    vehicles_on = [k for k in candidate if any(s["units"][m].get("vehicle") for m in state.units_on(s, k, "US"))]
    if vehicles_on:
        return vehicles_on  # L857: priority 2, random if several
    st = {k: sum(state.steps(s["units"][m]) for m in state.units_on(s, k, "US")) for k in candidate}
    best = max(st.values())
    candidate = [k for k in candidate if st[k] == best]
    d = min(geometry.distance(s, e["card"], k) for k in candidate)
    return [k for k in candidate if geometry.distance(s, e["card"], k) == d]


def spotter_target(s, n):
    candidate = spotter_targets(s, n)
    if len(candidate) > 1:
        s.setdefault("_hints", []).append(f"Spotter targets tied: {', '.join(candidate)}; choose by R# [8.10]")
    return candidate[0] if candidate else None


def fire_candidates_g(s, n):
    """G! unit without PDF: target in LOS and range (player aid: 'Also applies to a G! rated unit on a card with no PDF, but with a target in LOS')."""
    e = s["units"][n]
    return [
        k
        for k in s["cards"]
        if k != e["card"]
        and state.valid_target(s, k, e["side"])
        and geometry.in_range(s, e, k)
        and geometry.los(
            s,
            e["card"],
            k,
            ha=geometry.height_bonus(s, e),
            hb=geometry.card_height_bonus(s, k, geometry.opponent_of(e)),
        )[0]
    ]


def leader_rg_target(s, n):
    """[RULE 8.9 p.67] Leader with Rifle Grenade: 'can fire them along their card's existing PDF ... treat them as G!-rated units on the
    Enemy Activity Chart'. Returns the target card along an existing PDF of his card (rifle grenade range), else None."""
    e = s["units"][n]
    if not e.get("leader") or e.get("rifle_grenades", 0) <= 0 or not state.good_order(e) or state.fire_team_side(e):
        return None
    card_id = e["card"]
    rw = s.get("rifle_grenade_range", "C")
    for m, x in s["units"].items():
        if (
            m == n
            or x.get("side") != e["side"]
            or x.get("card") != card_id
            or not fire.is_firing(x)
            or x.get("target") in (None, card_id)
        ):
            continue
        target_card = x["target"]
        if state.valid_target(s, target_card, e["side"]) and geometry.in_range(s, dict(e, range=rw), target_card):
            return target_card
    return None


def asset_weapon_target(s, n):
    """An enemy unit with shots left for its asset weapon (B40/RPG) that draws a Grenade Attack fires it along its
    own PDF at Close Range [RULE 8.4.3 p.64: such units open fire with their Basic VOF; rules forum: the asset is
    used on a 'Grenade Attack' result]. Returns the target card, else None."""
    e = s["units"][n]
    w = e.get("asset_weapon") or {}
    if w.get("shots", 0) <= 0 or state.fire_team_side(e) or not fire.is_firing(e):
        return None
    target_card = fire.effective_fire_target(s, n)
    if target_card in (None, e["card"]) or geometry.distance(s, e["card"], target_card) > 1:
        return None
    return target_card if state.valid_target(s, target_card, e["side"]) else None


def leader_cards(s, e):
    """[RULE 8.9 p.67] 'All enemy units in Visual-Verbal communication with a Good Order enemy leader draw one additional card
    for any action attempts made.'"""
    return 1 if e.get("side") == "Enemy" and leader_present(s, e) else 0


def enemy_attempt_cards(s, e, concentrate=False):
    """Cards for an enemy attempt: base 2, experience, Leader +1 (8.9), tripod +1 for Concentrate Fire (7.11.2)."""
    n = 2 + {"Green": -1, "Veteran": 1}.get(comms.experience(e), 0) + leader_cards(s, e)
    if concentrate and state.tripod_mounted(e):
        n += 1
    return max(1, n)


def largest_targets(s, card_id):
    """[RULE 8.6.1B p.66] targets on the enemy's own card: 'the largest target (highest number of steps) first, then randomly
    among equal sized targets'. Returns the names of the largest target(s): a stack under a cover marker counts as one target."""
    us = [m for m in state.units_on(s, card_id, "US") if s["units"][m]["type"] != "Casualty"]
    if not us:
        return []
    size = {}
    for m in us:
        b = s["units"][m].get("area", "open")
        key = m if b == "open" else f"stack {b}"
        size[key] = size.get(key, 0) + state.steps(s["units"][m])
    top = max(size.values())
    best = []
    for m in us:
        b = s["units"][m].get("area", "open")
        key = m if b == "open" else f"stack {b}"
        if size[key] == top:
            best.append(m)
    return best


def largest_target_note(s, e):
    best = largest_targets(s, e["card"]) if state.valid_target(s, e["card"], "Enemy") else []
    return f"; on the own card the largest target first: {', '.join(best)}" if best else ""


def restricted_mover(e):
    """[RULE 4.2.5 p.26] Pinned units and Paralyzed/Litter Teams move to an adjacent card only without VOF there (E90)."""
    return state.pinned(e) or e.get("type") in ("Paralyzed Team", "Litter Team")


def fall_back_candidates(s, e, positions=None):
    """[RULE 8.6.3 p.66] Fall Back towards the own side (one row towards the enemy edge, straight or diagonal, cards that exist):
    2. cards out of LOS of every US unit; 3. highest cover value (terrain C&C plus the best free cover marker). Returns the
    best set (several = random choice by R#); empty if no card exists. L783: with positions (mission without an enemy
    side, fall_back_sides) those take the place of the row towards the enemy edge."""
    c = state.card(s, e["card"])
    cands = []
    if positions is not None:
        cands = [k for k in (_map_card_at(s, r, col) for r, col in positions) if k]
    else:
        for column in (c["column"] - 1, c["column"], c["column"] + 1):
            k = geometry.card_at(s, c["row"] + 1, column)
            if k and not state.card(s, k).get("staging"):
                cands.append(k)

    cands = [k for k in cands if _diagonal_free(s, e, k)]  # [RULE 5.1.2 p.32]: no diagonal across a PDF
    cands = [k for k in cands if geometry.step_ok(s, e["card"], k)]  # L702 [Heartbreak Ridge CSR 3]
    if restricted_mover(e):
        # E90/ [RULE 4.2.5 p.26, 8.6.1C p.66] reading B: Pinned units, Paralyzed and Litter Teams need no
        # friendly-occupied card (8.6.1C), but 'with no VOF on it' still applies
        cands = [k for k in cands if fire.vof_against(s, k, e["side"]) is None]
    if not cands:
        return []
    us_cards = {x["card"] for x in s["units"].values() if x["side"] == "US" and x.get("card") in s["cards"]}

    def seen(k):  # with the US height bonus like every other LOS pair
        return any(
            geometry.los(
                s, uk, k, ha=geometry.card_height_bonus(s, uk, "US"), hb=geometry.card_height_bonus(s, k, "Enemy")
            )[0]
            for uk in us_cards
        )

    hidden = [k for k in cands if not seen(k)]
    pool = hidden or cands

    def cover_value(k):
        ck = state.card(s, k)
        free = [cv["value"] for cv in state.free_cover(s, k, side="Enemy", steps=state.steps(e))]
        return (ck.get("cc") or 0) + (max(free) if free else 0)

    top = max(cover_value(k) for k in pool)
    return [k for k in pool if cover_value(k) == top]


def leader_present(s, e):
    """[RULE 8.9 p.67] Good Order leader in Visual-Verbal (same card, same area)."""
    return any(
        x.get("leader")
        and x["side"] == e["side"]
        and x["card"] == e["card"]
        and x.get("area", "open") == e.get("area", "open")
        and state.good_order(x)
        and x is not e
        for x in s["units"].values()
    )
