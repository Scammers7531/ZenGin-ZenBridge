# WorldBuilder: feasibility report (ZenBridge 1.5, stage 1)

[Polish version](FEASIBILITY.md) (authoritative) · [Architecture](ARCHITECTURE.en.md) · [Roadmap](ROADMAP.en.md) · [Experiments](EXPERIMENTS.en.md)

Date: 2026-12-28. Branch `development/1.5-worldbuilder`, based on `9d81d24` (after RC1). Scope: [issue #1](https://github.com/Scammers7531/ZenGin-ZenBridge/issues/1).

## Conclusion

**WorldBuilder is feasible across the whole vision.** None of the 15 features turned out to be technically impossible. From one seed, experimental code generated an island with a settlement, port, roads, furnished houses, crypt, cave, forest and WayNet. The original engine compiled it for four seeds (90/90 sectors), and the character walked 87 of 90 routes in game.

**This is not a finished feature yet.** What exists is a prototype in `research/worldbuilder`, not program commands. Three things remain open and could change the plan:

1. **Artistic quality.** Locations are correct and have the game's mood, but shapes are simple and transitions between materials are sharp. No person has judged them.
2. **Live brush preview** needs changes to the mesh of the running game. This was not tested.
3. **The ordinary game without the plug-in.** The world ran only in the test copy with the ZenBridge plug-in. The ZEN file contains nothing that would need it, but that is a **hypothesis**, not a result.

**Since the report:** the `wb_*` commands are in the program, and the world from seed 22 runs in the ordinary game without the plug-in [E17]. Saving and loading the game was checked through the plug-in [E20]. After the owner's first review, material transitions and building proportions were corrected [E14, E15]. The rest of the report describes the state at stage 1.

**Added since the report (as of 2026-12-29):**

| F | Added, with evidence from the game | Still missing |
|---|---|---|
| 1 | transition strips, bays, bridges [E14, E19]; sea only outside the land [E24] | lakes, waterfalls |
| 3 | houses in measured proportions, a ruin with a cellar [E15, E19] | castles, mines, walls with a gate, richer shapes |
| 6 | freepoints and camps, used by monsters [E20] | NPC routines, triggers and cameras from the plan |
| 7 | doors and windows as commands [E22] | storeys, cellars, extensions |
| 8 | a building with its objects and WayNet as a command, no gaps at the ground [E25] | NPCs, triggers, movers, several rooms |
| 10 | repair of faces lost by the compiler [E16] | repair of existing worlds, a set of broken worlds |
| 11 | frame-time measurement and plant view range [E17] | occluders, LOD, budget report |

Features 2, 4, 5, 9, 12, 13, 14 and 15 stand where the table below puts them.

## Rating scale

- **confirmed**: works in the prototype and was checked in game or on real worlds;
- **partly**: the hardest part was checked, the rest is known work;
- **analysis**: judged from code, documentation and existing features, without a trial.

## Feature ratings

| F | Feature | Rating | What was shown | What remains |
|---|---|---|---|---|
| 1 | Terrain | **confirmed** | island, mountains, cliff, beaches, river bed, roads of exact width; up to 100,000 triangles compiled in game [E2, E10] | bridges, lakes, waterfalls, transition materials, more natural cliffs |
| 2 | Placement | **confirmed** | about 2,200 plants and rocks with spacing, slope, zones, and avoidance of roads and buildings [E2] | collision on triangles instead of boxes; composition (clearings, clusters, dead trees) |
| 3 | Buildings, underground | **confirmed** | houses with storeys, cellar, windows and stairs, a crypt, a forked cave, a pier; 90/90 sectors over 4 seeds [E2] | more types, slanted walls, castles, mines; richer shapes |
| 4 | 3D models | **confirmed** | a well with UV; the engine itself turns `.3DS` into `.MRM`, which works without the source and has collision [E6] | animated and interactive objects (MDS/MDL) need separate research |
| 5 | Furnishing | **confirmed** | furniture with a free `ZS_POS` point of use; passages kept except for 3 of 90 routes [E2] | more clearance around furniture; use confirmed in game; `ZS_POS` nodes in the API; more styles |
| 6 | WayNet, freepoints, logic | **partly** | one connected graph, routes in rooms, walks in game [E2, E11] | freepoints, NPC routines, triggers and cameras from the plan; 1.0 already has commands for them |
| 7 | Rebuilding | **confirmed** for a window | a window in an OLDWORLD wall at a place found by the algorithm, with a reveal and portal; 38/38 sectors kept [E7] | doors, storeys, cellars; uneven walls: the algorithm found only 2 places in the whole world |
| 8 | Moving fragments | **partly** | a hut from OLDWORLD with its sector, materials and objects in a new world [E8] | joining with terrain (a visible gap), trigger chains, NPCs, the fragment's WayNet |
| 9 | Variants | **confirmed** | whole, abandoned, ruined and winter states from one seed [E9] | gradual decay, plants on walls, variants of a whole settlement |
| 10 | Diagnostics | **partly** | plan validation found 3 kinds of real errors; `diagnose_world` and `geometry_validate` exist | geometry repair in existing worlds, a set of worlds broken on purpose |
| 11 | Optimisation | **partly** | merging the sea bed cut terrain from 18,400 to 9,600 triangles; compile cost measured [E10] | frame-time measurement, `GHOSTOCCLUDER` occluders, LOD |
| 12 | Brushes | **partly** | a workshop change in 2–7 ms with an index instead of 16–414 s [E12]; `pick` exists | live preview in the engine, interface |
| 13 | History | **partly** | difference and restore of selected mesh tiles [E13]; `compare_with` exists for objects | joining the two, a GUI view |
| 14 | Design | **analysis** | the layout picks places with a scoring function (distance, slope, sea) | combat, exploration and story goals as measurable conditions |
| 15 | DevBridge | **analysis** | v1.0.0 has 85 commands, including `player_navigate`, `vob_interact`, `waynet_check` | an adapter and a shared result format; a separate game installation |
| – | Knowledge library | **confirmed** | 6 worlds, including Irdorath; about 15–108 s per world [E1] | more rules: roofs, facade details, settlement layout |

**Added 2026-12-30 (F16–F20, [requirements and measured gaps](ROADMAP.en.md)).** Interaction, loot and secrets: **analysis**. The program already creates and saves the classes needed (`oCItem`, chests with locks, doors, levers, ladders, `zCMover`, triggers, music zones), and their fields were checked in the engine. Not checked yet: whether the character can use objects placed by the generator, and a lever–mover chain in a generated world; these are the first experiments of the new stage.

## Knowledge library

The analysis works on every full world in the installation: NEWWORLD, OLDWORLD and ADDONWORLD from Night of the Raven, and NEWWORLD, OLDWORLD and DRAGONISLAND (Irdorath) from classic Gothic II. Examples of rules the generators used:

| Rule | Value | Source |
|---|---|---|
| terrain triangle edge, median | 5.1 m (OLDWORLD), 3.1 m (NEWWORLD) | E1 |
| door opening, median | 140 × 220 cm (OLDWORLD), 172 × 240 cm (NEWWORLD) | E1 |
| room height, median | about 500 cm | E1 |
| tree spacing, median | 6–8 m, 75% on slopes up to about 20° | E1 |
| trunk depth | 57–95 cm below ground | E1 |
| texture repeat: forest floor / rock | about 5 m / 14–20 m | E1 |
| WayNet edge length, median | 6.8–10 m | E1 |

The result is distributions and names, 30–40 KB per world, without geometry or map layout. We **do not redistribute** even these files: each user computes the index from their own installation. The aim is the style, not a copy.

Users' worlds go through the same analysis. We do not plan to ship an extension based on other people's mods without the authors' consent.

## What ZenBridge 1.0 already has

This is the main reason 1.5 is realistic. WorldBuilder does not need its own versions of:

| Need | Ready |
|---|---|
| new world, geometry workshop, import, UV, materials | `new_world`, `geometry_*` |
| BSP, sector and light compilation in the original engine | `compile_geometry`, `compile_lighting` |
| a transaction with thousands of changes and one `undo` | `changeset_apply` |
| WayNet and terrain access | `suggest_waypoints`, `navigation_analysis`, `waypoint_path` |
| model sizes and dependencies | `asset_info`, `asset_dependencies` |
| image and perception | `observe`, `pick`, `frame_view`, `object_visibility` |
| objects from another world | `copy_from_world`, `geometry_import_world` |
| mod package | `mod_build` |

**Gaps found during the trials:**

1. a plan's mesh and objects take two revisions instead of one;
2. `changeset_apply` does not compute bounding boxes, while `add_object` does; the plan has to supply them;
3. `changeset_apply` accepts `on` for a static light, and only saving the world refuses it;
4. `asset_info` lists a model's nodes without positions, so `ZS_POS` points must be read from the file;
5. `get_waypoint` exports the whole network on every call; `waynet_export` is the command for bulk reading;
6. `geometry_move_vertices` scans every face: 16 s for 18,000 faces;
7. two programs with the same `work_dir` delete each other's session files;
8. `engine_hero_walk` turned while running; a `turn_first` parameter was added (on this branch).

Points 2–7 also apply to version 1.0, but **1.0 was not changed**. Whether to carry fixes over is the owner's decision.

## Open source libraries

Licences and repository state were checked through the GitHub API on 2026-12-27. None is a dependency today, and nothing was copied from them.

| Project | Licence | For what | Assessment |
|---|---|---|---|
| [Manifold](https://github.com/elalish/manifold) | Apache-2.0 | boolean operations on solids | **candidate** for F7 and F8 when convex cutting is not enough |
| [Recast Navigation](https://github.com/recastnavigation/recastnavigation) | Zlib | navigation mesh | **candidate** for F6 on large worlds; no ready Python binding that builds the mesh was found |
| [meshoptimizer](https://github.com/zeux/meshoptimizer) | MIT | mesh simplification | candidate for F11 |
| [xatlas](https://github.com/jpcy/xatlas) | MIT | UV unwrapping | candidate for F4; last change in 2024 |
| [FastNoiseLite](https://github.com/Auburn/FastNoiseLite) | MIT | noise | not needed: our own noise works and is repeatable |
| [earcut.hpp](https://github.com/mapbox/earcut.hpp), [Delaunator](https://github.com/mapbox/delaunator) | ISC | triangulation | auxiliary candidates |
| [Clipper2](https://github.com/PolyClipping/Clipper2) | BSL-1.0 (old repository) | 2D outlines | the old repository is archived; development moved to this address |
| [WaveFunctionCollapse](https://github.com/mxgmn/WaveFunctionCollapse) | MIT | layout from tiles | an idea for F14, not for terrain |
| [Infinigen](https://github.com/princeton-vl/infinigen) | BSD-3-Clause | procedural scenes | inspiration only: needs Blender and makes meshes that are too dense |
| [CDT](https://github.com/artem-ogre/CDT) | MPL-2.0 | constrained triangulation | the licence needs care when combined with MIT |
| [CGAL](https://github.com/cgal/cgal) | mixed, largely GPL (**not verified for specific modules**) | geometry | **not recommended** in an MIT project |

In the literature, work on generating villages on arbitrary terrain is closest to F3 and F14, especially [Emilien et al., 2012](https://hal.archives-ouvertes.fr/hal-00694525): road network, then parcels, then buildings. We read the description, not the full text.

**Recommendation:** start without dependencies. Plain Python was enough for every trial, and its cost (about 105–130 s per island plan on a computer with two 1.65 GHz cores) can be cut with better data structures. Add native libraries only where a measurement shows the need.

## DevBridge

DevBridge 1.0.0 is a separate plug-in with a JSON file protocol and runs in another game installation. It suits checks ZenBridge cannot do: navigation around obstacles, object use, dialogues and combat. Its code does not need to be reused; an adapter is enough. The DevBridge project was neither changed nor run.

## Limits of this study

- One computer and one game copy. Times apply to weak hardware.
- The island was compiled for four seeds (11–14). Three routes in furnished rooms still fail.
- The crypt layout, the course of the cave tunnels and the house styles are written in the prototype's code. The algorithm chooses where they go.
- Walks are done by the player character under an engine order. An NPC with a routine may behave differently.
- Saving and loading the game in a generated world, combat and story were not checked.
