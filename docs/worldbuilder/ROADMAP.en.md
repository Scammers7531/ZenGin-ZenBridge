# WorldBuilder: roadmap for 1.5

[Polish version](ROADMAP.md) (authoritative) · [Feasibility](FEASIBILITY.en.md) · [Architecture](ARCHITECTURE.en.md) · [Experiments](EXPERIMENTS.en.md)

The order follows dependencies and risk, not how attractive a feature is. There are no dates: a stage ends when its criteria are met. Feature numbers (F1–F15) match the [1.5 scope](FEASIBILITY.en.md); F16–F20 were added on 2026-12-30.

## Stages

| Stage | Result | Features | Needs |
|---|---|---|---|
| **0. Research** | feasibility, architecture, experiments | all | – |
| **1. Foundation** | specification → plan → `wb_apply` as one revision, element ownership, `.zbwb` file, plan validation, engine rules with tests | basis of F1–F14 | 0 |
| **2. Terrain and underground** | islands, mountains, rivers with bridges, lakes, roads, material transitions, caves, crypts | F1, part of F3 | 1 |
| **3. Buildings and navigation** | houses of various types, furnishing, settlements, ports, WayNet, freepoints | F3, F5, F6 | 1, 2 |
| **3a. A living world** | doors, locks, mechanisms, items, loot, secrets, sound and music; controlled by the agent | F16–F20, the rest of F5 and F6 | 1, 3 |
| **4. Models and nature** | object generator to MRM, placement from library rules | F2, F4 | 1 |
| **5. Work on existing worlds** | openings, extensions, cellars, moving fragments, variants, diagnostics | F7, F8, F9, F10 | 1, 3 |
| **6. Author's tools** | brushes, comparison and selective restore, budget and optimisation | F11, F12, F13 | 1, 5 |
| **7. Design and testing** | gameplay goals, DevBridge adapter, improvement loop | F14, F15 | 3, optionally DevBridge |
| **8. 1.5 acceptance** | an island from scratch by an independent agent, judged by a person | all | 2–7 |

Stages 2, 4 and part of 5 can run in parallel once stage 1 is done. Stage 1 is the bottleneck and should not be shortened: without element ownership, rebuilding, variants and history would have to be built twice.

### Stage 1 — tasks in order

1. A `worldbuilder` package with plan and specification types and determinism tests.
2. Compound revision: mesh, objects and WayNet as one `undo`; recovery after a crash.
3. Move `cells`, `mesh`, `noise`, `terrain` and `nav` out of `research/` after a code review.
4. `wb_types`, `wb_layout`, `wb_plan`, `wb_apply`, `wb_check` in the API, CLI and panel.
5. Writing and reading `.zbwb`, detecting manual changes.
6. An engine rules module (table in the [architecture](ARCHITECTURE.en.md), chapter 9), each rule with a test.
7. A `work_dir` lock against a second process.
8. `library_build` and `library_query`.

**State:** items 1–3 and 8 are done. Item 4 lacks a separate `wb_layout`. For item 5 the file is written, read on opening and carried into later saves, but the program only notes that the world was changed, not what changed. Item 7 is done: a second program with the same data directory ends with the error `work_dir_in_use`. Item 6 is done for the rules visible in a plan (`rules.py`). Element ownership is ahead. From stages 2 and 3, material transitions, the shore profile, roads with bridges, three house types and a ruin are done.

## A playable world: the owner's requirements of 2026-12-30

The goal of 1.5 is not only terrain and architecture but a complete world: the player walks around, opens chests, collects items, discovers secrets and uses the furniture. An agent can leave this to the generator or place every element itself. Everything must work with ZenGin mechanisms and game assets, in plain Gothic II without ZenBridge.

**How far we are** (object counts in ZEN files, island from seed 76, generator 15):

