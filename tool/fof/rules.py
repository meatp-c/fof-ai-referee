"""Rule tables: sequence of play, action menu, LAT limits, VOF values, default options (3.0, 4.2, 6.2)."""

from __future__ import annotations

from typing import Any

from . import messages

SOP_OFFENSIVE = [
    ("3.1", "Friendly Higher HQ Event Phase (from turn 2)"),
    ("3.3.1a", "Activation Segment: BN HQ Impulse"),
    ("3.3.1b", "Activation Segment: CO HQ Impulse"),
    ("3.3.1c", "Activation Segment: PLT HQ / CO Staff Impulse"),
    ("3.3.2a", "Initiative Segment: CO HQ Initiative Impulse"),
    ("3.3.2b", "Initiative Segment: PLT HQ Initiative Impulse"),
    ("3.3.2c", "Initiative Segment: CO Staff Initiative Impulse"),
    ("3.3.2d", "Initiative Segment: General Initiative Impulse"),
    ("3.4.1", "Enemy Higher HQ Event Segment (from turn 2)"),
    ("3.4.2", "Enemy Activity Check Segment"),
    ("3.5.1", "Capture Segment"),
    ("3.5.2", "Retreat Segment"),
    ("3.6", "AT Combat & Vehicle Movement Phase"),
    ("3.7.1", "Fire Mission Update Segment"),
    ("3.7.2", "Potential Contact Evaluation Segment"),
    ("3.7.3", "Pinned Recovery Segment"),
    ("3.7.4", "Combat Effects Segment"),
    ("3.8", "Clean Up Phase"),
]


SOP_DEFENSIVE = (
    [
        SOP_OFFENSIVE[0],
        ("3.2.1", "Enemy Higher HQ Event Segment (from turn 2)"),
        ("3.2.2", "Enemy Activity Check Segment"),
    ]
    + SOP_OFFENSIVE[1:8]
    + SOP_OFFENSIVE[10:]
)


IMPULSES = {"3.3.1a", "3.3.1b", "3.3.1c", "3.3.2a", "3.3.2b", "3.3.2c", "3.3.2d"}


PLT_IMPULSES = {"3.3.1c", "3.3.2b"}


FROM_TURN_2 = {"3.1", "3.2.1", "3.4.1"}


