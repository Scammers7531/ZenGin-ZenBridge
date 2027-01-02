# ZenBridge API tests

[Polska wersja](API_TESTS.md) (authoritative)

This document describes how the public API commands (`describe`) are tested and what exactly a green result proves. Each statement about a result is tagged with the origin of the evidence: **[suite]** — offline, the real `zenbridge-offline.exe`, no game; **[game]** — confirmed in Gothic II (test copy); **[static test]** — unit tests on synthetic data.

## Rules

1. **Independent oracle.** A command's result is compared with a value computed in the test by a different method than the implementation: Dijkstra and BFS for the WayNet, ray–triangle intersection (Möller) for `raycast`, brute force for `find_near` and `find_in_box`, an own VDF archive reader for `asset_*`, an own 3DS file builder for geometry import, a manual bbox intersection for `find_overlaps`. A test that only checks that "something was returned" is not a pass.
2. **Refusals are tested like successes.** For world-changing commands, invalid input must give a concrete error code **and** leave the world unchanged (a fingerprint of the whole world before and after: objects, hierarchy, positions, WayNet).
3. **Every world change: undo and redo.** A world-changing command must be a single undo step; after `undo` the fingerprint equals the one before, after `redo` the one after the change (`roundtrip` in `suite_editing.py`).
4. **No "or True".** Checks have no branches that always pass; empty results (0 compared elements) are not a pass; each suite records the number of checks and the list of commands actually called (`build/api-suite/<stamp>-<suite>/result.json`).
5. **The game only where there is a reason.** Purely offline commands (reads, editing, exports, assets, scripts) are tested in suites without the game. Engine effects (`engine_*`, preview, compilation, simulation) need Gothic II and have separate scenarios.

## Offline suites (no game)

Run from the repository root (`build\tools-python\python.exe -I scripts\app\suite_<name>.py`). Test world: an OLDWORLD save (7971 VObs, 1408 waypoints, a 24-polygon mesh). Helper code: `scripts/app/apisuite.py`.

| Suite | Scope | Checks |
|---|---|---|
| `suite_queries.py` | object reads, spatial queries, WayNet (analysis, paths, reachability), mesh (polygons, rays, UV, BSP), validation, diagnosis, changes, world comparison, `find_overlaps`, `history_log` | 113 |
| `suite_editing.py` | add, change, move, delete, class conversion, containers, mover keys, WayNet editing, bulk operations, groups, selections, changesets | 243 |
| `suite_assets.py` | archive mounting, lists, metadata, duplicates, dependencies, name resolution, thumbnails, archive creation | 84 |
| `suite_world.py` | materials, polygon UV, scatter, arrays, populate, world repair, camera frames, light presets, copy from world | 109 |
| `suite_scripts.py` | `.DAT` loading, symbol search, instances, Daedalus generator, `check_world_scripts`, Spacer rules, Spawn tab, `script_patch_dat` | 78 |
| `suite_geometry.py` | offline geometry workshop: 3DS and OBJ import, export, portals, validation, refusals | 100 |
| `suite_params.py` | optional parameters used by no other suite or scenario; sloped terrain on the original OLDWORLD (read only) | 81 |
| `suite_effects.py` | 51 world-changing commands: effect in the saved file read independently of ZenKit, persistence after opening, undo and refusal; runs in CI on a synthetic world | 209 |
| `suite_refusals.py` | every command from `describe`: unknown, missing and mistyped parameters (1086 requests), objects that do not exist, no open world and the game switched off; the world stays unchanged; runs in CI | 249 |

Result of the last run: 2026-12-25, all suites green **[suite]**.

## Evidence levels (A-06)

Calling a command does not prove that it works. `scripts/app/command_coverage.py` therefore counts six levels separately and uses only passed checks of the latest runs:

| Level | Meaning | Confirmed / applicable |
|---|---|---|
| called | the command is used in a test | 244 / 244 |
| effect | the result was compared with an independent source | 244 / 244 |
| persisted | the effect is in the file after saving and opening | 58 / 58 |
| undo | `undo` restores the state | 52 / 52 |
| engine | the effect was read from the running Gothic II | 102 / 102 |
| refusal | wrong input is refused and the world does not change | 237 / 237 |

All 61 critical operations, that is those which change, save or open a world, have every level. The assignments are in `tests/command_evidence.json`; an entry pointing to a missing or failed check is an error.

Limits of these numbers: for some read commands the effect and the refusal are assigned automatically (`~` in the report), and there a refusal only means that wrong parameters are rejected. Image and sound are judged by measurement, not by a human eye or ear.

## What the suites already found (examples)

