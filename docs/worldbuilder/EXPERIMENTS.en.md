# WorldBuilder: experiment results (stage 1)

[Polish version](EXPERIMENTS.md) (authoritative) · [Feasibility](FEASIBILITY.en.md) · [Architecture](ARCHITECTURE.en.md) · [Code](../../research/worldbuilder)

Date: 27–28 December 2026. Computer: two threads, 3.8 GB RAM, Windows 10. Game: a test copy of Gothic II NotR with the plug-in from this branch. The original installation, `main` and RC1 were not changed.

**How to read this:** "in game" means a result from the original engine. Raw results (`result.json`, frames) stay locally in `build/worldbuilder/` and are not in the repository, because frames contain game assets.

## Summary

| Trial | Question | Answer |
|---|---|---|
| E1 | Do the game's worlds yield numeric rules? | **Yes**, all 6, in 15–108 s per world |
| E2 | Does a whole island from a seed compile, and can it be walked? | **Yes**: all sectors; walks in the table below |
| E5 | How much room does the character need? | 60 cm width, 180 cm height, stairs up to 30.5° when climbing |
| E6 | Can our own model be an ordinary object? | **Yes**, the engine makes the `.MRM` itself |
| E7 | Can a window be cut in an original world? | **Yes**, 38/38 sectors kept |
| E8 | Can a building be moved between worlds? | **Yes** for a simple hut; dependencies not checked |
| E9 | Can variants come from one seed? | **Yes**, 4 states, 16/16 sectors |
| E10 | How does compile time grow? | 38 s for 18,000 and 219 s for 100,000 triangles |
| E11–E13 | WayNet, brushes, history | WayNet connected; brushes need an index; differences work |

## E1. Knowledge library

`e1_knowledge.py` reads a world through the public API, analyses the mesh and stores statistics only.

| World | Polygons | Reading + export + analysis |
|---|---|---|
| OLDWORLD (NotR) | 86,927 | 26 s |
| DRAGONISLAND (Irdorath) | 79,995 | 15 s |
| ADDONWORLD | 316,430 | 65 s |
| NEWWORLD (NotR) | 461,283 | 97 s |

The first version took 9 minutes to read OLDWORLD, because `get_waypoint` exports the whole network on every call. `waynet_export` solved it.

The most interesting findings: much of the "forest" in NEWWORLD is flat walls with a tree texture in the world mesh (1.3 million m² of one material), and some furniture regularly occurs together, such as books with a fireplace and a carpet with an armchair.

## E2. An island from one seed

`e2_island.py --seed N`: plan → mesh import → one transaction for objects and WayNet → compilation with `low` lighting → save → reopen → 13 frames → the character walks from the settlement to every room.

A plan has about 13,900 faces, 2,300 objects and 115 waypoints. It takes about 105–130 s to make, and compilation with light takes about 40–50 s.

| Run | Sectors | Routes | Notes |
|---|---|---|---|
| seed 11, commit `77f8bd8` | 24/24 | **24/24** | 0 repeated orders |
| seed 12, same code | 22/22 | 19/22 | 3 stops 97–99 cm from the point with a 95 cm threshold; the same points passed in other routes |
| seed 12, 110 cm threshold | 22/22 | 21/22 | the character gets stuck in a room of house 0 |
| seed 13, new | 20/20 | 14/19 | the road ended inside the chapel; a step in the floor at the cave fork |
| **final code `1d55edd`:** seed 11 | 24/24 | **24/24** | |
| seed 12 | 22/22 | 20/22 | the same room of house 0 |
| seed 13 | 20/20 | **20/20** | both faults fixed |
| seed 14, first time | 24/24 | 23/24 | the way to the cellar of house 3 |

**Final result: 90/90 sectors and 87/90 routes over four seeds** (97%). The three remaining failures are stops in furnished rooms. In seed 12 the same places are sometimes passable and sometimes not, so the clearance between furniture is at the edge of what the engine tolerates. The cause is not fully established; the 1.5 acceptance threshold (98%) is not met yet.

Seed 13 showed why the criteria require many seeds: neither fault was visible on seed 11, which was used for tuning.

The island was not right the first time. Successive full runs of seed 11 had 0, 11, 11, 3, 13, 22, 3 and 24 successful routes out of 24. Both results of 3 were faults of the measurement, not of the map: once the movement order froze the character (E5), and once a 55 cm threshold was stricter than the engine's accuracy. The fixes came from observations in the engine:

| Fault | How it was found | Fix |
|---|---|---|
| the character fell below the terrain in the middle of the settlement | walks | the point lay exactly on a mesh vertex; shifted by 3 cm |
| a hole of about 1 cm where roads meet | watertightness test | do not discard slivers after cutting |
| a road leading into the middle of the chapel | walks, seed 13 | the road ends in front of the door and goes around the building |
| a step at the cave fork | walks, seed 13 | floor level blended from neighbouring tunnels |
| a road of crosswise stripes | frame | UV along the road |
| the mound buried the cave entrance | frame | a mask in front of the portal |
| a bright gap at the cave threshold | frame | check that the rectangle fits inside the section |
| cave above the terrain | plan validation | the terrain adapts to the underground |
| `save_world` refused the world | save verification | no `on` field for static lights |
| stairs that cannot be climbed | walks, then E5 | a slope of 29° instead of 36–45° |
| furniture on the way to the stairs | walks | furniture is placed only if passages stay connected |
| corners cut on landings | walks | deeper landings; routes also checked from the stopping place |
| zero bounding boxes of objects | E11 | the plan supplies `bbox` |

## E5. How much room the character needs

A measuring track with 24 stations, two attempts each way. Results were fully repeatable (2/2 or 0/2).