# id: (name, cost, draw type, originator, rule reference)   draw type: auto | attempt | attempt_vof (Rally: auto without VOF) | cover | cff
ACTIONS = {
    "4.2.1a": ("Activate a subordinate HQ or Staff", 1, "auto", "CO_BN", "4.2.1a p.22"),
    "4.2.1b": ("Exhort", 1, "auto", "HQ", "4.2.1b p.22"),
    "4.2.1c": ("Deploy Pyrotechnic", 1, "auto", "HQ", "4.2.1c p.22"),
    "4.2.1d": ("Reconstitute a Platoon HQ", 1, "auto", "HQ", "4.2.1d p.22, 6.5.2 p.49"),
    "4.2.1e": ("Reconstitute the CO HQ", 1, "auto", "BN_STAFF", "4.2.1e p.22, 6.5.2 p.49/50"),
    "4.2.1f": ("Create a Runner", 1, "auto", "CO_ONLY", "4.2.1f p.22, 4.3.2 p.27"),
    "4.2.1g": ("Dispatch a Runner", 1, "auto", "CO_ONLY", "4.2.1g p.22, 4.3.2 p.27"),
    "4.2.1h": ("Dismiss a Runner", 1, "auto", "CO_ONLY", "4.2.1h p.22, 4.3.2 p.27"),
    "4.2.1j": ("Switch Radio/Phone to a Different Network", 1, "auto", "HQ", "4.2.1j p.22, 4.3.3 p.27"),
    "4.2.1k": ("Repair a Cut Phone Line", 1, "auto", "HQ", "4.2.1k p.22, 4.3.4 p.29"),
    "4.2.1l": ("Designate a New Tactical Control", 1, "auto", "CO", "4.2.1l p.22, 5.1.7 p.33"),
    "4.2.1i": ("Activate for AT Combat & Vehicle Movement", 1, "auto", "HQ", "4.2.1i p.22, 10.4 p.72"),
    "4.2.2a": ("Move to an Adjacent Card", 1, "auto", "HQ", "4.2.2a p.23"),
    "4.2.2b": ("Move a Platoon to an Adjacent Card", 2, "auto", "PLT", "4.2.2b p.23"),
    "4.2.2c": ("Attempt to Infiltrate an Adjacent Card", 1, "attempt", "HQ", "4.2.2c p.23"),
    "4.2.2d": ("Attempt to have a Platoon Infiltrate an Adjacent Card", 2, "attempt", "PLT", "4.2.2d p.23"),
    "4.2.2e": ("Attempt to Seek Cover", 1, "cover", "HQ", "4.2.2e p.23"),
    "4.2.2f": ("Move within a Card", 1, "auto", "HQ", "4.2.2f p.23"),
    "4.2.2g": ("Attempt to Infiltrate within a Card", 1, "attempt", "HQ", "4.2.2g p.23"),
    "4.2.2h": ("Pick up, load, unload, embark", 1, "auto", "HQ", "4.2.2h p.23"),
    "4.2.3a": ("Attempt to Remove a Pinned marker", 1, "attempt_vof", "HQ", "4.2.3a p.24"),
    "4.2.3b": ("Attempt to Convert a Paralyzed Team to a Litter Team", 1, "attempt_vof", "HQ", "4.2.3b p.24"),
    "4.2.3c": ("Attempt to Convert a Litter Team to a Fire Team", 1, "attempt_vof", "HQ", "4.2.3c p.24"),
    "4.2.3d": ("Attempt to Convert a Fire Team to an Assault Team", 1, "attempt_vof", "HQ", "4.2.3d p.24"),
    "4.2.3e": ("Convert an Assault Team to a Fire Team", 1, "auto", "HQ", "4.2.3e p.24"),
    "4.2.3f": ("Attempt to Flip a unit with a Fire Team side to Front", 1, "attempt_vof", "HQ", "4.2.3f p.24"),
    "4.2.3g": ("Detach Team", 1, "auto", "HQ", "4.2.3g p.24"),
    "4.2.3h": ("Supplement Squad", 1, "auto", "HQ", "4.2.3h p.24"),
    "4.2.3i": ("Attempt to Reconstitute Squad", 1, "attempt", "HQ", "4.2.3i p.24, 6.5.2 p.49"),
    "4.2.3j": ("Flip a unit with a Fire Team side to its Fire Team side", 1, "auto", "HQ", "4.2.3j p.24"),
    "4.2.4a": ("Attempt to Spot", 1, "attempt", "HQ", "4.2.4a p.25, 8.5 p.65"),
    "4.2.4b": ("Attempt to Concentrate Fire", 1, "attempt", "HQ", "4.2.4b p.25, 7.11 p.56"),
    "4.2.4c": ("Attempt to have a Platoon Concentrate Fire", 2, "attempt", "PLT", "4.2.4c p.25, 7.11 p.56"),
    "4.2.4d": ("Attempt to make a Grenade Attack", 1, "attempt", "HQ", "4.2.4d p.25, 7.10 p.54"),
    "4.2.4h": ("Attempt to have a Platoon make a Grenade Attack", 2, "attempt", "PLT", "4.2.4h p.25, 7.10 p.54"),
    "4.2.4i": ("Attempt to Call for Fire from an Off-Map Firing Agency", 1, "cff", "HQ", "4.2.4i p.25, 7.16 p.57"),
    "4.2.4j": ("Call for Indirect Fire from an On-Map Mortar", 1, "auto", "HQ", "4.2.4j p.25, 7.3.2 p.53"),
    "4.2.4k": ("Cease Fire", 1, "auto", "HQ", "4.2.4k p.26, 6.3.3 p.43"),
    "4.2.4m": ("Fire FPF/FPL", 1, "auto", "CO_ONLY", "4.2.4m p.26, 7.16.2D p.58, 7.2.4 p.52"),
    "4.2.4l": ("Shift Fire", 1, "auto", "HQ", "4.2.4l p.26, 6.3.3 p.43"),
}


