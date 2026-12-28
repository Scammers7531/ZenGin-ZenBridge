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

## Not checked

- running the world in the ordinary game without the plug-in, saving and loading the game;
- NPCs with routines, combat, dialogues, using furniture;
- brush preview in the engine, and frame time;
- a person's judgement of the look.
