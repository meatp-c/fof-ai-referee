# Changelog

Version numbers: the first number counts the campaigns the engine was played with at the table (1 Normandy, 2 Korea
Naktong River, 3 Korea Heartbreak Ridge, 4 Vietnam), the second new missions or rule blocks, the third releases with
fixes only. `python3 tool/fof.py version` prints the version of your copy. Up to 3.2.0 the releases were counted (first
to sixteenth release); their version numbers were assigned afterwards.

## 4.1.0 (2026-12-30)
The second Vietnam mission, a night defense held as a box of cards, played at the table once to the end, and a review of
the whole engine that corrects several rules used in every campaign. If you update in the middle of a mission, read the
list of the third review first: units now go on firing until ordered to stop, and Crossfire counts the PDFs of both sides.

The building blocks of the mission:
- L803: a defensive position as a perimeter (setup key `perimeter`: centre card and the cards around it): PC markers by turn for the centre and the perimeter cards, a placement table per triggering card, no unit leaves the position, Advance Straight Ahead heads for the perimeter and then for the centre, objective and Experience per Secured perimeter card. Setup rules may name cards instead of rows; a card for units the mission sets aside. Claymores (7.9.2): `objective claymore <card>`, `claymore <card> <unit>`. Passive IR (9.3.1): the asset Starlight Scope lets a squad fire and Spot to full range without the Light Level modifier. Strobe lights mark for an Air Strike at night (`--asset=Strobe`). Fixed Wing Gunship (10.8.7): `gunship <card> [--vof=..] [--illum=..]`. Attack Helicopters (10.8.5) by event, called like an Air Strike, with an optional adjacent card; Reaction Fire against them stays with the player.

Found in a third review of the whole engine (L840 to L890): four independent readings, every serious finding backed by a script, then random games with random orders over all missions and 16 more tests built on worked examples of the rulebook. What changes at the table:
- Your units never cease fire by themselves (6.1.1, L889). After a capture, when the last Point Blank target has gone where the fire cannot follow, and when Smoke or Incoming on their own card lifts, they go on firing at that card and use ammunition until a Cease Fire or Shift Fire order or a move. When the light goes, the PDF stays and the VOF moves back to the closest occupied card in sight, your own units included. The start of the Command Phase lists units that still fire without a target. The enemy ceases fire at the times of 8.6.4 as before.
- Crossfire counts the PDFs of both sides (6.2.4, example of 6.3.5): own fire from one direction and enemy fire from another give the marker, and it affects every unit on the card (L852).
- An enemy that opens fire across a PC marker at its own elevation removes it every time, not only when its package is placed; mortars fire over it (8.4.4, L853).
- Passengers share the fate of their vehicle (10.7): Casualties when it brews up, one Fire Team with a HIT per step when it is knocked out, off the map on a Retreat (L856). A transport helicopter in direct support unloads and takes off only after the fire on it is booked (11.1.5, L884).
- A Grenade VOF marker counts as a VOF marker for the Command draw of an HQ on it (-3), for infiltration, Rally and the Activity level (L844, L850, L863); a ranged Grenade Attack across a dark edge uses the higher Cover & Concealment (5.2.3, L854); a unit on its Fire Team side answers only a successful one (7.10.5, L855).
- Platoon Concentrate Fire and Platoon Grenade Attack take only Good Order units of that platoon (L845). Platoon Infiltrate leaves mortars behind instead of failing (L846), and one member that may not move no longer holds up the platoon (L885). Supplement Squad does not go above the strength of the counter (L847).
- One impulse at a time: another HQ only after `done`, General Initiative once per turn (L873). Exhort only in the impulse of the failed attempt; after a failed infiltration it takes the Exposed marker off (L876). No Skills for Limited Action Teams (L875).
- Movement signals do not move vehicles and respect the stacking limit (L861).
- Enemy: spotters prefer a card with a vehicle (8.10, L857), leaders without a printed VOF make no Grenade Attack (L858), a leader adds a card to a Call for Fire and to a reconstitution (8.9, L888), Rally and Fall Back events cost the Activity Check only for units that act (L859), a unit checks once per turn (L866), snipers rank the VOF that is really projected (L864), the enemy Target marker stays when an event removes the spotters (L868), no G! package against a lone vehicle (L865).
- The Burst value does not apply to an Air Strike (L849). Concentrate Fire of a vehicle costs ammunition (L871).
- In defensive missions enemy Casualties and bunkers not captured score at the end too (L843). An event that displaces machine guns works in Vietnam (L851).
- Light, illumination and revealed cards adjust the fire at once, with every marker line (L881). Fewer refused bookings: the Activity level follows the board at every save (L841).
- Smaller fixes: L840, L842, L848, L860, L862, L867, L869, L870, L872, L874, L877 to L880, L882, L883, L886, L887, L890.

Found by reading the rules sentence by sentence against the code (night and illumination, Claymores, retreat, fire targets, Fixed Wing Gunship, Attack Helicopters; L836 to L839):
- L839: an aircraft of the player occupies its card: a Cleared card with only the Fixed Wing Gunship on it counts as Secured, and a PC marker there is resolved (packages that open fire have no effect on it; a letter with only such packages is No Contact without a draw).
- L838: Attack Helicopters in their second turn can be sent to a new target by a new call with a mark, without a new mission (10.8.5); only one flight can be in play at once.
- L837: a Short on an Air Strike uses the mark of the calling observer when several marks lie on the map.
- L836: an event table without a column for the current turn gives no event and asks for no draw (a mission may print its enemy events for fewer turns than it lasts).

Found in a dry run before the second try (L825 to L835): the mission tables read against the book, every package placed from every card of the position, and 34 random games over the whole sequence of play.
- L835: text only (a resupply helicopter on a mission without coloured smoke).
- L834: an enemy Call for Fire is booked only on the card the priorities of 8.10 name.
- L833: a Fall Back event that leads away from the closest unit of the player towards the best terrain (setup key `away`), for missions without an enemy side.
- L832: an enemy team that cannot fall back anywhere is told to redraw at once.
- L831: when a PDF bars the diagonal step of an Advance Straight Ahead towards a perimeter, the unit takes the next best card (5.1.2).
- L830: when a lone mortar opens fire by 8.6.5, the Activity level follows in the same step; the booking was refused before.
- L829: an enemy Infiltrate that is not possible (no VOF marker on either card, tripod or H VOF, mortar, Exposed) is played as Advance Straight Ahead, as the key of the Enemy Activity chart says. Until now the unit made a plain move towards the closest opposing unit.
- L828: Enemy Activity chart, offensive row for A, G! and H units with a target along their PDF: the Assault and Overrun columns were swapped (since October 2026). If you played Overrun or Assault missions with the tool, these units acted on the wrong column.
- L827: at Limited Visibility a package can ask for a map extension beyond one card when illumination gives the LOS (9.2.1).
- L826: a mortar unit of a package that opens fire is not placed on a card mortars may not fire from; the direction is redrawn.
- L825: a recoilless rifle team keeps the cover of its package instead of a building it may not fire from (7.4).

Found in play of that mission (L806 to L824), a night defense lost by one card at the first try:
- L824: the flip text of a Pending marker of Attack Helicopters no longer claims a loss of LOS; their VOF blocks none and stays for the second attack.
- L823: with a MEDEVAC LZ the marker is named so, and it needs a card with a helicopter icon.
- L822: on a perimeter map the Fixed Wing Gunship stays on the cards of the position; its markers reach the adjacent cards.
- L821: mission data only (a Human Wave package placed on one card).
- L820: a unit whose last step becomes a team hands its Assets to the team, not only the radio (5.1.6E); a Paralyzed Team forced to retreat leaves Assets and radio on its card.
- L819: the card of an automatic retreat (3.5.2) is chosen by the printed Cover & Concealment alone; under which free Cover marker a team of the player ends is the player's choice (`--area`).
- L818: with the option that keeps weaker VOF markers, an All Pinned marker is announced beside another marker only when every unit firing at the card from outside is Pinned (6.2.2); Point Blank markers are unchanged.
- L817, L815: a unit of the player between equally close target cards takes the one projecting the strongest VOF wherever that VOF lands (6.1.1), the -3 of a Sniper and the active Fire Mission of a spotter included; a random draw only on a real tie.
- L816: an automatic retreat may lead to a card the opponent holds when no other card is left (3.5.2).
- L814: an enemy unit on its Fire Team side rallies as Green.
- L813: in a mission without an enemy side, enemy Paralyzed and Litter Teams retreat away from the closest units of the player and off the map at any edge in that direction.
- L812: a Ranged Grenade Attack is refused only when an enemy on the own card is Spotted or fires at it (7.10.1), not for an Unspotted spotter there.
- L811: a lone Grenade Miss marker allows no Infiltration (5.1.4); it counts as a VOF only in the Combat Effects Segment.
- L810: an enemy weapons team that flips to its Fire Team side with its last shot opens fire at once.
- L809: a lone Grenade Miss counts like Automatic Weapons -1 in the NCM: visibility modifiers apply, no stacking penalty (7.10.4).
- L807: when smoke or Incoming on a unit's own card ends, its old PDF is not remembered (what the unit does then: replaced by L889).
- L806: the last step of a mortar section takes the lowest free team counter.
- L805, L804, L808: mission data only.