# 4.1.1 p.19: actions that need an HQ/Staff as originator even under General Initiative (Clarification 3), Fire FPF/FPL included
HQ_REQUIRED_UNDER_GI = {"4.2.1b", "4.2.1d", "4.2.1e", "4.2.1f", "4.2.1g", "4.2.1h", "4.2.1l", "4.2.3i", "4.2.4m"}
assert HQ_REQUIRED_UNDER_GI <= set(ACTIONS), "every GI exception must be an action of the menu"

# Actions of the menu that 'order' does not carry out (no order handler): they stay in ACTIONS for cost, originator and
# the GI rules, but are given with their own command.
ORDER_NOT_IMPLEMENTED = {"4.2.1a": "activate <hq>"}  # [RULE 4.2.1a p.22] commands.cmd_activate
assert set(ORDER_NOT_IMPLEMENTED) <= set(ACTIONS), "an action given by its own command is still an action of the menu"


def order_not_implemented(action_id: str) -> Violation:
    """The Violation for an action that cmd_order cannot carry out (registry ORDER_NOT_IMPLEMENTED)."""
    if action_id in ORDER_NOT_IMPLEMENTED:
        return Violation(
            f"Action {action_id} ({ACTIONS[action_id][0]}) is not given with order; use: {ORDER_NOT_IMPLEMENTED[action_id]}",
            rule=ACTIONS[action_id][4],
        )
    return Violation(f"Action {action_id} not implemented yet")


# 4.2.5 p.26 LAT restrictions (allow lists)
LAT_ALLOWED = {
    "Assault Team": {
        "4.2.2a",
        "4.2.2c",
        "4.2.2e",
        "4.2.2f",
        "4.2.2g",
        "4.2.2h",
        "4.2.3e",
        "4.2.3h",
        "4.2.3i",
        "4.2.4a",
        "4.2.4b",
        "4.2.4d",
        "4.2.4k",
        "4.2.4l",
    },
    "Fire Team": {
        "4.2.2a",
        "4.2.2c",
        "4.2.2e",
        "4.2.2f",
        "4.2.2g",
        "4.2.2h",
        "4.2.3d",
        "4.2.3h",
        "4.2.3i",
        "4.2.4a",
        "4.2.4b",
        "4.2.4d",
        "4.2.4k",
        "4.2.4l",
    },
    "Litter Team": {"4.2.2a", "4.2.2c", "4.2.2e", "4.2.2f", "4.2.2g", "4.2.2h", "4.2.3c"},
    "Paralyzed Team": {"4.2.2a", "4.2.3b"},
}


# 4.2.5 p.26 Pinned: takes precedence over LAT; allows a (restricted), e, f, Rally a, Exhort
PINNED_ALLOWED = {"4.2.2a", "4.2.2e", "4.2.2f", "4.2.3a", "4.2.1b"}


LAT_TYPES = {"C": "Casualty", "P": "Paralyzed Team", "L": "Litter Team", "F": "Fire Team", "A": "Assault Team"}


LAT_EXPERIENCE = {"Assault Team": "Line", "Fire Team": "Green", "Litter Team": "Green", "Paralyzed Team": "Green"}


def lat_experience(type_, e=None):
    """[RULE 4.2.5 p.26] fixed LAT levels; L700 (E186): KATUSA teams stay Green ('add Green KATUSA units', Naktong M6
    p.36), also an Assault Team."""
    return "Green" if e is not None and e.get("katusa") else LAT_EXPERIENCE[type_]


SAVE_LIMIT = {"Green": (3, 2), "Line": (6, 4), "Veteran": (9, 6)}  # 4.1.3 p.20


MAX_PER_IMPULSE = {"day": 6, "limited": 4}  # 4.1.3 p.20


VOF_VALUE = {"Pinned": 2, "S": 0, "A": -1, "H": -3, "FPL": -3}  # 6.2.2 p.42 (A/S: A at Point Blank, otherwise S)