- `add_waypoint` with `connect_nearest` created the point and edges in several steps (one `undo` left the point behind) — now a single revision.
- `container_set_items` silently ignored unknown item keys (`amount` instead of `count` gave 1 piece) — now an `invalid_params` error.
- `scatter_objects` in `dry_run` accepted a nonexistent class; `waynet_import` accepted a wrong `format`; `check_world_scripts` reported 69 false "missing" effects (the empty `.PFX` placeholder).
- `suite_params.py`: `scatter_objects half_extents` rejected every place on a real map, because the level object's box covers the whole world (for the same reason `placement_check` never returned `free`); in a world without objects candidates were not checked against each other; `suggest_waypoints levels=2` gave no points on the lower floor; `add_object at` with text instead of a number ended in an exception.
- `scenario_engine_fields.py`: `anim_mode`, `bias` and `ambient` reached the game with a different value. The "save and read back" test passed because writing and reading were wrong in the same way; so every field is now compared with what the engine has in memory.
- `scenario_api_world_edits.py`: `suggest_waypoints` placed points in tree crowns. The offline suites used maps without leaves, and `scenario_cameras.py` passed because it took a leaf for a slope itself (corrected).
- Earlier G-10 diagnostics had false passes (blind measurements); see `docs/KNOWN_LIMITATIONS.md` and `tests/app/test_region_compare.py`.

## Static tests

`tests/app/*.py` (dispatcher, core, GUI contract, `datpatch`, `read_obj`, protection of the G-10 diagnostics against false passes: `test_region_compare.py`, `test_region_persistence.py`) and `tests/offline` (doctest, C++ backend). Run `ctest -C Release` in the build directory or `python -I tests/app/<file>.py` directly.

## Game tests

Scenarios in `scripts/app/scenario_*.py` and `diag_*.py` run the real Gothic II on a **test copy** (`sandbox/native-regression/game`); never on the original installation. Each restores the plugin and `Gothic.ini` (baseline copy via `sa.ini_baseline()`) and ends with a checksum verification.