## 4.0.0 (2026-12-26)
A third campaign: the first Vietnam mission, a helicopter assault in four waves onto a Landing Zone in the middle of a
map without a Staging Area, played at the table to the end (ten turns, after one restart), with the Between Mission
Sequence after it. The building blocks (L763 to L775) were built beside the running Korea game and merged before the
mission; L777 to L801 are what play at the table found. The mission data stay local as before; the blocks are switched
on by setup keys. Also in this version: the fifth and sixth mission of Heartbreak Ridge (Attack on Hill 1024, Defense
of Hill 1024), both played at the table to the end, and the between mission sequences after them (L746 to L762).
- L802: version numbers instead of counted releases; new command `version`.
- L801: on a map without a Staging Area a Paralyzed or Litter Team of the player retreats towards the Landing Zone (3.5.2 with 11.1.3): only adjacent cards closer to it count, then no VOF before the best cover as before. A team on the Landing Zone itself and the enemy keep any adjacent card without the opponent.
- L800: wording found in play. With the option that keeps a weaker VOF marker beside a stronger one, a weaker VOF that ends or begins is announced as a marker to remove or to add; a Critical Hit of a Grenade Attack names the CRITICAL HIT! marker (with one Grenade! marker on a target out of cover, 7.10.3); the line for a squad's last step names its rating; `status` shows `+Crossfire` on an empty card under two PDFs (6.2.4).
- L799: `reconstitute` of a unit built from Replacement steps alone puts it on the Staging Area card, or on the card of the CO HQ where the map has none.
- L798: new `campaign rotate <unit> [--replacement=1]` for a campaign that sends Veteran steps home before reconstitution (campaign key `veteran_steps_removed`): without the option a Veteran unit loses a step or leaves the roster; with it a Green Replacement takes over a Line or Veteran PLT HQ after the promotions, once per sequence.
- L797: `campaign between` drops the step mix a unit got from the experience pool of the setup: after the mission every step has the level of its unit (12.4), so promotion costs and Veteran steps are counted from the unit level.
- L796: `extend` takes rows down to -3 on a map without a Staging Area, so a chain of new cards to maximum range (8.4.5) can also run below the map; card ids of negative rows start with `m` like those of negative columns.
- L795: `set <unit> lat_vof=<rating>` records the rating of the generic Fire Team of the campaign for a unit that has no squad breakdown (weapons teams, HQs, Staff, FOs), so a team rallied from them gets the counter of its era (6.5.2).
- L794: a team that a Rally order turns into a Fire or Assault Team is the generic team of the era; the grenade launcher of a squad's last steps does not come back with it (6.5).
- L793: the Capture Segment first handles every Paralyzed and Litter Team and then the Casualties, so steps that captors turn into Casualties (missions without prisoners, 8.15) leave the board and score in the same segment (3.5.1).
- L789: `heli result ... --shooter=<enemy>[,..]`: the unit that fired at the helicopter uses up its shot, also after a failed attempt (10.6.2), and is marked Moved/Fired (10.5.4).
- L788: an enemy squad with grenade launchers (7.7) that draws a Grenade Attack fires along its PDF at a target at Close range, without ammunition and without Jam; two cards away it takes the alternative of the table.
- L787: `extend` takes columns down to -3 (a second and third ring to the left).
- L786: Fall Back without an enemy side: several US-occupied cards at the same distance give one direction (their sum, rounded to the nearest of the eight directions); R# decides only when they cancel each other.
- L785: a new Litter or Paralyzed Team keeps the LAT table of its squad, so a later Rally gives the Fire Team rating of the campaign.
- L783: new setup key `no_enemy_side` for missions where contact comes from every side (8.6.3 note): Fall Back leads away from the closest US-occupied card, the three places on the far side are the candidates, and a place without a card is off-map; `--away=<card>` after an R# draw where the direction is open. Missions with a clear enemy side are unchanged.
- L782: squads with grenade launchers are AT-capable at Point Blank and Close range (chart row 40mm Grenade Launcher) and count for Reaction Fire on landing helicopters; a helicopter is under fire only from a weapon with a gunnery value at that range. The WATCH line names weapon and value per firer.
- L779: a squad with grenade launchers that is placed with a PDF at Close range opens fire with its basic VOF and also attempts a Grenade Attack (8.4.3); `pc contact ... --grenade=yes|no`.
- L777: `heli detach` gives the detached team the fixed level of its type (Assault Team Line, Fire Team Green) and leaves the squad's level alone (4.2.5, 12.4).
- Tests that read mission setup files skip where the files are missing, as in this kit.
- L775: the briefing and `status` name the objective `clear_min` with its count of Cleared cards instead of the line of the training games.
- L774: the test of L762 no longer depends on where the reshuffle card lies in the shuffled deck.
- L773: merge of L763 to L772 onto L762; rule quotations in the new comments replaced by paraphrases with the rule number.
- L772: campaign key `veteran_steps_removed`: the mission end text names the Veteran steps that leave before reconstitution and promotion.
- L771: smaller rules. Building cover from the setup's `building_table` names its own source in the messages; setup key `no_mortar_fire_from` (terrain types a mortar may not fire from); on a map without a Staging Area (`no_staging`) a Paralyzed or Litter Team retreats to any adjacent card without the opponent, first without VOF, then by the best cover (3.5.2, own reading); the direction prompt lists the names of an 8-direction table.
- L770: setup key `medevac`: Designate New Tactical Control (4.2.1l) puts the MEDEVAC LZ only on a card with the helicopter symbol, and casualties leave from it in the Clean Up only with an HQ or Staff unit on the card (5.1.7).
- L769: helicopters under fire (11.1.5, 10.7) as a guided step. With VOF on a Landing Zone the helicopters taking off stay until their result is booked, and the others wait; a helicopter that lands under fire keeps its troops on board. The player draws the AT card; `heli result <helicopter> ok|undamaged|damaged|autorotate|crashed` books the result with its consequences (Loiter, Outbound and grounded in the Pick-Up Zone, Wreck marker with one Fire Team per step that owes a HIT, Burning Wreck with casualties). The phase cannot be left before that. Wrecks count against the vehicle limit of a Landing Zone. A flight can be sent to a Secondary LZ: `heli land <flight> --lz=<card>` (helicopter symbol and coloured smoke, 11.1.3).
- L768: helicopter assault (11.1, 11.2): new module `helicopter.py`, command `heli` (status, `load`, `unload`, `leave`, `detach`, `depart`, `loiter`, `abort`, `land`, `activate`, `result`). The Helicopter Control Card boxes are cards outside the grid (`heli_area`); the load plan is made before turn 1 (every unit on board or left behind, capacity per helicopter, `heli detach` splits one step off a squad); on entering phase 3.6 the helicopters move by themselves; troops disembark Exposed (10.2.2), at most 16 steps on the card and four vehicles on a Landing Zone; passengers are out of communication (11.1.4). New options `--cup`, `--levels`, `--lz`, `--ammo`.
- L767: Higher HQ events of the mission type: two events that demand newly cleared cards in the same turn (checked in the Clean Up), an ammunition resupply helicopter in direct support (`event ... --ammo=<type>`, then `heli activate <helicopter> [--lz=<card>]` in the impulse of the CO HQ, 11.1.1), tank support with its own chart row, the staff counter names of Checking Up from the event entry (`staff`), and a Fall Back towards the nearest map edge away from the player's units (`edge`; ties by R# and `--to="<unit>:<card>"`).
- L766: setup key `tunnels`: at placement the player's units on the candidate cards do not count; a unit placed among them fires there at Point Blank, units in a Bunker and mortars keep the triggering card. The Tunnels event puts new unknown PC markers on the cleared cards.
- L765: enemy of the mission type: packages over several cards (`with_previous`), a direction table with eight directions (side and rear), squads drawn from a cup of differing counters (`pc contact ... --cup=<no>[,<no>]`, setup key `squad_cup`), map extension in every direction on a map without a Staging Area (one ring, 8.4.5), a one-shot AT asset (`asset_weapon`) used in the Grenade Attack of the Activity Check and as AT fire, a hint at the replacement package (`fallback_package`), and Advance towards the Landing Zone where there is no Staging Area.
- L764: units of the mission type: man pack radios reach every card (4.3.5B) and any device of the net serves the battalion net; the choice between two mortar organisations before turn 1 (`setup "CO HQ" --mortar=section|platoon`, setup key `mortar_options`); squads with grenade launchers (7.7: Close Range, no ammunition, no Jam); breakdown values per unit (`lat_vof`, `last_two_values`); experience per step from a campaign pool (`setup <unit> --levels=V,L,G`, unit level by 12.6; the pool has to be used up before turn 1).
- L763: setup keys for a mission without a Staging Area that starts by helicopter (`no_staging`, `air_assault`, `helicopters`, `heli_depart`), the objective `clear_min` (a number of Cleared cards), Experience per Cleared card with a higher value above a threshold, and separate values for captured and uncaptured enemy casualty steps. Face-down cards need no terrain before turn 1.
- L762: `sequence --draw` takes its cards from the virtual deck of L757, so they are used up like every other draw.
- L761: a Rally Action under General Initiative is the unit's own attempt, drawn with its own experience; `--originator=<HQ>` is refused for it (6.5.1, rules forum). The actions that always need an HQ (4.1.3) keep the option.
- L760: an Attempt to Reconstitute Squad is the action of this impulse for every team named, so a second attempt with the same teams and another recipient is refused (4.2).
- L759: a Grenade Attack given with `--unit=<enemy on another card>` and no `--target` is checked for that card before the draw prompt (7.10.1).
- L758: no Infiltrate offer to a Fire Team or a Litter Team unless the destination is friendly-occupied and without VOF (4.2.5).
- L757: new command `draw <n> [--r=<column>] [--ncm=<column>] [--hit=yes] [--for=<text>]`: Action cards from a virtual deck with draw pile, discard pile and reshuffle card (2.2.3). The reshuffle card does not count as a drawn card; the draw is finished, then the whole deck is shuffled again. The deck lies in `<game>/deck.json` outside the game state (an undo does not put cards back) and needs the player's own card data (`data/action_cards.json`, the reshuffle card as an entry without card fields). Every draw is noted in the log.
- L756: a Rally Action (4.2.3a to f) and an Infiltrate within a Card are automatic only without any VOF marker on the card; the player's own Point Blank VOF marker counts (Action Menu 4.2.3, rules forum).
- L755: `step.py --probe` takes the snapshot of the start of the Combat Effects Segment into its copy, so the marker table on leaving the segment is complete in the probe too (the booking always printed it).
- L754: `hit <unit> HIT P L` reads letters given as separate words like `PL`; more than two letters are refused (6.4.3). A second word was dropped without a message.
- L753: the hints that offer an Infiltration name the number of cards for the experience of the unit (5.1.4), not always 2.
- L752: a gun in a Bunker or Pillbox takes a Final Protective Line only when the arrow of the marker points along the same diagonal (5.3.2, 7.2.4); an FPL along a diagonal without a map card gets a `WATCH` line.
- L750: Grenade Preference (both sides on one card) only for units with a printed VOF rating (7.10.1); a Spotter on a card with player units keeps its Spotter row.
- L751: no free response throw (7.10.5) for a unit without a printed VOF rating (an HQ, Staff or FO), since only such units can attempt a Grenade Attack (7.10.1).
- L749: setup of a defensive mission with its own instructions: `foxhole_setup` with `"occupied": true` puts Foxholes only on US-occupied cards; `objective bunker <card> <card it faces>` (setup key `bunker_setup`) places a Bunker with its step limit and fire direction (5.3.2); `fpf_groups` gives one FPF marker per kind and lets the player name its firing agency (7.16.2D); an enemy heavy fire event with `"random_card": true` puts a single Pending Fire Mission on a random US-occupied card (`--card=`), without Spotter and Target marker.
- L748: Max LOS/Range of package units placed together on one card follows the longest weapon range of the group; a unit whose own range does not reach the trigger card waits and opens fire once a target is in its range (rules forum).
- L747: notes collected in play. With the table convention `U46_weaker_vof_marker_stays` the Point Blank VOF markers (upper right, lower left) stay beneath a whole-card VOF that is at least as good; their changes are reported with `lies beneath ...` and get a row in the marker table (`(beneath)` in the `lies:` list). A unit that enters a card under a Pending Fire Mission gets a `WATCH` line (the mission turns active in 3.7.1 of the same turn). An enemy Concentrate Fire result without the ammo for the turn (7.18.4) is refused with the request to draw the activity R# again (8.6.2); only a row without another result ends in no action. `reconstitute --veteran=<n>` adds Veteran Replacement steps (12.4), limited to one per `veteran_per_casualties` casualty steps of the mission.
- L746: a sharp crest between two columns (setup key `crest`, `{"after_column": n, "ncm": 1}`): no LOS runs diagonally across it, and direct fire, a Sniper and Grenade markers that come across it get the modifier as a fire effect of their own (6.4). The event Keep Pushing can put its Secondary Objective into a random column (`"secondary_column": "random"`, `--column=` after an R# draw).

## 3.2.0 (2026-12-18)
Updates from the third and fourth mission of Heartbreak Ridge (Attack on Hill 983-940 and Attack on Hill 894), both
played at the table to the end, and from the between mission sequences after them.
- L744: Staging and Tank Support Area cards are no mission rows or columns: the top row and the off-map Fall Back at the enemy edge ignore them (8.6.3).
- L743: fixes found in play: no Infiltrate-within-a-Card offer to a unit marked Exposed (5.1.4); one fire-target draw per card in the Clean Up, the other pending units join the PDF it gives, and `fire` refuses an extra PDF for a unit that can fire along the card's PDF (6.3.5); `pc <card>` names the R# column that keeps the proportions of the placeable packages, or the single placeable package; setup text for a Tank Support Area card.
- L742: an enemy unit that leaves its Bunker or Pillbox for a Point Blank Grenade Attack (5.3) loses a Grenade marker on it, which becomes a Grenade Miss (7.10.4), and fires on its own card from then on; `correct grenade` in the Combat Effects Segment records the unit's NCM rows again.
- L741: `endturn` names the Turn marker move.
- L740: every save with PDF or VOF marker changes also prints them as one table (`Marker table, card | change`), sorted by origin card, beneath each PDF row the target card with its VOF change and the markers that lie there afterwards.
- L739: a Limited Action Team cannot use an Auto skill held by a PLT HQ (12.7).
- L738: no map extension is asked for when the mission map fixes the level of the missing card and that level blocks the LOS anyway (rising ridge line, 5.2.2).
- L737: a Tank Support Area beside the map (setup key `tank_support`, cards with `support`): its tanks fire only when Activated and called by an unassigned colored smoke (`4.2.1c --tank-target=<card>`), along their own row into one map column, and cease fire in Clean Up. An event can block several firing units at once (`groups`) or the tank support for a turn (`no_tank_support`); a Fall Back event with `near_us` moves only the enemy units on or adjacent to a US-occupied card.
- L736: a campaign whose mission instructions replenish the whole TO&E sets `"replacement_green": "full"`; the unit key `toe_steps` gives the full size of a unit that started the mission below strength, so `reconstitute` can fill it up.
- L735: no map extension is asked for behind a card with Smoke or Incoming! on the line of a package: such a card blocks the LOS beyond it at every elevation (5.2.2, 5.4).
- L734: "Infiltrate towards the closest opposing unit" no longer offers a closest card that has no legal step card (for example a diagonal neighbour in a mission without diagonal movement).
- L732: setup key `target_marker_names` (per firing unit) adds the name of the counter to every Target marker line.
- L731: `hq <name>` prints the unit table only for the CO HQ and the PLT HQs, not for Staff.
- L730: an enemy downhill hand grenade at Close Range (`grenade_downhill`) is booked as a Grenade Attack: a miss places the Grenade Miss Modifier, a hit the Grenade marker.
- L729: PDF markers follow the edge they lie on (6.3.1): two PDFs that cross the same edge in opposite directions share one double-arrow marker, facing PDFs with a card in between keep two single-arrow markers, and a ceased side is reported for removal.
- L728: setup key `fm_two_cards` for a fire mission that also hits one adjacent card chosen by the player (`--second=<card>`).

## 3.1.0 (2026-12-08)
Updates from the second mission of Heartbreak Ridge (Attack on Hill 773), played at the table to the end, and from
the between mission sequence after it.
- L727: `hq <name>` lists the units of the HQ or Staff with their Experience and ammo at the start of the impulse.
- L726: guard and prisoner records keep the name a unit had at its capture; a later unit taking over that name and being renamed no longer rewrites them.
- L725: `reconstitute <unit> --replacement=<n>` adds Green Replacement steps (12.4), also to rebuild a company unit that left play without any LAT; `xp promote` refuses to promote those steps (12.2: "These Green Replacements cannot be given promotions").
- L724: an enemy unit placed by an event on a card with Spotted enemies is Spotted at once (8.5).
- L723: `event` accepts `--card=` (Heartbreak Ridge Sniper event).
- L722: the Fire Team side of a tripod machine gun keeps the tripod arrow on most counters, so it does not fire with an Exposed marker and still draws the extra card for Concentrate Fire (7.2.1); unit key `ft_tripod: false` for a counter whose back shows no arrow.

## 3.0.0 (2026-12-05)
Updates from the first mission of the Korea campaign Heartbreak Ridge (Attack on Hill 983-940), played at the table
to the end, and from the setup of Naktong River Mission 6. Heartbreak Ridge brings a steep ridge with its own movement
and grenade rules, an enemy that prefers grenades, new events on both sides and a package table that depends on the
row. Naktong Mission 6 adds KATUSA steps and the Air Strike. All of it is driven by keys in the mission setup, so
other missions are not affected.
- L721: the event Keep Pushing can add its new row without a Secondary Objective (`"secondary_column": null` in the event, Heartbreak Ridge Mission 2).
- L720: the ammo drop events name the pick up action 4.2.2h in their text.
- L719: `pc <card>` lists the packages the way the contact places them: on an edge row Close Range units go to Point Blank and Spotters are left out, the trigger card is checked as a place, and a placement by R# that can land at Point Blank counts as placeable. Before, the list and `pc contact` could disagree on such a row.
- L718: a package unit is not placed at Point Blank on a trigger card that already holds enemy units (8.4.3: "You cannot place an enemy package on a card that already contains enemy units"); `pc contact` asks for a new placement R# or a new package. Markers of a package (Mines, Incoming) still go there.
- L717: an enemy Spotter that draws "Short" (`enemyaction <spotter> "Call for Fire" --target=<card> --short=yes`): the fire mission lands one card closer to the Spotter and is used up, the Target marker is neither placed nor moved (7.16.4).
- L716: a Booby Trap marker counts as a VOF marker for the Activity Level (8.1, 8.7.2); the level used to stay at No Contact and the next Potential Contact draw got too many cards.
- L715: setup key `card_elevation`: `terrain` and `extend` take the elevation of a card from the mission plan.
- L713: experience table keys `bunker_cleared`, `mission_success` and `lat_rallied`; setup key `evacuate_staging` (casualties on a Staging Area card are evacuated in Clean Up); objective cards without points in the table give none.
- L712: enemy events of Heartbreak Ridge: Evacuate Casualties also from jointly occupied cards, Reinforcements (a squad on every enemy card next to a friendly card, into a free Trench or by an Infiltration Attempt), Counter Attack with PC A markers on friendly cards next to enemy cards, Charge!, Comm Failure, Ammo Resupply, Sniper, and the heavy mortar and artillery events with a Spotter and its own Target marker. "US-occupied" and "NKPA-occupied" mean occupied by that side only (1.2).
- L711: friendly events of Heartbreak Ridge: ammo drops onto a Staging Area card (`--place=`), Hot Coffee (LAT steps in the Staging Area reform a squad), Working Party (two steps leave until the end of the mission and return at their level), Keep Pushing (a new row with PC A markers and a Secondary Objective, once per mission), Counter Battery Fire, and Comm Failure with the number of Commands from the event.
- L710: package tables per row (`package_table_rows`), edge rows (`edge_rows`: Close Range contacts at Point Blank, no Spotter), "Point Blank or Close Range" decided by an R# (8.4.1, `--r=`), no `--direction` when the placement table has a single direction, and a Human Wave that takes as many squads as the counter mix has.
- L709: Booby Trap (8.7.2) as a package marker: the VOF is placed on one unit of the trigger card (`--unit=` after an R# draw if there are several), resolved in the Combat Effects Segment and removed in Clean Up.
- L708: setup key `enemy_grazing_through_own`: enemy tripod teams fire Grazing Fire through their own units (Heartbreak Ridge CSR 4).
- L707: setup key `pc_refill`: in Clean Up every card without a friendly unit gets back the PC marker it started with, also when enemy units are on it (CSR 4).
- L705: setup key `grenade_preference`: when both sides are on a card, every unpinned enemy unit makes a Grenade Attack as its Activity Check (CSR 4).
- L704: setup key `grenade_downhill`: hand grenades at Close Range downhill along a PDF of the unit's card, without ammo, Jam or response throw; the enemy turns "Grenade Attack (or Concentrate Fire)" into such a grenade when it fires downhill (CSR 3, CSR 4).
- L703: setup key `extend_front_rows`: the map does not grow to the left or right and only by the given number of rows to the front (CSR 3).
- L702: setup key `no_diagonal`: no diagonal movement for either side, for retreats, pyrotechnic moves and vehicles (CSR 3).
- L701: `correct platoon <unit> <no> --reason=..` assigns a unit to a platoon after setup, for an attachment forgotten at the table.
- L700: KATUSA teams stay Green, also as Assault Teams.
- L699: the radio overview shows a FAC with its AIR CTL radio.
- L698: a "Short" on an Air Strike lands on a random card next to the mark (7.16.4), `--place=` after an R# draw.
- L697: Naktong Mission 6 event Flank Company Pinned Down: `event ... --side=left|right` adds a column inside the boundary with PC markers by row.
- L696: Air Strike (7.16.2 G): agencies listed in the setup key `fm_air` need a mark (colored smoke on the nearest friendly card or a WP mission on the target), get no Target marker, and the net AIR CTL counts for communication; the Pending marker becomes the Air Strike marker in 3.7.1.
- L695: KATUSA steps (Naktong Mission 6, MSR 2): unit key `katusa`; they do not supplement or reconstitute regular squads or a Platoon HQ, and are not promoted from Line to Veteran.

## 2.6.0 (2026-12-01)
Updates from Naktong River Mission 5, TF Bradley Counterattack: an attack over five rows with a tank platoon against
enemy tanks, played at the table to the end, and the review after the mission. All open options and table decisions
were checked against the rulebook, the Clarifications and the developer answers in the rules forum; where the tool
deviated it follows the official reading now. The largest corrections: map extension for Max LOS/Range packages goes
out to maximum range, tanks of either side leave play when they fire their last ammo, and an enemy activity result
that cannot be carried out is drawn again.
- L694: when an enemy unit details a guard for prisoners and is left with one step that has no one-step side, the step becomes a Fire Team or an Assault Team by random choice (8.15): `capture <team> <guard> --team=fire|assault` after an R# draw in column 2.
- L693: a friendly team that flips to its Fire Team side because it fired its last ammo opens fire at once on a valid target (6.1.1), not only with the next booking.
- L692: a tank of either side that fires its last ammo withdraws and is removed from play (7.18.1 G: "Tanks do not reload during a mission. When their ammunition runs out, they are no longer combat effective so they withdraw"). Until now only enemy vehicles left; friendly tanks kept fighting with an Out of Ammo marker.
- L691: a Shift Fire (4.2.4l) that no firing unit of the card can follow (no LOS or out of range) is refused; use Cease Fire or another target.
- L690: HQs and Staff reconstituted in the Between Mission Sequence or in the reattempt preparation cannot be promoted in the same sequence (12.2); an HQ reconstituted during the mission stays eligible.
- L689: an enemy Shift PDF that cannot be carried out (no LOS, out of range, no valid target) is refused with the request to draw the activity again (8.6.2: "If a result is drawn ... that an enemy unit cannot legally perform, redraw"); it used to be booked as "fire continues".
- L688: a weapons unit on a Fire Team side rated S (for example a recoilless rifle after an F hit) fires small arms and spends no weapon ammo in the Combat Effects Segment; a Fire Team side rated A still does (7.18.1).
- L687: when a friendly unit details a guard and is left with one step that has no one-step side, `capture` asks for `--team=fire|assault` (8.15: "as the player desires").
- L686: map extension for Max LOS/Range packages follows the official reading with option `U19_extend_to_range`: keep drawing terrain cards out to maximum range; no extension card behind cards with units in between (8.4.3, 8.4.5). `pc <card>` and `pc contact` now agree on extension cards.
- L685: when an enemy on a unit's own card becomes Spotted, units there that fire at another card shift to Point Blank (6.1.2).
- L684: `setup <vehicle> --platoon=<n>` refuses a vehicle that belongs to a vehicle platoon: it takes orders only from its Vehicle PLT HQ and the CO HQ (10.1.2). A weapons platoon with its own HQ (the HMG Platoon) can still be attached.
- L683: an enemy tank priority list that names "any visible US Tank" (`special_rules.tank_targets = "tanks"` in the mission setup) no longer takes a Jeep or a truck as its priority 1 target; Reaction Fire stays the general rule (10.5.4).

## 2.5.0 (2026-11-29)
Updates from Naktong River Mission 4, NKPA Offensive Phase II: a daytime defensive mission with enemy tanks and
trucks, played at the table to the end, and the work after the mission. New are the placement overview for a PC
marker (`pc <card>`), the Commands line with every check line, the `sequence` command and the Between Mission
Sequence in the tool (`campaign between`, `campaign company`).
- L682: the Between Mission Sequence (12.2) in the tool: `campaign between` runs steps 1 to 3 (Experience total, units back from their Fire Team side, unused Skill markers lost, guard steps back at their level, list of free steps and missing units); then `reconstitute`, `xp promote`, `xp skill` as before; `campaign company [--out=<json>] [--md=<file>]` prints the company for the next mission, and `campaign.apply_company(setup, record)` puts steps, experience and Skill markers into the next mission's setup.
- L681: new command `sequence <a,b,c,..> [<R#> ..] [--draw]`: a random order from R# draws (column of the list length, then one lower for the rest), noted in the log; `--draw` takes the numbers from your own `data/action_cards.json` (full deck for every draw).
- L680: `Direction ..: no valid card` names the reason for every card; new `pc options <card>`, also printed at the end of `pc <card>`: every package of the PC column with its R# band, whether it can be placed and, per direction, the card, a map extension or the reasons.
- L679: every CHECKSTAMP inside an impulse is preceded by `Commands <HQ>: x left in total / y spendable in this impulse / z of them can be saved`.
- L678: the retreat destination (3.5.2) counts the best free Cover marker for the Cover & Concealment value, as Fall Back does.
- L677: the Infiltrate hint is given again for a Move from the map into the Staging Area (replaces part of L651): such a Move marks the unit Exposed (2.5 A, 5.1.3), a successful Infiltrate does not; `--plain=yes` books the intended Move.
- L676: a package that places no PDF ("Place PDF/VOF: No", Max LOS) is placed by the Line of Sight of the triggering unit only: it sees into a card with Smoke or Incoming, but out of its own smoked card it sees nothing, so there is no valid card and the direction or package is redrawn (8.4.3).
- L673: a second spotter package of the same type announces `Move the enemy Target marker (..) from A to B`; new option `U46_weaker_vof_marker_stays` (a table convention, off by default): when a stronger VOF joins a weaker one whose source still fires, the board line says `add the VOF marker X next to Y` instead of `swap the marker`.
- L672: no Point Blank placement on the trigger card for packages placed in a direction (Max LOS, Max LOS/Range, Close Range): rule 8.4.1 excludes it. `pc contact --place=<trigger card>` is refused; redraw the direction, then the package (8.4.3).
- L671: a retreating friendly Paralyzed or Litter Team (3.5.2) ends under a free Cover marker of the destination card; with several markers the command stops and asks for a random draw and `--area=<id>`; `--area=open` keeps it in the open.
- L670: Flip to Front (4.2.3f) of a weapons team with 0 ammo is refused also after a HIT on its Fire Team side (7.18.2; on purpose with `--ooa-flip=yes`).
- L669: a Litter Team that carries casualties and is converted by a hit drops them on the card.
- L668: the VOF on a vehicle's card is resolved before its action (10.5.1 step 1) for trucks too, not only for vehicles with a VOF or an AT weapon.
- L667: an H VOF rocket launcher or RCL marked Exposed cannot fire at all (7.4): no AT Fire and no Reaction Fire; `vehicle react pass` without an open window resumes a pending action.
- L666: `vehicle enemy --route=<card>` (random tie of the exit route) is a registered option.
- L665: a Grenade VOF marker on a unit counts as a VOF marker in the Pinned Recovery Segment (3.7.3): the Pinned marker stays.
- L664: the double-headed PDF marker is used only between adjacent cards; with a card in between each side keeps its own single-arrow marker (6.3.1).
- L663: the Leader of the Naktong Human Wave package joins a squad that is out of cover and Exposed, so it is placed Exposed as well.
- L662: a G!-rated unit firing with a PDF only (Mortar Team, light rocket launcher or RCL) cannot Concentrate Fire (Weapons Capability Chart).
- L660: the NKPA 82mm Mortar Section breaks down as shown in the Naktong campaign book: a first-step hit gives a generic team, the last two steps become the Mortar Teams 1/x Mtr (Fire Team side) and 2/x Mtr (G! • C-V), each with the section's ammo; the teams are the x/y Mtr counters of the countermix (type `NKPA Mtr Team`), so they count against the counter mix of the Mortar Team packages.
- L659: Supplement Squad keeps the squad's experience level (only Reconstitute and the between-mission rebuild set a new one).
- L658: optional terrain card database `data/terrain_cards.json` (not shipped): `terrain <card> #<number>` takes the terrain type, printed values, edges and the Multi-Story, OP and helicopter symbols from the card; `terrain <card> <type> --no=<number>` checks the type against the card; `--rotated=yes` for a card lying upside down; a hint when the map uses more Hill cards than the deck has. Without the file nothing changes.
- L657: a vehicle package unit is never placed on a card vehicles may not enter (NO).
- L656: a package vehicle without a VOF (`no_vof`, e.g. a truck) is placed without a VOF prompt and never opens fire.
- L655: package placement tables per column band (`direction_table.by_column`); a package unit can ride in the vehicle placed before it (`mounted`); `special_rules.vehicle_exit` sends enemy tanks and trucks towards and off the bottom of the map (least VOF first, regular terrain before SLOW, ties drawn with `--route=`); mounted units make no Activity Check and take no actions from Events; the enemy Fall Back event no longer moves vehicles.

## 2.4.0 (2026-11-25)
Defensive missions, built for Naktong River Mission 3 (a night defensive mission against the NKPA offensive) and
played at the table to the end of the mission.
- L653: rule citations name the rules forum in general instead of single threads.
- L652: an enemy beyond a side boundary with no card straight ahead advances diagonally towards the staging area instead of leaving play (corrects L651).
- L651: end-of-mission text for campaigns without replacements; no Infiltrate hint for a move into the Staging Area; the last-step Fire Team message names the Pinned marker; step.py clears lock files under .git/objects and .git/refs.
- L650: a Cease Fire signal ends a firing FPL and removes its marker; the gun then opens fire as a regular tripod MG [7.2.4].
- L649: the card count of an enemy Rally under VOF includes the Leader's extra card [8.9].
- L648: a mortar section under an Out of Ammo marker (S VOF, Close range) may fire Point Blank [7.18.2, 7.3.1].
- L647: a detached team opens fire at once when it has a valid target [6.1.1].
- L646: VOF marker changes say whether to flip the marker (Small Arms/All Pinned, Automatic Weapons/Heavy Weapons) or swap it.
- L645: a team conversion changes the range (Assault Team P, Fire Team C): a target out of reach ceases fire, an unengaged team opens fire [6.1.1].
- L644: an enemy leaving the map (Overrun advance, Fall Back off-map) ends the Point Blank fire aimed at it; the shooters cease fire and open fire anew [6.3.4].
- L643: Concentrate Fire with `--target=` on a card the unit does not fire at is refused instead of being booked against its real target [7.11.1].
- L642: `retreat` takes `--area=<cover>`; 3.5.2 names no area, so a mission rule can put the retreating team under cover.
- L641: Cease Fire removes the FPL marker only from a gun whose FPL already fires; a gun still waiting on its FPL keeps it [7.2.4].
- L640: no Call for Fire from the Staging Area [2.5]; a move between Staging Area cards in a defensive mission is no longer refused as a move in front of the MLR.
- L639: no map extension for a missing card two or more cards away while visibility is limited (night LOS is one card) [8.4.5, 5.4].
- L638: an enemy unit moving onto a card with equally good free cover markers takes the marker drawn by R# (`--cover=<id>`) instead of always the first one [8.6.1E].
- PC markers of a defensive mission are placed by the tool in the Enemy Activity Check Segment on every card of
  the rows the mission's Attack Timing Table (`attack_timing`) gives for the turn (8.2.2). L631
- The Main Line of Resistance (`mlr_row`): only Assault Teams may scout one row beyond it (2.4.1B). The events
  Flanks are Open (the MLR and the unpinned units move back one row, a new row is asked for when needed) and Fall
  Back with a free platoon move over the MLR (`--who= --to=`) move it. L631
- Final Protective Fires (7.16.2D): `objective fpf <card> <agency>` before the mission on an unoccupied card in the
  LOS of an observer; the CO HQ fires them with action 4.2.4m or a pyrotechnic signal; each turn one HE Fire
  Mission of that agency until they run out or an observer orders Cease Fire (`--fpf=<agency>`). Rulings from the
  rules forum. L631
- Final Protective Lines (7.2.4): `setup <MG> --fpl=left|right` on tripod machine guns; the gun neither reacts nor
  moves until the CO HQ orders the FPL (4.2.4m or a signal), then fires Heavy Weapons -3 along its diagonal like
  grazing fire, without the Limited Visibility limit, 2 ammo per turn; Cease Fire or Shift Fire removes the marker.
  L631
- Objective `defend_secure` (secured cards behind the MLR) and the defensive experience points; `objective
  foxholes <card> <n>` for missions that distribute Foxholes; signal codes of the defensive list (CF, FPF, FPL,
  M2S). Before turn 1 the tool asks for a missing FPF marker and notes missing Foxholes. L631
- Enemy casualties in front of the MLR on an unoccupied card are not captured automatically (3.5.1). L632
- A defensive mission may keep units in its Staging Area (`setup_field.staging`). When an event asks for a new row
  below row 1, `extend 0 <column> <terrain>` creates it and the Staging Area moves below it. L633
- Before turn 1 of a defensive mission, `line lay <card>` puts a Phone Line from the pool on a card behind the MLR
  (2.4.1B). L634
- A phone chain over diagonally adjacent cards is confirmed by the example of 4.3.4 (p.28); the message names it instead of an open-question tag. L635
- Package variant and placement messages cite the mission's package table instead of a fixed Normandy page. L636

## 2.3.0 (2026-11-17)
Updates from Naktong River Mission 2, Holding the Naktong Line, a Combat Patrols mission played with all three
patrols. Combat Patrols no longer depend on the Normandy layout, and the rulings found on the rules forum after the
mission are built in.
- Combat Patrols are no longer tied to the layout of Normandy Mission 3. A setup may carry a `patrol_plan` (start
  row of the patrol, rows for the other units, the row the MLR lies behind, rows of the Route Points and the
  Primary Objective, whether there is a Combat Outpost, a fixed light value, rows whose cleared cards score). The
  points per Route Point come from the campaign's experience table (`cp_route`), and `cp_card` scores cleared
  cards at the end of a patrol. L619
- A package may tie an optional unit (`optional_pc`) or an Incoming variant (`pc`) to the letter of the PC marker
  that triggered it. L620
- The edges printed on a terrain card are kept by card number (`terrain <card> <type> --no=<n> --edges=..`) and
  reused whenever that card number is entered again, because cards of one type differ. L622
- Lost in the Dark offers every patrol unit on the board, teams created by hit effects included (Fire, Litter and
  Paralyzed Teams). L623
- A unit rebuilt in the reattempt sequence between two patrols stays with the rear rows when its platoon is not
  the one going out next. L624
- Casualties carried onto the Casualty Collection Point are dropped there at once (no Command, 5.1.6B), so they
  are evacuated in the next Clean Up. L625
- A Short on a Call for Fire places or moves no Target marker: it is not a successful call (developer ruling on
  the rules forum). The open-question tag is gone. L626
- An enemy Concentrate Fire or Grenade Attack accepts a Cover marker id (`--unit=C1`) for the stack beneath it,
  like the friendly side. L627
- Message texts: "smoke/Incoming lifted" when an Incoming ends; a unit that ceases fire only asks to remove the VOF
  marker when no other unit of its side still fires at that card; the patrol start names `objective concentration`;
  a CO Staff given `--platoon` is told to join a patrol with `--with`. L628
- The board totals list the cards per observer for each firing agency of the mission. L629

## 2.2.0 (2026-11-14)
The engine is now English inside as well. Until this release the game state, the setup files and the words the engine
used internally for commands, options and values were German, and GLOSSARY.md translated them. Now the keys and values
in the game state and in setup files are English (`units`, `card`, `side: Enemy`, `area: open`, ...), and so are the
command names, sub-commands and options inside the engine, and the names of files, folders and the step runner.
- Older files keep working: a game, setup file or undo snapshot from an earlier release is converted when the engine
  loads it and saved in English from then on. Nothing has to be changed by hand. `tool/fof/migrate.py` holds the
  German words and is the only module that contains them; a test refuses a German key anywhere else.
- German command names, sub-commands, option names and option values still work on the command line as aliases
  (`befehl` for `order`, `--ziel` for `--target`, `ja` for `yes`).
- The rule index written by `build_rules_index.py` uses English keys (`title`, `page`, `line_txt`, `line_compact`); an
  index built with an earlier release is still read.
- File and folder names are English: `<game>/game_state.json`, `<game>/history/` (undo snapshots), `.current_game`,
  `data/rulebook.txt`, `data/rulebook_compact.txt`, `data/rule_index.json`, `data/<name>_compact.txt`,
  `data/action_cards.json`; the environment variable is `FOF_GAME`. The step runner is `tool/step.py` (until now
  `zug.py`, option `--game`). A game folder of an earlier release is renamed to the new names when it is loaded, and
  rule texts built by an earlier release are read under their old names, so there is nothing to rename by hand.
- GLOSSARY.md now lists the English keys of the game state and the setup file; the mission and action card templates
  use them too.
- The regression games of the full project (357 and 98 commands) give the same exit code for every command and the
  same final state as before, apart from the key names; the test scripts of these games now use the English command
  names.
- Counter names: an optional `counter_names` table in the setup gives the names printed on the enemy counters, in the
  order you keep them; a newly placed counter gets the first free name, and a counter that leaves the map frees its
  name again. An optional `enemy_prefix` (e.g. NKPA) goes in front of every enemy counter name. L563, L564
- Step runner fix: the renamed `tool/step.py` ran its probe against the real game instead of the scratch copy, so
  every step was booked twice and `--probe` booked once. The probe runs in the copy again, and a test checks the
  folder it hands to `fof.py`. A game played with the faulty runner shows each protocol entry twice. L565
- Weapons platoon attachments: a team of a platoon with its own PLT HQ (the HMG Platoon in Naktong Mission 1)
  that is attached to a rifle platoon with `setup <team> --platoon=<n>` stays in its own platoon, so its PLT HQ
  and the rifle platoon's HQ can both order it. Until now the attachment moved it out of the HMG Platoon. L566
- A booked attempt now names its draw as well (number of Action cards with base, experience and modifiers, and
  the success symbol), not only the prompt before the draw, so the cards drawn at the table can be checked against
  the booking. The source text of a terrain type read from the board is English; older games are translated when
  loaded. L567
- The Command lines name the save limit of 4.1.3 (Green 3, Line 6, Veteran 9 by day), so it is clear before
  `done` which Commands would be lost. An enemy spotter's Target marker is announced as a board change when the
  spotter is placed. L568
- The draw breakdown of a Concentrate Fire names the extra card of a tripod MG (7.11.2). L569
- A unit on its Fire Team side now opens fire with its Fire Team VOF even if its front side has none: an enemy
  spotter flipped by an F or A hit (8.10) and a US HQ on its Fire Team side never opened fire before. L570
- New command `names lat card`: the generic team counters are called by counter type and card (`AT 45`, `FT 33`,
  `P 55`, `L 42`, enemy teams with the enemy prefix) and are renamed, with a board line, when their type or card
  changes. Without it the numbered names stay. L571
- Clean-up without a change in behaviour: a never-called function, an unused constant and a few unused
  parameters and variables removed. L572
- Identifiers derived from German abbreviations renamed to English (`card_id`, `action_id`, `target_card`,
  `recipient`, ...); no change in behaviour. L573
- Comments and docstrings describe what the code does; the change history (entry numbers, review ids) moved out
  of the code. L574
- The internal labels v2/v3/v4 gave way to names that say what they mean (`is_campaign`, `pc_contact_campaign`,
  `place_series_unit`, ...), and the eighteen most branched functions were split into smaller ones. L575-L577
- `correct number <card> <card number>` fixes a terrain card number that was entered wrongly. L578
- The retreat of a Paralyzed or Litter Team (3.5.2) now updates the Activity level; a retreat that lowered the
  level could not be booked before. L579
- The status lists Assets dropped on a card (Rifle Grenades, smoke of a removed unit) as 'lying here'; the cover
  key of a vehicle wreck is registered. L580
- A reattempt (3.9) also removes Assets dropped on the cards; they go back to the refilled pool. L581
- An enemy unit that step 8 of a reattempt puts into a Deep Bunker places no VOF (Naktong CSR 7). L582
- Enemy spotter priority 1 (Target marker card, 8.10) keeps its LOS requirement (developer ruling); L583 withdrawn. L584
- Tests: 581 tests in the full project (the kit skips those that need mission data). L560-L584
- Rulings and fixes from the first Naktong mission:
  - A unit on its Fire Team side takes orders from any HQ or Staff, like a Limited Action Team, until it is back on
    its front side (4.0; rules forum). L585
  - `gi skill <HQ>` uses the General Initiative skill at any time during the General Initiative impulse, also after
    the draw and after other GI Commands (rules forum). L586
  - A CO Staff gets its Initiative Command once per turn; calling `hq` for it a second time no longer grants another
    one. L587
  - A grenaded enemy that leaves the map (Fall Back off-map, retreat over the edge) leaves a Grenade Miss on its
    card (7.10.4). L588
  - Deep Bunkers work for both sides: a US unit inside places no VOF and is refused Spot, Concentrate Fire, Grenade
    Attack and Deploy Pyrotechnic. The messages name the campaign rule for Normandy, Vietnam and Naktong. L589
  - `xp promote` without `--result` takes the unit level from table 12.6 instead of raising the whole unit; the step
    mix set by `reconstitute` is kept for the promotions of that between-missions phase. L590
- Undo snapshots no longer carry a copy of the whole protocol, only the number of entries; `undo` cuts the protocol
  from the current one. The `history/` folder of a long game shrinks to about a quarter. Snapshots written by an
  earlier release are still read. L592
- Command log: every command line that changed the game is appended to `<game>/commands.txt` as typed (refused and
  read-only commands are left out), so a played game can be replayed line by line with `fof.py`. L593
- Announcements and hints:
  - Marker changes also name a VOF that comes or goes beneath the top VOF marker of a card. L595
  - An enemy Fall Back without `--target` takes the card the priorities of 8.6.3 leave; on a tie the message lists
    the tied cards and the R# column. L596
  - The draw prompt of a Call for Fire names own units on the target card and the card a Short would hit; the
    booking warns when own units lie under the Fire Mission. L597
  - Seek Cover on a building card names the column and source of the campaign's building table; Ammo Resupply names
    the cards of mission row 1; the Command line after a draw subtracts Commands already spent in the impulse (event
    payment) from the impulse limit. L598
  - Move within a Card is refused where an Infiltrate within the Card is possible (`--plain=yes` for an intended
    Move), as for a Move to an Adjacent Card. L599
  - `--unit` of a Grenade Attack or Concentrate Fire accepts a Cover marker id (`--unit=C1`); a single Spotted enemy
    needs no `--unit`. L600
  - With `names lat card` a new team gets its card name at once; a retreat is listed once; `step.py` does not
    commit a step that changed nothing. L601
  - An open 'Company ahead' or 'Screaming for Action' event is named at the start of every Command impulse; the
    Enemy Higher HQ Event segment says at once when a Planned Counter Attack needs no draw. L602, L603
  - The step list of an enemy Infiltrate leaves out diagonal steps across a PDF (5.1.2). L604
  - The extra Command of a General Initiative skill is checked: a PLT HQ's skill serves units of that platoon, a CO
    HQ's or Staff's skill only its holder (12.7). L605
  - Shift Fire: a unit that cannot follow the new PDF and ceases fire opens fire again at once on a target it can
    reach (6.1.1, 6.3.5). L606
- Enemy reconstitution (6.5.2): two or more unpinned enemy Fire/Assault Teams with a Good Order Leader, not on a
  card with opposing units, get the chart result 'Attempt to Reconstitute Squad' (row P5 of the LAT/Pinned
  hierarchy). `enemyaction <team> "Attempt to Reconstitute Squad" --success=yes|no [--type=<counter type>]` swaps
  the teams for a squad counter that is free in the counter mix and has no more firepower than the teams; with
  several eligible types the counter is picked by R#. L607
- Reconstitution on the US side (6.5.2): the CO HQ is reconstituted from the XO first, then any PLT HQ, the Arty FO
  and the CO Staff by rank, and a CO Staff may give the order as well as the BN HQ (`order <Staff> <unit> 4.2.1e`).
  A reconstituted squad returns as its own counter with the values it was set up with, takes at most as many teams
  as it has steps, and gets its experience from the teams by table 12.6. A BN HQ lost on the map gives no orders in
  the following turn. L608-L610
- Rules added after a review of the coverage table:
  - Concentrated Fire markers are removed when the firing unit shifts or ceases fire, loses its line of fire or
    leaves the board, or when the target moves to another card or cover marker (7.11.5). L611
  - Lone Mortar Reaction (8.6.5): a G!-rated one-step enemy mortar alone on a card with opposing units flips to its
    Fire Team side and opens fire; a mortar on its Fire Team side fires as a Fire Team. L612
  - An enemy team flipped for lack of ammo becomes Unspotted when it falls back out of LOS and leaves play in the
    Clean Up Phase while Unspotted (8.11.1, errata of May 2025). L613
  - Concentrate Fire is refused for a unit with fewer than 2 ammo points (7.18.4). L614
  - Snipers pick their target card by the sniper priorities of 6.1.1 (card with an HQ, Staff or Leader first). L615
  - A Church Tower marker holds one step (5.3.3). L616

## 2.1.0 (2026-11-07)
This release comes mostly from a full review of the engine code rather than from play at the table. The fixes come
with tests. It also adds the company jeep for Naktong River Mission 1.
- Company jeep (Naktong Mission 1, 10.8.1): a jeep without crew that carries up to two steps of infantry
  (`order <HQ> <unit> 4.2.2h --what=jeep`, the same order again to dismount). It is activated by an HQ or Staff on
  board, or by an HQ in visual or verbal contact with command over a passenger. Its experience is the highest on board
  (10.8.8) and is recalculated whenever the game is loaded or saved; vehicle and passengers move as one. L528, L548
- Step runner: `zug.py` decides by the exit code of `fof.py` (0 legal, 2 VIOLATION, anything else an error). Help
  texts or notes that contain the word VIOLATION no longer stop a step, a crash books nothing, and an error in the
  real run names the commands that were already booked but not committed. `new` creates missing parent folders and
  does not leave the game pointer on a game that failed to save; an invalid setup file is a violation. Arguments that
  used to crash the engine (`steps=null`, a doubled `--from` or `--with`, an invalid `--experience`, a bare
  `--success`) are refused, and `--plain=no` now means no. L529, L547
- Vehicle phase (3.6): sides alternate after every enemy tank action (before, all enemy tanks acted in a row before
  the first US vehicle). Reaction Fire is an open window in the plan: when an enemy vehicle moves or fires in LOS and
  range of a US AT unit, the tool stops until each firing unit is booked with `vehicle react <unit> <vehicle>` or the
  window is closed with `vehicle react pass`. Enemy tank Concentrate Fire takes `--target=<unit>`. Move & Fire with
  several targets is a plan step after VOF and Reaction Fire, and a tank whose chart has no Move & Fire value
  (SU-76M) does not fire after moving. Crew losses of a brewed up vehicle are handled as normal casualties, and an
  enemy route over a card with unknown trafficability is refused instead of taking a silent detour. L531, L543, L551
- Enemy: point blank and bunker facing are cleared when a unit leaves its bunker or pillbox; a unit in a Deep Bunker
  gets no target at placement and ceases fire before it opens fire after leaving; cover choice respects the capacity
  of the marker (5.3.2), so a Fall Back under full foxholes can be booked; Fall Back with Casualty takes the casualty
  along; Paralyzed and Litter Teams moving towards a casualty do not enter a card under VOF; with option U20 a
  successful enemy Seek Cover on a mined card asks for a mine check; enemy Rally keeps a flip caused by running out of
  ammo (only resupply removes it); Advance from row 1 avoids diagonals across a PDF; enemy Infiltrate goes only onto
  a step card towards the nearest opponent; a Litter Team at its own map edge leaves the map with its casualty.
  L532-L534, L539-L541, L550, L551
- Contacts: a G! grenade attack at contact uses the full grenade resolution (whole stack, Critical Hit, Jam);
  `pc set` with a second open letter applies 8.2.3 at once. L542, L550
- Orders and fire: Move and Infiltrate share one test for VOF or Grenade Miss on the start or destination card
  (before, a unit under its own point blank VOF could do neither); removing an Incoming or Air Strike marker in 3.7.1
  also checks for lost LOS; a Staff that gives up its step in 4.2.1d ends the HQ's impulse, and 4.2.1d is limited to
  PLT HQs; removing a counter clears its open mine check, rally, heat, capture and sniper prompts; Retreat uses the
  normal move path (Grenade VOF, mine check, wire); refusals that depend on the state of the game come before the
  draw prompt; Move within a Card refuses jeep passengers; the free answer roll (always point blank) has no Jam
  branch; Indirect Lay ceases the previous fire; a change of target clears the fields of the old target; usage texts
  match the words the command line accepts. L535-L538, L544-L546, L549, L550
- Housekeeping: Hold Up is removed in Clean Up; snapshots and BRIEFING.md are written atomically, and undo checks
  the snapshot before using it; `visibility --this-turn-only` needs a weather value; `extend` from row or column 10
  is refused. L551, L554
- Structure, without effect on play: a register of every key in the game state with its meaning and lifetime
  (`tool/fof/keys.py`; with `FOF_KEY_CHECK=1`, as in the tests, a state with an unregistered key is not saved);
  `commands.py` split into `fire_support`, `grenades`, `pickup` and `pyro`; the five longest functions split up;
  type annotations at the module boundaries, with a mypy test where mypy is installed; a new `ARCHITECTURE.md` that
  explains how the engine is built. L530, L554-L558
- Tests: 549 tests in the full project (the kit skips those that need mission data).

## 2.0.0 (2026-11-05)
Engine updates from the first game of the Korea campaign at the table (Naktong River Mission 1, attempt 1 and most of
attempt 2, counter attack included) and from a research pass on open rules questions:
- Setup: rifle grenades as one 2-shot counter per platoon where the mission says so; free radios from the TO&E
  (`setup <unit> --device=<type>`); packages with a random number of units or a leader that joins a randomly drawn
  squad (`--leader-squad=<n>`); package variants with R# bands from the mission table (Naktong package 1:
  Artillery or Mortar). L491, L492, L521, L522
- Face-down cards: a card seen only across another face-down card is announced as WAIT until the nearer card is
  revealed (5.2.2). L493
- Contacts: building table column and source taken from the campaign; G! first fire names the number of cards;
  enemy package infiltration draws 2 cards adjusted for experience; Max LOS of a package without PDF counts the
  trigger's view into a card with Incoming or Smoke (5.4, 8.4.3). L494, L497, L519, L525
- Fire: the Sniper VOF marker (-3) is announced like every other marker; LOS and range are checked again after the
  visibility change at the end of a turn; the fire follows the last unit under a VOF that moves one card further along
  the same PDF (6.3.4); a failed ranged enemy Grenade Attack places a Grenade Miss marker (7.10.4). L495, L498, L513,
  L518
- Orders: a Move is refused while Infiltrate is possible (book it on purpose with `--plain=yes`); a Platoon Move or
  Infiltrate counts as the single action of every member (4.2); a detached team is placed without an Exposed marker
  (2nd printing; replaces L496); a Pinned or Paralyzed unit must drop radios, assets and casualties before it moves
  (4.2.5); Flip to Front of a unit that flipped only because it ran out of ammo needs `--ooa-flip=yes` (open U45);
  Call for Fire by PLT HQs where the fire support table has a PLT HQ column (7.16.1, CO TAC relay); a jeep-mounted
  radio also works for the dismounted observer on the jeep's card. L496, L509, L509a, L511, L512, L514, L523, L524,
  L526
- Enemy: Grenade VOF on a unit counts as Under Fire; row Z5 needs a visible target on the PDF card; Fall Back of a
  Pinned unit or LAT without a legal card asks for a redraw (Stead: "Redraw if a move isn't possible"). L510, L515,
  L517
- Events and campaign: heat casualties read R#/4 = 1 only, end with the attempt, and convert the last step like a
  hit (the new Fire Team is not pinned); the reattempt removes saved Commands, puts enemies into freed cover, uses
  the secured cards at the end of the attempt, and keeps free radios; the capture note names the campaign's prisoner
  rule; the 3.7.2 list is sorted by PC letter. L499-L508, L516, L520
- `fof.py` refuses options that belong to `zug.py` (`--probe`, `--all`, `--msg`). L501
- Tests: 459 tests in the full project (the kit skips those that need mission data).

## 1.5.0 (2026-10-31)
Engine updates from Normandy Mission 7 (campaign complete) and first building blocks for the Korea campaign:
- Game step runner: new `tool/zug.py`, one call per game step (commands on stdin), probe in a scratch copy, booking
  only without VIOLATION, then git commit; undo works in the probe; new result `OPEN:` (exit 0) for steps that are
  saved and wait for a draw (first case: VOF against vehicles at the end of 3.6). L470, L474, L475
- History: snapshots in `verlauf/` are a ring of 41 files, also where the file system does not allow deletes. L471
- Setup: packages with an optional extra on a die roll (`--extra=yes|no`), single-variant packages need no
  `--variant`, objective rows per mission (`ziele_reihen`, `ap_neben`), `terrain --cc2=none`, Normandy CSR 1 Arty
  Jeep (`setup "Arty FO" --jeep=yes|no`). L452-L456, L467, L469
- Fire: Concentrate Fire takes the only spotted enemy without `--unit`; Shift Fire names the PDF marker correctly;
  moving with Cease Fire names the PDF left behind; HC/WP smoke on a firing card keeps the VOF on the own card
  (6.1.2); opening fire takes the own card first when both sides are on it (6.2.1b); after a capture the shooters
  whose only target were the prisoners open fire anew (6.3.3); `WATCH friendly fire` when a unit moves onto a card
  under friendly VOF. L457, L458, L461, L462, L466, L468, L472
- Orders: Rally on an unpinned generic LAT names the upgrade action (4.2.3b-d); a second failed Grenade Attack keeps
  one Miss marker (7.10.4); `vehicle spot` checks LOS like infantry Spot (5.4); vehicle fire hint only with an enemy
  vehicle in LOS and range; Arty Jeep riders are not marked Exposed inside the Staging Area. L459, L460, L463-L465
- Enemy: Fall Back avoids diagonals that cross a PDF (5.1.2). L473
- Skill name unified: "Auto Concentrate" (the old "Auto Concentrate Fire" is accepted as alias). L476
- Korea building blocks (Naktong River Mission 1, preliminary, not yet played at the table): attempt plan with
  turns, visibility per turn, enemy experience and package ammo per attempt; fortifying secured objectives between
  attempts (`objective fortify`); no prisoners (8.15); Korea chart rows and recoilless rifles (75mm RCL cannot fire
  while Exposed, no RCL fire from building/bunker cover); face-down cards with reveal prompts and a lock until
  revealed; new terrain types during setup (`terrain ... --new-type=yes`); Heat Casualties (`heat <unit> yes|no`);
  Naktong counter attack (CSR 5) incl. the planned counter attack; event units with a pool (.50 cal HMG); Human Wave
  (8.14: PIN becomes MISS, every hit a casualty, never pinned); enemy tank priorities 1 to 4 and enemy vehicles
  activated every turn (MSR 3, CSR 9), tanks out of ammo leave the board. L477-L488
- Tests: 16 new test files, 421 tests in the full project (the kit skips those that need mission data).

## 1.4.0 (2026-10-24)
Engine updates from Normandy Missions 5 and 6 (the first mission with tanks and AT guns) and from a full code review
of the engine:
- Vehicles and AT combat (chapter 10): new module `vehicles.py` with the Vehicle and AT Weapons chart (WWII rows, AT
  modifiers, result V), vehicles as units (crew = steps, Tank HQ as HQ), action 4.2.1i Activate for AT Combat, the
  AT Combat & Vehicle Movement Phase 3.6 with alternating actions (10.5.1), activation groups (tanks, jeeps, AT guns
  and AT-capable infantry), trafficability per terrain, move, fire, Concentrate Fire and Spot as plan steps, Reaction
  Fire, enemy vehicle and AT actions, AT draws (`at <number>`), wrecks with cover, Grenade VOF and friendly fire on
  vehicles (10.5.3), stacking counts infantry steps only (5.1.5). Commands `vehicle ...` and `at ...`. L187-L196,
  L200, L201, L205, L214, L290-L305
- Fire: VOF markers per 6.2.1 (top marker from outside, best friendly and best enemy Point Blank VOF as corner
  markers); units waiting for a target choice on one card join the first PDF instead of laying a second one (6.3.5);
  PDF markers that disappear are named for removal; Battalion Fire Mission hint after 3 bursts (7.16.2B); mortars
  never fire from building cover (7.3.1); Cease Fire is passed to every unit on the card (4.2.4k). L179, L198, L203,
  L206, L207, L217, L218
- Grenades and ammo: the grenade marker expires as Grenade Miss when the target seeks cover within its card (7.10.4);
  rockets are used for grenade attacks only (7.18.1D); jam-prone detection for rocket teams and Out of Ammo units
  (7.12); new Fire Teams after a jam open fire at once; weapon choice `--weapon=rifle|own` for a unit with its own
  ranged grenade and a picked-up rifle grenade; Pick Up needs `--what`. L171-L178, L211, L216
- Enemy: Fall Back of pinned enemies and enemy Paralyzed/Litter Teams avoids cards with a VOF; enemy Seek Cover on
  village/farm/church cards can find buildings (Normandy CSR 8); removed enemy counters go back to the counter mix and
  their numbers are reused; one movement path for every enemy move (ammo surplus, grenade expiry, Exposed, cover,
  fire after move, mine check); the Enemy Activity Check hierarchy is data instead of code; defensive missions use
  the right enemy segments (3.2.1/3.2.2). L213, L215, L219, L260-L282, L320
- Capture and retreat: vehicles and pinned units are no captors (3.5.1), `phase next` waits for an open capture,
  the guard must meet the captor conditions, prisoners leave the board through one removal path. L199, L208, L209,
  L370-L374
- Campaign: `reconstitute` only during the reattempt preparation (3.9); mission number in the patrol end text;
  `patrol next` checks platoon and `--with` before it books anything. L185, L186, L336
- Input checks everywhere: missing or non-numeric arguments are a VIOLATION with the usage instead of a traceback;
  options come from an explicit registry (unknown, empty and repeated options are refused); English value aliases
  (yes/no/open ...) are translated only for enumerations, free text stays untouched; `--move-target-marker` no longer
  overwrites the Call for Fire target. L192, L212, L220-L223, L230-L257, L330-L338, L373
- Safety: `new` refuses a folder that already holds a game (`--force` to overwrite) and checks the setup before it
  switches the current game; the game state is written atomically; a damaged `spielstand.json` names the latest
  snapshot to restore. L223, L335, L348
- Initiative and General Initiative prompts name the small number in the star, not the helmet number. L210, L212
- Speed: one fire map per read-only pass (marker summary, activity level, NCM rows), the state is read once per
  command, a Platoon Move runs the board-wide fire check once after the last member. L344, L349, L382, L450
- Code structure (no change in play): `cmd_order`, `cmd_vehicle`, `cmd_at`, `cmd_setup`, `cmd_end_turn` and the
  briefing split into small functions; segment tables in `phase.py`; dataclasses for the order context; status
  markers as constants; `undo` lives in `history.py`. L255, L256, L304, L342, L343, L383-L385, L420-L448
- Tests: 332 pass in a clean copy of the kit; 45 skip because they need the Normandy mission setups or game
  states, which are not part of the kit (they run in the author's project: 376 pass). Regression games
  (Normandy M1 357 commands, M4 98 commands) unchanged except one intended correction: a Fire Team that becomes a
  casualty is now listed as Removed from Play. L350

## 1.3.0 (2026-10-18)
Engine updates from a rules audit against the rulebook examples and from Normandy Mission 5 play (night combat
patrols, three platoons one after the other):
- Fire: Grazing Fire for tripod MGs along the whole PDF up to maximum range, same elevation or a steady slope only
  (7.2.2); Overhead Fire also for tripod MGs with an A VOF (7.2.3 examples); out of range keeps the PDF and puts the
  VOF on the last card in range (6.3.2 example); Smoke or Incoming! on the firing card turns the fire into a
  Point Blank VOF on that card (6.1.2 example 1); when the last Point Blank target moves to an adjacent card the
  fire follows it (6.3.4). L128, L147, L148, L149
- NCM: every fire effect on a unit (direct VOF, Incoming-type VOF, Mines!, Sniper, Grenade, Grenade Miss) is
  worked out with its own modifiers and the strongest total counts (6.4, Clarification 3). L129
- New actions 4.2.4c Platoon Concentrate Fire and 4.2.4h Platoon Grenade Attack: each eligible unit of the
  platoon on the HQ card makes its own attempt (`--success=<unit>:yes|no,..`). L136
- Concentrate Fire: one extra card for a tripod MG (7.11.2); the target must be a spotted enemy the shooter can
  see itself (7.11.1, 5.2.2 Fig 3), for enemy CF too; Critical Hit with `--critical=yes` (7.11.4). L137, L140, L150, L154
- New command `grenade response <unit> --success=yes|no [--critical=yes] [--jam=yes]` for the free response of
  7.10.5, offered with the card count after a Point Blank grenade attack, for both sides, no Command. L144
- Every card draw request with a success symbol adds a WATCH line: Jam symbol for jam-prone units (7.12),
  Critical Hit on 2 or more symbols (7.10.3, 7.11.4), Short on Call for Fire (7.16.4). L153
- Combat Effects: new command `ncm next` shows the next group of 3.7.4 as a numbered list (card, NCM and column,
  number of cards to draw, units in order, NCM rows one per line); printed again after every `hit`. L155, L156
- Enemy AI: Fall Back priorities 2 (out of LOS) and 3 (best cover) are computed and enforced (8.6.3); enemy moves
  check diagonals through a PDF (5.1.2); Deep Bunker handling (Normandy CSR 5); enemy Seek Cover respects the
  card's Cover Potential (5.3); leader extra card for every enemy attempt (8.9); target on the same card is the
  largest stack (8.6.1B); ammo surplus on every enemy movement (8.11); enemy Infiltrate names the closest
  opponent cards and is a normal move with Exposed when neither card has a VOF (5.1.4); enemy Advance and
  Infiltrate take the best free or own Cover marker on the new card (8.6.1E). L130, L131, L133, L141, L142, L143,
  L145, L168, L169
- LATs: a HIT that turns one LAT type into another takes that type's VOF and range (Assault Team A, Point Blank;
  Fire Team S, Close); enemy Rally of an unpinned Assault Team is reported as already the highest LAT. L163, L165
- Contact: equal PC letters name the cards and the R# column for the random order (8.2.4); missing package cover
  values are a VIOLATION instead of a silent +1; package placement is blocked by units between the placement card
  and the trigger unless Grazing or Overhead Fire applies (8.4.3 examples). L134, L135, L151
- Campaign: US guard steps from a capture return between missions with their experience level (8.15); new
  commands `xp promote <unit> --from=Green|Line --steps=n` and `xp skill <HQ> <skill>` (12.3, 12.3.1, 12.7, skill
  marker countermix); in combat patrols only units of finished patrols can be promoted, counted per step;
  `reconstitute` derives the level from table 12.6 and counts every LAT as a Green step (3.9, 12.2). L126, L146,
  L152, L158, L166, L167
- Small rules checks: coloured smoke cannot signal at night (4.4.1); Infiltrate within a card refused for tripods,
  H VOF, mortars and Exposed units (5.1.4); dark Hill borders replace light ones (5.2.2A); Move or Infiltrate onto
  a card with a free Cover marker reminds you of 5.1.2; Initiative impulses of PLT HQs and staff are listed "in
  any order you choose" (3.3.2b/c); Out of Ammo without LOS no longer reports a VOF shift. L138, L139, L157, L161,
  L162, L164
- Small fixes: `patrol start` reads the row 1 cards from the map; `objective` without arguments prints its usage.
  L159, L160
- Tests: 40 worked examples from the Series Rules as unit tests (`tests/test_examples_a/b/c.py`, one skipped:
  enemy reconstitution 6.5.2 is not built), coverage tests for Mission 5 rules; 84 tests pass. Regression games
  (Normandy M1 357 commands, M4 98 commands) unchanged except two intended corrections (Fall Back priority 3,
  Smoke on the firing card).

## 1.2.0 (2026-10-13)
Engine updates found during Normandy Mission 4 play (counter attack, grenade fights, retreats and captures), plus
the fall-back and grenade rulings collected from the rules forum after the mission:
- New command `retreat <unit> [<card>]` (German `rueckzug`) for 3.5.2: checks whether a retreat is mandatory
  (unpinned, not Exposed, under a VOF; Litter Teams only with a casualty), picks the card one row towards the
  friendly edge without a VOF, then the highest C&C (ties by R#), the Litter Team takes the casualty along, the
  unit becomes Exposed. `phase next` out of 3.5.2 is refused while a mandatory retreat is still open. L110, L123
- Capture (3.5.1, 8.15): Paralyzed/Litter Teams that are alone on their card are taken as one group with a single
  guard step; enemy casualties on that card are captured right after. L117
- Enemy fall back (8.6.3): priority 1 (off-map) is enforced when the unit stands on or behind the top mission row
  and one of the three places towards the enemy edge has no card, or when it stands beyond a side boundary;
  `--target=off-map` is rejected in every other position. L125
- Grenade attacks hit the whole stack under a cover marker (7.10.1), for enemy attacks too; Critical Hit (7.10.3)
  with `--critical=yes`; no Grenade Miss marker while part of the hit stack remains (7.10.4); the free grenade
  response (7.10.5) is offered only against a point-blank attack from the same card, never from a bunker or
  pillbox, never while Pinned, and is listed per unit of the hit stack. L112, L115, L116, L124
- Opening fire: a unit on a card that already has a friendly PDF joins that fire (6.1.1); no target behind a
  nearer card with visible enemies (6.1.2); a PDF that already lies on the same card to the same target is
  reported instead of a second marker. L121, L122
- Cease Fire and Shift Fire reach every firing unit of the card, not only those with the same target (4.3.1
  note). L114
- Every save now reports changed VOF markers (strongest VOF per card), Crossfire markers, and new or ended mutual
  PDFs (6.3.1) as Board lines before the CHECKSTAMP; during 3.7.4 these reports are held back and compared once
  against the state at the start of the segment. L111, L113, L119
- Every movement lists the markers that travel with the unit (Pinned, ammo, Out of Ammo, assets, radios). L109
- Infiltrate (4.2.2c) checks 5.1.4 (a VOF on the start or target card) before asking for the card draw;
  Engineers infiltrating within a mine card need no `--area` (Normandy CSR 10). L107, L120
- An enemy moving onto a card where spotted and unspotted enemies would mix makes the whole card spotted
  (8.5). L108
- Small fixes: English area names in the move-within-a-card message, `hit` without arguments prints its usage. L105, L118

## 1.1.1 (2026-10-12) (restructuring, same behaviour)
- New command `undo <entry> --reason=..` (German `zurueck`): every save keeps a snapshot of the state in
  `<game>/verlauf/<entry>.json` (last 40 entries); undo restores one and lists the discarded entries.
- Fix after the rename: 35 keyword arguments that write game-state keys (`update(karte=...)`, `dict(punkte=...)`)
  had been renamed to English; restored, guarded by `tests/test_state_keys.py`.
Verified with two state-based regression games (454 commands): identical exit codes and identical final game
states before and after every step.
- One engine package `tool/fof/` (16 modules) instead of a 9000-line file; `tool/fof.py` is the entry point.
- English identifiers for functions, constants, parameters and locals (4560 renames); JSON keys and stored values
  stay German (GLOSSARY.md), so existing game states keep working.
- `ruff format` (line length 120) and `ruff check` clean; `pyproject.toml`.
- The 550-line order function is one handler per action class (`ORDER_HANDLERS`), enemy actions one handler per
  result (`ENEMY_ACTION_HANDLERS`), phase changes and enemy placement split into smaller functions.
- `lateorder` counts the Commands an HQ already spent from the game state instead of parsing protocol text; no more
  monkeypatching of the save function.
- One `COMMANDS` table drives dispatch, English aliases and the new `help` command; a missing file is a
  VIOLATION line instead of a traceback.
- `messages.py` holds the output vocabulary (ALLOWED, VIOLATION, Board, Note, CHECKSTAMP) and the rule citation
  format; `Violation(msg, rule=...)`.
- `tests/`: unit tests on a synthetic board (geometry, LOS, VOF, Commands, CLI), no game data needed.

Internal change numbers (L..) refer to the gap list kept during play. Rule references are Series Rules 3rd Edition
(page numbers) and the Normandy Campaign Book (CSR/MSR).

## 1.1.0 (2026-10-12)
Engine updates found during Normandy Mission 3 and 4 play:
- Enemy leaders with Rifle Grenades act as G! units along their card's PDF (8.9); offensive table rows fixed
  (Assault 1/4 No Action, 2-3/4 Grenade Attack, 4/4 Advance; Overrun Auto). L67, L86, L89
- Upper Story / Church Tower count as +1 elevation for LOS and spotting (5.2.2); Multi-Story symbol recorded with
  `multistory <card>`; Rifle Grenades and rocket launchers (Bazooka, Panzerschreck, RCL) cannot fire from
  building/bunker/cave/pillbox cover (7.4, 7.6). L73, L79, L84, L85, L97
- Smoke/Incoming/Air Strike on an intervening card moves the VOF back along the PDF to the blocking card instead of
  ceasing fire (6.1.2 p.44); fire ceases only when LOS or range is really lost, with the real reason. L94-L96
- Counter attack (Normandy M4 MSR 4): PC A placement, two face-up PC markers (8.2.3), enemy tactic switch. L74, L88
- Engineers clear mine paths (CSR 10) and draw 1 card for mine checks; mines package redraw. L82
- Spotter counters per firing agency (Arty/Mortar), one concentration marker per type (7.16.5); AT guns with a Small
  Arms VOF use no ammo (CSR 7); FJ squad breakdown keeps the MG ammo with the A fire team (Normandy p.48). L87, L91, L93
- Setup rules for missions with a setup row and one extra card (M4), 16-step stacking at setup, setup hints
  (assets in the pool, signals without an order, CCP). L75-L77
- New commands: `lateorder` (order for an HQ whose impulse already ended, cost from its saved Commands),
  `correct casualty|status|grenade|ammo|target` (fix a wrong booking with a reason), `drop <unit> <asset>`,
  `radio check <HQ>` (every unit the HQ can reach), command track display above 10. L78, L80, L83, L92, L98, L99
- Unknown options are rejected instead of silently ignored (`--agency` and friends are accepted as aliases). L72
- Grenade markers expire on movement/fall back (7.10.4); removed counters report their markers; grenade-back rule
  messages (7.10.5). L69, L70, L92
- Dead code removed, f-string and unused-variable cleanups (pyflakes clean). L81

## 1.0.0 (2026-10-09)
Engine as used for Field Manual 1 and Normandy Missions 1 to 3, with English output and English command aliases.