| | WorldBuilder island | OLDWORLD | NEWWORLD | ADDONWORLD |
|---|---|---|---|---|
| items to pick up (`oCItem`) | **0** | 940 | 2331 | 1751 |
| chests / locked | 13 / **0** | 65 / 45 | 159 / 109 | 70 / 45 |
| kinds of things in a non-empty chest, average | 1 (always 12 gold) | 2.9 | 2.9 | 2.9 |
| levers and wheels | **0** | 6 | 22 | 13 |
| moving elements (`zCMover`) | **0** | 9 | 56 | 85 |
| triggers of all kinds | **0** | 4 | 62 | 85 |
| sounds | 22 | 273 | 540 | 424 |
| music zones | **0** | 6 | 37 | 19 |
| freepoints | 42 | 1175 | 2256 | 955 |

The island is much smaller than these worlds, so equal numbers are not the goal, but the zeros show real gaps.

| Requirement | State | What exists and what is missing |
|---|---|---|
| Terrain, vegetation, water, roads, caves, varied areas | mostly done | in the game: island, mountains, river with bridges, roads, forest, cave; no lakes or waterfalls (F1) |
| Furnished buildings, castles, mines, crypts, ruins | partly | three house types, a ruin, a crypt, a watchtower, a castle ([E39](EXPERIMENTS.en.md)) and a mine ([E40](EXPERIMENTS.en.md)); no tavern or storehouse (F3) |
| WayNet and freepoints for daily activities | partly | connected WayNet; freepoints for roaming, talking, standing and gathering; none for sleeping, sitting, working, guarding (F6) |
| Beds, chairs, benches, tables, hearths, anvils | mostly done | the furniture in houses works in the game (32 of 32, [E33](EXPERIMENTS.en.md)); forge, anvil, cauldron and alchemy table work on the island of seed 85 ([E36](EXPERIMENTS.en.md), F5, F16) |
| Doors, gates, ladders, levers, mechanisms | partly | house doors and a hidden wall with a plate work on the island ([E34](EXPERIMENTS.en.md)); a ladder leads up a watchtower ([E38](EXPERIMENTS.en.md)); a lever raises the grille of the castle gate ([E39](EXPERIMENTS.en.md), F16) |
| Chests with contents and locks | done | contents depend on the place, locks, lockpicks; on the island of seed 84 the character opened and emptied 15 of 15 chests with the lockpicks it found ([E35](EXPERIMENTS.en.md), F17) |
| Items to pick up | first version done | 66 of 66 picked up in the game; weapons and potions only in chests (F17) |
| Treasure, secret rooms, rewards for exploring | first version done | a hidden chamber, a summit and stashes; reached in the game ([E34](EXPERIMENTS.en.md), F18) |
| Placement that follows the purpose of a place | partly | rooms have furniture sets; items and workshops are not covered (F5, F17) |
| Light, collisions, portals, compilation | technically done | checked in every trial; the look of the light is still being improved |
| Sound | partly | ambient sounds exist, no music zones (F19) |
| Triggers and cameras | planned | the commands exist in 1.0, the generator does not use them (F6, F16) |
| Density, loot value and secrets set by the agent | partly | parameters `items`, `loot_value`, `locked_chests`, `secrets`, `furnishing`, `doors`; no exact placement by meaning yet (F20) |
| Precise placement by the agent | partly | single edit commands exist; no placement by meaning, such as "a sword on the table in the smithy" (F20) |
| Runs in plain Gothic II | confirmed for the current island | has to be repeated once mechanisms and loot are added |

**The script layer.** Daedalus NPCs, dialogs, quests and routines are outside the generator. WorldBuilder prepares the place for them: named waypoints and freepoints, empty spawn points, a description of the locations in the `.zbwb` file. Items and mechanisms use instances and functions that are already in the game scripts. A new, unique key or story item needs a script, so it belongs to that layer; the secrets of F18 must work without it.

## Priorities and acceptance criteria

Priority: **P1** needed for the acceptance island, **P2** full 1.5 scope, **P3** valuable but last. "In game" means evidence in Gothic II NotR on a test copy. Unless stated otherwise, a criterion applies to 10 consecutive seeds, not one chosen seed.