| Station | Passes | Does not pass |
|---|---|---|
| width 60–160 cm | all | – |
| height | from 180 cm | 170 cm |
| stairs up (rise/tread) | 15/28, 20/34, 20/40 (up to 30.5°) | 20/28, 20/24, 20/20, 25/28, 30/28, 40/28 (from 35.5°) |
| stairs down | all | – |

**A note on method.** The first three runs were worthless: exactly every second attempt succeeded, whatever the width. The movement order was to blame. Without turning first, the character runs in an arc of about 1.5 m, and the `EV_TURNTOPOS` and `EV_SETWALKMODE` messages froze it in place. Setting the heading directly (`turn_first`) worked: 24/24 on an empty plane, with up to 26 cm of deviation. The 30.5–35.5° limit applies to the `EV_GOTOPOS` order; a player on the keyboard may have a different one.

## E6. A procedural model as a world object

The 1.0 documentation says an ordinary object needs `.MRM`, while the program makes only `.MSH`. The trial: a well from `props.py` (116 triangles) → `geometry_export_3ds` → a file in `_work/Data/Meshes`.

- Without the file, the object is empty (control).
- With the `.3DS` file, the engine itself created `ZBWB_WELL.MRM` (9,857 B), and the object is visible and has collision.
- After removing the `.3DS` and restarting the game, the `.MRM` alone works the same.

Conclusion: the pipeline "generator → 3DS → MRM → mod package" does not need our own MRM writer.

## E7. A window in an existing building

The algorithm searched 86,927 faces of OLDWORLD for a solid wall between a sector and the outside. It found 2 places, 1 of them with free space on both sides (sector `HGN1`). After cutting a 100 × 110 cm opening and compiling:

- 38/38 sectors were kept, and `HGN1` has 4 portal faces instead of 2;
- a ray from inside reaches 1,746 cm instead of 50 cm; the frames show the courtyard from the room and the room from the courtyard;
- `undo` closes the wall. The whole run took 5.5 minutes.

The small number of places is a limitation: few walls meet the condition of a solid, flat wall. F7 needs a variant for uneven walls.

## E8. Moving a building

A hut with sector `NCLO01` (264 faces, 3 objects) went into a new world with its materials and portals; the sector was created by the compilation. There is a visible **gap at ground level**, because joining with the terrain does not exist yet. The fragment had no waypoints, triggers or interactive objects, so dependencies **were not checked**.

## E9. Variants

One house in four states: whole, abandoned (no furniture, overgrown), ruined (no roof, broken walls, the cellar still a sector) and winter. Result: 16/16 sectors and 11/11 checks, including walking down into the ruin's cellar. The ruin and the whole house share a seed, so rebuilding means changing one parameter.

## E10. How compilation scales

Terrain only, `low` lighting, no parallel load.

| Triangles | Generating | Preparing | Engine compilation | Light | BSP nodes |
|---|---|---|---|---|---|
| 18,432 | 11 s | 11 s | 23 s (with game start) | 4 s | 3,499 |
| 51,200 | 40 s | 47 s | 26 s | 9 s | 7,445 |
| 100,352 | 90 s | 76 s | 127 s | 13 s | 8,191 |

For the middle terrain, half of the time is **our** Python (mostly closing T-junctions), not the engine, so there is something to speed up. At 100,000 triangles the tree stopped at 8,191 nodes and compilation took five times longer. **Hypothesis:** the engine limits the tree's depth, and larger leaves cost more.

## E11–E13. WayNet, brushes, history

- **E11:** the generated WayNet (114 points) is one connected graph. The existing `suggest_waypoints` proposes 78 points for a 60 × 60 m area in 0.3 s, and `navigation_analysis` takes 0.2 s. `diagnose_world` reported no problems.
- **E12:** one brush stroke through the current commands takes **20 s**. The same change with a vertex index: 2 ms for 18,000 and 6.5 ms for 74,000 faces (`move_vertices`: 16 s and 414 s). A preview in the engine was not studied.
- **E13:** comparing two versions of a terrain found 5 changed tiles out of 256 in 3 s, and restoring selected ones left the other changes alone.

Trials E5–E9 ran on earlier commits of the same branch. Only the island and cave generator and the walking test threshold changed after them.

## E14. Material transitions in the original worlds

Material borders were measured in NEWWORLD, OLDWORLD and ADDONWORLD. The engine does not blend textures; 22–41% of border length uses **separate transition textures** with one material on the top edge and the other on the bottom. V crosses the strip exactly once, U runs along the border.

| Border | Strip texture | Strip width (V) | Repeat along (U) |
|---|---|---|---|
| grass – sand | `NW_NATURE_SEESTRAND_01` | about 900 | about 670 |
| grass – forest floor | `NW_NATURE_WALDBODEN_TRANS_01` | about 360 (140–580) | about 430 |
| grass – rock | `NW_NATURE_STEIN_02` | about 1100 | about 1020 |
| gravel – grass | `NW_NATURE_TRANS_KIES_WALDBODEN_01` | about 960 | about 975 |
| sand – seabed | `NW_NATURE_SEESTRAND_TRANS_BODEN_01` | about 880 | about 610 |

The first generator chose a material per whole triangle, which caused the hard edges the owner reported. A border is now a smooth isoline, triangles are cut on both edges of the strip, and grass separates materials that share no transition texture. A test checks that grass never touches sand or forest floor directly and that the ground area does not change. Viewed in the engine on seeds 31 and 35.

## E15. Building proportions

62 residential sectors of NEWWORLD were measured: 49 have one storey, a typical interior is 7–9 × 9–11.5 m, doors are 160 × 240, and the whole world has 18 open windows (the rest are models and textures).