VOF_NAME = {
    "S": "Small Arms",
    "A": "Automatic Weapons",
    "H": "Heavy Weapons",
    "Pinned": "All Pinned",
    "Incoming": "Incoming!",
    "Mines": "Mines",
    "AirStrike": "Air Strike!",
    "G": "Grenade",
    "Sniper": "Sniper",
    "Pending": "Pending",
    "Indirect": "Heavy Weapons (Indirect Lay)",
    "FPL": "Heavy Weapons (FPL)",
}


CMD_VOF_MODIFIERS = {
    "S": -1,
    "A": -2,
    "H": -3,
    "Sniper": -3,
    "G": -3,
    "Incoming": -3,
    "AirStrike": -3,
    "Pinned": 0,
    "Mines": 0,
    "Indirect": -3,
}  # 4.1.2B; Indirect Lay is a Heavy Weapons VOF (7.3.2 p.53)


# [RULE 5.2.3 p.36] lower C&C value and burst for Incoming and indirect mortar fire
TERRAIN_LIKE_INCOMING = ("Incoming", "AirStrike", "Indirect")


KATUSA_REF = "Naktong M6 MSR 2 p.39"
KATUSA_MIX = (
    "KATUSA steps 'cannot be used to supplement or reconstitute regular squads. Only KATUSA teams may be used to "
    "reconstitute a KATUSA squad'"
)


FIXED_COVER = (
    "Trench",
    "Bunker",
    "Pillbox",
    "Deep Bunker",
)  # [RULE 5.1.1 p.31, 5.1.2 p.32] movement without Exposed; Deep Bunker like a Bunker
DEEP_BUNKER_REF = "CSR Deep Bunkers: Normandy CSR 5, Vietnam CSR 6, Naktong CSR 7"


STRUCTURES = ("Bunker", "Pillbox")  # [RULE 5.3.2 p.37] fire arc, no Point Blank

# [RULE 7.3.1 p.52, 7.4 p.54, 7.6 p.54, 5.2.2B p.36] high-angle and rocket weapons do not fire from these cover markers
# (Light/Strong Building are the CSR 8 names; Upper Story/Church Tower per E55)
NO_FIRE_FROM_COVER = STRUCTURES + (
    "Building",
    "Light Building",
    "Strong Building",
    "Cave",
    "Upper Story",
    "Church Tower",
)

GRENADE_VOF_DEFAULT = (
    -4
)  # [RULE 7.10 p.54, Normandy p.13] value of a successful Grenade Attack when the setup gives none

# status markers on a counter (e["status"])
PINNED, EXPOSED, ACTIVATED, MOVED_FIRED, FIRE_TEAM_SIDE = (
    "Pinned",
    "Exposed",
    "Activated",
    "Moved/Fired",
    "Fire Team side",
)


SIDE_NAME = {(1, 0): "top", (-1, 0): "bottom", (0, -1): "left", (0, 1): "right"}