| F | Prio | Depends on | Acceptance criteria |
|---|---|---|---|
| **1. Terrain** | P1 | stage 1 | 0 open edges except the outer border; roads ≤ 18° along 95% of their length; ≥ 90% of land without a grass–rock edge that lacks a transition material; rivers end in the sea or a lake; byte-identical result for the same seed; compiles in game |
| **2. Placement** | P1 | F1, library | 0 objects on roads, in water or in buildings; spacing and slopes within the library's p5–p95; 0 trunks floating above ground; 3,000 objects as one revision |
| **3. Buildings and underground** | P1 | F1 | 100% of planned sectors created by the compiler; the character can reach every room in game; at least: house, tavern, storehouse, tower, wall with gate, castle, port, cave, mine, crypt |
| **4. Models** | P2 | – | 10 object types as MRM, visible in game, with collision and without the source file; UV stretch ≤ 2×; MRM included by `mod_build` |
| **5. Furnishing** | P1 | F3, `ZS_POS` nodes in the API | 100% of interactive objects have a free place of use; use confirmed in game for a bed, chest, bench, stove and door; no furniture cuts a passage |
| **6. WayNet and logic** | P1 | F3, F5 | one connected graph; ≥ 98% of edges walkable in game; an NPC with a routine reaches its bed and workplace; repair removes every error-level finding on a copy damaged on purpose; a trigger and a camera from the plan work in game |
| **7. Rebuilding** | P2 | stage 1 | window, door, storey and cellar added to 5 buildings from each NotR world; other sectors unchanged; `undo` restores the state |
| **8. Moving fragments** | P2 | F7 | a fragment with an NPC, chest, trigger and mover works in the new world; the list of missing dependencies is complete; no gaps at the join |
| **9. Variants** | P2 | stage 1, F2 | 4 states from one seed; returning to the original state gives an identical plan; ruin and winter walkable in game |
| **10. Diagnostics** | P2 | F6 | a set of 30 worlds broken on purpose: ≥ 95% detected, 0 false error-level alarms in the NotR worlds; repairs do not damage other places |
| **11. Optimisation** | P2 | F1, F3 | budget report per region; merging and hiding change ≤ 1% of pixels; frame time measured before and after (needs in-game measurement) |
| **12. Brushes** | P2 | stage 1, plug-in command | stroke preview ≤ 100 ms; one `undo` per stroke; committed with one compilation |
| **13. History** | P2 | element ownership | difference of two world versions by node and tile; restoring one fragment leaves the rest alone; also works for objects and WayNet |
| **14. Design** | P3 | F3, F6 | the layout meets given goals (time to reach, number of ways to a goal, ambush places, viewpoints), measured in the plan and confirmed by walking in game |
| **15. DevBridge** | P2 | F6 | the same routes executed by both runners; a report naming the place and node; at least one automatic fix confirmed by a repeated test |
| **16. Interaction and mechanisms** | P1 | F3, F5 | a door in every house, a gate, a ladder and a lever that drives a moving element work in the game; use of every kind of object (bed, chair, bench, stove, anvil, cauldron, alchemy table) confirmed in the game; 0 dummies: an interactive model always has the right class |
| **17. Loot** | P1 | F5, instances from the game scripts | items lie on the ground or on furniture (0 floating, 0 inside a wall) and can be picked up in the game; the contents of chests and shelves follow from the kind of place; the share of locked chests and the loot value are within p5–p95 of the library or the agent's settings; a lock opens with the given combination; every instance exists in `GOTHIC.DAT` |
| **18. Secrets and exploration** | P1 | F16, F17 | at least 5 secrets of 3 kinds on the island (hidden room with a mechanism, hard-to-reach place, buried or hidden treasure); each reachable in the game and not visible from the main road; the reward grows with the difficulty of getting there |
| **19. Atmosphere** | P2 | F1, F3 | music zones, sounds and their time of day fit the kind of place; no silence longer than 60 s on the way between locations |
| **20. Control by the agent** | P1 | F16–F18 | the specification takes the density of furniture and items, the loot value and the number of secrets, and the result is within ±10% of the requested values; a command that places by meaning (room, furniture, wall); elements placed by hand survive a new generation |
| **Library** | P1 | – | an index of 6 worlds in ≤ 10 min on a weak computer; no geometry in the result (tested); works without an index on defaults |