| Type | Eaves above floor | Ridge above floor | Example |
|---|---|---|---|
| hut | 193 | 376 | `GRPWALDHUETTE01` |
| cottage | 258 | 539 | `HAFEN02` |
| farm | 326 | 909–968 | `FARM01`, `GRPBAUER01` |

The `cottage` generator stays within these ranges (tested on 18 houses). Houses stand by the square and the roads, facing them, not on a circle.

## E16. Faces lost by the engine's compiler

On seed 35 there was a hole in the beach although the mesh was complete. The cause: the Gothic II compiler had not put a few faces into **any leaf of the BSP tree**, so the engine does not draw them.

| World | Faces | Lost |
|---|---|---|
| NEWWORLD, ADDONWORLD | 461,283 and 316,430 | 0 |
| islands from seeds 11–35 | 16,000–28,000 | 0–35 |
| small worlds E8, E9 | 600–4,000 | 0 |

After compiling, ZenBridge now adds such faces to the leaves they cross (`bsptree.py`). The rule was checked on every seventh face of a world: in 3,849 cases the chosen leaves always included all those the engine had chosen. After the repair the hole was gone in the game. This concerns every `compile_geometry`, so also **release 1.0.0-rc.1**, which does not have the repair. Whether collisions worked on a lost face was not checked separately.

## E17. The ordinary game without the plug-in, and frame time

`scripts/app/scenario_plain_game.py` builds a mod, removes the plug-in for the trial and reads the game's state from process memory.

- Seed 21: the game crashed at start. The start point lay exactly on a terrain vertex and the character fell under the ground. The generator now keeps the start and waypoints away from edges.
- Seed 22: 5/5, the world works without ZenBridge. Control, OLDWORLD: 5/5.
- Seed 41, built entirely from the panel, after the changes described below the table: 5/5, frame 38–46 ms.

Frame time at the start of island 22 (OLDWORLD: about 33 ms):

| Variant | Frame |
|---|---|
| view distance 22,000 | 100 ms |
| view distance 11,500, as in NEWWORLD | about 70 ms |
| view distance 6,000 | about 35 ms |
| no grass or bushes | about 45 ms |
| no plants | about 11 ms |

So the cost comes from plants and their range, not from the mesh. The generator now uses a view distance of 11,500, and grass and bushes disappear closer (`far_clip_scale` 0.35 and 0.55).

## E18. The new version end to end on unused seeds

- **Seed 36**, `scripts/app/scenario_worldbuilder.py`: 18/18. The same plan in two processes, a single `undo`, recovery after killing the program, saving and reopening, 15/15 walking routes.
- **Seed 41**, the panel in a browser: empty world, plan with a map, building, agreement check, saving and preview. No console errors.

## E19. Bridges, a ruin, a rock cave entrance and the shape of the coast

- **Seed 37:** 21/23. The new rock over the cave entrance cut through the passage and the character could not get in. A generator test now checks that the passage is clear on 12 seeds.
- **Seed 40**, after the fix: 24/24, all 16 routes without repeating an order, including 22 legs from the settlement over the bridge to the ruin's cellar.
- **Plans for seeds 38, 39 and 40:** no problems, one bridge on each (13.7–14.8 m). Before, the river always ran north and lay on no route.

## E20. Freepoints, saving and loading the game

Measured in NEWWORLD: 1554 `FP_ROAM` (median 321 from a waypoint), 225 `FP_STAND`, 138 `FP_SMALLTALK` in pairs about 170 apart, points about 20 above the ground. The generator follows this with pairs by the square, places by doors, gathering spots behind houses and 4 camps with 4 `FP_ROAM` each.

The world from seed 46, `scripts/app/scenario_world_life.py`: 9/9.

- **Monsters:** wolves spawned in 3 camps walked between 2–3 `FP_ROAM` for 90 s and stayed within 310. Before, they stood still, because the freepoints had their box at (0, 0, 0) and the engine searches by box.
- **Saving and loading** (engine functions called through the plug-in): the world, player, 1250 objects, NPCs, mesh and hour agree.
- **Spawning after compilation:** compiling geometry switched off NPC spawning in the same game process. `engine_npc_spawn` now switches it on.
- Human NPCs with a daily routine were not checked: the routine lives in the game's scripts and names waypoints of the original worlds.

## E21. The island from seed 11 as a standalone mod

- **A buried house.** First version: 16/19 routes. The mound over the cave was made after the roads and houses and covered them. Its zone is now kept clear, and the plan itself reports buried doors and roads that are too steep (negative control: detected).
- **Offline backend crash.** `changeset_apply` crashed in 48 of 224 trials when an `add` operation lacked the `parent` and `visual` fields. The plan now provides them: 161 of 161 trials without a crash. The fix in the C++ code is written but **not built** yet.
- **Result:** 19/20 routes; the twentieth, to the ruin's cellar, passed 3 out of 3 times when repeated.
- **The ZIP** unpacked into the game copy, without the plug-in: the world loads, a frame takes about 47 ms, the menu starts. Clicking "New game" in the menu and the GothicStarter window itself were not checked.

## E22. Doors and windows in existing buildings

`wb_openings` searches for places, `wb_cut_opening` cuts the opening in the workshop, and `compile_geometry` stores it as one revision.

- **Coverage in OLDWORLD:** places for a window in 27 of 38 rooms and for a door in 16 (including between rooms). The first trial (E7) found 2 places in the whole world. The numbers were taken before two conditions were added: an unobstructed passage, and rejecting walls below ground.
- **In game** (`scripts/app/scenario_rebuild.py`): 14/14. A door in the castle room `HH1` and a window in `EG2`, all rooms kept, the character walked through the door both ways, `undo` restores the building.
- **What the trials taught:** a point's sector must not be read from its BSP leaf, which confuses the outside with a cellar below it; the first door was blocked by a shelf.
- Storeys, cellars and extensions do not exist yet. NEWWORLD and ADDONWORLD were not checked.