# Open rules questions from cac/regeln_cac_run3.md (appendix). Default = the reading marked as more likely in the research;
# where none is marked, the reasoning is in cac/aenderungen_fof_v3.md. Effective only if the setup contains "options".
DEFAULT_OPTIONS = {
    "U1_remove_pc_no_action": (
        True,
        "Special rule 'Remove unit, place PC' = No Action also applies in Run 2/3 (reading a)",
    ),
    "U2_fo_fd_radio": (True, "FOs implicitly have their FD radio (reading a)"),
    "U3_incoming_blocks_radio": (True, "Incoming! also blocks SCR536 LOS (reading a, only smoke excepted)"),
    "U4_as_counts_as_a": (
        False,
        "A/S does not count as A in the hierarchy row 'A or H VOF unit that has opened fire' (reading a)",
    ),
    "U6_activate_in_initiative_impulse": (
        False,
        "CO HQ does not activate PLT HQs in the CO HQ Initiative Impulse (reading b)",
    ),
    "U7_lat_keeps_radio": (True, "HQ becomes Paralyzed/Litter Team: the team keeps the radio (reading a)"),
    "U9_objective_reading": (
        "a",
        "a: no enemy non-Casualty unit left on the board; b: prisoners/withdrawn units also count",
    ),
    "U9_reattempt": (False, "no Reattempt after the last turn (FM1 names none)"),
    "U10_staging_radio_over_hill": (False, "Staging Area radios only to the adjacent cards of row 1 (wording of 2.5)"),
    "U11_plt_mtr_via_hub": (
        True,
        "two SCR536 other than the CO HQ talk to each other if both have a connection to the CO HQ (reading a; example of 4.3.5 p.29, K78)",
    ),
    "U12_mortar_range": ("C-L", "Range 'C-L' = Close to Long"),
    "U12_indirect_under_gi": (False, "Indirect Lay not allowed under General Initiative (reading a)"),
    "U13_target_marker_on_short": (
        False,
        "no Target marker after Short: not a successful Call for Fire (K54, rules forum)",
    ),
    # campaign: open rules questions Normandy Mission 1 (normandy/regeln_normandy_m1.md, section U)
    "U14_phone_diagonal": (
        True,
        "Phone lines also connect diagonally adjacent cards (adjacent includes diagonals, 1.2.6; the example of 4.3.4 p.28 shows diagonal links)",
    ),
    "U15_line_automatic": (
        True,
        "A unit with lines automatically lays one when leaving a card without a line (4.3.4 'occurs automatically'); --line=no suppresses it",
    ),
    "U16_first_commands_with_saved": (
        True,
        "'first N Commands' (Situation Report, Comm Trouble) include saved Commands",
    ),
    "U17_counterattack_staging": (False, "Counterattack: no PC markers on staging cards (map area only)"),
    "U18_fall_back_edge_offmap": (
        True,
        "Enemy Event Fall Back at the top map edge: unit leaves the board (8.6.3, no map extension)",
    ),
    "U19_extend_to_range": (
        True,
        "Max LOS/Range: extend the map up to maximum range, because Hills could give visibility (wording of 8.4.5)",
    ),
    "U20_mine_on_seek_cover": (
        True,
        "successful Seek Cover on a mine card triggers a mine check (movement within the card)",
    ),
    "U21_pyro_all_units": (
        True,
        "Signal applies to all units with LOS, including higher-ranking HQs (wording of 4.4.1; K77, rules forum)",
    ),
    "U22_ammo_empty_in_clean_up": (
        True,
        "Out of Ammo consequences (flip/marker) only in Clean Up, after simultaneous combat",
    ),
    "U24_assault_in_staging": (
        True,
        "Advance Straight Ahead (Assault) from the first card row also into the Staging Area toward US units",
    ),
    "U27_mtr_sec_not_fa": (
        True,
        "Mtr Sec: C/L/P results as normal (Casualty/LAT), last remaining step becomes a 1-step Mortar Team (CSR 2)",
    ),
    "U28_counterattack_all_pc_a": (
        True,
        "during the counterattack all PC A markers use the Counter-Attack list (MSR 1 'any PC A Markers')",
    ),
    "U46_weaker_vof_marker_stays": (
        False,
        "table convention, not a rule: a weaker VOF marker stays next to the stronger one while its source fires (V49); "
        "the Point Blank markers stay beneath a whole-card VOF as well (L747)",
    ),
    "U29_one_target_marker_he_wp": (
        True,
        "HE and WP of the same firing agency (15th FA) share one Target marker (7.16.5)",
    ),
}


AMMO_CAPACITY = {"MG": 6, "MTR": 2, "RKT": 3, "RCL": 3}  # [RULE 5.1.6A p.33] per step


PYRO_AERIAL = ("RSP", "RSC", "GSP", "GSC", "Handheld Illumination")  # [RULE 4.4 p.30] Aerial: same or adjacent card


