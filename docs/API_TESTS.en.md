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
| `suite_world.py` | materials, polygon UV, scatter, arrays, populate, world repair, camera frames, light presets, copy from world | 94 |
| `suite_scripts.py` | `.DAT` loading, symbol search, instances, Daedalus generator, `check_world_scripts`, Spacer rules, Spawn tab, `script_patch_dat` | 76 |
| `suite_geometry.py` | offline geometry workshop: 3DS and OBJ import, export, portals, validation, refusals | 100 |

Result of the last run (2026-12-21, code of the commit after d0e4481): all suites green **[suite]**. Command coverage: `scripts/app/command_coverage.py` (a table per group; shows which commands have proof in the game, which in a suite, which only in static tests).

## What the suites already found (examples)

- `add_waypoint` with `connect_nearest` created the point and edges in several steps (one `undo` left the point behind) — now a single revision.
- `container_set_items` silently ignored unknown item keys (`amount` instead of `count` gave 1 piece) — now an `invalid_params` error.
- `scatter_objects` in `dry_run` accepted a nonexistent class; `waynet_import` accepted a wrong `format`; `check_world_scripts` reported 69 false "missing" effects (the empty `.PFX` placeholder).
- Earlier G-10 diagnostics had false passes (blind measurements); see `docs/KNOWN_LIMITATIONS.md` and `tests/app/test_region_compare.py`.

## Static tests

`tests/app/*.py` (dispatcher, core, GUI contract, `datpatch`, `read_obj`, protection of the G-10 diagnostics against false passes: `test_region_compare.py`, `test_region_persistence.py`) and `tests/offline` (doctest, C++ backend). Run `ctest -C Release` in the build directory or `python -I tests/app/<file>.py` directly.

## Game tests

Scenarios in `scripts/app/scenario_*.py` and `diag_*.py` run the real Gothic II on a **test copy** (`sandbox/native-regression/game`); never on the original installation. Each restores the plugin and `Gothic.ini` (baseline copy via `sa.ini_baseline()`) and ends with a checksum verification.

## What a green result does NOT prove

- The offline suites do not prove engine behaviour; `engine_*` commands have separate game scenarios.
- An oracle independent of the implementation is not independent of the specification: if both misread a format, the test passes. That is why reference data from real worlds (OLDWORLD, NEWWORLD, ADDONWORLD) is also checked in the game.