## E23. The hour in the engine

Since version 1.0 `engine_set_time` always set a time around midnight: it passed the number of hours, while the engine counts 250,000 units per hour. Reading back in the same wrong unit confirmed success. After the fix, 12:00 shows daylight in the picture. **Release 1.0.0-rc.1 has this bug.**

## E24. The sea only where the ground reaches the water

The sea surface used to lie under the whole island. Where it cut through a cellar, the compiler assigned the **whole sea** to that cellar's sector (`S:H0K_ZB_SEA`). From the shore only the seabed was visible, and the water appeared in the cellar. Generator 9 places the sea only on cells where the ground goes down to its level, and the river between its banks. `wb_check` reports water that belongs to a room (`water_in_room`).

`scripts/app/scenario_sea.py` compares, in the game, a world of the older generator with the new one from the same seed:

| Seed | Sea before | Sea after | Character below ground before / after | Result |
|---|---|---|---|---|
| 11 (demo-1) | in the cellar of house 0 | outside | 0 / 0 of 150 points | 5/5 |
| 46 | outside | outside | 0 / 0 of 150 points | 5/5 |

- **Full run on the unused seed 52** (`scenario_worldbuilder.py`): 18/18, including 19/19 routes and session recovery after killing the program, with the data directory lock on.
- **Confirmed:** in the demo-1 frames the shore shows only the seabed; after the fix it shows the sea.
- **Not reproduced:** an earlier trial, whose results were not kept, suggested that the surface under the land holds the character below the ground (26 of 40 points). In both old worlds above it never happened, so we do not list it as an effect of the surface.
- **Holes in the world** reported by the owner: the exposed seabed fits the description, but this is a **hypothesis** until the next walk.

## E25. Moving a building as a command

`wb_fragment` cuts a room out of another world with its building, objects and WayNet, and `wb_transplant` places it in the open world as one revision and fits the ground to it. This continues trial E8, which left a gap at the ground.

`scripts/app/scenario_transplant.py`, huts from OLDWORLD (`NCLO01`) and NEWWORLD (`GRPWALDHUETTE01`), 13/13 each:

- the room is added and the others stay; the ground has no holes; the character walks in;
- the NEWWORLD hut brings 19 objects, including a door, 3 interactive objects and 5 lights, and its waypoints;
- an occupied place and a second copy of the same room are refused; one `undo` restores the world.

NPCs, triggers, movers and buildings with several rooms were not checked.

## E26. Floating pieces of mountains and the route to the ruin

**Mountains.** In a demo-2 frame, torn-off pieces of mountains hung above the horizon although the mesh is complete. The engine does not draw terrain beyond the fog, and the generator set the fog range to 14,000 for an island with a radius of 15,500. The same world and view with other ranges:

| Fog range | Mountains on the far side | Frame at the start, ordinary game |
|---|---|---|
| 14,000 | floating pieces | 37 ms |
| 20,000 | single scraps | – |
| 30,000 (generator 10) | whole | 36–37 ms |
| 45,000 | whole | 38–39 ms |

At 30,000 the fog ends before the edge of the sea for every allowed radius; the edge is not visible in 8 directions from the shore. NEWWORLD, OLDWORLD and ADDONWORLD use 10,000–11,000, and the open island of Irdorath 80,000. Frame time was measured only at the start point. Next to the sea (E24), this is the second candidate for the "holes in the world" reported by the owner; only a walk will confirm it.

**Ruin.** The way down to the cellar failed in demo-1 and demo-3, and in 2 of 6 repeats. The test was at fault, not the stairs: `wb_playtest` did not turn the character on the spot on the route to the ruin, so it ran in an arc (E5) into a wall. After the fix: **10/10 without repeated orders** on the same demo-3 file.

**Package demo-3** (exactly this ZIP, the ordinary game without the plug-in): 5/5. Routes: 19/20 before the test was fixed; the missing one then passed 10/10. The full set of 20 routes was not repeated after the fix.

## E27. Trial by an independent agent: not completed

An agent with no knowledge of the code got a trial package, its documentation and the task "build a new island". It chose seed 7301 itself (`radius` 16,500, `peak` 6000, 9 houses).

| Stage | Result |
|---|---|
| `wb_plan` | 87 s, no problems; 7 of 9 houses, 1356 objects, 111 waypoints, 17 sectors |
| `wb_apply` (`mid`) | 63 s, 36,638 polygons, 3 of 3 lost faces restored |
| `wb_check`, `refresh_preview` | no problems, preview current |
| saving, routes, screenshots, an own change, the mod | **not done** |

An AI service failure interrupted the agent's session, and the permissions of the environment did not allow the program to be started again. The program reported no error. **The 1.5 acceptance condition is not met**, and `recover_session` was not checked in this trial.

What the trial showed:

- **A map without the river.** `wb_plan_view` painted water by ground height, but the river flows above sea level. The agent concluded that the island had none. The river (141 m) is now on the map and in `report.river`; a test guards this.
- **A straight river.** The corrected map showed the river running in a straight line. On 12 seeds the straight stretches were 55–157 m long. Generator 11 adds bends: on 8 seeds (7301, 11, 46, 52, 62, 63, 64, 67) the longest straight stretch is 26–31 m.
- **Goals crowded next to the settlement.** The smallest distance between the crypt, the ruin and the cave was 31–61 m and is now 70–99 m; the farthest goal lies 113–136 m from the settlement. The road to a goal is up to 143 m long. The settlement is still built in the south, and the mountains and the north have no goals.