PYRO_COLOR = ("Red Smoke", "Green Smoke", "Yellow Smoke", "Purple Smoke")
# [RULE 12.7 p.82, Charts & Tables 2 Skills] Experience Point cost per skill marker
SKILL_COST = {
    "General Initiative": 2,
    "Paralyzed to Assault Team": 2,
    "Paralyzed to Fire Team": 1,
    "Spawn Team": 1,
    "Extra Draw": 1,
    "Auto Spot": 1,
    "Auto Cover": 1,
    "Auto Concentrate": 1,
    "Auto Infiltrate": 1,
    "Auto Grenade": 1,
}
# E67 (marker photos): the 12 two-sided Skill markers of the Normandy box (front / back)
SKILL_MARKERS_NORMANDY = [
    ["General Initiative", "Extra Draw"],
    ["Auto Infiltrate", "Extra Draw"],
    ["Spawn Team", "Auto Grenade"],
    ["Auto Spot", "Paralyzed to Assault Team"],
    ["Auto Infiltrate", "Auto Grenade"],
    ["Extra Draw", "General Initiative"],
    ["Extra Draw", "General Initiative"],
    ["Spawn Team", "Auto Cover"],
    ["Paralyzed to Assault Team", "Auto Spot"],
    ["Spawn Team", "Auto Cover"],
    ["Spawn Team", "Auto Concentrate"],
    ["Paralyzed to Fire Team", "Auto Concentrate"],
]
SKILLS_MAX_PER_HQ = 3  # [RULE 12.7 p.82] "No one HQ or Staff may have more than three Skill markers"
PROMOTION_COST = {"Green": 1, "Line": 3}  # [RULE 12.3 p.81] Green to Line 1, Line to Veteran 3


PYRO_CODES_OFF = ("CF", "M2PO", "InfAP2PO", "M2SO", "InfAP2SO", "M2S")  # [RULE 4.4.1 p.30] plus XPL#


PYRO_CODES_PAT = ("CF", "M2PO", "M2S")  # [RULE 4.4.1 p.30] Patrol Mission, plus M2RP#
PYRO_CODES_DEF = ("CF", "FPF", "FPL", "M2S")  # [RULE 4.4.1 p.30] Defensive Mission


PC_DRAWS = {
    "A": {"No Contact": 0, "Contact": 7, "Engaged": 5, "Heavily Engaged": 3},
    "B": {"No Contact": 0, "Contact": 5, "Engaged": 3, "Heavily Engaged": 2},
    "C": {"No Contact": 4, "Contact": 3, "Engaged": 2, "Heavily Engaged": 1},
}  # 8.2.4 Chart


RANGE_CARDS = {"P": 0, "C": 1, "L": 2, "V": 3}  # 1.2.6 Range


class Violation(Exception):
    """A step the rules do not allow; nothing is saved when it is raised. Optional citation: Violation(msg, rule="6.1.2 p.44")."""

    def __init__(self, message, rule=None):
        super().__init__(message + (" " + messages.rule(rule) if rule else ""))


class Pending(Violation):
    """the step saved a partial result (an open draw) and stops there; printed as OPEN, exit code 0, so a batch
    can resolve the draw next. Callers that catch Violation still stop on it."""


def need(args: list[str], n: int, usage: str) -> None:
    """Positional arguments: a Violation with the usage line instead of an IndexError."""
    if len(args) < n:
        raise Violation(f"Usage: {usage}")


def int_value(text: Any, what: str) -> int:
    """int() for user input: a Violation instead of a ValueError/TypeError."""
    try:
        return int(text)
    except (TypeError, ValueError):
        raise Violation(f"{what}: a whole number is expected, got '{text}'") from None


EXPERIENCE_LEVELS = ("Green", "Line", "Veteran")


def experience_value(text: Any, what: str) -> str:
    """an experience level given on the command line, any case; a Violation instead of storing a
    value that card counts and save limits silently treat as Line."""
    for level in EXPERIENCE_LEVELS:
        if isinstance(text, str) and text.strip().lower() == level.lower():
            return level
    raise Violation(f"{what}: one of {', '.join(EXPERIENCE_LEVELS)} expected, got '{text}'")