## 1.5 acceptance

State on 2026-12-29: the second trial was completed and the technical part is met ([E27](EXPERIMENTS.en.md)). The look does not match the original yet; since 2026-12-29 it is judged by testing (screenshots next to original locations and independent agents), not by the owner.

An independent agent gets the finished package, the documentation and a one-sentence task. Conditions:

1. A new island with a port, settlement, roads, interiors, forest and underground is created, without manual modelling and without code written by the agent beyond API commands.
2. Validation levels 1–3 pass without errors; ≥ 98% of routes are walkable in game.
3. The world works in an **ordinary** Gothic II NotR installation without the ZenBridge plug-in: loading, walking the main route, saving and loading the game.
4. The player can explore the island normally: opens chests and locks, collects items, walks through doors, operates mechanisms, uses furniture and workshops, and finds at least 5 secrets (F16–F18). Each of these is checked in the plain game.
5. A person judges its look next to original locations. A clean compilation does not replace that judgement.

## Demo world

[WorldBuilder Demo Island](DEMO_ISLAND.en.md) (seed 11) remains the main demo island. When the roadmap is done, one final version is made from it with everything the generator can do, without manual fixes; no more intermediate versions are prepared. It must meet the acceptance conditions above and the [conditions of the final version](DEMO_ISLAND.en.md#the-final-version). It is released with 1.5 as an optional, standalone mod, and the earlier versions are kept for comparison. The sea only outside the land is done in generator 9 (E24). Next tasks from the review of demo-1: holes in the world, richer architecture and surroundings.

## Estimated time

An estimate of 2026-12-30, not a deadline. It is based on the pace of stages 0–3 and on game tests running one after another on a single computer that works almost without a break. The work starts after RC2 is released.

| Scope | Before this addition | Now |
|---|---|---|
| Playable island (all P1) | about a week | 2–3 weeks |
| Full roadmap (P1–P3) | 2–4 weeks | 4–7 weeks |

The least certain parts are the look, the mechanisms (trigger–mover chains) and checking the use of objects in the game, for which there is no tool yet. Next in order: ownership of elements, F16, F17, F20, F18, with the castle and the mine alongside.

## Risks

| Risk | Likelihood | Effect | Response |
|---|---|---|---|
| The result is correct but dull or "boxy" | high | fails human judgement | show frames to the owner early; shape detail (beams, plinths, irregularity) and transition materials before more building types |
| The character or an NPC gets stuck although the plan is clear | high | unplayable interiors | the E5 track in the regression; generator constants come from measurement, not assumption |
| Brush preview needs changes to the running game's mesh | medium | F12 without a live preview | a technical trial at the start of stage 6; fallback: 2D overlay |
| Large worlds compile too slowly for iteration | high | slow work | build locations in a small world and attach them at the end; `lighting=none` while iterating |
| The author's own elements overwritten by regeneration | medium | lost work | ownership and detaching of elements from stage 1 |
| Rights to assets (index, mods, fragments) | medium | cannot publish | local index only, no geometry, a warning when moving from other people's worlds |
| Scope growth | high | no release | P1 completes the acceptance island; P2 and P3 do not block stage 8 if the owner decides so |
| One game copy and one weak computer | certain | tests queue up | plan tests without the game in CI; in game only what cannot be checked otherwise |

## Out of scope for 1.5

- Training our own language model, and mandatory paid services.
- Generating Daedalus story scripts beyond what objects need to work.
- External generator plug-ins with third-party code.
- Gothic I.