Generator 11: 8 plans without problems, and in the game the unused seed 68 passed `scenario_worldbuilder.py` 18/18, with 20/20 routes on the first try and session recovery after the program was killed. Demo-3 comes from generator 10.

- **Documentation:** the recipe did not say to save the world right after `wb_check` and did not explain `diagnose_findings`; command counts and the save path were out of date, and the package had links to files it does not contain. Fixed.

### Second trial: completed

A new agent, a corrected package (generator 11), its own seed 2718. Three interruptions caused by the connection to the AI service; the work was resumed from a save.

| Stage | Result |
|---|---|
| plan, `wb_apply`, `wb_check` | no problems, 41,329 polygons, 17 sectors |
| walking in the game | **21/21 routes**, two repeated orders |
| own change | a well, a fire pit, benches and lanterns on the square; 6/6 routes after it |
| final save and mod | `verified`, 0 differences; `mod_build` done |
| ordinary game without the plug-in (checked separately, `scenario_plain_game.py`) | 5/5, frame 38–40 ms |

**The technical part of the acceptance is met.** The main route and saving and loading were not checked in the ordinary game. The agent's judgement of the look: a convincing skeleton, but empty and dark, clearly below Khorinis (compared from memory). Most urgent: black wedges indoors (E29), darkness, empty squares, crypts and camps, cut-off paths, identical house shapes, a mountain without ridges.

## E28. How Piranha Bytes built houses

`research/worldbuilder/e28_architecture.py` measured 104 buildings of NEWWORLD from the outside. The result is statistics and material names, without geometry.

- **A wall texture is a finished bay**, not a repeating pattern: a plinth or moss at the bottom, a beam at the top, sometimes a painted window. Width 200–300 (rural about 400), height equal to one storey.
- **Houses belong to families** and materials are not mixed. A typical house has 8 of them (5 to 11).

| Family | Walls | Roof | Slope | Eaves |
|---|---|---|---|---|
| harbour | `HAFEN_HOLZWAND_01/02`, beams, gable `HAFEN_GIEBEL_01` | `CITY_ROOF_01` | 31° | 258 |
| rural | `BAUERNHAUS_01/03/04` | `MISC_ROOF_01` | 41–46° | 326 |
| town | below `FACHWERKBASEMENT_*`, above `CITY_WALL_03`, `WINDOW_03` | `CITY_ROOF_01` | 28° | 514 |
| rich | below `STRONG_STONEWALL_*`, above `RICH_WALL/WINDOW` | `CITY_ROOF_04` | 41° | 370 and more |

The previous generator mixed families and laid the bays with a random offset. Generator 12 (`facade.py`) divides every wall into a whole number of bays, never puts a painted window where the door is, and adds a two-storey town house. The beach is now a strip along the water; before, every low meadow turned into sand, also between houses. **The mesh test passes; the look in the game has not been judged yet.**

## E29. Black wedges on walls

A stairwell had triangular, black "holes". The mesh was closed (0 open edges) and the BSP tree complete. The cause: when lighting the world, the engine gave a few narrow faces no **lightmap** and draws them with vertex light only, almost black. The world from seed 2718 had 22 of them.

After every full lighting, `lightpatch.py` gives such a face the map of a coplanar neighbour with the same material, if it fits inside the area of that map. Only the map number changes; 22 of 22 were repaired in the saved world. This concerns every `compile_geometry`, so also 1.0.0-rc.1, which does not have the repair. Single small faces without such a neighbour stay dark.

## E31. Comparing a rebuilt map with its original

`library_remake` tells how much of the old surface stayed and how much was remapped, repainted, stitched on, added and removed. The audit of 2026-12-29 (P2) showed that the first version was wrong: it compared UVs as a sorted set and a re-cut face only at its centre.

| Case | Before | After |
|---|---|---|
| the same UVs assigned to other vertices | kept 100% | remapped 100% |
| a triangle enlarged by 80% | kept 100% | kept 56%, stitched 44% |
| a face moved by 30% of its width | kept 100% | kept 70%, stitched 30% |
| a face turned back to front | kept 100% | stitched 100% |
| the sea cut differently | stitched 100% | kept 100% |

Surfaces are now matched one to one by clipping polygons, and UVs are checked at the corners of the common part. Both balances, of the world and of the original, add up to the whole.

- **A check with a known answer** (`e31_remake.py`): OLDWORLD cut again at random, with known changes. The difference is at most 0.1 m² in 4.2 million m² (24.5 m² before the fix of 2026-12-30).
- **Velaya and NEWWORLD:** kept 99.85% (94% before the fix), removed 6,658 m² (436,828), repainted 3,997 m², stitched and new 6,726 m². None of the 1129 tiles of 40 × 40 m is more than 60% rebuilt, and 14 are partly rebuilt. The main techniques are burned versions of existing materials (ground and half-timbered walls) and added camps, not new terrain. Shares are counted from the whole mesh including the sea.
- **Limits:** position within 1 cm, UV within 0.02 of a repeat. A UV shift by whole repeats counts as the same, because the picture does not change.

**Tiles (audit of 2026-12-30, P2).** The whole area of a face went to the tile of its first vertex, so the same mesh with rotated vertices gave different clusters of change. The area of every face, and of every changed part of it, is now cut along the tile borders in 3D, on vertical walls too. The tiles add up to the area of the world.

| Velaya and NEWWORLD | Before | After |
|---|---|---|
| tiles: count / untouched / partly / rebuilt | 914 / 900 / 14 / 0 | 1129 / 1115 / 14 / 0 |
| the same after rotating the vertices of Velaya | 906 / 891 / 15 / 0 | 1129 / 1115 / 14 / 0 |
| tiles changed by the rotation by more than 1 m² | 928 of 941 | 0 of 1163 |
| area in the fullest tile | 67,446 m² | 32,715 m² |
| processor time | 163 s | 186 s (+14%) |
| peak memory | 177 MB | 177 MB |