| Scenario | What it confirms in the engine | Result (2026-12-26) |
|---|---|---|
| `scenario_api_engine.py` (parts `edit`, `persist`, `simulation`) | every editing command (add/rename/duplicate/bulk_*/group/rotate/convert/container/waypoint/place_on_ground) read back from the engine (`engine_object`, `engine_find`, `measure_object`, `engine_waypoint`), `undo` restores the engine state; save and reopen from disk; simulation: trigger, mover, sound, particles, cutscene camera, mob | parts `edit` and `persist` together 40/40, `simulation` 15/15 (including the closing checks: source world, `Gothic.ini`), after the test fixes (see below) **[game]** |
| `scenario_engine_fields.py` | every editable field of every class that can be created: an object with one changed field read by the engine's archiver; exactly that field must differ and have the set value. Control: fails on the program from before patch 0018 | 8/8, 383 of 386 fields match, 3 exceptions in [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) **[game]** |
| `scenario_api_world_edits.py` | edits that earlier had evidence only in the suites: engine state after the edit, after undo equal to the start, after redo and after save and reopen equal to the edited one | 83/83 **[game]** |
| `scenario_material_state.py` | Materials after compilations and world swaps in the same game: 12 fields, references from meshes, models, decals and effects, object counts of every engine class, save, reopen, restart, names in the file. Reference: a freshly started game (small world, OLDWORLD, NEWWORLD). The negative control recreates the P1 bug of 2026-12-24 | 49/49 [game] |
| `scenario_mesh_edits.py` | `set_material`, `set_polygon_material`, `set_polygon_uv`, `transform_uv` on OLDWORLD and NEWWORLD: mesh, materials, collision and image read from the game after the edit, undo, redo, and save and reopen; all other polygons and the vertex colours unchanged. Control: a reload without edits. Lightmaps (since 2026-12-24; before that only their number): at every stage the pixels and the polygon assignment from engine memory (`light_dump`), and the format, size, all mipmaps and map axes from the world saved by the game, read without ZenKit (`lightmap_reader.py`); equal to state A and to the source file. Negative control: one changed bit in a working copy of the save is detected in engine memory and in the game's save. Map and texture numbers are not compared, because the game and ZenKit assign them anew on every save. Level 0 is read from memory; the maps of these worlds have one level each | OLDWORLD (30 textures, 800 maps) and NEWWORLD (180 textures, 10,034 maps): 71/71 together **[game]** |
| `scenario_generated_assets.py` | `.MSH` from `generate_model` (loose file) and `import_obj_model` (in an archive from `asset_create_archive`) as the shape of a particle effect: every particle comes from a triangle of the right model. Control: the game's own meshes and the other model do not match | 11/11 **[game]** |
| `scenario_npc_zen.py` | I06: two `oCNpc` stored in ZEN by ZenBridge are loaded by the engine (NPC list +2, body from the script, position, object after the NPCs intact), save and reopen, refusals, negative control | 21/21 **[game]** |
| `scenario_cameras.py` | H11, H13, B07: the cutscene camera stands where the view was, the object's axis equals the ground normal, the engine loads the exported dialogue camera file with the change; B11: an object placed by pixel lands where the engine's ray hits | 27/27 **[game]** |
| `scenario_acceptance.py` | one continuous agent task: image and data, plan, editing, an error and its correction, limits, the hero walking, undo, killing the program and the game, recovery, saving, a new process, difference report | 22/22 **[game]** |
| `scenario_concurrency.py` | several clients at once: edits, reads from the engine, screenshots and full loads; the game killed halfway through a load and a compilation; two compilations together; a client that leaves; saving during a bulk edit; the server killed during changes and the session recovered | 46/46 **[game]** |
| `scenario_editing_tools.py` | cameras, movers, triggers, materials, merging, screenshot overlay, light switch, picking, fog and plants, mod; 11 engine classes unknown to ZenKit, with a working teleport; searching, missing models and the difference report compared with the engine memory | 63/63 **[game]** |
| `scenario_region_seam.py` | regional lighting: no seam at the border, every map in the region matches a full relight, the rest of the world unchanged | 29/29 **[game]** |
| `scenario_world_reloads.py` | game memory over 30 and 100 swaps of large worlds, with a control that detects a leak | 10/10, 4/4 **[game]** |
| `scenario_pfx_dat.py` | `script_patch_dat`: the engine reads the new FIRE fields from the replaced `PARTICLEFX.DAT`, and the other FIRE and SNOW fields equal the original | 16/16 **[game]** |
| `scenario_uncompiled_indoor.py` | A05 (`save_world uncompiled`), A13 (`mode=indoor`: opens in the game, save, reopen, VObs and WayNet equal to the compiled world), F05 on the outdoor house | 25/25 **[game]** |
| `diag_light_sectors.py` | F05: the `STATIC_LIGHT_NO_PORTAL` rule against `zCVob::GetSectorNameVobIsIn` for every static light of the outdoor house, the indoor house and NEWWORLD | 19/19 **[game]** |
| `diag_region_polygons.py` | G-10 and P2 (persistence of the regional compile after save and reopen) | 226/226 (house), 300/300 (tile grid) **[game]** |
| `scenario_time_rain.py`, `scenario_rain_hold.py`, `scenario_render_view.py`, `scenario_view_range.py`, `scenario_pfx_preview.py` | G-14 (time, rain, render mode, class visibility, view range) and G-18 (PFX preview) | see the "G-14 and G-18" section below **[game]** |

Test bugs found in the first `scenario_api_engine.py` run (not product bugs): the object class is in `engine.class` of the `engine_object` reply; a loop undoing "everything" erased objects needed by the save part; a trigger with unlimited activations changes no field when fired, so the test picks a trigger whose state the firing changes (otherwise there would be no proof).

## G-14 and G-18: repeatable in-game verification

Run of 2026-12-21 on the final plugin (test copy; each scenario restores the plugin and `Gothic.ini`) **[game]**:

| Scenario | Scope | Result |
|---|---|---|
| `scenario_time_rain.py` | `engine_set_time`, `engine_set_rain`, rejection of bad values | 15/15 |
| `scenario_rain_hold.py` | `engine_rain_hold`: intermediate rain weights 0; 0.3; 0.7; 1, pixel motion grows with the weight | 16/16 |
| `scenario_render_view.py` | `engine_render_mode`, `engine_class_visibility` | 13/13 |
| `scenario_view_range.py` | view range (`vob_far_plane_z`) | 9/9 |
| `scenario_pfx_preview.py` | G-18: PFX preview, overrides read back from the engine, rejection of bad overrides, preset restored, live particle count depends on `ppsValue`, frame pixel change | 22/22 |

Each can be rerun with one command (`build\tools-python\python.exe -I scripts\app\<name>.py`). Caveat unchanged: the PFX preview screenshot confirms changed pixels, not particle shape; judging the effect visually stays with a human.

## What a green result does NOT prove

- The offline suites do not prove engine behaviour; `engine_*` commands have separate game scenarios.
- An oracle independent of the implementation is not independent of the specification: if both misread a format, the test passes. That is why reference data from real worlds (OLDWORLD, NEWWORLD, ADDONWORLD) is also checked in the game.
