# Fields of Fire Deluxe: AI rules referee kit

A command-line "shadow board" plus a working method that lets an AI assistant referee a solo game of
**Fields of Fire Deluxe** (GMT Games, Series Rules 3rd Edition) while you play on the real table.
You announce your moves in chat, the AI checks them with the tool and tells you what is legal,
which rule applies and which markers to place.

**Fields of Fire Deluxe and all original game content are copyright and TM GMT Games, LLC. This is an unofficial,
fan-made project and not an official GMT Games release.** Not affiliated with or endorsed by GMT Games. No rule text,
card data or mission data is included; you need your own copy of the game and its PDFs.

**Video:** [How to play with an AI rules referee](https://youtu.be/kG2culMlsQA) (7 minutes, two turns of Vietnam Mission 1).
The board in the video is an illustration, the kit itself works as text in the chat and contains no game graphics.

**New here and not a programmer?** Read [GETTING_STARTED.md](GETTING_STARTED.md): download, give the AI the folder,
paste the first prompt.

## What is in the kit
| path | content |
|---|---|
| `GETTING_STARTED.md` | step-by-step for players without programming background, with the first prompt to paste |
| `AI_BRIEFING.md` | the working contract for the AI (roles, "tool first", answer format, shorthand). Give it to the AI first. |
| `tool/fof.py` | command-line entry point; `fof.py help` lists the commands, `fof.py help <command>` shows one |
| `tool/fof/` | the engine as a package: `rules` (tables), `state`, `keys` (register of the state keys), `geometry` (LOS), `fire` (VOF/PDF/Crossfire), `comms`, `commands` (orders), `fire_support`, `grenades`, `pickup`, `pyro`, `enemy`, `contact` (PC/packages), `combat` (NCM/hits), `vehicles`, `setup`, `events`, `campaign`, `phase`, `briefing`, `messages`, `cli` |
| `tests/` | unit tests on a synthetic board (`python3 -m pytest tests`), no game data needed |
| `tool/step.py` | one call per game step: probe in a scratch copy, book only if every command is legal, then git commit |
| `tool/build_rules_index.py` | builds the rule text index from your own rulebook PDF, used by `fof.py rule <no>` |
| `templates/mission_template.json` | skeleton of a mission setup (fill it from your Mission Book) |
| `templates/action_cards_template.json` | skeleton of an action card archive (optional, for ":NN" card lookups) |
| `GLOSSARY.md` | the keys of the game state and the setup file |
| `ARCHITECTURE.md` | how the engine is built: module map, game state, the way of a command, phase machine, conventions (for developers) |

## How it works
1. **The AI runs the tool.** The AI needs a shell (for example Claude with a code/terminal environment, or any
   agent that can run `python3`). The tool keeps the full board in `<game>/game_state.json`.
2. **You describe, the tool decides.** You say "Move 2/2 to 44" or "E" (success) or "4" (a value you read off a card).
   The AI translates that into a tool call. Illegal steps come back as `VIOLATION: ... [RULE x.y p.n]` and nothing is saved.
3. **Board instructions come back.** Every booked step prints `Board:` lines (markers to place, flip, remove) and ends
   with `CHECKSTAMP OK Turn X Phase Y Entry N`.
4. **Status on demand.** `fof.py status` prints a full board briefing and writes `<game>/BRIEFING.md`.
   That file is what the AI reads after a context reset.
5. **Probe, then book.** The AI tests each step in a scratch copy of the game folder first, then books it for real.
   `tool/step.py` does both in one call (commands on stdin) and commits the game folder if it is a git repository.

## Requirements
- Python 3.9 or newer, no extra packages (pytest only for the tests, ruff only for formatting: `ruff format`, `ruff check`).
- `pdftotext` (poppler-utils) only for building the rule index.

## Setup
```
project/
  tool/fof.py            <- entry point
  tool/fof/*.py          <- engine package
  tool/build_rules_index.py
  data/            <- rule texts built from your PDFs (not included)
  <game folders>   <- created by `fof.py new`
```
1. Rule texts (once): `python3 tool/build_rules_index.py --rules "<Series Rules PDF>" --clarifications "<Clarifications PDF>" --extra "<Mission Book PDF>"`
2. Mission setup: copy `templates/mission_template.json`, fill every `<...>` from your Mission Book
   (units with their counter values, terrain card values, packages, event tables, fire support, assets).
   The keys are explained in GLOSSARY.md.
3. `python3 tool/fof.py new my_mission.json game1` creates the game folder `game1` and makes it current.
   It refuses a folder that already holds a game; add `--force` to overwrite it.
4. Before turn 1 the tool lists what is still missing (terrain per card, objectives, setup positions, visibility ...).
   Fill those in with `terrain`, `setup`, `objective`, `visibility`, then `phase next` starts the game.

## Commands
`python3 tool/fof.py help` prints the command list, `help <command>` the usage of one command. English names
and the German names of earlier releases both work. Most used:
```
status | check | rule <no> | search <term> | options | version
phase next | event ? yes <R#> | event ? no
hq <HQ> | card ? <number> | activate <HQ> | order <HQ|GI> <unit> <action id> [--target=<card>] [--success=yes|no] [--area=C1|open] | done
gi ? <number> | gi skill <HQ> | enemycheck | enemyaction <enemy> "<result>" | pc reveal <card> <A|B|C> | pc <card> | pc options <card> | pc contact <card> <package> --direction=Front|Left|Right
ncm <unit> | ncm next | hit <unit> HIT|PIN|MISS [letters] | mine <unit> yes|no | capture <enemy> <guard> | endturn
setup <unit> <card> [--area=C1] [--platoon=<n>] [--asset=<type>] | terrain <card> <type> | extend <row> <col> <type>
objective primary|route|cop|concentration ... | visibility <light> | illum <card> <top> [<bottom>]
patrol start|next <platoon> [--with=a,b] | reattempt done | reconstitute <unit> --from=<LATs> | xp [add|spend <n> <reason>]
lateorder <hq> <unit> <action id> [...]   forgotten order of an HQ whose impulse already ended this turn
correct casualty|status|grenade|ammo|target ... --reason=..   fix a proven wrong booking (the board is the master)
radio check <HQ>                  every unit the HQ can reach right now | radio check <a> <b>   one pair
multistory <card>                 record the Multi-Story symbol (Upper Story marker, 5.3.3)
retreat <unit> [<card>]           3.5.2 retreat of a Paralyzed/Litter Team (mandatory retreats are enforced)
grenade response <unit> --success=yes|no   7.10.5 free grenade response after a Point Blank attack (no Command)
xp promote <unit> --from=Green|Line --steps=n | xp skill <HQ> <skill>   promotions and skill purchases between missions (12.3, 12.7)
campaign between | campaign rotate <unit> | campaign company [--out=<json>] [--md=<file>]   Between Mission Sequence (12.2) and the company for the next mission
heli [status] | heli load <unit> <helicopter> | heli depart|loiter|abort|land <flight> | heli result <helicopter> <result>   transport helicopters and the planned assault (11.1, 11.2)
draw <n> [--r=<column>] [--ncm=<column>] [--hit=yes]   Action cards from a virtual deck, only if you ask the AI to draw for you
sequence <a,b,c,..> [<R#> ..] [--draw]   random order from R# draws, noted in the log
undo <entry no> --reason=..       restore the state after that entry, lists the discarded entries for the board
                                  (<game>/commands.txt keeps every command that changed the game, in order)
vehicle move <v> <card> | vehicle fire <unit> <target> | vehicle cf <v> --unit= --success= | vehicle spot <v> --target= --success= | vehicle done <unit>
vehicle enemy | vehicle react <unit> <target> | vehicle traffic <terrain> normal|slow|no   AT Combat & Vehicle Movement Phase 3.6 (10.5)
at <AT number>|:<card no>         resolve the open AT draw (10.5.3, 10.6)
```
Action ids follow the Action Menus (4.2.2a Move, 4.2.2b Move a Platoon, 4.2.2c Infiltrate, 4.2.2e Seek Cover,
4.2.3a Rally, 4.2.4a Spot, 4.2.4c/4.2.4h Platoon Concentrate Fire/Grenade Attack (--success=<unit>:yes|no,..), 4.2.4d Grenade Attack, 4.2.4i Call for Fire, 4.2.4k Cease Fire, ...).

## Scope and limits
- Built and tested on Field Manual 1 (platoon and company courses) and the complete Normandy campaign, missions 1 to 7
  (offensive missions, night patrols, combat patrols, reattempts, counter attacks, tanks and AT guns, campaign
  experience). Several hundred turns of real play.
- Korea (Naktong River, Mission 1): face-down cards, attempt plans, Human Wave, no prisoners, heat casualties, the
  Naktong counter attack and enemy tank priorities, played at the table to the end of the mission (three attempts,
  rain and night turns, the planned counter attack with Human Waves and a T-34/85) and through the between-missions
  sequence.
- Korea (Naktong River, Missions 2 and 3): a Combat Patrols mission with all three patrols, and a night defensive
  mission against the NKPA offensive (MLR, Staging Area on the field, PC markers placed by row per the Attack Timing
  Table, Final Protective Fire and Final Protective Lines, Foxholes, pyrotechnic signals), both played at the table
  to the end.
- Korea (Naktong River, Missions 4 and 5): a daytime defensive mission with enemy tanks and trucks, and an attack over
  five rows with a tank platoon against enemy tanks, both played at the table to the end, with the Between Mission
  Sequence in the tool.
- Korea (Heartbreak Ridge, Missions 1 to 4): the steep ridge (no diagonal movement, hand grenades downhill, a map that
  only grows to the front), Grenade Preference, PC markers that return in Clean Up, Booby Traps, package tables by row,
  the events of the campaign, a FAC with an Air Strike and a tank platoon in a Tank Support Area beside the map, all
  four played at the table to the end, with the Between Mission Sequences in the tool.
- Korea (Heartbreak Ridge, Missions 5 and 6): an attack along a sharp crest and a night defense with Bunkers, Final
  Protective Lines and registered Final Protective Fire, both played at the table to the end.
- Vietnam (Mission 2): a night defense held as a perimeter of nine cards, with Claymores, Starlight Scopes, illumination,
  Strobe lights, a Fixed Wing Gunship and Attack Helicopters; played to the end once.
- Vietnam (Mission 1): a planned helicopter assault in four waves onto a Landing Zone in the middle of a map without a
  Staging Area (load plan, the boxes of the Helicopter Control Card, landing and take-off under fire, loiter and
  abort), enemy squads drawn from a cup, packages in eight directions with map extension to every side, Tunnels, an
  enemy without a fixed side of the map, squads with grenade launchers, a MEDEVAC LZ, an Air Strike through the FAC,
  and the rotation of Veteran steps between missions. Played at the table to the end, with the Between Mission
  Sequence in the tool.
- One code base: the same `fof.py` is the file used in play, so every fix found at the table lands here.
  `CHANGELOG.md` lists the changes.
- Vehicles and AT combat (chapter 10) cover the WWII rows of the Vehicle and AT Weapons chart as used in Normandy
  Missions 6 and 7, plus the Korea rows used in Naktong Mission 1 (T-34/85, SU-76M, M26, Quad .50, 57mm and 75mm RCL). Transport helicopters and the planned helicopter assault (11.1, 11.2) are covered as far as the first Vietnam mission uses them; the AT draw against a helicopter is still made by the player and booked with `heli result`. A Fixed Wing Gunship (10.8.7) and Attack Helicopters called like an Air Strike (10.8.5) are built for the second Vietnam mission. Not implemented: Reaction Fire against attack helicopters, mid-game air assaults, urban combat (13.0).
  Other campaigns need their own setup data and may need code for their special rules.
- Where the rules are unclear the tool uses a documented reading. `fof.py options` lists these, and output marks
  them as `[open Uxx]`. You can switch them in the setup's `options`.
- The engine trusts the values you enter for draws. It draws cards only on request (`draw`, from a virtual deck built
  from your own card archive).

## Tests
`python3 -m pytest tests` runs the unit tests (Python 3.9+, pytest). Tests that need mission data skip in the kit.

## License
Code and documentation: MIT, see LICENSE. Rules, charts, cards and mission texts of the game are GMT Games' property and are
not part of this repository; `.gitignore` keeps the files you build from your own PDFs out of git.