The shares and areas of the whole world were correct and differ by at most 6 m² in 7.4 million m², so the conclusions about Velaya stand. The number of tiles changed because huge sea faces used to go to a single tile as a whole.

A review of the other statistics found the same kind of error in four places. All are fixed:

- **stitched and new:** a new floor cut into a fan was 25% "new", because one triangle did not touch the old mesh. The whole flat patch now counts;
- **layers:** where two old faces lay in one place, a worse match could take the place of a better one;
- **`library_build`, terrain edge length:** only the first edge of every seventh face was counted (Velaya: median 324, 342 after the rotation). All edges now count: 343;
- **`library_build`, terrain heights:** the whole area of a face went to the band of its average vertex. It is now divided between the 10 m bands.

Library entries made earlier hold the old values of the last two measures; running `library_build` again corrects them. The generator does not use them.

Two approximations remain: an extra vertex on an edge of the old world can change the split between stitched and new, and `library_build` picks the walls next to a house by their average vertex, so they depend on the triangulation. The order of vertices affects neither.

## E32. Using objects in the game

The first measurement of what the player really touches. The plug-in got the commands `engine_hero_use`, `engine_hero_take`, `engine_hero_state` and `engine_mob_spots`: the character carries out the same orders as in the scripts (`AI_UseMob`, `AI_TakeItem`), and the result is read from the engine. Empty test world, `scenario_interactions.py`:

- **14 of 14 kinds of objects work:** bed, chair, bench, throne, stove, cauldron, forge, anvil, grindstone, alchemy table, saw, water pipe, shrine, door.
- **A lever and a stone plate** move a gate (`mob_target` → `zCMover`), in both classes and with and without `rewind`.
- **A chest** opens when unlocked and refuses when locked.

Rules that follow:

| Rule | Source |
|---|---|
| the player can use an object from at most 150 from a free `ZS_POS` point with a clear way to it | game code 0x71DF50 |
| in the originals the same model almost always has the same class, function and required item; the catalogue is in `interactive.py` | measurement of 3 worlds |
| the height of a wall-mounted object follows from its `ZS_POS` point (the character's centre is about 98 above the floor), not from the bottom of the model | lever |
| at a lever or plate the engine waits for the "forward" key; a chair or bed continues by itself | game code 0x71F396 |

## E33. Loot, and two errors that made the furniture dummies

Generator 16 places items (`loot.py`): food on tables, herbs, mushrooms and berries outdoors, chest contents that depend on the place, locks and lockpicks. It is based on a measurement of the originals: about 80% of items are plants, OLDWORLD has about 8 of them per hectare, a chest holds 2.9 kinds of things on average, and a lock usually has 4–6 moves. The model and value of an item come from the user's game scripts.

The island from seed 81 in the game (`scenario_loot.py`): **66 of 66 items picked up, 32 of 32 unlocked objects used, 8 of 8 locked chests refused.** Walking to the furniture is checked separately by `wb_playtest`; here the character starts beside the object.

Before that worked, the trial showed that **in all earlier islands, the demo island included, the furniture did not work**:

1. **Zero states.** `add_object` fills in the class defaults, a changeset does not, so the objects had `state_count` 0: the character sat down and stood up at once. The new plan rule `interactive_without_states` guards this; another one, `interactive_wrong_class`, guards the classes and fields from the catalogue.
2. **Front to back.** The rotation of the parent node was skipped when reading `ZS_POS` points. For 34 of 50 models the point fell on the opposite side, so chests, chairs and stoves faced the wall. After the fix they agree with the engine: 50 of 50.

A world built earlier has to be generated again. A stove needs raw meat, so some lies on the nearest table.

## E34. Doors, secrets and the bridge

Generator 17 places real doors (`doors`, share of houses, 0.6 by default), controls the amount of furniture (`furnishing`, 0–2) and adds secrets (`secrets`, 0–9, 5 by default) of three kinds:

| Kind | How it works |
|---|---|
| hidden chamber | a wall in the crypt sinks under the floor after pressing a plate in a side chamber; the most valuable chest is inside |
| summit | a chest on a height that can be reached on foot |
| stash | items in the open, in a place not visible from the road |

The ways to the secrets come from a path search over the terrain: no water, buildings, fences or slopes above 33°.

**In the game** (`scenario_secrets.py`): seed 82 with 5 secrets 16 of 16 checks, seed 83 with 7 secrets 20 of 20. On seed 82: The hidden wall closes the way, the plate sinks it, the character walks in and opens the chest. It walks to the summit and to 3 of 3 stashes and collects everything in the stashes. `wb_playtest`: 20 of 20 routes, and the character opens the doors itself. The chest on the summit is locked and refuses; E35 describes opening locks.

What the failed trials taught:

| Symptom | Cause | Guard |
|---|---|---|
| the wall stands across the recess after loading | a mover key holds the rotation **inverse** to the object matrix (25 of 25 rotated movers in NEWWORLD); moving world fragments had the same error | rule `mover_first_key` |
| the mover reports the last key but stands still | `cd_static` blocks it against the floor; off in 150 of 150 originals | rule `mover_stuck`; `engine_mover_state` now gives the real `position` |
| the wall moves when touched | `react_to_on_touch`; 2 of 150 originals | rule `mover_stuck` |
| the closed wall is black | a mover has no lightmap | a dynamic light in front of it |
| the character turns back before the passage | a torch on the hidden wall, at head height | nothing hangs on that wall |
| a bridge deck 74 above the road | both abutments share one level, the banks do not | steps down to the ground |
| the character leaves the route | a path across a steep slope | a slope limit in every direction |

## E35. The lockpick and the contents of a chest

The new command `engine_hero_press` presses a player key (`left`, `right`, `up`, `down`, `action`) at the object the character is using. The lock, the lockpicks and the chest window are handled by the unchanged game code. `engine_hero_talent` gives the character a skill in the running game, for trials only.

**Test world** (`scenario_lock.py`): 11 of 11.

- Without a lockpick and without the skill the chest refuses.
- The right key moves the lock one step, a wrong one sends it back to the start and may break the lockpick: the game draws a number from 1 to 100, and the lockpick breaks when it exceeds the dexterity.
- The combination written by the generator (`L` left, `R` right) opens the lock, the lid goes up and all 28 pieces land in the inventory.
- The game ignores a key pressed before the character has knelt down.

The gate trial from E32 was repeated with the real position measured instead of the movement key: 22 of 22, the conclusion stands.

**The whole island of seed 84** (`scenario_treasure.py`): a character with the starting dexterity emptied **15 of 15 chests**, 10 of them locked, including the summit and the hidden chamber. It did not know the combinations: it tried left, and right after a mistake. 19 of 27 lockpicks broke, and all of them came from the open chests of the island. Generator 18 derives the supply from the length of all locks; before, it gave 1.5 per lock and skipped the secret chests. The character started next to every chest, because other trials check the way there. A test command gave it the lockpicking skill; in the game the player has to learn it.

**Holes in the terrain.** The rule `bad_face` stopped the plan of seed 84: a forest border 0.1 mm from a vertex left triangles that the compiler loses. A border closer than 1 unit now passes exactly through the vertex. A test guards against gaps and overlaps and checks the area. Seeds 84–89 have clean plans.

## E36. The smithy and the alchemist's workshop

Generator 19 places a smithy (`smithy`) in the settlement and an alchemy table in one of the stone houses (`alchemy`). Both are on by default in `features`.

**The smithy** is a shed on posts with a forge under the ridge (the model is 383 high), an anvil, a bucket, a grindstone and a table with steel. The game itself runs the forging: the forge turns `ITMISWORDRAW` into `ITMISWORDRAWHOT`, and the anvil takes it and opens the forging menu. The alchemy table with a flask `ITMI_FLASK` opens the brewing menu. The bucket wants a hot blade, so without one it refuses the player.

**Seed 85 in the game** (`scenario_loot.py`): 80 of 80 items picked up, all unlocked objects used, the locked chests and the bucket refuse. `wb_playtest`: 21, 15 and 21 of 21 routes in three walks of one game; the six failures are doors that the test itself had closed.

| Symptom | Cause | Fix |
|---|---|---|
| the cauldron, forge and grindstone refuse | the scoop, steel and blade were too long for any rotation on a table, so the generator skipped them silently | long things lie along the table, and a missing tool goes to the `notes` of the plan |
| the character gets stuck before the cave | waypoints every 700 cut a bend of the road through a rock | a link stays within 110 of the axis of the road |
| the character does not enter houses on the second walk | the test used an open door and so closed it | open doors are left alone |
| the character stands still after using the alchemy table | the game menu waits for a choice | `engine_hero_press` operates the menu, and `engine_hero_state` gives it in the field `menu` |

## E37. The visual class of new 3DS objects

A report from GO3: a world with new `zCVob` objects and `.3DS` models passed ZenBridge validation, but Gothic II stopped at about 52% of loading with an error about `zCMesh` and `zCProgMeshProto`.

**Cause.** When loading a VOb, the engine creates the visual itself from the model name (`zCProgMeshProto` for `.3DS`) and then reads the stored object from the file into its place. ZenBridge up to 1.0.0-rc.2 stored `zCMesh` there. The engine then skips that part of the file and reports `Fault: skipping object-chunk, class from file does not match class from 'objectUseThis', file: zCMesh, obj: zCProgMeshProto`. The rule in the code was marked as a hypothesis, and a test had fixed its wrong version.

**Originals measured.** In NEWWORLD and OLDWORLD all 15,987 `.3DS` models on ordinary objects are `zCProgMeshProto`. Only `zCVobLevelCompo` objects have `zCMesh`. Three mod worlds follow the same rule (The Chronicles of Myrtana, SAMOA, Velaya).

**Reproduction:** a small world with three tables from `add_object`, saved by 1.0.0-rc.2.

| How the game is started | Result |
|---|---|
| without a log | it loads, the error leaves no trace |
| `-zlog:0,s` | it loads, 3 errors in the log |
| `-zlog:5,s` | it stops at an error window on the first object |

This is why the ZenBridge preview, which starts the game without a log, showed nothing. It also closed the error windows of the game itself and only counted them.

**Fix.** The class now follows from the extension and the class of the object, when creating, changing the visual, duplicating and importing. A new mismatch blocks saving; an inherited one is the warning `visual_class_mismatch`, and `repair_world` fixes it. The new command `engine_load_check` loads the world in a game with the log on and returns the engine errors, and `refresh_preview` gives the text of closed windows in `engine_dialogs`.

**Confirmed in the game** (`scenario_visual_class.py`): 7 of 7. A world with new, changed, duplicated and copied objects loads without errors. The old world is detected and loads cleanly after the repair.

**Saving without changes.** OLDWORLD compared with a copy saved by 1.0.0-rc.2, with our own reader without ZenKit: 16,649 of 16,707 objects have identical data, and the mesh and the field numbers are the same. In 58 objects the same value is written differently (true as 1 instead of -1, a grey colour as three numbers instead of one). Besides that, the date and user in the header and the order of the field name table differ.

## E38. Ladders and a watchtower

**Originals.** OLDWORLD and NEWWORLD have no ladders at all, and ADDONWORLD has two (`oCMobLadder`, `LADDER_9.ASC`). The game does have the models `LADDER_2`–`LADDER_10` and human climbing animations. The nodes of the model `LADDER_n` give the rule: the deck lies exactly 100·n above the base, the character grabs the ladder 48.6 in front of its plane and steps off 48.6 behind it.

**A held key.** The trial first sent single presses. When they overlapped, the transition started again; with pauses, the character slid down the rungs and fell while stepping onto the deck. The engine reads the key state in every frame, so `engine_hero_press` now has `hold`: the key is held for the given time, as a player does.

**Test world** (`scenario_ladder.py`): 15 of 15 for decks at 200, 500 and 900. The character grabs the ladder from below, climbs, walks on the deck, grabs it from above and goes down without losing health.

**The tower** (`tower.py`, generator 20): a deck on four posts with `LADDER_5`, a railing, a roof, a chest and a lamp, and an `FP_GUARD` point by the path. It stands in the settlement; places farther from the square and higher up are preferred, and no trees grow within 1000. `wb_playtest` climbs every ladder of the world up and down.

| Seed | Result in the game |
|---|---|
| 90 | 21 of 21 routes, climbing up worked, going down did not: the use order led the character in a 1.5 m arc to the railing |
| 92, after correcting the trial | 22 of 22 routes, up and down both worked, whole scenario 18 of 18 |

The plans of seeds 11, 84, 85, 90, 91 and 92 have no problems. It was not checked whether an NPC with a routine climbs the ladder on its own, so the top of the tower has no waypoint.

## E39. A castle with a lever gate

Generator 21 places a castle (`castle.py`, option `castle`): a 30 × 30 m wall with a walk, battlements and bastions, a gatehouse, stairs up the wall, a courtyard with a well and a shed, and a two-storey keep with a cellar. The rooms have their own sets: hall, kitchen, barracks, the lord's chamber. When there is no room or no road for it, the castle is left out and the plan report says why.

**The pattern in the originals.** In OLDWORLD and NEWWORLD the lever `LEVER_1_OC.MDS` points through `mob_target` to a grille `OC_LOB_GATE_*`, which moves about 210–250 up at a speed of 0.05–0.1 with `GATE_*` sounds. The castle uses the grille `OC_LOB_GATE_SMALL3`, raised by 372, and two levers, outside and in the courtyard. The engine stops a moving element when it collides with the world (E34), so there is a real shaft above the passage.

`wb_playtest` now opens the gate with the lever, as a player does, and leaves an open one alone.

| Seed | Result in the game |
|---|---|
| 92, first version | gate opened, 6 of 7 castle routes; the character fell off the wall walk, 120 wide, at a corner |
| 85, walk 200 wide and denser points | 29 of 29 routes of the whole island, gate and ladder work, `engine_load_check`: `passed` without errors |
| 91, full scenario | 18 of 18, 29 of 29 routes |

The plan test also found a camp placed inside a bastion (seed 5): the square castle was described by one circle, which does not cover the corners. In seeds 84 and 91 the middle of the cellar fell into a pocket closed by barrels, with no way from the stairs; the generator now picks only places reachable from the doors and stairs, in houses too. Seed 104 reported the buried door of a house: it stood in the strip where the ground slopes to the castle level. Generator 22 keeps houses out of the whole levelled area. Seeds 11, 13, 21, 84, 90, 91 and 101–106 (104 after the correction) and 107 and 108 have clean plans.

## E40. A mine

**Measurement.** The gold mine in Jarkendar is a good model: 30 blocks of ore, a median drift width of 4.6 m and height of 2.35 m, usually 2–4 m between blocks, a torch at every second block, and props, barrels, crates and tables around. OLDWORLD has 15 `ORE_GROUND` blocks, mostly in high caves.

Generator 23 digs the mine (`mine.py`, option `mine`) with the same code as the cave: an adit in the hillside, two side drifts and three working faces, 12 blocks of ore in all. A block works only with the pickaxe `ITMW_2H_AXE_L_01`, so a pickaxe and ore nuggets lie at every face. Without a hillside or a road the mine is left out, and the plan report says so.

| Seed | Result in the game |
|---|---|
| 91 | 30 of 30 routes, including the three faces; `engine_load_check`: `passed` without errors |
| 92 | 103 of 103 items picked up, ore used 12 of 12 times, 32 of 32 routes |
| 101, first trial | routes to the mine blocked: a crate added in front of the entrance stood on the road |
| 101, after the correction | 97 of 97 items, 80 of 80 open objects at the first try, 32 of 32 routes; `engine_load_check`: `passed` without errors |
Without a pickaxe in the inventory the ore refused.

**Errors of the trial, not of the world.** `scenario_loot.py` first failed the ladder, the levers and the beds. The sleep menu opens late and blocked the next object, and a character getting up from a bed lost the order. The trial now closes the menu and repeats a failed use at most once; repeats are in the result. The anvil refused because the game gives the hot steel only when the character steps back from the forge (state 1 → 0); the trial left too early.

**A castle closer than 82 m pushed out the settlement.** On seed 91 the smithy disappeared because of the wide strip without buildings. The castle now picks farther places. The plans of ten seeds (5, 11, 84, 85, 91, 92, 101–104) have no problems, and each has a mine, a smithy and a tower. A settlement by the shore could not fit all houses around the square (seeds 5, 11, 85 and 102); when there is no room it now grows along the roads, and seeds 5, 11 and 85 have all of them.

## Not checked

- NPCs with routines, combat, dialogues;
- brush preview in the engine;
- a person's judgement of the look after the E14–E15 changes (the owner's first review concerned an earlier version).
