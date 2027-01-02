# Changelog

[Wersja polska](CHANGELOG.md) — the Polish version is authoritative.

Version numbers: [Semantic Versioning](https://semver.org/).

## 1.5 WorldBuilder (research, branch `development/1.5-worldbuilder`)

Under construction, no release.

- **Commands:** `wb_types`, `wb_plan`, `wb_plan_view`, `wb_apply` (one revision), `wb_check`, `wb_playtest`, `library_build`, `library_query`; a "WorldBuilder" tab in the panel and the mode `python -m zenbridge worldbuild --name NAME --seed N`. The only plan type so far is `island`.
- **Look:** strips with transition textures instead of hard borders, houses in proportions measured in NEWWORLD, a settlement along a square and roads, gentle beaches, bays and headlands, a rock cave entrance.
- **New places:** a bridge where a road crosses the river, and a ruined watch house with a cellar (`features: ruin`, on by default).
- **Rebuilding:** `wb_openings` and `wb_cut_opening` find a place for a window or door in existing buildings and cut it with a reveal and portals.
- **Life in the world:** freepoints, monster camps; `engine_npc_list`, `engine_game_save`, `engine_game_load`.
- **`engine_set_time`:** always set a time around midnight, now the given hour. 1.0.0-rc.1 has this bug too.
- **Water (generator 9):** the sea and the river lie only where the ground goes down to their level. Before, the surface under the land cut through a cellar and the whole sea vanished from the shore ([E24](docs/worldbuilder/EXPERIMENTS.en.md)). `wb_check` reports water in a room.
- **Fog (generator 10):** range 30,000 instead of 14,000; mountains on the far side of the island no longer break into floating pieces (E26).
- **`wb_playtest`:** the character turns on the spot on the route to the ruin too; the test used to report false failures there.
- **River and goals (generator 11):** the river has bends, and the crypt, ruin and cave lie farther apart. Checked in the game (E27).
- **Facades (generator 12):** walls made of whole bays and house families measured in NEWWORLD, a two-storey town house, a beach only along the water (E28). The look in the game has not been judged yet.
- **Loot (generator 16):** items on tables and outdoors, chest contents that depend on the place, locks and lockpicks; parameters `items`, `loot_value`, `locked_chests` (E33).
- **Doors, secrets and the bridge (generator 17):** real doors in houses, a hidden chamber opened by a plate, a chest on a summit, stashes not visible from the road, steps at the bridge; parameters `doors`, `secrets`, `furnishing`. Moved world fragments keep the correct rotation of moving elements, and `engine_mover_state` gives their real position (E34).
- **Player keys in trials:** `engine_hero_press` and `engine_hero_talent`; the character opens a lock with a lockpick and empties the chest (E35).
- **Generator 18:** there are enough lockpicks for every lock on the island, and material borders no longer leave holes in the terrain (E35).
- **Furniture works:** it used to have zero states and part of it faced the wall, so the character could not use it. Older worlds have to be generated again (E33).
- **Using the world in tests:** `engine_hero_use`, `engine_hero_take`, `engine_hero_state`, `engine_mob_spots` (E32).
- **Engine rules:** `wb_plan` checks 12 rules and rejects a plan that breaks them.
- **Workshops (generator 19):** a smithy under a shed and an alchemy table with the materials they need; they open the game menus. Options `smithy` and `alchemy` in `features` (E36).
- **Ladders and a watchtower (generator 20):** a tower with a ladder, a chest and a guard post stands at the edge of the settlement; option `tower` in `features`. `wb_playtest` climbs every ladder up and down (E38).
- **A castle (generator 21):** walls with a walk and battlements, a gate with a grille raised by a lever, a courtyard and a furnished keep with a cellar; option `castle` in `features`. `wb_playtest` opens the gate itself (E39).
- **A mine (generator 23):** propped drifts and three working faces with ore, mined with a pickaxe that lies there; option `mine` in `features` (E40).
- **Holding a key in trials:** `engine_hero_press` has the parameter `hold` in seconds (E38).
- **New 3DS objects load in the game:** they get the visual class the engine expects. Before, a game started with a log stopped at an error window (1.0.0-rc.2 is affected too). `repair_world` fixes older worlds, and `engine_load_check` checks a world in the game together with the engine errors (E37).
- **World library:** `library_build` also measures the architecture of any ZEN world, `library_compare` puts worlds side by side, and `library_remake` studies how a map was rebuilt. The algorithm of the last one was corrected after an audit: it computes the real surface coverage and the UVs at the vertices, and the clusters of change per tile do not depend on the order of vertices or the triangulation (E31).
- **Origin of a world:** `open_world` returns `worldbuilder.spec`, and later saves no longer lose it.
- **Plan map:** `wb_plan_view` shows the river and the plan report has `river`; `wb_check` lists the kinds of warnings in `diagnose_codes` (E27).
- **Portable package:** links to documents outside the package lead to the repository.
- **Agent guide:** a recipe for a new world from a seed in [AGENT_GUIDE.en.md](docs/AGENT_GUIDE.en.md).
- **Data directory:** a second program with the same `work_dir` ends with the error `work_dir_in_use` instead of deleting the first one's session files.
- **Demo world:** the island from seed 11 as the [WorldBuilder Demo Island](docs/worldbuilder/DEMO_ISLAND.en.md), to be released with 1.5.
- **Geometry compilation:** in larger worlds the Gothic II compiler lost a few faces, leaving holes in the terrain. They are now restored, and the result is in `compiled.bsp_repair`. Release 1.0.0-rc.1 does not have this fix ([details](docs/worldbuilder/EXPERIMENTS.en.md), E16).

- **Report:** [feasibility](docs/worldbuilder/FEASIBILITY.en.md), [architecture](docs/worldbuilder/ARCHITECTURE.en.md), [roadmap](docs/worldbuilder/ROADMAP.en.md), [experiments](docs/worldbuilder/EXPERIMENTS.en.md).
- **Trials** in `research/worldbuilder`: one seed gives an island with a settlement, port, interiors, crypt, cave and WayNet, compiled and walkable in Gothic II.
- **`engine_hero_walk turn_first`:** the character faces the target at once. Without it, it turns while running in an arc of about 1.5 m and hits the walls of a room. The default behaviour has not changed. Needs the plug-in built from this branch.

## 1.0.0-rc.3 — 2027-01-01

The third public release candidate for 1.0. It is not the stable 1.0. It fixes an error of RC1 and RC2 that could stop the game while loading a world with new objects. **Check and repair worlds edited with RC1 or RC2: [REPAIR_RC_WORLDS.en.md](docs/REPAIR_RC_WORLDS.en.md).** Results: [RC3_REPORT.en.md](docs/RC3_REPORT.en.md).

- **New `.3DS` objects** get the visual class `zCProgMeshProto`, which the engine expects; `zCMesh` stays only on `zCVobLevelCompo`. Before, a game started with a log stopped at an error window. The rule comes from measuring 10 original worlds.
- **Detection and repair:** `open_world` and `save_world` give the number of defective objects (`visual_class_mismatches`), `diagnose_world` points them out and `repair_world` repairs them. A new mismatch blocks saving.
- **`engine_load_check`:** a new command that loads a saved ZEN file in a game with the engine log on and returns its errors. The original worlds report none. `ok: true` needs evidence: the log must receive a mark sent by the engine before and after loading, the SHA-256 of the loaded file must match the saved one, and the game must see at least as many objects as the file has. Without it the result is `status: unverified` (audit of 2027-01-01).
- **`save_world`** gives the SHA-256 of the saved file.
- **The preview does not hide game errors:** it used to close error windows and only count them. Now `refresh_preview` gives their text in `engine_dialogs`.
- **`zCPFXController` without an effect name:** validation warns about it, because the engine reports an error.
- **`engine_mover_state`** gives the real position of the mover. The movement key alone goes up even when the mover is blocked.
- **Plugin command channel:** a response file locked for a moment no longer interrupts a command.
- **Compiling geometry:** the game reported the error `BSP leaf destroyed, but had still vob(s)` during it, and with error windows on it could stop there. The cause was the order of steps in the plugin. Worlds compiled before are not damaged: the result before and after the fix is the same.
- **Regression:** every start of the game has the engine log on, and every error, every closed window and every unconfirmed log fails the item.

## 1.0.0-rc.2 — 2026-12-30

The second public release candidate for 1.0. It is not the stable 1.0. The priority is safe work on existing mods. **The test on the original GO3 world has to be repeated, so compatibility with it is not confirmed.** Results: [RC2_REPORT.en.md](docs/RC2_REPORT.en.md), limitations: [KNOWN_LIMITATIONS.en.md](docs/KNOWN_LIMITATIONS.en.md).

- **Saving mods made in the Spacer (RC1 test on GO3):** on saving the program changed `visualCamAlign` -1 to 255 and the `oCWorld` version 36865 to 64513, so the integrity check rightly blocked the save. Both values now stay as in the file; the source check is unchanged. Details and evidence: [RC1_GO3_REPORT.en.md](docs/RC1_GO3_REPORT.en.md).
- **Closing the program:** a normal shutdown with unsaved work deleted the compiled mesh that `recover_session` needs.
- **Very large worlds:** above about 65 thousand objects a BIN_SAFE save gave a damaged file in spite of `verified: true`. It now ends with the error `format_limit`, and ASCII works. Every ASCII and BIN_SAFE save is also checked by a second reader.
- **Pixels and the image:** when the screen does not support the resolution from `Gothic.ini`, the game draws in another one, while the program reported and accepted pixels for the configured one. `observe`, `pick`, `project_points` and framing then pointed beside the object. The size of the real frame is now used.
- **`changeset_apply`:** a changeset with a missing field or a wrong type could stop the program or give a random result. The whole changeset is now checked before the first change, and a bad one gives the error `invalid_changeset` with a list of places to correct. A conflict in the middle of an operation undoes all of it.
- **History after a refusal:** a refused command no longer deletes the `redo` steps.
- **Holes after compilation:** in some worlds the Gothic compiler loses a few faces, and the character falls under the terrain through them. `compile_geometry` puts them back into the BSP tree and reports the result in `compiled.bsp_repair`.
- **`engine_set_time`:** it always set a time around midnight, although the answer confirmed the requested hour.
- **Panel, the "Zakończ" (Quit) button:** it decided on a slightly old state. Right after a change made by an agent it could close the program without warning about unsaved work, and right after a save it could refuse needlessly. It now asks the program for the current state first.
- **Panel, the status bar:** the long path of a saved file stretched the page and pushed the save field off the screen.
- **Test scripts (P3 from the 2026-12-27 audit):** when the server did not start, 28 scripts left a swapped plugin in the test copy of the game. The original now comes back after a failed start or cleanup too (`keep_original`), guarded by `tests/app/test_scenario_restore.py`. The original game and users of the package were not affected.

## 1.0.0-rc.1 — 2026-12-27

The first public release candidate for 1.0 ([GitHub release](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1), marked as a Pre-release). It is not the stable 1.0.

- It covers everything since the Public Beta: geometry and compilation in the engine, the installer, 243 commands and the other changes described below.
- Full regression of code `4b93eab`: 55 of 55 items ([RC report](https://github.com/Scammers7531/ZenGin-ZenBridge/blob/v1.0.0-rc.1/docs/RC_REPORT.en.md)). Since that code only the version number, documentation and its list in the packaging script have changed; the offline engine and the plugin are the same files.
- Independent audit: all 8 findings closed ([answer](https://github.com/Scammers7531/ZenGin-ZenBridge/blob/v1.0.0-rc.1/docs/AUDIT_RESPONSE_2026-12-25.en.md)).
- Merged the changes made on `main` on 2026-12-21: the MIT license, security and contribution rules, English versions of documents. Documents that described the old beta were updated.
- **Pending:** a practical test on a copy of the GO3 mod. The decision on the stable 1.0 comes only after it. Limitations: [KNOWN_LIMITATIONS.en.md](docs/KNOWN_LIMITATIONS.en.md).

## Changes included in 1.0.0-rc.1

### 2026-12-25 — Closing the RC audit: Spacer functions, regional lighting, memory, panel, evidence (A-01, A-03–A-06)

**New**

- Merging worlds: `merge_world` (objects and WayNet), `geometry_import_world` (mesh).
- Cameras: `camera_path` (path and collisions), `camera_set_frame`, `camera_retime`, `camera_view`. Movers: `mover_edit_key`, `engine_mover_goto`, `keep_keyframes`. Triggers: `trigger_volume`, `trigger_test`, `trigger_chain`.
- `find_objects` has the 24 Spacer filters, regular expressions, derived classes and container contents. `pick` accepts an object kind and also hits invisible objects.
- `geometry_map_uv` (8 modes), 3DS export, all material properties, UV report and the missing rules of the Spacer error report.
- Preview: `engine_fog`, `engine_vegetation`, `annotate_view`.
- Mods and assets: `mod_list`, `mod_build`, `world_asset_manifest`, `vob_catalog`; a new particle effect with `script_patch_dat new_instance`.
- **11 classes that Spacer could create and ZenBridge could not** (among others the teleport `zCTriggerTeleport`, the reverb zone `zCZoneReverb`, the item slot `oCMobItemSlot`): `add_engine_object`. Fields and default values come from the engine itself, and in the game the teleport moves the hero. `unknown_objects`, `set_unknown_field` and `remove_unknown_object` list, change and remove such objects.
- `recover_session` restores an unsaved world with its undo history after the program was killed.
- Panel: the "Narzędzia" (Tools) tab, 65 forms without JSON.
- Fixed on 2026-12-26 in the panel: after the last engine object was removed the message said "Nic się nie zmieniło" (nothing changed), and the list of these objects showed only the first five. The world field now holds the path of the open world instead of a repository path.
- **Several clients at once (2026-12-26):** the change journal credited another client's edit to a plain read when the two coincided. Every change now has its own command. A client that disconnects is no longer printed as a program error.
- **Game crash while computing light (2026-12-26):** the program was meant to retry by itself, but the retry always failed because the game had taken the world file on the first attempt. One crash no longer interrupts the work; two in a row give a clear error and an unchanged world.

**Regional lighting (A-04)**

- A region has a transition band (`feather`) and there is no seam at the border: 0 difference on 170 lightmap edges, before up to 128 levels.
- The result is marked as provisional; `save_world final=true` and `mod_build` require a full relight.
- **Fixed on 2026-12-26:** some maps inside the region (10 of 347 as measured) kept old or placeholder light, because the engine was given a box limiting the lights. It now computes exactly as in a full relight. The test threshold was too lenient; it no longer lets a single such map through.

**Fixed**

- **Preview memory (A-03):** two engine leaks are released after every load; 100 swaps of large worlds without growth.
- **Movers:** a new mover had speed 0 and never moved. It now gets the engine defaults.
- **Polish letters in class fields** were saved in another encoding than names, so for example a trigger target did not match its object.
- **One undo after `repair_world`** reverted only part of the repairs.
- **The difference report** with repeated names described deleting the first object as moving the first and deleting the second.
- A mover without keys lost its speed after saving and opening, so it would not move once keys were added.
- `replace_in_property` with a field that does not exist answered "ok"; it now refuses.
- Time limits grow with the size of the world, and exceeding one gives its own error instead of a retry.

**Evidence (A-06)**

- `scenario_concurrency.py` (46 checks in the game): four writing clients at once, the game killed halfway through a load and a compilation, two compilations requested together, a client that leaves, the server killed while changes were being written. No confirmed change was lost.
- `world_asset_manifest` without mounted assets reported everything as missing; it now refuses (`assets_not_mounted`).
- `suite_refusals.py`: each of the 243 commands refuses wrong input without changing the world (1086 requests). `scenario_acceptance.py`: a continuous agent task in the game, with the program killed in the middle (22/22).
- `command_coverage.py` shows separately: called, effect, persistence, undo, engine, refusal. `suite_effects.py` checks 51 world-changing commands with an independent file reader.

### 2026-12-25 — Correction to A-02: unknown classes are saved again without consent to losses (G-07)

- **Regression from the previous entry fixed:** a world with an object of an unknown class was refused on save and in the preview although its data was kept in full. The check left out child counters on one side of the comparison only. It now compares the number of kept children of every object, so a changed hierarchy is still detected.
- **Three separate cases:** a complete block of an unknown class is carried over without asking; a read error blocks saving also when the file contains an unknown class (`allow_class_loss` does not cover it); an unknown field of a known class still blocks saving.
- **Gap closed:** the presence of any unknown class silenced messages about an unread root object and an unresolved reference. In a BINARY file nothing else would have detected them. A message is now skipped only when that unknown class explains it.
- **Proof on save:** a second, independent reader compares every unknown block and every reference to it in the source and in the result (`unknown_objects.independent_check`).
- An intact file has the same fingerprint as the world in memory; `reader_issues` appears only when there are problems. The README gives the current number of commands (138).

### 2026-12-25 — RC audit: saving no longer loses data silently (A-02), matrix and package checks (A-07, A-08)

- **Silent data loss fixed (A-02):** the program saved worlds with an unknown section, a field under another name or swapped fields, and truncated BINARY files, although part of the data had not been read. Every unexplained parser error or warning now blocks saving, preview, compiling, copying and prefab import.
- **Independent check on opening:** the file is written back in memory at once and compared with the original field by field on raw bytes (`source_integrity`, also reported by `open_world`). Ten worlds from the game: 0 differences, NEWWORLD 180,965 fields in about 6 s.
- **Consent to a loss** covers only the list shown: `accept_source_losses` needs its digest. `allow_class_loss` no longer covers lost fields.
- **Fixed, ASCII saves:** empty `visual` and `ai` sections were missing, so the file was read with errors (ZenKit patch 0019). Verification after saving now rejects a file that is read with an error.
- **Fixed, damaged files:** a mesh with a wrong section size and a truncated file hung the reader until the 120 s limit; now there is an error at once (patch 0020).
- **Behaviour change, `save_world`:** saving no longer clears the undo history.
- New `tests/offline/test_damaged_worlds.py` (215 checks) with its own ZEN writer and reader, without ZenKit; it fails on the backend of the previous RC.
- **A-08:** packages no longer have an exception for `.ZEN` in `examples`. Game assets are also recognised by content, and the finished ZIP is checked separately (`scripts/package_guard.py`).
- **A-07:** `check_spacer_matrix.py` gives the same result in a fresh clone and is part of the tests in CI.

### 2026-12-25 — Full regression after the material fix

- 46 of 46 tests passed at the first attempt on commit `1d578bc`, including compiling OLDWORLD, NEWWORLD and ADDONWORLD in the game. Results and the failed runs of 24 December: [docs/RC_REPORT.en.md](docs/RC_REPORT.en.md).

### 2026-12-24 — P1: compilation silently reverted material property changes

- **Fixed (P1), lost edits:** after a geometry compilation, a changed material property (for example smoothing angle 12) went back to its old value (60) at the next compilation and was written into the world without a warning. The engine looks materials up by name and, when it finds a living object, skips the data in the file; every compilation left a full set of old materials in memory (`Load3DS` never releases one reference). The plugin now releases that reference and, before loading a world, takes old materials out of the name lookup. Requires the new `ZenBridgeNative.dll`.
- **Safeguard:** the plugin refuses to save a world whose mesh would contain a temporary `ZBSTALE_` name.
- **Fixed, `compile_geometry`:** world materials without a texture (`FELS`, `_NIXDRAUF`, `SUN_BLOCKER_2000` in the original worlds) were given a non-existent `<name>.TGA` texture and a different colour.
- **Fixed, `geometry_set_material`:** `texture=""` now really removes the texture; before, the engine silently kept the old one.
- **Fixed plugin leaks:** 1–3 lightmaps after a region lighting compilation, a camera object after every world load and the hero after every compilation.
- New `scenario_material_state.py`: all 12 material fields after compilations, world swaps, save, reopen and restart; references from meshes, models, decals and effects; object counts of every engine class; names in the saved world. The reference is a freshly started game (OLDWORLD, NEWWORLD, a small world). The negative control recreates the original bug and the test detects it.
- The region tests (`diag_region_memory.py`, `diag_region_polygons.py`) now require every lightmap's counter to equal the number of distinct polygons. The previous condition let the leak through.

### 2026-12-24 — Materials and UV of a compiled mesh are saved and work in the game

- **Changed behaviour:** `set_material`, `set_polygon_material`, `set_polygon_uv` and `transform_uv` can be previewed and saved as `binsafe` without the `allow_mesh_reserialization` consent. The program used to refuse, although since ZenKit patches 0008–0011 the game reads such a mesh correctly. Saving as `ascii` or `binary` is still refused.
- **Safeguard:** changing a portal, sector or `GHOSTOCCLUDER` material with these commands is refused (`structural_material`), because it needs a new BSP tree.
- **Safeguard:** after such an edit, a geometry workshop opened earlier is out of date and will not overwrite the edit when compiling.
- New `scenario_mesh_edits.py`: these four commands on OLDWORLD and NEWWORLD, read from the game after the edit, undo, redo, and after saving and reopening; other polygons and the vertex colours unchanged. The first version checked only the number of lightmaps; an independent pixel reader (`scripts/app/lightmap_reader.py`) and a control with one damaged pixel were added. Result in the game: 71/71, lightmaps unchanged, the damaged bit detected on both worlds.
- **Test environment fault (not in the program):** `engine_load_check.py` copied the original world together with its read-only attribute, so from 2026-12-18 three of the four preview files (`ZB_LIVE*.ZEN`) in the test copy of the game were blocked and every full load restarted the game. Replacing the world in a running process was therefore hardly tested, and `scenario.py` failed (50/54). After the files were set aside and the tool fixed: 54/54; the game tests are being repeated from the start.
- New `scenario_generated_assets.py`: `.MSH` models from `generate_model` and `import_obj_model` and an archive from `asset_create_archive` loaded by the game. An ordinary world object needs `.MRM`; the command descriptions now say so.
- The field `destroyed` (9 classes) confirmed in the game: 383 of 386 fields match, 3 exceptions on the engine's side.

### 2026-12-23 — Effects of edits checked field by field in the game; two bugs the regression missed

- **Fixed, fields `anim_mode`, `bias` and `ambient`:** they were read and written one bit too low. The program showed wrong values, and changed ones reached the game as different values (`bias=3` as 17). Worlds where nobody changed these fields were saved correctly. The bug was in ZenKit (patch 0018); save-and-read tests did not see it because both sides were wrong in the same way.
- **Fixed, ground:** `suggest_waypoints`, `navigation_analysis`, `scatter_objects`, `populate_region`, `place_on_ground`, `placement_check` and the `check_ground` diagnosis treated leaves and grass without collision as ground. Waypoints ended up in tree crowns.
- **Changed behaviour, `suggest_waypoints`:** points are placed at ground + 50, as the game does. The game could drop a point lying exactly on the ground to a lower surface.
- **Second full regression (40 tests, commit `63d5eb2`):** 39 passed. `scenario_cameras.py` failed (21/22) because it took a tree leaf for a slope; it had passed before because the program also put the object on the leaf. The test is corrected and extended (an object under a tree stands on the ground reported by the engine): 24/24, and it fails on the old program.
- New `scenario_engine_fields.py`: 386 fields in 40 object classes, each set and read back from the game's memory; 374 match, 12 are described in [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) (Polish).
- New `scenario_api_world_edits.py`: editing commands that only had evidence without the game (arrays, hierarchy, cameras, light presets, placement, copying, changesets, repair, WayNet), read from the engine after the edit, undo, redo, and after saving and reopening.

### 2026-12-23 — Full regression of the candidate

- 38 of 38 tests passed on commit `0265081` (results: [docs/RC_REPORT.en.md](docs/RC_REPORT.en.md)). The report also lists the failed runs of 22 December with their causes and shows where Undo/Redo, WayNet, portals, collisions, unknown classes, saving and memory are checked.
- New known limitation: saving a large world after lighting is sometimes very slow in the engine (NEWWORLD once 79 minutes, correct result).

### 2026-12-22 — Command parameters without a test and the bugs missed because of it

- Test coverage was counted by command name, so optional parameters that nobody used were missed. The new suite `suite_params.py` checks them (81 checks), and `scenario_cameras.py` checks those that need the preview (22/22 in the game).
- **Fixed, `scatter_objects` and `populate_region` with `half_extents`:** every place on a real map was rejected, because the level object with a box of the whole world counted as an obstacle, and so did sounds, lights and zones. Obstacles are now objects with collision enabled and items. In a world without objects candidates are checked against each other.
- **Fixed, `placement_check`:** for the same reason `free` was never true on a real map, and the level object of OLDWORLD counted as a collision.
- **Fixed, `suggest_waypoints` with `levels` > 1:** a point on the upper floor blocked the points below it. Nothing changes for `levels=1`.
- **Fixed, `add_object at`:** text instead of a number gives `invalid_params`, not an exception.
- `scenario_g07_engine.py` recreates its input world itself; unknown classes were checked again in the game.
- Corrected documents that described an outdated state (among others: unknown classes are kept in BIN_SAFE, not lost).

### 2026-12-22 — P1: the installer could delete the original game

- **Critical bug fixed:** `Install-ZenBridge.ps1 -Recreate` with a `-Target` pointing to the game's parent directory deleted that directory entirely. Earlier packages must not be used with `-Recreate`. The target is now compared with the game both ways using real paths, and only an unchanged copy with an installer manifest can be recreated; recursive deletion is gone. Rules, refusal codes and results: [INSTALLER_SAFETY.en.md](docs/INSTALLER_SAFETY.en.md).
- **Behaviour change:** `-Recreate` refuses when the copy contains anything new (also after using the preview). Give a new `-Target` directory then.
- The same kind of bug removed from `New-NativeTestGame.ps1`, both packaging scripts and the cleanup scripts; `extract_worlds.py` keeps changed worlds instead of overwriting them.
- New CI gate: `tests/app/test_installer_safety.py` (PowerShell 5.1 and 7).
- **A refusal no longer adds anything to the user profile:** under PowerShell 7 the installer caused `ModuleAnalysisCache-…` to be created. The test now detects any change of a file's content, write time and attributes. PowerShell's own startup file still appears, without ZenBridge too.
- **G-10, region boundary measured on OLDWORLD [game]:** a visible edge can appear on the boundary (contrast up to 65 levels where the original and the full compile have 0). A region is for trials; a world for release needs a full compile. Numbers (Polish): [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).
- `diag_region_polygons.py`: the negative control picks a region where the engine really changed the surroundings. In the "house" layout it used `room1`, where there is nothing to detect (218/219).

### 2026-12-21 — RC: P2 (persistence of the regional compile alone), API test suites, A05/I04/F05/A13, `script_patch_dat`

- **P2 from the audit of commit `230afe7` closed with evidence [game]:** `scripts/app/diag_region_polygons.py` has a new "P2" phase: (1) the world saved and reopened from disk as the baseline, (2) a light colour change, (3) **only** `compile_lighting` with `region`, a dump in the game process right before saving, (4) `save_world` with no full compile, (5) `open_world` from disk and a preview refresh, (6) a dump and a comparison of the pre-save state with the reopened state: structure, corner colours, corner attributes (normals, UV), lightmap content, inside and outside of the region, feature sharing. The previous "save → open" test compared against the state after a **full** compile, so it did not prove persistence of the region result itself.
- **Proof of order:** every API call and raw command in the window from the regional compile to the reopen is recorded, and the plugin leaves `compile_light_region enter/exit` entries in `zenbridge-native.log` (the full paths leave `compile_light … enter`, `compile_world light enter`, `mesh_compile light enter`). `region_compare.window_violations`: exactly one regional compile, zero full ones (in calls and in the log), order compile → save → open → refresh; missing evidence (empty records) is a violation, not a pass. **Negative control of the proof:** the same sequence with a deliberately injected full compile is detected (in calls and in the native log).
- **Results [game]:** house, `mid`, five regions (including an empty region) — **216/216**, `20261221-164602-polygons`; tile grid (boundaries on grid lines, through tiles, strip, floor, single tile, ceiling, empty region) with the negative control of the protection — **291/291**, `20261221-173709-polygons`. In all regions after saving and reopening from disk: 845 (house) / 1050 (grid) corners with no colour difference, corner attributes unchanged, lightmap content without differences, outside the region unchanged, no features merged or split away from the boundary. The inside of the region reopened from disk equals a full compile within engine noise (colours 0, maps ≤ 6.0 at the tolerance measured from noise). A region without polygons changes nothing (checked explicitly, not as an empty agreement).
- **Two fixes to my own diagnostic found on the way:** (a) the first version compared feature numbers of the in-process state with the state reopened from disk; the in-process engine has more features (713) than the saved world (535) because `ShareFeatures` merges them on save, so that condition always failed (5/5 regions) and was turned into a measurement; the sharing layout is judged in the same representation (baseline reopened from disk versus the region result reopened from disk); (b) the "inside = full compile" comparison took the last region of the list, which is the empty region (0 polygons), i.e. an empty agreement; the first region with lightmap polygons is now chosen and `> 0` compared polygons is required.
- **The documented boundary-feature limit is honoured:** a corner outside the region tied to the inside by a shared feature (same feature number, or same position and features equal by `S_FeaturesAreEqual`) may keep the old colour or take the colour of the inside corner; any other colour is an error. In these runs there were 2–14 boundary corners per region, none took the inside colour (the engine's default result for these layouts).
- **Tests against false passes [static test]:** `tests/app/test_region_persistence.py` (28 tests: every way a save could spoil a colour, attribute, map, structure, feature sharing or a change outside the region, and every violation of the order proof, including missing evidence and wrong order); `tests/app/test_region_compare.py` 67/67.
- **API test suite (offline, real backend, independent oracles):** `scripts/app/suite_{queries,editing,assets,world,scripts,geometry}.py`; described in `docs/API_TESTS.en.md`. They found: `add_waypoint(connect_nearest)` in several undo steps, silent ignoring of unknown container item keys, `dry_run` scatter with a nonexistent class, a wrong `format` in `waynet_import`, 69 false `.PFX` reports in `check_world_scripts`; all fixed.
- **New features (1.0):** `save_world uncompiled` (SAVE_ZEN_UC, A05), the **Spawn** tab and `spawnlist_spacernet.txt` (I04; `spawn_groups`, `spawn_group_set`, `spawn_group_delete`, `spawn_collect`), the `STATIC_LIGHT_NO_PORTAL` rule (F05), `bsp_summary.mode` (A13), `operation_progress` and progress of long operations in the GUI, 3DS/OBJ import in the Geometry tab, a faster `read_obj`.
- **F05 fixed and confirmed in the game:** a BSP sector's `node_indices` are leaf numbers (the `leaf_node_indices` array), not node indices; the earlier reading reported 2161 false lights on NEWWORLD. The rule now agrees with the engine for all 2750 static lights of NEWWORLD (13 outside a sector), and the outdoor and indoor houses have no unexplained disagreement (`scripts/app/diag_light_sectors.py` 19/19). New: `bsp_summary locate=[[x,y,z(,range)]]`, plugin diagnostics `vob_sectors` and `sector_dump`; `scenario_uncompiled_indoor.py` 25/25 in the game.
- **MIT licence** (owner decision): `LICENSE`, licence texts of every bundled component in `third_party/licenses` and in the package, new [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Earlier packages lacked these texts.
- **Visual C++ libraries:** the installer and `zenbridge.cmd` check for them (x64 and x86) and give Microsoft's download address.
- **Comparison with the menu of the original Spacer II:** [SPACER2_MENU.en.md](docs/SPACER2_MENU.en.md). F09 is not a gap; newly found gap: a fog switch in the preview.
- **Audit items closed that had been deferred to an owner decision (H11, H13, B07, F09):**
  - `camera_frame_from_view`: a cutscene camera key from the current view (position and rotation, or the target); in the game the camera stands exactly there.
  - `camera_presets_import`, `camera_presets_export`, `engine_dialog_cameras`: editing the dialogue cameras of `DialogCams.zen`; the engine loads the exported file and sees the change.
  - `place_on_ground(align_to_normal=true)`: aligns an object to the ground slope, one undo step.
  - F09 does not apply to a world file: the engine stores the sky controller only in saved games (0 occurrences in six worlds). `SendNewKeyPreset` and `ResetKeysDefault` in the H13 row are keyboard shortcuts, not cameras.
  - **Bug fixed:** `camera_add_frame` wrote an absolute `originalPose` also for `trajectory_for=1` (camera space). It now matches the game files: 16/16 frames of `DialogCams.zen` and 25/25 world frames.
  - Evidence: `scripts/app/scenario_cameras.py` 15/15 in the game, `suite_world.py` 109/109.
- **`oCNpc` in ZEN works in the game (I06, previously "blocked by the engine").** The cause was the written layout, not the engine: in a world (outside a saved game) the engine stores only `npcInstance`, while ZenKit wrote the full savegame layout and the game exited. ZenKit patch 0017; `add_object oCNpc` requires `npc_instance` (`npc_instance_required`), fields that exist only in a saved game are refused (`field_not_saved_in_world`), `duplicate_object` supports NPCs, and worlds with NPCs written by the engine can be read. Evidence: `scripts/app/scenario_npc_zen.py` 21/21 in the game (two NPCs, body from the script, position, save and reopen).
- **Installer:** Union does not start the game from a path with Polish characters or a tilde; the installer refuses such a place for the game copy before copying (use `-Target`), and the program returns `game_path_unsupported`. New real installation test `scripts/check-portable-install.py` 16/16. Readiness report: [RC_REPORT.en.md](docs/RC_REPORT.en.md).
- **GUI:** tab audit completed ([GUI_AUDIT.en.md](docs/GUI_AUDIT.en.md)); `geometry_open` on NEWWORLD takes 46 s instead of 87 s and shows progress; a world with a single BSP leaf is refused at once (`geometry_too_simple`) instead of crashing the engine after 4 minutes; the first frame of a small world no longer shows the game menu.
- **`script_patch_dat` confirmed in the game** (`scenario_pfx_dat.py` 12/12) and a **scenario for the effects of API commands in the engine** (`scenario_api_engine.py` 40/40 and 15/15).
- **`script_patch_dat` (saving PFX/instances without a Daedalus compiler):** changes numbers and texts in a script instance's constructor and writes a NEW `.DAT` file into `exports`; verified by the ZenKit virtual machine (the new file is loaded and read back, all fields other than the changed ones are equal, the changed ones have new values); refuses fields not assigned in the constructor, prototypes, and constants also used elsewhere. [suite] + [static test]; in-game compatibility (`engine_pfx_emitter` after swapping the file in the test copy) is not yet confirmed.
- **NEWWORLD and ADDONWORLD regression on the new plugin [game]:** `scenario_geometry.py --only newworld,addonworld` 34/34 (6643 s), `Gothic.ini` and the plugin restored.

### 2026-12-21 — G-10: feature memory corruption after save fixed; region checked on a real world (`vertex` mode)

- **Bug found and fixed [game]:** the previous design of splitting shared features replaced a polygon's feature pointers with `new` copies. Saving a world (`save_world_compiled`) itself splits and re-merges features (`UnshareFeatures`/`ShareFeatures`) and frees feature blocks through `feature[0]` (engine pool; 3-corner polygons have their own pool, disassembly of `Gothic2.exe`), so it freed our copies and handed their memory to other polygons: after the save two polygons pointed at the same block and corner `(242,2)` carried the UV of corner `(227,0)`. The bug appeared only in the `grid` layout (14 copies; region `ceiling`) and only after a save; the earlier green runs of the house (136/136, 123/123) did not show it; why is not established (hypothesis: the swapped corners there were not corner 0 of a polygon, or the freed block was not reused). Located with a dump of feature pointers (`light_dump` fields `fp`, `pfp`) before the region, after it and after the save (`scripts/app/diag_ceiling_probe.py`).
- **New design:** the plugin neither swaps pointers nor allocates features. The engine merges features of the same vertex when the normals have a dot product > 0.7 and the UV differ by at most 0.03 (`S_FeaturesAreEqual`, colour is not compared) and does so at every save, and a feature has one colour. Corners outside the box **without** such a counterpart inside the box return to their old colour; corners outside the box **with** one take the inside colour (the engine value) and are not restored, because the save would merge them anyway and the winner used to be arbitrary (the inside got the old colour). This is a limit of the engine data representation, not a bug: a vertex shared by the inside and the outside has one lighting value.
- **Real world, `vertex` mode [game]:** in the test house (also with `disable_lightmap` on floor, ceiling and wall) and in OLDWORLD vertex colours do not depend on light colour, position or range (measured: not one corner), so inside sensitivity cannot be triggered by changing a light. The stimulus is the difference between a relight and the original: a full `vertex` relight changes 43,954 corners of OLDWORLD (155,640 polygons, 469,894 corners). `scripts/app/diag_region_world.py` (`20261221-124500-worldregion`, **65/65** on the final plugin; an earlier run scored 58/59 with the only failure in the `Gothic.ini` checksum, see below): three regions. Dense cluster of changes: 2,253 changed corners inside reproduced by the region value for value, 41,668 changed outside stayed at the old colour; cluster cut by the boundary: 673 reproduced, 43,226 kept; area without changes: 43,954 kept. Corners not tied to the boundary: inside = full relight (0 differences), outside = baseline (0 differences in colours and attributes), also after save and reload. The baseline is the same world saved by the engine without a light change, because the save alone changes 26 corners of an untouched OLDWORLD (feature merging). Boundary classes (15 and 22 classes, 105–106 corners of 469,894): each uniform, the value chosen by the engine. Evidence that this is an engine invariant and not a consequence of the region: the same world saved by the engine **without any light change** has the same classes uniform (15/15 and 22/22, test `…baseline_engine_save_makes_mixed_classes_uniform`), and a feature has one colour, so a corner outside the box in such a class cannot keep a separate value. The class value is sometimes a blend that no member has (dense_cluster run: 43 of 106 corners outside the members' range); its source in `ShareFeatures` is not established, so the criterion is uniformity of the class and its share of the world (0.02% of corners), not a specific value. The earlier attempt at “value within the members' range” was my own idea with no basis in the data model and it failed; I replaced it with a criterion that follows from the data, and flag it here as a criterion change. Region time 80 s, full 80 s: the region is not faster.
- **Diagnostics:** (1) tolerance for a sample shifted by a fraction of a texel (3×3 window, the strict measure stays in the report): the tile grid exposed a sample lying on a texel boundary; 6 new tests, `tests/app` 283/283; (2) negative control: the command `compile_light_region … norestore` skips the protection and the diagnostics must detect it (they do: 23 colour levels outside the box in `vertex` mode); (3) `--layout grid` (floor, ceiling and wall of room 1 as a 4×4 tile grid, 7 regions on grid lines and through tiles) and `--layout vertexlit`; (4) `diag_region_memory.py`: after every recompute a world save and a dump of all corners; geometry, normals and UV must not change; `ZB_MEM_ALT=1` interleaves three regions in the same world without reloading.
- **Results after the plugin change [game]:** memory with interleaved regions and a save after every iteration **163/163** (30 iterations, features untouched after the region and after the save); `scenario_region_light` **10/10**; grid `mid` with negative control and reopen **180/180**; house `vertex` **118/118**; house `mid` 131/131.
- **Environment incident:** two interrupted `find /` commands stayed in the background (one with 12 million handles) and filled the kernel paged pool (7.7 GB), the virtual memory limit and the disk (page file), seen as `bad allocation` in `zenbridge-offline` and `MemoryError`; after the processes ended everything recovered (6.3 GB free). 1.8 GB were also reclaimed by deleting reproducible test saves (manifests `build/cleanup/20261220-install-test.json`, `20261221-test-saves.json`).
- **`Gothic.ini`:** after I interrupted the game with `taskkill`, the `gameAbnormalExit` counter in the test copy stays 1 (cause of the checksum failure in the 58/59 run: the same test started from a clean state passed 65/65 with the checksum matching; the diagnostics now print the differing lines).

### 2026-12-20 — portability in an isolated environment; a bug with Polish characters in paths fixed

- **New test:** `scripts/check-portable-isolated.py <package.zip>`: unpacks outside the repository into a directory with a space and “ąę” characters, runs `zenbridge.cmd stdio` with a scrubbed environment (no PYTHONPATH, PATH only System32, redirected profile), SHA-256 sums, no game files or private data, `describe` (203 commands), a new world, two objects, save with verification, close, no dependency on the repository. It replaces the requirement for a separate computer for the portability criterion in GOAL.md (own assessment: reliable for Python, the offline backend and paths; it does **not** check Gothic or Union).
- **Bug found:** in a directory with “ąę”, `new_world` ended with `file_not_found`, because `zenbridge-offline.exe` read UTF-8 paths (JSON, arguments) through the ANSI code page. User profiles with Polish letters are common, so the package would not have worked for some users. Fix: the manifest `src/offline/zenbridge-utf8.manifest` (`activeCodePage` UTF-8, `longPathAware`) linked into `zenbridge-offline`. After the fix 13/13 also in “ąę”; the same attempt in an ASCII path with a space passed before the fix as well.
- **Limits:** Gothic II and Union are ANSI programs; installing the game in a directory with Polish letters is not verified and may not work regardless of ZenBridge. Requires Windows 10 1903 or later (UTF-8 code page).

### 2026-12-20 — G-10 closed in the game: regional light compilation

- **Result [game]:** `scripts/app/diag_region_polygons.py` (`mid` mode, five regions, with save and reopen) 136/136, `20261220-190637-polygons`; `vertex` mode 123/123, `20261220-182259-polygons`; `scripts/app/diag_region_memory.py` 72/72 (30 repetitions in one process), `20261220-190302-memory`; `scripts/app/scenario_region_light.py` 10/10, `20261220-185156` (inside 0.02 against the full compile, 18.13 before the region). Outside the region the difference is 0.0 (maps and colours; in memory and after save and reopen).
- **The former “4.53 against 4.0” and “113 units” were not a measure of a defect but an artefact of blind measurements.** All lightmaps of one compile live in one texture atlas (house 128×128, RGB565); `GetTextureBuffer(0, buffer, X)` takes the pitch, so the old read covered one row; the atlas is repacked on every compile, so byte comparisons are meaningless. The old “map restored” checks could not detect anything, and the scenario changed the colour of one light (room 2 changes by 0.44 under a full compile).
- **Plugin:** splitting of vertex features shared on the region boundary, with restoring before `open`, `DisposeWorld`, `DisposeStaticWorld`; a registry of live `zCLightMap` (hooks on constructor 0x005F8EA0 and destructor 0x005F8F60; the constructor must return `this`); the `memstat` command; `light_dump` v3 (textures, maps, polygons, corners); **fix of a leak found by the memory test:** from the second region compile in one session 3 maps were lost, because only new maps were cleaned up; a map with no reference anywhere in the world is now released (30 repetitions: live maps constant at 18, unreferenced 0).
- **Diagnostics (fix P2):** `scripts/app/region_compare.py` (data completeness, structure, colours by corner identity, lightmap samples with a noise-derived tolerance), a rewritten `diag_region_polygons.py`, an extended `diag_region_memory.py` (control `ZB_MEM_CONTROL=full`), 67 tests in `tests/app/test_region_compare.py` for every false-pass case (empty result, missing record, different polygon and corner counts, colour swap between corners, invalid base64, repacked atlas). `tests/app` 277/277.
- **Noise and calibration:** two identical full compiles differ in 6–12 of 49 polygons with a map (max 4.2–5.2 on a 0–255 scale); the tolerance is the largest difference of three compiles, not less than 5.0, plus 1.0. One pair gave 2.0 once and 4.83 another time, so a single-pair measurement was unstable (the failures of the first run after the plugin change were due to this, not a regression).
- **Limits:** (1) regional compilation is not faster than a full one (the engine relights the whole world; the house takes about 0.4 s, 66 s through ZenBridge including open and save); (2) in `vertex` mode vertex colours do not depend on light colour in this world, so `mid` tests the region's sensitivity, and `vertex` confirms the protection outside the box (the engine changed 3–12 corners outside the box, 0 after restoring); (3) private memory growth of 6.5 MB over 30 repetitions is comparable to a plain full engine compile (7.4 MB in the control).
- Change: the `house` scenario in `scenario_geometry.py` uses a region covering all of room 1 (the old box left walls outside, so the “white room” check could not pass).
- **Large worlds after the plugin changes [game]:** ADDONWORLD (run `20261220-205615`) all world checks green (save verified, 10,134 objects and 1510 waypoints untouched, the box visible and blocking the hero). NEWWORLD in the same run failed at `refresh_preview` (`engine_move_failed`, preview file missing) while I was building and packaging in the same repository in parallel; a rerun of NEWWORLD alone with the same code: **19/19** (`20261220-213545`, 3605 s), including `gothic_ini_restored`. The cause of the first failure is a hypothesis (collision with parallel activity), not established. `ctest` after the manifest change: 2/2 (offline 116 s, app 11 s).
- **Geometry regression after the plugin changes [game]:** `scenario_geometry.py --only house,uncompiled,edits,materials,occluder,oldworld` 96/97 (`20261220-193638`); the only failure was the old proxy “room after the region is white”. Room 1 also receives the yellow light of room 2 (range 1100 passes through the wall), so component balance is not a measure. Replaced by checks that green disappears and the image after the region equals the image after a FULL compile (`house_room1_region_matches_full_compile`, 0.04 against a threshold of 4.0); `--only house` after the change 36/36 (`20261220-204122`).

### 2026-12-20 — disk audit of C: (read-only); 5,563 MB free (up 5.3 GB: 1.6 GB verified deletions, about 3.7 GB with no identified cause)

- **Audit (read-only):** one NTFS volume (C:, 58.08 GB), no other volumes. Usage: `C:\Windows` 21.6 GB (incl. `SoftwareDistribution` 1.2 GB), `C:\Users` 16.4 GB (desktop 12.3 GB: ZenBridge 11.06 GB and `DO_USUNIECIA` 1.24 GB; `.cache\codex-runtimes` 1.2 GB; `.codex` 0.53 GB; `.claude` 0.47 GB; `AppData` 2.3 GB), `Program Files (x86)` 9.3 GB, `ProgramData` 2.15 GB, `Program Files` 1.4 GB. Pagefile `pagefile.sys`: 6,581 MB allocated, 1,916 MB in use. `hiberfil.sys`: 1,558 MB. Recycle bin 1 MB, `C:\Windows\Temp` 0 MB. VSS shadow copies: not accessible without administrator rights. The visible totals match the volume usage (~58 GiB), so there is no hidden allocation.
- **Why deletions did not increase free space:** control test in `build/` (write and delete 60 MB of random data, `df` reading): free space drops by 60 MB and returns after deletion. Batches D (732 MB) and E (170 MB) raised free space by exactly the removed size. The earlier discrepancy (about 1.5 GB removed, about 60 MB gained) is **not fully explained**: free space stayed at about 234 MB during the removals, then rose to 3,906 MB around 12:11 with no recorded cause. Ruled out: hard links (0 files with link count > 1), shadow copies (no access), Storage Sense (last attempt 09:36 failed), growth of session folders (tens of MB). A PowerShell measurement (`Win32_LogicalDisk`) during a 60 MB write showed no drop while `df` in Bash did; the cause of that difference is not established.
- **Removed (SHA-256 manifests in `build/cleanup/`):**
  - batch C (`20261220-batch-C.json`): `build/dist-candidate-20261220b` (the package contained game world files, which violates the portability criterion) and `build/dist/zenbridge-rc1` (an old package), except the blocked file `base.ZEN.e47da78a86624fe6.bak`; the Blender ZIP archive (the extracted copy with `blender.exe` remains).
  - **Correction:** three files `ZB_LIVE*.ZEN` in `sandbox/native-regression/game/_work/Data/Worlds` were copies of original worlds (SHA-256 identical to the original, read-only, timestamps 2002–2003). They were classified in error. They were moved to the trash and immediately restored to their place (SHA-256 verified). They were not removed.
  - batch D (`20261220-batch-D.json`): 426 files, 732 MB: scenario runs not described in the docs and not the newest (PNG screenshots, `.ZEN` saves, `.bak` copies). `result.json` and logs remain.
  - batch E (`20261220-batch-E.json`): 27 files, 170 MB: intermediate binaries (objects, saves, textures) in experiment folders with no docs entry (`roundtrip-d5`, `tex-san`, `roundtrip-tex`, `tex-subset-200/300`, `d5-unc`, `tex-small`, `oldworld-portal`). Logs and text results remain.
  - an empty shell `build/dist-candidate-20261220b`.
- **Deliberately kept:** `build/zenkit-src` (103 files differ from `reference/ZenKit`, they hold research patches), `save-tx-work-20261220` (evidence of the transactional save), `oldworld-keep`, `bisect-P`, all cited runs, `sandbox/worlds`, `game/`, packages `20261220` and `20261220c`.
- **Packages:** checked `build/dist/zenbridge-portable`, `dist-candidate-20261220` and `dist-candidate-20261220c` and all ZIP archives under `build/`. They contain no `.ZEN`, `.VDF`, `.MOD`, `.MDS/.MDL/.MRM`, `.TGA`, sound or video files.
- **State:** 5,563 MB free, stable at idle (60 s). The 5 GB minimum from the task is reached. The 2 GB threshold (AGENTS.md item 7) is exceeded, so operations that need much space are unblocked. Reaching 8–10 GB needs owner decisions (ROADMAP, consents section).
- **Outside the granted scope, not touched:** `DO_USUNIECIA\install-test-game-copy-20261220` 1.22 GB (blocked by the safety guard); `C:\Windows\SoftwareDistribution` 1.2 GB and `ProgramData\Package Cache` 0.54 GB (need administrator rights); `hiberfil.sys` 1.56 GB (hibernation, owner consent needed); `.cache\codex-runtimes` 1.2 GB and `.codex` 0.53 GB (Codex caches, not ZenBridge artifacts); `.claude` 0.47 GB and `AppData\Local\Claude-Data` 0.44 GB (Claude history and app state); `Temp\claude` 0.43 GB (this session's results).

### 2026-12-20 — static tests 210/210; partial disk cleanup; 2 GB threshold still blocked

- **Static test:** `tests/app` 210/210 after adding `light_dump` to the command catalogue (`src/app/zenbridge/catalog.py`, G-10 diagnostics, read-only). The test `test_every_plugin_command_is_classified` had been failing since commit c91db85. Audit of the matrix `scripts/check_spacer_matrix.py`: 25/25 PL/EN areas, 22/22 cited paths exist.
- **Python:** tests run with the bundled `build/tools-python/python.exe` (3.12.7). No system Python is on PATH.
- **Disk space (AGENTS.md, item 14):** at the start of this part C: had 242 MB free (below the 2 GB threshold, item 7). Removed after SHA-256 verification, with manifests in `build/cleanup/`:
  - `DO_USUNIECIA\g07-engine-20261218` and `g07-scratch-20261218`: 870 MB of G-07 test saves (33 files, `20261220-trash-g07-tests.json`; the `manifest.tsv` from the first session copied alongside).
  - `build/dist-candidate` (an old package duplicating the worlds of `dist-candidate-20261220b`, not cited in the docs), two older `app-g07-engine-scenario` runs (saves and `.bak` copies; `result.json` kept), and one `.bak` copy from `save-tx-work-20261220`: 111 files, 411 MB (`20261220-batch-A.json`).
  - `sandbox/g07-structure`: 282 MB of test saves from the unknown-class experiment, reproducible with `scripts/offline/unknown_class_preservation_test.py` (`20261220-batch-B.json`).
- **Not removed (safety guard, not bypassed):** `DO_USUNIECIA\install-test-game-copy-20261220`, 1.22 GB; manifest `build/cleanup/20261220-install-test.json`. It is the largest remaining item. The decision is recorded in `docs/ROADMAP.md`.
- **Not removed:** `build/dist/zenbridge-rc1/work/backups/base.ZEN.e47da78a86624fe6.bak` (blocked since 2026-12-18; not retried).
- **State after cleanup:** about 0.3 GB free on C: (measured before closing this part). Still below the 2 GB threshold: world saves, DLL compilation, full in-game runs and the candidate package stay on hold (AGENTS.md, item 7). Files in `build/cleanup/` are not in Git (`/build/` in `.gitignore`).
- **Outside AGENTS.md scope:** Claude application data in the user profile (`.claude`, `AppData\Local\Claude-Data`, `AppData\Local\Temp\claude`) takes about 0.4–0.5 GB each. The agent does not clean them.
- **Not completed in this part:** the G-10 fix (maps outside the box, leaks), repeatable G-18 tests, full G-14 verification, GUI audit in a browser, in-game regressions, regional compile and save/reopen tests, the 1.0 candidate. These need more than 2 GB of free space and in-game runs.

### 2026-12-20 — fresh candidate package; installer partly; disk space freed

- Package `build/dist-candidate-20261220/zenbridge-portable` (98 files, 25.4 MB, ZIP 12.1 MB) built with `scripts/package-portable-app.py --zip`. Smoke test from the package: 203 API commands, the offline backend responds; game-resource check: no Gothic in the package.
- The installer `Install-ZenBridge.ps1` (package `20261220b`) with `-UnionFrom sandbox\union-overlay` (7 Union files from the test copy, outside the package and outside the original game) **completed a full install** to `build\install-test-20261220b\game-copy`: game copy, plugin, Union, extraction of OLDWORLD/NEWWORLD/ADDONWORLD, `-Check` green, `describe` through `zenbridge.cmd stdio`: 203 commands. The earlier block (no Union in the package or the game) was resolved by pointing at the existing test copy. The test copy was moved to `DO_USUNIECIA` with a SHA-256 manifest (336 files, `build/cleanup/20261220-install-test.json`); permanent removal is left for manual action because the tool blocked removal of that path. (Previously: the earlier text said the install was blocked by missing Union files, which is superseded by this entry.) (`Data\Union.vdf`, `System\Union.patch` and the others), and Union is neither in the repository nor in the game directory. The installer refused before copying (nothing was copied). Unblocking needs Union 1.0m supplied by the owner.
- E3 (Spacer II matrix): the PL and EN matrices are updated with the results of stages 2–3 (header 2026-12-20; rows 2, 14, 17, 21). Audit: PL/EN statuses match in all 25 rows, and all 22 cited paths exist. Row 21 no longer says intermediate rain does not work (confirmed in the game). E3 is ticked in ROADMAP PL and EN.
- Candidate package `20261220c` built after the DLL changes (smoke test 203 commands). Free space on C: 2.07 GB; the installer test copy in `DO_USUNIECIA` is still not removed (the tool blocks the removal).
- G-10 (vertex diagnostics): a new read-only plugin command `light_dump` (writes to a file) and `scripts/app/diag_region_polygons.py` (`20261220-085208-polygons`). Result: with the region compile, corners outside the box whose vertex feature is shared with a polygon inside change by up to 113 units (the current checks do not detect this); comparing region and full vertex colours is not a measure of G-10 (the full compile does not change vertex colours). The fix requires splitting features at the boundary (memory risk). **Open.**
- G-10 (diagnostics, result unchanged): a control without a region compile (`scripts/app/diag_region_control.py`) shows that the colour change alone does not change the picture (0.0). Boundary 1014.5: interior 4.52, room 2 0.5. Boundary 1015: interior 3.7, room 2 5.72. Light box +1500: interior 4.53 (light reach is not the cause). Conclusion: polygons crossing the boundary are classified as inside as a whole; needs polygon-level diagnostics. The result stays **open** (4.53 against a threshold of 4.0); the matrix is updated.
- GUI and model preview fixes: the "Preview in engine" button is refreshed when the preview state changes (it used to stay disabled); `preview_model` frames the model on the surface the camera looks at, instead of above the camera where the engine drew no world. `scenario_agent` checks `preview_model_*` 4/4 and the full run 68/68; `zenbridge_app` passes. The candidate package must be rebuilt after these changes.
- GUI (`docs/GUI_AUDIT.en.md`, section 4): Assets partly (search, metadata and model preview work after the fixes); Geometry partly (`no_geometry_workspace` is correct; opening the workshop on NEWWORLD measured at 87 s: whole-world export to OBJ and parsing in Python; progress or a shorter path to be decided). Ending the server from the GUI restored `Gothic.ini`.
- Disk space (AGENTS.md, items 1–9, 14–15): before packaging C: had 3.16 GB. `build/dist/zenbridge-modtest/work` (134 files, 563 MB: test saves, backups, screenshots and the session of the modder/agent, reproducible by the scripts; the evidence in the `result.json` files is kept) was moved to `DO_USUNIECIA`, its contents checked (134/134, sizes match), then permanently deleted. The manifest with the SHA-256 of every file: `build/cleanup/20261220-disk.json`. Afterwards C: has 4.00 GB free (below the 5 GB warning, above the 2 GB pause threshold).
- `build/dist/zenbridge-rc1/work` (0.49 GB) was not deleted: its reproducibility from the current repository cannot be verified (it is an old RC1 package).

### 2026-12-20 — regression batch: all engine scenarios green

- Batch `build/regression-batch-20261220/SUMMARY.txt` (sequential, test copy): modder 13/13, agent 68/68, g20 3DS 17/17, convert_object 15/15, NPC 13/13, material_group 6/6, render_view 13/13, compile_progress 18/18, g07_engine 14/14, view_range 9/9, rain_hold 14/14, stability 98/98.
- `check_save_transaction` 9/9 (real offline backend, transactional save, Undo after save, refused overwrite, Undo after refusal).
- `ctest` in `build/integration-x64`: 2/2 (zenbridge_offline 117 s, zenbridge_app 11.6 s).
- Still open: the G-10 interior (geometry regression 126/127, check `house_room1_region_relit_white`) and the leak of restored maps; `scenario_region_light` 9/10 (run `20261220-003539`, the only failure `inside_region_matches_full_compile`).

### 2026-12-20 — geometry regression: 126/127

- Full regression `scripts/app/scenario_geometry.py --only oldworld,house,uncompiled,edits,materials,occluder,newworld,addonworld` (`build/app-geometry-scenario/20261220-011910`, 10,769 s): 126/127 checks. The only failure is `house_room1_region_relit_white` (23.8/41.6/18.1), the G-10 interior check known since 2026-12-19. OLDWORLD, NEWWORLD and ADDONWORLD (save, geometry, BSP, portals, collisions, WayNet, lighting) passed.

### 2026-12-20 — G-18: effect visible; darkness does not depend on the clock

- `scripts/app/scenario_pfx_preview.py` 22/22 (`20261220-010535`): visibility is measured as pixels changed against the baseline frame (6312), not red pixels. The screenshot was viewed: glowing particles in the test override colour.
- Diagnostic `scripts/app/diag_sky_refresh.py`: outdoors, noon and midnight give the same brightness (3.73/5.12/9.84 and 3.76/5.15/9.91). The `sky_refresh` command (UpdateWorldDependencies on the sky) changes nothing. Interiors lit by torches do not depend on the clock either. Open: why the outdoor preview lighting does not react to the clock.
- The earlier hypothesis "setting the clock does not work" is wrong for interiors (torch lighting) and unconfirmed for outdoors (result above).

### 2026-12-20 — G-10: region box covers room 1; measurement noise

- The `scenario_region_light.py` region box now covers the whole of room 1 (`x 0..1014`, `y 0..430`, `z 1000..1800`). The previous box left room 1's walls (x = 30, z = 1770) outside the region, so the whole-image comparison measured their restored, old lighting. The interior difference fell from 8.65 to 4.53 (threshold 4.0, unchanged).
- A box to x = 1030 (the whole partition wall) gave 3.7, but changed room 2 (5.72 > 3.0) because its wall falls inside the box. The 1014 boundary keeps room 2 outside.
- Measurement noise (`scripts/app/scenario_noise_floor.py`): two identical full compiles differ by 0.02. The 4.53 difference is therefore real, not noise.
- Open: the remaining interior difference 4.53 (largest in the top right of the image and near the door) and the leak of restored maps. The regional pass creates 25 maps inside, a full compile 17 maps in the whole world.

### 2026-12-20 — G-14: `smooth_seconds` in real seconds

- `engine_set_rain(weight, smooth_seconds)` now takes real seconds. The engine works in a fraction of a game day and clamped values to 1, so a 5 s fade used to last almost a whole day. The plugin converts seconds through a game day of about 6000 s (`kGameDaySeconds` in `src/native/plugin/zenbridge_plugin.cc`).
- In-game measurement (`scripts/app/scenario_rain_units.py`): the `masterTime` rate is 1/6000 per second; fades of 5 s and 20 s lasted 5.09 s and 20.08 s.
- The fade shape is not linear (weight 1 up to about 70 % of the window, then a drop to 0). The documentation does not assume linearity.
- `scripts/app/scenario_time_rain.py` 15/15: the clock runs during the fade (it was previously tested with the clock stopped); after 4 s rain still runs, after 9.5 s it is gone.
- Finding during measurement: switching rain on with `smooth_seconds` 0 while the clock runs switches it off at once, because a zero-length window lies in the past. Scenarios switch rain on with the clock stopped.
- Compatibility matrix (PL/EN): the `smooth_seconds` item is closed.

### 2026-12-19 (part 4) — P2: a failed save keeps Undo; G-10 restoring maps outside the box

- **G-10 interior diagnosis (2026-12-19 evening):** the interior difference after a region compile fell from 12.07 to 8.65 after fixing the region definition in the scenario (the room ceiling is at y = 420 and the region ended at y = 400, so the ceiling counted as outside). Without restoring the pointers the difference is 0.02, so the restore changes the interior through shared maps: 7 maps were shared by polygons inside and outside. The engine does not regenerate maps for polygons inside whose maps were zeroed in the regional pass (11 of 15). Experiments without effect: reordering `treePolyList`, a wider light box, `nullptr`, the `mustRelight` flag. Open. The reference-counted restore does not release new maps (a leak, to be resolved).
- **G-14 immediate rain switch-off:** `engine_set_rain` with weight 0 and 0 s clears the weight and `raining` (before, the weight stayed 1, because a degenerate fade window gives weight 1 in `zCSkyControler_Outdoor`). The plugin moves the window into the past (`scripts/app/scenario_time_rain.py`, 14/14). Correction: the earlier "fade-out in 5 s" was wrong (the test started with rain already off); the engine takes `smooth_seconds` as a fraction of a day clamped to 0..1, not as seconds. Open: the unit of the parameter in the API.
- **Geometry regression (OLDWORLD):** the default run 93/97 (`build/app-geometry-scenario/20261219-173329`). Three crash checks were a scenario fault: the test sent SIGTERM to a pid from `status` that was stale (the engine starts during the compile), so the compile was not interrupted. The `Gothic2.exe` detection now uses processes started from the test copy. Isolated OLDWORLD run: 22/22 (`build/app-geometry-scenario/20261219-184222`), including a game crash during the compile reported as `compile_failed` with the revision kept. The inside check of the box after the region compile (G-10) remains failing.
- **Transactional save (P2):** `save_world` no longer clears the ZenBridge history before saving. The backend must commit the session before `save_experimental` (it rejects an open session), so after a failed save (`verification_failed`, a write error, a backend refusal to overwrite, backend loss during the save) the edit session is rebuilt from the command log together with the Undo/Redo stack. The current revision and `unsaved_changes` stay unchanged. After a successful save the history starts at the saved revision. Backend loss during the commit rebuilds the session to its state before the save. A rebuild after a failed save does not increase the `recoveries` counter.
- **P2 tests:** application tests 210/210. `test_failed_save_leaves_the_world_editable` performs Undo after `verification_failed`; the `SaveHistory` class (7 cases) covers a write error, a refused overwrite before and from the backend, backend loss during the commit and during the save, a successful save, and a failed save after a successful one. On the real backend `scripts/app/check_save_transaction.py`: 9/9 (save, history cleared after save, edit after save, Undo, refused overwrite without loss of state, Undo after the refusal).
- **G-10 (plugin, measured in the game):** the mechanism is in `zCWorld::GenerateLightmaps` (Addon 0x0062F3A0): it releases and zeroes the polygon lightmaps. The plugin restores the original map pointers outside the box with correct reference counts. Result 9/10 (`build/app-region-light-scenario/20261219-172251`): checks outside the box 5/5. The failing check is the inside: 11 of 15 polygons in the box have no lightmap after the region compile (12.07 against a threshold of 4.0).
- **Open:** the inside of the box after a region compile (the engine does not rebuild maps for all polygons in the regional pass); a leak of new maps with no polygon (the engine reference counts are sometimes too low); the full regression after the changes are closed; the candidate package; the E3 and GUI browser audits.

### 2026-12-19 (part 3) — G-20 in the game, G-14 rain and view range, G-18 visually, open_world

- **G-20 3DS file:** a file exported from Blender 2.79 (its built-in 3DS exporter, not from the repository) imported, scale, axes, UV, materials, compile, save and in-game test: 17/17 (`scripts/app/scenario_g20_external_3ds.py`). Limitation: Blender 2.79 writes vertices in world space plus the object matrix, so objects with a translation or rotation must have their transform applied before export.
- **G-18 PFX visually:** the game screenshot shows the red particles of the effect (0 → 2583 pixels in `scripts/app/scenario_pfx_preview.py`, 22/22).
- **G-14 intermediate rain intensity:** new commands `engine_rain_hold(weight)` and `engine_rain_hold_off`. The plugin holds the effect weight in every frame; the engine itself switches rain 0/1. In the game, weights 0, 0.3, 0.7 and 1 read back in every frame and the sky greys monotonically (`scripts/app/scenario_rain_hold.py`, 14/14). Droplet emission is non-linear: at 0.3 almost none are visible.
- **G-14 view range:** the zone field `vob_far_plane_z` limits the visibility of VOBs; saving and reading back after reload agree (`scripts/app/scenario_view_range.py`, 8/8). The range does not change BSP geometry.
- **open_world:** relative paths resolve against the project directory (not the process working directory); a missing file is reported as `file_not_found` with the path; a corrupt world reports the read error of the verifying process instead of the generic "file probably corrupt" message (commit 6a57ff2).
- **GUI commands vs API:** the earlier figure "75 commands in the GUI" was wrong. The verified count is 201 API commands (`describe`, 14 groups); the GUI Commands tab shows all of them. Two rain commands were added: 203.
- **Tests:** `ctest` 2/2 (offline 116 s, app 10 s); app tests 201/201. Fixed a GUI test that did not include the engine commands from `catalog.ENGINE`, and classified the rain diagnostic commands with a reason.
- **Disk:** removed `build/install-test-candidate` (504 files, manifest `build/cleanup/20261219-install-test.json`). Free space on C: fell below the 5 GB threshold. The game copy `zenbridge-modtest/game-copy` (1.2 GB) had already been permanently removed on 18.12 after verification (`build/cleanup/manifest-20261218-dup-gamecopy-permanent.json`); the earlier wording of this section was out of date.
- **Open:** G-10 (restoring lightmaps outside the box does not pass its checks; needs restoring `zCLightMap` pointers with reference counting), full in-game regression after the plugin changes, GUI audit against the API and Spacer II, E3 matrix audit, candidate package after the fixes.

### 2026-12-19 (part 2) — G-15 in the game, Effects tab in the GUI, installer and the 1.0 candidate package
- **G-15 material groups:** 6/6 in the game (`scripts/app/scenario_material_group.py`): a WOOD group set in the workshop reaches the engine at compile, survives save and reload (group 3); an unchanged material stays at 0.
- **G-18 PFX in the GUI:** the “Efekty” (Effects) tab (preview, state, emitter fields with overrides, stop with preset restore) checked in the browser on OLDWORLD. Particle counts in the GUI were not confirmed visually.
- **G-14 rain:** the experiment writing an intermediate weight (`scripts/app/scenario_rain_direct.py`) did not work: the engine returns to 0 in the next frame; a hook on the sky update is needed.
- **Installer:** the full installer test of the candidate found a world extraction error (a read-only file in the game copy); fixed (commit b3ace05). After the fix the installation ends without warnings, all three worlds extracted.
- **Candidate package:** 98 files, 25.3 MB, archive 12.1 MB, smoke test 201 API commands, no game resources. Checked: stdio (`describe`, `status`), HTTP (token, refusal with a bad token, clean shutdown), agent client tests 7/7, the `01_inspect.py` example on the installed OLDWORLD.
- **Still open:** G-14 (sky-update hook), G-10 (outside-box maps), G-20 (blocked: no 3DS file), E3 (matrix update after the full audit), full game regression and the matrix audit.

### 2026-12-19 — N24 closed in the game; commands tab in the GUI
- **N24 (compile progress and cancel):** confirmed in the game: `compile_progress` answers in about 0.1 s during a compile, `compile_cancel` stops the lighting compile without changing the world or geometry, the engine shuts down, `Gothic.ini` returns to its state before the start, and the vertex recompile succeeds.
- **N24 large world:** a full `compile_geometry` (lighting=low) on NEWWORLD takes about 61 min with stages; the save is verified (0 differences), reopening matches (23288 objects, 2959 WayNet points). Result: 21/21.
- **Fixed:** `compile_progress` and `compile_cancel` waited for the end of a compile because they went through the change journal (core lock). They are excluded from the journal (commit 19d6e7f).
- **Fixed:** the "Stan" button in the geometry workshop showed world counts instead of the workshop state (commit 60fddef).
- **GUI:** the "Polecenia" (Commands) tab builds a form from the parameter description of every API command; destructive commands ask for confirmation. Checked in the browser: open, empty workshop, status, add object, undo, redo.
- **Scenario:** the long compile uses its own client with a 6 h limit; the first run of part 3 stopped at the default 600 s limit (commit 2c424db).
- **Gothic.ini stability:** 20 cycles (`scripts/app/scenario_stability.py`, result 98/98 in `build/app-stability-scenario/20261219-014938/result.json`): server restart, OLDWORLD open, normal and full preview refresh, shutdown and fault modes (server killed, game killed, shutdown straight after a refresh). After each stop `Gothic.ini` has the checksum from before the run (checked at 0–20 s), and no game or offline process is left.
- **Fixed:** after the server was killed during work, the test copy's `Gothic.ini` stayed modified until the next engine start. The backend now restores it when it is created (commit 7c71338). The earlier failures (one NPC run and one region run) did not recur in the 20 cycles; their cause is not confirmed.
- **G-15 material groups:** 6/6 in the game (`scripts/app/scenario_material_group.py`): a WOOD group set in the workshop reaches the engine at compile, survives save and reload (group 3); an unchanged material stays at 0.
- **Still open:** G-14 (intermediate rain intensity, needs a hook on the sky update), G-18, G-20 (blocked: no 3DS file), G-10 (outside-box maps), E3 and the 1.0 package are not done yet.
- **Known, to fix:** `open_world` with a relative path reports `world_parse_failed` ("the file is probably corrupt") although the file is fine; an absolute path is needed.

### 2026-12-18 (part 5) — G-10 in the game: extended light box; outside maps still not preserved
- **Fixed:** the room inside the box matches a full compile after a region compile (2.0 against 18.1 before the region, threshold 4.0). The cause was the light list: the engine uses only lights whose range fits the box, so the light box now covers the range of every light touching the region (`compile_light_region` takes 12 numbers instead of 6).
- **Vertices outside the box:** 0 changes after the restore (the engine changed 62 outside vertices before).
- **Still open:** the engine replaces the lightmaps of polygons outside the box with new objects of a different buffer size (64 instead of 256 bytes, also with `mid`). Their data cannot be restored without the original object, and keeping a reference to the original changes the result inside the box (checked twice). The room outside the box differs by 2.07 after the region compile (full compile: 0.44). `scenario_region_light.py` reports these as failing checks; the criteria were not lowered.
- **Plugin:** earlier issues in this run were fixed: writing map pointers with references could release objects used by the inside. The current version does not change map reference counts.
- **Tool:** `scripts/app/scenario_region_light.py` (builds the house, compares the initial state, the region and a full compile; swaps and restores the plugin in the test copy).

### 2026-12-18 (part 4) — G-11 in the game after a full refresh; worlds regenerated from the game
- **G-11:** NPCs inserted by `engine_npc_spawn` are recorded in the session and, after a full preview load (`refresh_preview full=true`), inserted again into the new game process. Confirmed in the game: 1 of 1 inserted, and the NPC is found after the refresh (scenario 13/13, `scripts/app/scenario_npc.py`). The list is cleared when the world changes.
- **Bug found in the game:** when all four preview files (`ZB_LIVE*.ZEN`) were held by a running game process, the refresh failed with `engine_file_busy`. The backend now stops the game and retries the load once. The exact cause of the lock is not fully established; the run that caused it did not recur after the fix.
- **Gothic.ini:** the first NPC scenario run failed `gothic_ini_restored`. On a repeat run (13/13) the file came back identical to the copy from before the run (evidence: `Gothic.ini.before` and `.after` in the result folder). The first mismatch could not be reproduced or explained.
- **Worlds from the game instead of copies:** `scripts/ensure_worlds.py` regenerates OLDWORLD, NEWWORLD and ADDONWORLD from `game/` (extraction via `scripts/portable/extract_worlds.py`, with the path to `zenbridge-offline.exe` passed explicitly). The regenerated files are identical (SHA-256) to the copies in `sandbox/worlds/extracted-gothicvdfs`. Redundant copies in `build/dist/zenbridge-modtest/worlds` (130 MB; manifest `build/cleanup/manifest-20261218-modtest-worlds.json`) and the game copy in `DO_USUNIECIA/zenbridge-duplicates-20261218` (1222 MB; manifest `build/cleanup/manifest-20261218-dup-gamecopy-permanent.json`) were deleted permanently after verification.
- Application tests: 199/199.

### 2026-12-18 (part 3) — portable package and GUI
- **Portable package** (`scripts/package-portable-app.py --zip`): 98 files, 25.3 MB, archive 12.1 MB, 201 API commands in the smoke test. The SHA-256 sums in `SHA256SUMS.txt` match the archive contents; the archive holds no game data.
- **GUI:** the selected-object panel can change the object's class (`convert_object`). If the new class lacks fields, the GUI asks for consent with the field list; a refusal leaves the class unchanged. Checked in the built-in browser.
- **Disk cleanup:** 137 verified screenshot PNGs of superseded scenario runs were removed (327 MB; the `result.json` files stay; manifest `build/cleanup/manifest-20261218-scenario-frames.json`), and the reproducible check package (25 MB).
- **Owner decision (not deleted):** `build/dist/zenbridge-modtest/worlds` (copies of the original worlds, identical to the extracted ones in the sandbox) and the game copy in `DO_USUNIECIA/zenbridge-duplicates-20261218` (1.2 GB).
- Offline tests: 158/158 (48,028 assertions). App tests: OK.

### 2026-12-18 (part 2) — package without Gothic data; convert_object in the API; G-10 plugin bug
- **1.0 package:** the game copy was removed from `build/dist/zenbridge-rc1/game-copy` (342 files, 1222 MB). 327 files were identical to the `game/` install (SHA-256); the rest are Union files, test configuration, the plugin and working worlds. Manifest: `build/cleanup/manifest-20261218-rc1-game-copy.json`. `scripts/package-portable-app.py` refuses to build a package with game files (`check_no_game_data`); the game is copied from the user's install by `Install-ZenBridge.ps1`.
- **G-17 in the app API:** `convert_object` (`api.py`, `core.py`, classification in `catalog.py`); in the engine `scripts/app/scenario_convert_object.py` 15/15 (class changed, position and child kept, undo restores the class).
- **Object count reconciliation (G-07):** NEWWORLD: backend 23,288, engine 23,415, difference 127 fully explained by `scripts/app/reconcile_counts.py` (effects `oCVisualFX` created by the engine, level-compo objects outside the vob tree, the name `zCPFXControler`, a few lights, vobs and an NPC added on load). Two loads give the same total; only the positions of animated objects change. Tests `ReconcileCounts`.
- **G-07 regression:** the counter-name check (`childs0..N-1`) returns `counters_checked`; the tests `G-07: adding ...` and `G-07: removing ...` require `counters_checked > 0`.
- **G-10 plugin bug (fixed):** the `compile_light_region` command was handled by the `compile_light` branch (prefix match), so the box was ignored and the whole world was compiled. The earlier claim about an engine API limit was wrong. After the fix, vertex colours outside the box are restored (the room outside the box stays unchanged). Remaining: lightmaps inside the box are computed only for lights whose range lies in the box, so the room inside is lit less than with a full compile (`house` 34/35). Restoring only the lightmap pointers outside the box breaks the room outside, so the texture data must be kept.

### 2026-12-18 — G-17 class conversion in the backend; G-10 cause in the engine API
- **G-17 `convert_object` (backend):** changes a VOb's class, keeping its id, position and subtree (the children move to the new object). Common fields are copied by `copy_vob_base` (`src/offline/vob_types.cc`). Fields the new class lacks need `allow_loss` (error `conversion_would_lose_fields` with the field list). Undo and redo work inside the edit session (test `G-17: convert_object ...`). The program does not expose it yet (`OFFLINE_EXCLUDED` with the reason).
- **Limit on undo:** `commit_edit` clears the undo stack, so a conversion can be undone only within the same edit session. This is the existing session model, not a change made by G-17.
- **G-10 (cause, result unchanged):** `scripts/app/scenario_geometry.py --only house` is still 33/35. The engine's `zCWorld::GenerateStaticWorldLighting` has only the VERTLIGHT modes (`reference/apis/.../zWorld.h`). Vertex lighting recomputes the whole world, and the box limits only the lightmaps, so the room outside the box changes. The criterion is not lowered; the next step is to limit the vertex lighting outside the box, or a custom pass.
- Offline tests: 158/158 (48,025 assertions). App tests: 195 OK.

### 2026-12-18 — G-07 in the game: cause found and fixed, Gothic.ini after the game ends
- **Cause (proven in the engine):** the save with units of an unknown class (`splice_units`) wrote the counter name `childs0` twice (the VobTree root and the first node), so every later counter name was shifted by one. The engine then loaded only part of the world (15,892 of 22,237 objects). The same world without the units loads completely (22,238). Fixed in `src/offline/binsafe_raw.cc`; the save verification now checks that counter names are sequential.
- **Gothic.ini:** stopping the game killed only the main process, and child processes could rewrite the file after it was restored. `stop()` now ends the whole job (`ActiveProcesses = 0`), and only then restores `Gothic.ini` and checks it against the backup (`src/app/zenbridge/engine_backend.py`). Verified: `processes_left = 0`, the file came back byte for byte, the backup was removed.
- **G-07 in the game after a structural change:** `scripts/app/scenario_g07_engine.py --structure`: 17/17. The engine sees the added object (1), the removed leaf lowers the count by one (177 → 176), and the counts match the offline backend.
- **Tools:** `scripts/offline/binsafe_tree_inspect.py` (BIN_SAFE tree and counter names), `scripts/app/engine_load_check.py` (engine load with SHA-256 checks and the `Gothic.ini` check).
- **Cleanup (AGENTS.md items 14–15):** 13 reproducible diagnostic files and G-07 test saves (735 MB) were moved to `DO_USUNIECIA` with the manifest `build/cleanup/manifest-20261218-g07-diag.json` (local, outside git), then deleted after checking.
- **Open:** the game copy in `build/dist/zenbridge-rc1/game-copy` (`Data/*.vdf` files) must not go into the 1.0 package (AGENTS.md item 3). Removing it needs the owner's decision, because it is an installation copy.
- Offline tests: 157/157 (47,624 assertions).

### 2026-12-18 — G-07 in the game: id order fix, structure-change scenario (partial)
- Session: ids of known VObs in file order are now computed after the `.zbids.json` table is applied, not before (`src/offline/world_session.cc`). Without this the app path (`refresh_preview`) refused a world with unknown classes as `unknown_classes_would_be_lost`. After the fix `scripts/app/scenario_g07_engine.py` passes loading the source and the saved copy.
- Scenario: option `--structure` adds a known VOb and removes a named leaf before saving. The offline save passes (`structure: spliced`, 0 differences), but in the engine the added object is not visible (`engine_find` = 0) and `ITPL_BLUEPLANT` count in the copy is 176 instead of the expected 169. Cause unknown; G-07 in the game after a structure change is **still open**.
- The `gothic_ini_restored` check failed in this run: the game rewrites the test copy's `Gothic.ini` on exit. Reported, not hidden.
- Class conversion (G-17 `convert_object`) is not done: an unfinished attempt was reverted, because copying the base part needs separate work (the `VirtualObject` assignment operator is deleted).
- Offline tests: 157/157 (47,624 assertions).

### 2026-12-18 — P1 (read limits before authentication), G-07 on structure change, G-03 decal, N15 bbox
- HTTP server (`src/app/zenbridge/server.py`): a request has a 10 s timeout (`request_timeout`), at most 32 connections at once (extra ones are closed at once), and the POST body is limited to 1 MiB. The body is read before the 401 answer, so the client does not get a connection reset. Test: a client that announces a body and never sends it is disconnected after the timeout and the next request is served; the 33rd connection is refused. This does not replace verifying the Windows package on CI.
- G-07: units of unknown classes in `VobTree` are carried into the save also after known objects are added or removed. Known VOBs are matched by session id, a unit goes after its last surviving previous sibling, and `childsN` counters are numbered in stream order. The save is refused (`unit_parent_removed`) when the parent of a unit disappears, unless `allow_class_loss` is given. Offline tests: 3 G-07 cases (adding, removing, parent). On a NEWWORLD copy with one unknown object: adding and removing a known leaf, save `spliced`, 0 verification differences, class kept on reopen.
- G-03: decal fields (`decal_dimension`, `decal_offset`, `decal_two_sided`, `decal_ignore_daylight`, `decal_alpha_weight`, `decal_alpha_func`, `decal_tex_ani_fps`) for a VOb with a zCDecal visual. Test: round trip through a verified save. The property applicability cache is now also keyed by decal presence.
- N15 (MODDER_TEST_1): a new object with a visual and no explicit `bbox` takes the bbox of its model. Checked on a game asset (`OW_MISC_WALL_TORCH_01.3DS`: about ±8 × ±38 × ±22); an object without a visual keeps a zero bbox.
- Open: G-17 `convert_object`, G-10 (a room outside the box changes in the game, see the matrix), G-14 view range, G-07 engine check after a structural change.

### 2026-12-18 — G-14 and G-17 (part) and the HTTP test fix for CI
- P1 fix for the Windows package (`15a3749`): the server read the POST body only after checking the token. A 401 answered with the body unread reset the connection (WinError 10053 instead of the status code), and the test in `ctest` stopped the `Package` step. The body is now read before every answer; `test_wrong_token_with_large_body_gets_an_answer` sends a large body. Locally the error did not reproduce before or after the change, so this test guards the race; it is not evidence from CI.
- G-17: offline commands `bulk_reparent` (moves several objects' parent, atomically) and `bulk_rename` (names from a pattern `{n}` / `{n:0W}`, numbered in the order of the targets; collisions with objects outside the targets are refused; atomic). Tests `G-17*` (2) pass; `ZB-26` updated (134 commands, `docs/COMMANDS_OFFLINE.md` from the generator). Not done: class conversion (`convert_object`).
- G-14: plugin commands `render_mode` (`zRenderer::SetPolyDrawMode`) and `class_visibility` (`showVisual` of the VOBs of a chosen class). Scenario `scripts/app/scenario_render_view.py` on the test copy: 13/13. Mode `wire` changes 1.44 M pixels, hiding `zCVob` (13,482 objects) changes 152 k pixels. Restoration is checked against a threshold from the scene's noise (two unchanged frames differ by about 12.7 k pixels), so that check is weaker than the changes themselves. Not done: view range (the far plane has no confirmed write point) and rain intensity (the engine does not respect intermediate weight).
- G-18: the visual check in the PFX scenario is done on open terrain (`sa.Site`): 1554 red pixels with the effect against 0 without it; scenario 22/22. The helper `scripts/app/png_stats.py` counts pixels in PNG files with the standard library only. Not done: the GUI of the preview.

### 2026-12-18 — G-07: check in the original engine (part)
- `scripts/app/scenario_g07_engine.py` on the test copy: the classic NEWWORLD with eight `zCPFXControler` objects renamed to `zCTouchAnimate` (same name length; ZenKit does not know this class, the Gothic engine does). A G-07 save with verification and no differences (8 units, 16 objects), reopening keeps the class. The Gothic II engine loads the source and the result: the named object `EVT_TROLL_GRAVE_PFXCONTROLER_01` is present in both and in the original. Result 14/14.
- Scope: the engine looks objects up by name and only one of the eight controllers has a name; the other seven were checked offline only. A save after adding or removing known objects still needs consent.
- A test error found on the way: the first runs took names from the Addon world, while the copy was made from the classic NEWWORLD. Fixed by using one source world path.

### 2026-12-18 — G-18: PFX effect preview in the engine (part)
- New plugin commands: `pfx_preview <emitter> <x> <y> <z> [overrides|-]`, `pfx_preview_stop`, `pfx_preview_state`, `pfx_emitter <emitter>` (`src/native/plugin/zenbridge_plugin.cc`). The preview creates an object with the effect of a preset from PARTICLEFX.DAT at a world point.
- Overrides apply to 23 emitter fields from an allow-list (`catalog.PFX_FIELDS` and `pfx_preview::kFields`; a test keeps them in step). Changes exist only in the preview: the previous bytes of the fields are remembered and restored on stop, on a new preview and on a world change. Bad overrides (unknown field, wrong number of components, value out of range, not a number) are refused before the engine is called.
- API: `engine_pfx_preview`, `engine_pfx_preview_stop`, `engine_pfx_preview_state`, `engine_pfx_emitter` (`src/app/zenbridge/catalog.py`, `core.py`).
- Evidence in the game: `scripts/app/scenario_pfx_preview.py` on the test copy, 21/21 (effect SNOW): zero particles at ppsValue=0, emission with an override, a sweep 40 → 0 and 500 → 9 particles after 12 s (another run 500 → 11), reading the overrides back from the preset, refusal of bad overrides, all 23 fields restored on stop. App tests: 189 OK (6 new).
- Not done: visual confirmation of the particles in a screenshot (the screenshot is saved, but the effect is not visible on it), the GUI of the preview, writing PARTICLEFX.DAT (needs the Daedalus compiler). The second argument of `SetAndStartEmitter` is set to 0 (the emitter is not owned by the effect); confirmed by the result in the game, not by the engine description.

### 2026-12-18 — G-03: base VOb properties
- Added to the property registry (`src/offline/class_properties.cc`) the fields common to every VOb: `far_clip_scale`, `bias`, `ambient`, `anim_strength`, `sprite_camera_facing_mode`, `anim_mode`, `dynamic_shadows`. Values outside the enum range are rejected (`invalid_params`).
- Test `G-03: base VOb properties are stored, validated and survive a verified binsafe save`: values are written, read back from the file and saved with verification without differences.
- Open: decal fields (`visual_decal` in ZenKit) and a check in the game.

### 2026-12-18 — G-07: lossless keeping of objects of unknown classes
- A BIN_SAFE save carries objects of classes ZenKit does not know byte for byte from the source file (`src/offline/binsafe_raw.cc`). The unit is an object with its descendants; in the flattened `VobTree` it also includes children that ZenKit skips. References (`§`) to carried objects are rebuilt from the original, and the `childsN` counters of known parents are restored to their original values.
- For BIN_SAFE, `allow_class_loss` is no longer needed as long as the known objects keep their structure in the session. Adding or removing an object blocks the save (`unknown_classes_would_be_lost`, reason `structure_changed`); only `allow_class_loss` saves without those objects, and the result says so (`unknown_objects.lost`). ASCII and BINARY formats, and a world without a source file, still need the consent.
- The assembled file is checked before verification: the sequence of tags and keys, the bytes of carried entries, indices and object count. A mismatch means nothing is written; the verifier in the child process checks the result as before.
- The engine preview (`export_preview`) carries these objects the same way. The partial-read block counts only classes ZenKit did not skip (ZenKit also logs "Object not fully loaded" for skipped classes).
- Tests: 4 new `G-07*` cases in `tests/offline/offline_tests.cc`; full offline suite 151/151 (46,923 assertions); application tests 183 OK. On real worlds (`scripts/offline/unknown_class_preservation_test.py`, VOb class changed in a copy): OLDWORLD 8,923 objects inside units, NEWWORLD 13,050; verification shows no differences; the full element sequence matches the source copy (checked with an independent Python prototype: 88,055 and 253,856 elements). Local results in `build/g07/`.
- Not checked in the game, nor a save after a structural change of known objects without consent (needs matching objects by identifiers).

### 2026-12-17 — Spacer rules and fixes after the modder test
- `light_presets_import_engine` and `light_presets_export_engine`: light presets from the engine's `LIGHTPRESETS.ZEN` (the 11 original ones) into the session library and back to an ASCII archive in `exports` (parser checked on the original file, write and re-read lossless); game files are not changed.
- `compile_progress` and `compile_cancel`: progress (stage, time, intermediate files, engine log tail) and cancelling a running compile from a second HTTP connection, leaving the world unchanged (compiling NEWWORLD takes about 90 minutes). Over stdio commands run one after another, so they cannot be used there during a compile.
- `check_world_textures`: whether the textures (and details) of the world's materials exist in the mounted assets; OLDWORLD: 287 textures, 0 missing.
- Confirmed in real Gothic II (`scripts/app/scenario_modder.py`, `scenario_geometry.py --only house`): `asset_mount_game` with default options no longer blocks the preview and compile; a new `zCTrigger` and `zCMover` save with verification and the mover moves when fired; lights with default values light rooms; the engine loads 43 of the 44 classes from `add_object` (except `oCNpc`).
- `compile_lighting` is retried once after an engine failure (an identical retry passed in the NEWWORLD test). `observe` warns when the image is older than the world. `rotate_object` on a mover warns that keyframes rotate too.
- Audit P2 fix (`engine_backend`): the active preview slot (confirmed by the engine) is separate from the target slot; a failed file move, load or configuration neither shifts it nor endangers the file the engine uses.
- `check_spacer_rules`: about 40 rules of the Spacer error report (names, default zones, chests and keys, sounds, triggers, lights, WayNet); script-dependent rules after `script_load_dir`. It does not cover material rules or BSP sectors. Original worlds get findings too (e.g. OLDWORLD: 23 critical).
- New: `mover_key`, `container_set_items`, `add_object(at)`, `add_waypoint` with an automatic name and `connect_nearest`.
- `asset_mount_game` does not mount `_work/Data/Worlds` or `Meshes` (mapped files blocked the preview and compile); `add_object` takes base fields and `bbox`, and the bbox of a new object is computed from the model (animated ones too); `raycast` returns `normal` facing the ray; `list_classes` gives labels of enum values.

### 2026-12-17 — Engine defaults, new commands, trigger flags
- `add_object` gives new objects the engine's default values (white static light, trigger that reacts to and answers everything, sound 100/1200, unlocked mover, music and far-plane zones) and warns about dead objects (light range 0, no sound name, effect or trigger target). Turn off with `defaults=false`.
- New commands: `new_world` (empty world), `list_classes` (classes that can be created and their fields with initial values). `find_objects` accepts `category`, `types` and `where` (conditions on fields). `save_world` accepts `format` (binsafe, binary, ascii) and `allow_class_loss`.
- Fix: trigger flags (`start_enabled`, `react_to_*`, `respond_to_*`, `send_untrigger`) are written into the raw ZEN bytes; before, setting them to `true` disappeared on save and save verification reported a difference. Regression test in `offline_tests`.
- Fix: the engine preview uses four files in turn instead of two and skips a busy one (tester report: `engine_file_busy` after loading a large world, then another).
- A "task → command" map in `AGENT_GUIDE`.

### 2026-12-17 — GUI and change journal
- `history_log`: a shared session change journal (who: `gui`, `stdio`, `api`; command, revision, error). The HTTP server tags the client with the `X-ZenBridge-Client` header. The GUI gains the panels **Changes** (live, including the agent's changes, refreshing the selection and tree), **Resources** (search in the game archives, `asset_info`, model preview in the engine, putting a model into "New object") and **Geometry** (workspace, compilation, lighting), and the selected object's properties are editable (`list_properties`, `set_property`). `/view.png?name=` serves a screenshot of the given name from the `screens` folder. Tests: the journal, GUI command compatibility with the catalogue.
- Portable one-folder environment: `scripts/package-portable-app.py`, `Install-ZenBridge.ps1` (game copy, Union, plugin, worlds from the archives, configuration), `USER_GUIDE` and `AGENT_GUIDE` documentation (PL/EN).

### 2026-12-17 — NEWWORLD
- The first attempt at NEWWORLD geometry found a bug: one of its 1,400 materials is named, in the original, with a full path from the developers' disk (89 characters), and the workspace allowed 63. The limit was raised to 255 (regression test in `tests/app`). The material-properties file now separates the name with a tab, because names may contain spaces.
- NEWWORLD (478,698 triangles) and ADDONWORLD recompiled through the API in the original Gothic II: 34/34 checks (sectors 154/154 and 74/74, save without differences, objects and waypoints untouched, the box visible and blocking). The BSP build runs on a single core with no memory growth (dual-core AMD GX-217GA 1.65 GHz, 3.8 GB RAM): NEWWORLD about 40–50 minutes, ADDONWORLD about 25. The `newworld` and `addonworld` scenario parts run separately (`--only newworld,addonworld`, limit in `ZB_NEWWORLD_TIMEOUT`).
- The material-loss test only allows losing materials made of degenerate polygons (the compiler discards them); the box-visibility test uses the structural correlation of luminance, because recomputed lighting changes the brightness of the whole scene.

### 2026-12-17 — disk space
- After a disk audit and with the owner's consent, duplicated world copies and the output of finished tests were deleted (3.7 GB, every file hashed in a manifest), 304 TGA screenshots were converted to PNG after a pixel-by-pixel check (1.55 GB → 0.61 GB) and the test copy of the game was trimmed (2.65 GB). Free space: from 2.1 to 9.0 GB. Logs, reports and the original game installation are unchanged.
- `New-NativeTestGame.ps1` creates a minimal copy, with `-With` and `-Restore` for dialogue, videos and mods.
- Native test scripts finish with PNG instead of TGA (`Convert-Shots.ps1`, `scripts/tools/shots_to_png.py`); the program deletes the plugin's TGA right after reading it.

### 2026-12-16 — level geometry and compilation
- **API:** a `geometry` group (18 commands) and `engine_hero_walk`; 176 commands in total. Geometry is edited in a face workspace, and `compile_geometry` compiles the mesh, BSP, portals and lighting with the original engine and replaces only the MeshAndBsp section in the session. `compile_lighting` recomputes lighting alone. See [docs/APP.en.md](docs/APP.en.md).
- **Offline backend:** `replace_world_geometry` (with undo/redo, raw section bytes preserved on save), `export_mesh_obj` with a source form, lightmap and flags in `get_polygon`. 130 commands.
- **Plugin:** `mesh_compile`, `hero_walk`.
- **ZenKit patch 0016:** the binary archive header reader skipped every newline after `END`, so a world whose mesh had 10, 266 or 522 materials could not be read. Regression test in `tests/offline`.
- **Verified in Gothic II** (`scripts/app/scenario_geometry.py`): a copy of OLDWORLD with an added solid (86,927 faces, 38/38 sectors, 7,971 VObs and 1,408 waypoints unchanged, collision, frames from the same cameras, the game killed mid-compile), a house from scratch (2 sectors, portals, red and blue lights, a character walking through the doors, relighting to green), an uncompiled world with `P:`, `PN:`, `PI:` and `GHOSTOCCLUDER`. A separate part (2026-12-17, 26/26) compiles after each operation: material change, UV, moving vertices and a solid, OBJ import and removal.
- **Material properties at compile time:** `geometry_set_material(properties=...)`. Previously a world could not be compiled after `set_material` on the level mesh; the refusal now names the right path. In the game: a material without collision lets the character through, and properties survive recompilation and saving (13/13).
- **`GHOSTOCCLUDER` confirmed in rendering:** the sheet is invisible and a solid standing behind it is not drawn (7/7).
### 2026-12-21 — MIT license
- Maintainer decision: ZenBridge's own code is available under MIT, including modifications, forks, repurposing and commercial use. Third-party dependencies and assets retain their own licenses. Updated the PL/EN README and licensing information.

### 2026-12-16 — Public Beta
- Revision `1f65fc1` published on `main` as a development version to try out. No tag and no release.
- New README (PL and EN) with instructions for running ZenBridge and connecting an agent, screenshots, test results and limitations; the Spacer II parity matrix and the limitations list rewritten for the current state; older handover documents marked as historical.
- CI also runs on `main`.

### 2026-12-16 — agent API: complete command catalogue, world perception, live sync
- **API:** 157 commands behind one interface, discovered through `describe` (groups, one group, one command). Every `zenbridge-offline` and plugin command is either exposed or excluded with a reason (`src/app/zenbridge/catalog.py`); tests enforce this. Exports are confined to the program's work directory, and compound operations are one revision and one `undo` step.
- **Perception:** `observe` (frame + camera + revision + objects with identifiers), `pick` and `project_points`, `object_visibility` (from pixels), `frame_view`, `preview_model`, `evaluate_placement`, `measure_object`, `set_resolution`. New plugin commands: `scan`, `vob_sync`.
- **Sync:** moves, rotations, deletions and adding a `zCVob` go into the running world without reloading the ZEN, checked by reading back from the engine; other changes still take the full path.
- **Save:** the world fingerprint used for verification no longer decodes lightmaps (it hashes their raw bytes) and is computed in parallel with the verification in the child process. The scope of the verification is unchanged.
- **Measurements** (`scripts/app/benchmark.py`, Khorinis, same machine, single runs, baseline: `5680206`):

| Operation | Before | After |
|---|---|---|
| Preview refresh after moving an object (mean of 3) | 24.2 s | 0.21 s |
| Disk writes for such a refresh | full ZEN export (same path as a full reload: 83 MB) | 0 MB |
| Full preview reload | 24.2 s | 22.3 s |
| Verified world save | 79.6 s | 30.3 s |
| First preview (including game start) | 43.3 s | 42.2 s |
| Peak memory of the offline backend (working / after save) | 258 / 334 MB | 258 / 334 MB |
| Game starts over the whole cycle | 1 | 1 |

- **Verification in Gothic II** (copy of Khorinis, `scripts/app/scenario_agent.py`): 68/68 checks. Pixel → point → pixel mapping: median 0.00 px at 1600×900 (48 points, 4 cameras, p95 0.01 px), 1280×720 and 1024×768 (24 points and 2 cameras each). Object behind an obstacle: 0 visible pixels (`occluded`), 5372 without it. Five barrels placed automatically: no overlaps, 0.0 gap to the ground.

### 2026-12-16 — integration: one ZenBridge program
- New program `zenbridge.cmd` (`src/app/zenbridge/`, Python 3, standard library only): a browser GUI and the same command interface over HTTP and stdio. It starts and stops `zenbridge-offline` and Gothic II with the plugin by itself. Description: [docs/APP.en.md](docs/APP.en.md).
- Preview: the current revision is exported (`export_preview`, a new offline-backend command) and loaded into the running game without a restart. `status` says whether the preview is current.
- Persistent IDs are bound to objects in the engine through a new plugin command, `vob_dump`; on Khorinis 99.7% of objects match unambiguously. The plugin's `pick` also returns the class and position of the VOB that was hit.
- Fixed a use-after-free in the plugin: after a second `open` in the same process, `cam_own` attached a freed VOB of the previous world and the game died with an access violation.
- Verification: `scripts/app/scenario.py` in Gothic II on a copy of Khorinis, 54/54 checks, including killing the offline backend and the game mid-session. Program tests with fake backends and with the real backend run in CI.

### 2026-12-16 — stabilization closed out (audit ZB-06, ZB-11, ZB-13, ZB-17, ZB-18, ZB-21, ZB-24; movers, performance)
- **ZB-06:** a changeset `wp_remove` compares all properties and connections of the waypoint with the base state. A conflict keeps the point and its edges; in `abort` mode the whole changeset is rolled back.
- **ZB-17:** the fix from `01d53d7` did not work in the engine (`DIR_WORLD` is relative to the game directory) and the plugin overwrote existing files. Fixed, including `save_world_nohero`. ZB-17 and ZB-18 checked in Gothic II with the Python client: `scripts/native/Invoke-NativeClientTest.ps1`, 12/12.
- **Movers:** `zCMover` keyframes follow move, rotation, duplication, prefabs and copying. Before, a moved mover jumped back to its old place in the game.
- **Performance (NEWWORLD):** open 33–47 s → 3.2 s (the pre-check no longer computes a world fingerprint), 2500 × `add_object` 31–36 s → 1.8 s (the supervisor no longer sleeps until the Windows timer tick). Reopen with matching of 23288 IDs: 8 s. Verified save unchanged, about 60 s.
- **Memory:** `rollback_edit` releases the objects it created and drops the rolled-back commands from the journal. Ten batches of 2500 objects with rollback: about 200 MB with no trend (before: +4.4 MB per batch).
- **ZB-11:** test on a copy of a real world with an unknown class: the save is refused and no file is written. **ZB-13:** ASCII save of OLDWORLD, 0 differences. **ZB-21:** regression test in a green ASan/UBSan job. **ZB-24:** acceptance 3/3 on the original worlds; level-geometry sources are reported separately.
- **Final verification:** offline tests locally (Windows, MSVC, Release) 136/136 cases, 44,349 assertions; the performance test `stage 11: performance on a large world` was **skipped** in this run (`-tce="stage 11: performance*"`) and is not included in this result. In Gothic II five consecutive edit–save–reopen cycles, 19/19 each (NEWWORLD ×3, OLDWORLD, ADDONWORLD).

### 2026-12-16 — foundation stabilization (audit ZB-10, ZB-11, ZB-15, ZB-22 and ZB-25–ZB-30; partial)
- **Stable object IDs (ZB-15):** the ID table is bound to the file revision by SHA-256 (`zenbridge-ids` v2). Same file: structural match by position in the hierarchy. Changed file: multi-criteria match with an index; a conflict is reported, never guessed. IDs are kept across edit, save, rename, move and rotation (`src/offline/world_session.cc`, tests in `tests/offline`).
- **Counters after rollback (ZB-22):** objects created in a rolled-back batch do not stay in the session, and their IDs return to the pool. The test measures the number of objects kept; process memory was not measured.
- **Journal (ZB-10):** control commands (`begin_edit`, `commit_edit`, `rollback_edit`, `undo`, `redo`) are not written to the journal; after an undo the reply has `replayable: false`.
- **Protection against data loss (ZB-11, partial):** a save is refused when ZenKit skipped unknown classes or read objects only partially; ZenKit ERROR messages from reading a world are collected in `reader_errors` in `open_world`; a MSH read with a ZenKit error is rejected on import (`msh_read_errors`). Open: a world-level regression test and preservation of unknown fields (needs a ZenKit change).
- **Engine waypoint check (harness regression):** height and XZ are checked separately; points on a flat floor + 50 (pattern `tests/native/waypoint-height-baseline.json`). Result: OLDWORLD, NEWWORLD and ADDONWORLD each 19/19 in the engine on a copy.
- **`Mesh … b020` warning:** identified as a ZenKit write defect (missing `alpha_test` byte), fixed by patch 0010. Details in `docs/HANDOVER_PL.md` (Polish).
- **Outside this entry:** prefabs, hierarchy and undo/redo in the game; stability over many cycles; ZB-13, ZB-17, ZB-18, ZB-21, ZB-24.

### 2026-12-14 — D3: static lighting at hi quality, save matches the original in size (in progress)
- `compile_light [lightmaps|vertex] [mid|hi]` (`src/native/plugin/zenbridge_plugin.cc`) recomputes the static lighting on the kept mesh and BSP (`GenerateStaticWorldLighting`, as `DoCompileLight` in SpacerNET). The test `scripts/native/Invoke-CompileWorldTest.ps1 -LightOnly` uses `hi` quality by default.
- Result against the original OLDWORLD (`0xB000`–`0xB060`): every chunk except `0xB026` (lightmap textures) and `0xB040` (vertex features) has the same length. `low` quality gave 13 textures and a 10.16 MB block; `hi` gives 31 textures against 30 in the original and a 12,830,376 B block against 12,848,028 B. The `0xB040` difference (864 B) remains in both runs.
- Validation: BIN_SAFE POPRAWNY (10310 objects). The original engine opens the save without errors in the plugin log, the preview returns 1100 objects, and the screenshot from the engine shows the lit world with the hero.
- BSP and geometry compile from the level VOBs (`compile_world`) still does not work on a compiled world: it gives a BSP with one node and no sectors, because the level geometry sources (3DS/ASC) are not in the game. It needs geometry import (section 5).
- Render crashes after a full compile (`zCAIPlayer::CheckFloorSliding`, `zCAICamera::CheckUnderWaterFX`) are fixed by taking the hero and the camera out during the rebuild and `SetAI(0)` for the camera, as in `WorldAfterLoad`. Located from the exception offsets and `G2A_Names.hpp` (an exception logger in the plugin).
- Geometry: `export_mesh_obj` (offline backend, no engine, source opened read-only) writes the OLDWORLD mesh: 48,332 vertices, 141,902 UV/normals, 86,927 faces, zero bad indices (`scripts/offline/Invoke-MeshObjExportTest.ps1`). The engine's 3DS export (`export_bsp_3ds`) does not work on a compiled world: `cbspTree` is empty and `SaveBspTreeMesh3DS` crashes; the command now refuses the call with `cbsp_tree_empty`.
- Level-geometry round trip (`scripts/offline/Invoke-LevelCompoRoundTrip.ps1`): `export_mesh_obj` → `import_obj_model` (8.3 MB MSH) → `add_object zCVobLevelCompo` with that MSH → `save_experimental` (BIN_SAFE, re-read check, source unchanged). In the engine, `compile_world` still gives one BSP node. The diagnostic in `compile_world` (walk over `globalVobTree`, log `class ... xN`) shows the engine loads no `zCVobLevelCompo` VOb from a compiled world: the original OLDWORLD has 8125 VOBs of classes zCVob, zCVobSpot, oCItem, zCVobLight, zCVobSound, etc., and no level compo; the round trip has none either. My earlier remark that the diagnostic was unreliable was wrong. Next step: an uncompiled world (an editor save from the engine, without MeshAndBsp) that carries a level compo VOb, or another way to load the geometry. The OBJ export carries no lightmaps or polygon flags.
- Uncompiled world: `save_world` in the engine (`Invoke-CompileWorldTest.ps1 -ViaUncompiled -SkipSave`) writes about 6 MB of ASCII without a MeshAndBsp block; the engine opens it. The offline backend cannot open that file (`world_parse_failed`, the ZenKit child process fails), so a level VOB cannot be added offline. `Invoke-LevelCompoRoundTrip.ps1` now takes `-MeshSource` (mesh from the original, VOB into another world).
- Not done: comparing the lightmap values with the original, explaining the `0xB040` difference (864 B).

### 2026-12-14 — D1: MeshAndBsp serialisation matches the original (ZenKit patches 0008–0011)
- Causes of the differences in the ZenKit writer, each in a separate patch in `patches/zenkit/`:
  - 0008: the `date` and `user` header lines were also written into world archives (`saveGame 0`), and the `objects` field was one character too wide. That changed the length of the MATERIAL chunk (0xB020).
  - 0009: the text fields `texScale` and `texAniMapDir` now use the original format (8 significant digits, three-digit exponent, e.g. `9.9999997e-005`).
  - 0010: for G2 the reader expects an `alpha_test` byte after the MATERIAL sub-archive, which the writer did not write. This caused the `Mesh … b020` warning (D2).
  - 0011: the HEADER field of the BSP tree (an ushort ZenKit does not name) was always written as 2, while the original has 3. The engine did not open the world with 2. The value read from the file is now kept.
- Test `scripts/offline/Invoke-MeshSaveTest.ps1 -KeepOutput` (OLDWORLD, geometry unchanged, with `allow_mesh_reserialization`): save differences 0, BIN_SAFE validation POPRAWNY. All MeshAndBsp chunk lengths and the block size (12,848,028 B) match the original. The MATERIAL chunk (0xB020) is identical byte for byte. The BSP part after the mesh is identical, except for the tree header, which is now kept.
- Remaining byte differences do not change lengths and do not block loading: padding in the date field of 0xB000 (the original holds a value from memory, ZenKit writes zero) and the order of lightmap textures in 0xB026 (ZenKit writes them from an `unordered_map`). An attempt to write them in first-use order did not match the original, so it was reverted.
- Engine: `scripts/native/Invoke-EngineOpenCheck.ps1`. The original opens. The ZenKit save opens without errors in the plugin log and gives a preview with 1101 objects. The object count in the preview varies between runs even for the original (1100 and 1101), so it depends on the frame. Before patch 0011 the engine did not open the save; a hybrid test (original with its MeshAndBsp block replaced) confirmed this.
- To consider: the outer header of an offline save contains the date and the system user name (as the original save format does). The files are local only, but this should be limited before a world is shared.
- Not done: editing geometry with re-serialisation, confirming the warning disappears in zkprobe with the current patch set, BSP and lightmap compilation through native ZenGin functions (D3).

### 2026-12-14 — A2: stable identifiers analysis (read from headers, no writes)
- `zCVob::vobID` is a runtime counter: `ResetIDCtr()` and `GetNextFreeVobID()` (`reference/.../zVob.h`). It is not part of the world save, so it cannot be a stable ID across save and reopen (consistent with the ID changes between saves in CHANGELOG 2026-12-13).
- Conclusion: a stable ID needs a persisted field. Candidates: `presetName` (saved in the .ZEN, but it has meaning to the engine, so behaviour may change) or a helper table tied to the object. A design decision is needed before implementation; without it A2 stays open.

### 2026-12-14 — disk audit of C: and cleanup (owner consent)
- Before: 3.77 GB free of 58.08 GB. After: **6.38 GB** free (51.70 GB used). Recovered 2.6 GB; the 10–15 GB target is not reachable without touching the system, installed programs or unclassified data (see below).
- Moved to `DO_USUNIECIA` and permanently deleted after checking (manifest `build/cleanup/manifest-audit-20261214-004343.tsv`, 240 items, 2334 MB):
  - byte-identical duplicates (SHA-256, `build/cleanup/plan-duplicates.json`): 14 backup copies `.bak` (661 MB) and 10 work copies in `_work` (489 MB). Each has a kept counterpart (the original in `sandbox/worlds` or a save in `save-test`); the manifest gives the kept path;
  - screenshots and logs (`.tga`, `.png`, `.log`) in `build/light-test`, `build/fog-test`, `build/light-avg`, `build/native-regression` (683 MB); the results (`result.json`/`summary.json`) stayed in those folders;
  - compile output of the `sandbox/eq9gdp-test` worktree (`build`, `build2`, 502 MB), not tracked by git, reproducible from source (the worktree and its changes were left untouched).
- Interim `preview-test` runs (5 items, 28 MB) permanently deleted; the latest run with results is kept in `build/preview-test/20261214-001233`.
- Not touched: Windows (21.7 GB), pagefile and hiberfil (4.9 GB), installed programs and Visual Studio (`Program Files (x86)` 9.4 GB, `ProgramData` 2.06 GB), original worlds and the Gothic installation (`game/`, `sandbox/worlds`), the Gothic test copy (4.57 GB), research results (`build/research`, `build/stage3-control`), toolchains and dependencies of active builds.
- For the owner to decide (not done): (a) Windows Update `SoftwareDistribution` 1.21 GB and disabling hibernation (1.52 GB) are system configuration changes; (b) `ProgramData\Package Cache` 0.53 GB is the Visual Studio installer cache (removing it breaks component repair); (c) `AppData\Local\OpenAI` 0.67 GB, `AppData\Local\Claude-Data` 0.46 GB, `.cache\codex-runtimes` 1.14 GB and `.codex` 0.50 GB are other applications’ data, not classified as surplus; (d) `sandbox/native-regression/_archive_engine-test` 0.23 GB, not classified.
- Free space is enough for further ZenBridge work (a world-save test needs about 0.1–0.3 GB per run), but at the current rate of saves the 2 GB threshold in AGENTS.md will return within a few runs. Limiting work copies (AGENTS.md item 12) is recommended.

### 2026-12-14 — points 4–5 in the engine (trigger, sound, PFX)
- `scripts/native/Invoke-Points45NativeTest.ps1`: one NEWWORLD save (trigger `EVT_ADDON_TROLLPORTAL_MASTER_01` fire_delay_sec 2.75 and retrigger 4.5; sound `OW_CROW` radius 1234.5 and volume 0.37; PFX `..._EDGES_01` kill_when_done 0→1). Result: `build/points45/20261214-010658`.
- Trigger: the engine reads 2.75 and 4.5, as written. The source (`build/points45/20261214-011218`) gives 0 and 0, so the change went through the engine. Match.
- PFX: kill_when_done is 1 in the engine after the write, 0 in the source. Match.
- Sound: `sound_state` reports radius 2500 and volume 100 both for the save with 1234.5 and 0.37 and for the unchanged source (3000 and 80 in the file, offline). The command therefore does not return the archived values. This cannot count as verification of the write. Open: check which field `sound_state` reads in the plugin and whether the engine overrides the radius when the VOb is created.
- Mover (`EVT_XARDAS_SECRET_01`): state read only (keyframes 2, move_speed 0.05). No field in list_properties, so no verdict.


### 2026-12-14 — stage 3: edit cycle (add, move, waypoint, remove, save, reopen)
- `scripts/native/Invoke-Stage3CycleTest.ps1`, result `build/stage3-cycle/20261214-014317`: one offline save (differences 0, mesh_preserved true). Added `ZB_CYC_ADD` moved to (30120, 5260, −15620); after reopening in a new engine process, `vob_info` matches the save. Removed `ITPO_HEALTH_01` (vob:1086): the count of objects with that name drops from 28 to 27, no object at its position. Waypoint `ZB_WP_CYC` present in the engine.
- Error in the first attempts: the edit-session object ID does not survive the save (`unknown_object` on offline reread). Confirms A2. Lookup by name works.
- Observation: `waypoint_info` reports height 5198.2 for a waypoint saved at 5260 (offline reads 5260). The engine probably snaps the waypoint to the ground on load. To check against the waypoint-height experiment.
- Not checked in the engine: removal via `vob_info` (the name is not unique), visual model, WayNet connections.


### 2026-12-14 — stage 3: visual model when creating a VOb
- `scripts/native/Invoke-VisualChangeTest.ps1`, result `build/visual-change/20261214-014907`: a VOb added with `visual = ITPO_HEALTH_01.3DS`, offline save (differences 0), reopened in a new engine process: `vob_info` reports the same model and `show_visual` true. Match.
- Not checked: changing the model of an existing object (no command in the API). The asset catalog (`asset_resolve`) returns `.MRM` candidates, but `found` is empty, so the file name is not confirmed in the catalog.


### 2026-12-14 — stage 3: WayNet connection (connect_waypoints)
- `scripts/native/Invoke-WayNetTest.ps1`, result `build/waynet/20261214-015248`: two new waypoints `ZB_WP_A` and `ZB_WP_B` connected offline (edge on both ends, offline edges 1/1), save (differences 0), reopened in a new engine process: `waypoint_info` reports `edge_count` 1 and the neighbour at both ends. Match.
- Observation: both waypoints are at height 5198.2 in the engine while saved at 5260 (as in the edit cycle). Confirms the engine moves waypoints to the ground on load. To explain in the waypoint-height context.
- Not checked: disconnecting an edge, a waypoint with several edges, a WayNet in another world.


### 2026-12-14 — waypoint height: original versus added
- `scripts/native/Invoke-WaypointLoadCheck.ps1`, result `build/waynet/load-check-20261214-015739`: the original waypoint `TOT` in NEWWORLD has exactly the same position in the engine as in the file (37896.812 / 5489.539 / 33678.422). Loading the world does not move existing waypoints.
- The height change (5260 → 5198.2) affects only waypoints added offline with `add_waypoint`: the offline save holds 5260, the engine reports 5198.2. Cause not established (a shift on add in the engine, or on save offline). To check: move an existing waypoint and read it in the engine.


### 2026-12-14 — waypoint height: correction of the previous conclusion
- **Correction:** the 2026-12-14 entry (commit `48da96b`) said original waypoints keep their position in the engine. That holds only for the unchanged `TOT` and does not mean the engine reads the saved height. The move test (`scripts/native/Invoke-WaypointMoveTest.ps1`) showed this.
- Moving `TOT` up by 50 (X unchanged): offline save 5539.539; after loading the engine reports Y 5489.539 (the original height). Result: `build/waynet/move-*` (Y run).
- Moving `TOT` by 200 in X (Y unchanged): offline save X 38096.812 / Y 5489.539; engine X 38096.812 (match), Y 5466.385 (changed). The engine reads X and Z from the file, and Y is recomputed on load.
- Floor check (ray downward from Y 5600): floor under `TOT` at 5439.539, under `ZB_WP_A` at 4253.002. The simple rule "floor + constant" does not explain both points; mechanism not established.
- Operational conclusion: ZenBridge cannot assume that a waypoint height saved offline is kept by the engine. To document and to check later (height change on load).


### 2026-12-14 — stage 3, goal item 3: furnishing a Khorinis location (first step)
- `scripts/native/Invoke-FurnishTest.ps1`, result `build/furnish/20261214-021114`: in NEWWORLD a chest with the real model `CHESTBIG_NW_RICH_LOCKED.MDS` (the model of `NW_GOLEMCHEST`) and a `zCVobLight` were added. Offline save (differences 0), reopened in a new engine process: class, model, position and light data match. The engine did not change the chest Y (unlike waypoints).
- Not checked visually (screenshot). Missing: visual check of the location, the light and the choice of place from the image.


### 2026-12-14 — furnishing a location: visual check (engine screenshot)
- `scripts/native/Invoke-FurnishShot.ps1`, result `build/furnish/shot-20261214-021918`: after opening `S3_FURN.ZEN` in the engine (after `screen_clear` and `freeze_world on`, no menu), the south-west view shows the chest with model `CHESTBIG_NW_RICH_LOCKED.MDS` standing on the ground. Matches the save.
- The north-east view shows sky: the chest is not visible, although `project` places it in the frame. Projection does not account for occlusion, which confirms the open visibility problem (A3). The screenshot of this view does not show the chest.
- Earlier runs (`shot-20261214-021522`, `shot-20261214-021736`) showed the main menu or an unset camera; they are not evidence. The first script versions lacked `cam_own` and `screen_clear`.
- The dark chest on the left of the screenshot is probably the original `NW_GOLEMCHEST` nearby, not the added object. Not verified (no identifier in the frame).


### 2026-12-14 — A2: stable VOb identifiers (helper table beside the world)
- Owner decision: a table `<world>.zbids.json` beside the ZEN file, ZEN format unchanged. The table is written together with the saved world (before the final rename); on open it is loaded and matched.
- Matching: exact (name, type, position, tolerance 0.01) and only with one candidate; with no exact hit, unique by (name, type) among unassigned objects; otherwise no assignment (report `ambiguous`, `unmatched`).
- Test `scripts/offline/Invoke-StableIdTest.ps1` (result `build/stable-ids/20261214-*`): renaming (A → ZB_ID_A_RENAMED) and moving keep the identifier; two duplicate-name objects at different positions keep theirs; two objects with the same name and position get new identifiers, not the old ones; identifiers unique after reopening; save with 0 differences.
- Whole NEWWORLD: 23,276 of 23,294 objects keep their identifier; 18 have no unique match (16 × LEVEL-VOB with the same name and position, 2 test objects).
- Not checked: hierarchy and reparenting after reopening; compatibility with the native engine (the table exists only on the offline side).
- The source stays unchanged: a world without a table works as before (no table = no matching).

### 2026-12-14 — changing the model of an existing object (correction)
- **Correction:** earlier entries said that changing the model of an existing object is not possible ("no command in the API"). That was wrong: `set_property` with field `visual` already exists (`world_session.cc`, the `visual` branch).
- Test `scripts/native/Invoke-VisualSetTest.ps1` (result `build/visual-change/20261214-110249`): an object added with `ITPO_HEALTH_01.3DS`, then `set_property visual` to `CHESTBIG_NW_RICH_LOCKED.MDS`, save (differences 0), reopened in a new engine process: `vob_info` reports the new model, `show_visual` true. Match offline and in the engine.
- Not checked: changing the model of an object from the original world (not added in the session), and collisions after a model change.

### 2026-12-14 — A2: hierarchy in the identifier table
- Matching includes the parent: entries are processed from roots down; a child must sit under a parent whose identifier was already matched unambiguously. When the parent is unresolved, the parent condition is not applied, because an unresolved parent (for example one of the 16 × `LEVEL-VOB`) would cut off its whole subtree. The uniqueness rule still applies.
- The first version of this fix cut off subtrees (21 matches instead of 23,276); the report showed it and it was corrected.
- Test `scripts/offline/Invoke-HierarchyIdTest.ps1` (result `build/stable-ids/hier-20261214-*`): two parents and under each a child `ZB_H_C` at the same position. Both children keep their parents' identifiers. Save with 0 differences.
- Re-run of `Invoke-StableIdTest.ps1` (result `build/stable-ids/20261214-112312`): 23,276 matched, 18 ambiguous (16 × `LEVEL-VOB`, 2 test objects), 0 unmatched; all checks match.
- Not checked: changing the parent after reopening (reparenting).

### 2026-12-14 — A3: occlusion in projection (limitation, not a fix)
- `project x y z [vob]` now returns `visible`, `occluder` and `hit`. The optional VOb name: a hit on that object's own surface does not count as occlusion (without it, the chest's point was "occluded" by the chest itself).
- Test `scripts/native/Invoke-FurnishShot.ps1` (result `build/furnish/shot-20261214-114035`), two views of the chest `ZB_FURN_CHEST` in Khorinis:
  - SW: the screenshot shows the chest; the flag-0 ray says visible. Match.
  - NE: the screenshot shows sky; the flag-0 ray says visible. **Mismatch** — the ray hits no blocker.
  - Flag 164 (static polygons): SW and NE both occluded, hit ~100–130 units from the camera, in collision geometry not visible in the image. **Mismatch** with SW.
- Conclusion: ray visibility does not reproduce the image for world geometry. Flag 0 stays (as in `preview`); flag 164 is not suitable for visibility. Visibility needs the render buffer (pixels), not physics rays.
- `project` is unchanged for existing calls (the extra arguments are optional).

### 2026-12-14 — A3: pixel-based visibility (verification)
- New native command `vob_show <name> <0|1>` (field `showVisual`, the previous value in the reply). Test `scripts/native/Invoke-VisibilityPixelTest.ps1`: for each view, a shot with the object and one without it; `scripts/native/Compare-TgaRegion.py` counts the changed pixels in the object's region.
- Result `build/visibility-pixel/20261214-*`: SW — the chest region changes in 7.4% of pixels (visible); NE — 0% (occluded; the screenshot shows sky). The image agrees with both views.
- The ray (`project`, flag 0) says "visible" in NE: wrong. Ray visibility is therefore not reliable for world geometry; pixel visibility is.
- Limits: two renders per object (slow for a whole scene); the region is a rectangle around the projected centre, not an object mask; sky animation changes pixels outside the region (`outside_changed` 847 in NE, 8727 in SW), so the 2% threshold inside the region is needed.
- Conversion: projection works in 1600×900, the TGA is 1440×900 (X scale 0.9).

### 2026-12-14 — A3: batch pixel visibility
- `scripts/native/Invoke-PixelVisibility.ps1`: a list of VObs in one view; one shot with all of them, then one shot with each hidden in turn (`vob_show`).
- Result `build/pixel-visibility/20261214-115103` (SW): chest 7.4% of pixels — visible, agrees with the ray. `build/pixel-visibility/20261214-115220` (NE): chest 0% — occluded; the ray says "visible" (ray error).
- Light `ZB_FURN_LIGHT`: 0% in both views. It has no visual and `showVisual` does not switch the light off, so the pixel method does not cover it. The ray says "not visible" (matches the image), but that is not proof, since rays are not reliable for world geometry.

### 2026-12-14 — B6: NPC (a minimal oCNpc crashes the engine)
- `scripts/native/Invoke-NpcTest.ps1`: `add_object` of type `oCNpc` in NEWWORLD (`ZB_NPC_TEST`, 84700 / 5451.5 / 33300), `save_experimental` (0 differences, mesh preserved), offline reopen: an object of type `oCNpc` at the right position.
- Engine: `open S3_NPC.ZEN` exits during `LoadGame` (native log: `LoadGame enter`, then `DLL_PROCESS_DETACH`). Control: the same pipeline with a chest and a light (`Invoke-FurnishTest.ps1`) loads fine. So the cause is the minimally written NPC class, not saving in general.
- Result: `build/npc/20261214-*`. Which fields the engine requires is not determined. Next step: move a complete NPC from another world into NEWWORLD.

### 2026-12-14 — B6: NPCs in the world and Daedalus scripts
- The original worlds (OLDWORLD base and Addon, NEWWORLD) store no `oCNpc` in the ZEN file: the `find_vobs` type filter returns 0 in each (`build/light-probe/npc_source_probe.ps1`, `npc_types_count.ps1`). NPCs are inserted by script (`Wld_InsertNpc`), not saved in the world.
- Conclusion: writing `oCNpc` into ZEN does not reproduce the game's mechanism; a minimal class crashes the engine on load. The correct route is a native call to `Wld_InsertNpc` through the Daedalus VM.
- State: offline reads `C_NPC` instances from `GOTHIC.DAT` and generates `.d` text (`script_instance`, `script_instance_to_daedalus`); the native plugin does not call scripts. Open: `npc_spawn` in the plugin.

### 2026-12-14 — B6: npc_spawn (the object is created, insertion does not work)
- New native command `npc_spawn <C_NPC instance> <waypoint>`: `zCParser::GetIndex` + `oCSpawnManager::SpawnNpc(index, waypoint, 0)` + `InsertNpc` at the waypoint position.
- Test `scripts/native/Invoke-NpcSpawnTest.ps1` (`build/npc-spawn/20261214-122230` and later): `SpawnNpc` returns an object named `BAU_901_BAUER`; `InsertNpc` returns 0; `vob_info` does not find the NPC even after 30 s. `freeze_world` was removed as a possible cause; the result did not change.
- Conclusion: the engine does not insert an NPC from `SpawnNpc` alone. Something the Daedalus script does before insertion (instance or model initialisation) is missing. This is the next step, not a working mechanism.

### 2026-12-14 — B6: npc_spawn, third attempt
- Variant `SpawnNpc(oCNpc*, zVEC3, float)` instead of `InsertNpc`: `vob_info` still does not find the NPC; position 0,0,0 (`build/npc-spawn/20261214-*`). The `inserted` field in the reply is now `-1` (a void call, not verified).
- Conclusion: `SpawnNpc` alone does not put the NPC into the world in this test. The engine usually inserts spawn-list NPCs when the player is in range; the test does not ensure that. The next step is to check the range and the conditions of `CheckInsertNpcs`, not more call variants.

### 2026-12-14 — B6: fourth attempt (insert range)
- A large insert range (`SetInsertRange`), `SetSpawningEnabled(1)` and `SpawnImmediately(1)` before `SpawnNpc`: the NPC still does not enter the world (`build/npc-spawn/20261214-*`). The range is not enough to explain it. The settings were removed from the command because they change the engine's global state.
- Open: whether the world loop calls `CheckInsertNpcs` in this state; needs a hook on that function.

### 2026-12-14 — B6: NPC enters the world (position and model not controlled)
- `spawn_hook` (a hook on `oCSpawnManager::CheckInsertNpcs`): the world loop calls the function (about 100 calls per second in the test; `build/npc-spawn/20261214-*`).
- `SpawnNpc(index, ...)` does not queue the NPC (`spawn_list` 0 immediately and after 30 s). A manual entry (`InsertInList`) appears in the queue and stays there while the insert range is the default.
- With `SetInsertRange(1e7)` the engine inserts the NPC: `vob_info` returns `oCNpc` at `[74732.977, 3612.303, -10185.249]`, model `HUMANS.MDS`. Waypoint `TOT` (`[37896.812, 5489.539, 33678.422]`) and the player (`[29912.938, 5246.400, -15710.026]`) are not the insertion point.
- The range change is global and temporary (to be replaced by the proper path). The model is the default, not the instance `BAU_901_BAUER`'s.

### 2026-12-14 — B6: NPC in the world at waypoint TOT (2 of 2 runs)
- The remove range (`SetRemoveRange`) was why the NPC disappeared: the engine deleted it at once when it was far from the player. With the insert and remove ranges at 1e7 the NPC stays: `vob_info` returns `oCNpc` at `[37896.812, 5537.7, 33678.422]` (x and z match waypoint `TOT`; y is the ground height). Result: `build/npc-spawn/20261214-*`, `all_match` true in two runs.
- The earlier result `[74732, 3612, -10185]` is not explained; in later runs the NPC was at `TOT`.
- The range changes are global and temporary. The model is the default `HUMANS.MDS`, not the instance's. No visual check with a screenshot yet (`npc_spawn.png` saved, not reviewed).

### 2026-12-14 — B6: instance model and NPC screenshot
- The earlier statement that the model was the default was wrong: instance `BAU_901_BAUER` has no model field; the script constructor sets it. `HUMANS.MDS` is the standard human model (the player `PC_HERO` uses it too).
- The screenshot (`build/npc-spawn/20261214-125451/npc_spawn.png`) shows a human figure at `TOT`. The first screenshot (`20261214-125243`) did not show the NPC because the camera was aimed from `[0,0,0]` (a test bug, now fixed).
- Converter `scripts/native/Convert-TgaToPng.py` (standard library only) to view TGA screenshots.

### 2026-12-14 — B6: default ranges and the player blocker
- Default engine ranges: insert 4500, remove 5000 (`spawn_hook`). After restoring them (`spawn_ranges_restore`) the NPC at `TOT` disappears because the player (`[29912, 5246, -15710]`) is far away: a removal behaviour, not an insertion error.
- Attempts to move the player near `TOT`: `vob_place PC_HERO` returns ok, but the player's position does not change (as `hero_move` did before). A camera near `TOT` with default ranges does not insert the NPC either (the entry stays queued, `spawn_list` 1).
- The test uses widened ranges by default (restored after the screenshot); `-DefaultRanges` runs the camera experiment. The command `npc_spawn <instance> <waypoint> wide` widens the ranges only on request.
- Conclusion: a native player move is missing. That is the next step.

### 2026-12-14 — B6: NPC in the world on default ranges (2 of 2 runs)
- New command `hero_teleport <x> <y> <z>` (`oCNpc::ResetPos`): the player moves from `[29912, 5246, -15710]` next to `TOT` and stays there (5 s). The ordinary `hero_move` (`SetPositionWorld`) and `vob_place PC_HERO` do not do this.
- `Invoke-NpcSpawnTest.ps1` (default): teleport the player next to `TOT`, `npc_spawn` with default ranges (insert 4500, remove 5000). `BAU_901_BAUER` enters at `TOT` (`[37896.812, 5537.7, 33678.422]`) after 7–9 s and stays after the ranges are restored. Results: `build/npc-spawn/20261214-130*` and `20261214-131020`.
- Workaround: a queue entry (`InsertInList`), because `SpawnNpc` does not queue the NPC by itself. Ranges are widened only with `wide` / `-WideRanges`.
- Screenshot `20261214-131020/npc_spawn.png`: a human figure at `TOT` (dark scene).

### 2026-12-14 — B6: NPC persistence through a spawn list beside the world
- `scripts/native/Invoke-NpcListTest.ps1`: the list `<world>.zbnpc.json` (format `zenbridge-npc-spawns`, v1) sits beside the ZEN file. Two opens in separate Gothic processes: each time the list is read, the player is teleported next to the waypoint, `BAU_901_BAUER` is inserted and confirmed by `vob_info` (class `oCNpc`). Result `build/npc-list/20261214-131253` and later: the NPC is present in both opens; the ZEN file has the same SHA-256.
- Offset from the waypoint: 100 units in z in both opens of this run (0 in earlier runs). The cause is not known yet; the test records the value (`offset_xz`) and accepts up to 200.

### 2026-12-14 — B6: 100-unit offset, measured over time
- The NPC `BAU_901_BAUER` stands still for 20 s after insertion (the same reading from 2.8 s to 19.8 s): `[37896.812, 5552.471, 33778.422]`. It does not walk its routine in that time.
- The fixed 100-unit offset in z (`build/light-probe/npc_drift_probe.ps1`). Hypothesis, not checked: the engine moves the NPC to a free spot next to the object on the waypoint. Earlier runs with offset 0 are not explained yet.

### 2026-12-14 — A4: cam_near (partial, not verified on the image)
- New command `cam_near <name> [distance]`: camera at a distance from the object's centre, aimed at the centre. `scripts/native/Invoke-CamNearTest.ps1` (`build/cam-near/20261214-132253`): the object projects to the screen centre at 300 and 600 units.
- The screenshots of these runs show only sky: the camera is not in the rendered part of the world. The test therefore checks the projection arithmetic, not the image; field `visual_verified` = false. A4 is not closed.

### 2026-12-14 — A4: test with the player next to the chest (no success)
- Hypothesis: the camera sees only sky because the player is far away and the engine renders the area around the player. The test teleports the player next to the chest (`hero_teleport`, confirmed) before placing the camera. Result `build/cam-near/20261214-132516`: a uniform teal frame (probably inside geometry or no rendering). Hypothesis not confirmed.
- The working frame from the earlier NPC tests (`cam_look` at the NPC position near `TOT`, `build/npc-spawn/20261214-131020`) shows the tunnel: a reference point for A4.

### 2026-12-14 — A4: frame verified on the image at 300 units
- Cause of the earlier empty frames: the camera stood where no geometry was rendered (the chest is in another part of the world). The test now places the NPC at `TOT` by the same path as the working NPC test (`hero_teleport`, `npc_spawn`), then runs `cam_near`.
- `build/cam-near/20261214-132708/camnear_300.png`: the tunnel; the NPC (and the player at the same waypoint) near the frame centre. `camnear_600.png`: the camera outside the cave, the NPC out of frame. `Invoke-CamNearTest.ps1` still does not judge the image automatically (`visual_verified` = false).

### 2026-12-14 — A4: camera distance limit in the cave
- `build/cam-near/20261214-133326`: 200, 400, 500 units (NPC at `TOT`). 400: the NPC in the tunnel, near the centre. 500: the camera outside the cave (the same frame as 600 in `build/cam-near/20261214-132708`).
- Test: the distance list is set in the script (passing a list through `-File` turned it into one number). A text parameter did not work either; to fix.

### 2026-12-14 — A4: automatic framing (cam_pose, Invoke-AutoFrame)
- Cause of the earlier error: the collision ray started at the object's centre and hit the NPC's own body (33 units), so every view was pushed out in front of it. The ray now starts outside the body (`ComputeCamPose`).
- Cause of the empty and menu frames: the framing script lacked the `screen_clear` step after `suppress_menu`. Added.
- Results (images, `build/auto-frame`): chest 9 of 10 views pass, chosen `20261214-140233` (azimuth 315, distance 189); NPC 12 of 12, chosen `20261214-144409` (azimuth 45, distance 217); table in a house (`S3_FRAME.ZEN`) 5 of 12 pass, chosen `20261214-142609` (azimuth 0, elevation 25); stone outdoors 1 of 8, chosen `20261214-143027` (weak framing: the stone fills about 46% of the frame).
- Noise check: two identical frames can differ by tens of thousands of pixels indoors (animation). The object is therefore counted as the change inside the projected rectangle minus the noise in the same rectangle.
- `Prepare-FrameWorld.ps1`: a separate test copy `S3_FRAME.ZEN` (a copy of `S3_FURN.ZEN` in `_work`) with named objects; saved with `save_experimental` with 0 differences.
- Cleanup: intermediate TGA frames are deleted after each run; converted TGA files from earlier tests were removed too. Free space on C: about 3.4 GB (below the 5 GB warning threshold).

### 2026-12-14 — A4: closer distances for large objects (cluttered view)
- Added the 1.2R distance (`Invoke-AutoFrame.ps1`). Outdoor stone (`build/auto-frame/20261214-144925`): the chosen view now covers 12% of the frame instead of 46%, but the camera stands in a narrow passage between walls and rocks. The pixel measurement accepts this view, so measurement alone is not enough: a clutter check (other objects and geometry between the camera and the object) is needed.

### 2026-12-14 — A4: occlusion check (15 samples) and read retry
- `Get-OcclusionFraction`: 8 corners, centre and 6 face centres of the bounding box projected from the camera (`project`); occluded = hits another VOb or geometry. Threshold 25%. Table 5/12 (chosen 20%), chest 6/12 (13%), NPC 12/12 (20%). Stone: 0/18 pass, result `no_unoccluded_view` (`build/auto-frame/20261214-150604`).
- The check at the centre alone (`project` from the camera) did not catch clutter near the camera; sampling the faces does.
- Reading `zenbridge-response.json` is retried when the file is locked (before, this stopped the run).

### 2026-12-14 — A4: bbox centre through the object's orientation
- `ComputeCamPose`: the local box centre is converted through the object's right/up/forward vectors (before: position plus an offset without rotation). Chest (unrotated): 6/12, same choice (`build/auto-frame/20261214-153456`). The effect on rotated objects is not checked yet.

### 2026-12-14 — A4: rotated-object test and negative case
- Rotated objects (`vob_info`: table right≈(0.67,0,-0.74), stone full matrix). Table: 5/12, same choice (`build/auto-frame/20261214-154508`). Stone: 0/12, `no_unoccluded_view` (`build/auto-frame/20261214-155140`). The negative case is confirmed.

### 2026-12-14 — A5: model_preview (preview before placement)
- New command `model_preview` (offline, read-only): MRM bbox after rotation and translation, textures, `placement_check`, `ready`.
- Bug found and fixed on the way: the rotation matrix is stored with the axes as columns (as in `vob_info`), so world = position + M·local; the first version used the transpose.
- Engine check: `ZB_FRAME_TABLE` (`S3_FRAME.ZEN`), 8 world corners and the local bbox match `vob_bbox` (difference ≤ 0.01).
- `ready` result: in the test world all 5 positions were occupied (VOb collisions); the positive case is untested.

### 2026-12-14 — A5: collision criterion and a ready=true case
- `placement_check` counts collisions only for VObs with `cd_static` or `cd_dynamic` (`colliding_vobs`). Before, sound VObs (`zCVobSoundDaytime`) and level parts (`zCVobLevelCompo`) with huge bboxes gave false collisions.
- Polygons: the triangle-bbox test was replaced by an exact triangle–box test (separating axes). The object's base has a 2-unit tolerance.
- Grid scan of 49 positions near the table: 1 `ready=true` (30232, 5191, −15023), offline. Engine check still open.

### 2026-12-14 — A5: engine check of the ready=true spot
- A table added at (30232, 5191.4, −15023) in the copy `S3_PLACE.ZEN` (`scripts/native/Prepare-PlaceTest.ps1`, save with 0 differences). Engine `vob_bbox`: corners match `model_preview` to 0.01. Framing in the engine: 12 of 12 views, chosen `build/auto-frame/20261214-172302`; image: the table stands on the stone floor.
- Sensitivity: `ready` changes with height (5191.2 — 3 polygons; 5191.4 — 0). The scan rounded the coordinates, which is why 5191 was reported earlier.
- Fix: in `9291d9d` the `world_bbox` field was shifted by 2 units (the collision tolerance was applied to the reported box). The tolerance now applies only to the box passed to `placement_check`. Offline backend tests: 99/99.

### 2026-12-14 — C1: reopening a world without restarting the engine
- In one game process: `open S3_FRAME.ZEN`, then `open S3_FURN.ZEN`. After the second open `ZB_FURN_CHEST` is visible and `ZB_FRAME_TABLE` is not (`build/light-probe/reopen_probe.ps1`). The engine runs.
- An earlier attempt used two worlds sharing the same table (`S3_PLACE` is a copy of `S3_FRAME` plus a table) — the result was ambiguous and was discarded.
- Not checked: NPC and hero state after a reload.

### 2026-12-14 — A3: pixel ownership of VObs (vob_show_idx)
- New command `vob_show_idx <tree_index> <0|1>` (plugin): the same traversal order as `preview`, hides VObs without a name. Returns the name of the object it hit.
- `scripts/native/Measure-PixelOwnership.ps1`: a frame with the object and one without it, noise from a second frame; result `build/pixel-owner/20261214-180630`.
- Agreement: engine names = `preview` 11/11. Visible (flag `visible`) 7/7 have their own pixels. Hidden: 3/4 have none; one large object (`tree_index 19757`) uncovers about 28.7 k pixels after noise removal despite `visible=false`. Conclusion: the centre test misjudges large objects.
- Dropped: the first attempt used names (`vob_show`) — most VObs in the house have no name, and the offline box query found only one named object.

### 2026-12-14 — A3: attempted visibility fix for large objects (reverted)
- Change in `preview`: an object judged occluded by its centre counts as visible when any of the 8 box corners has a clear ray.
- Result `build/pixel-owner/20261214-181130`: agreement got worse (4 of 8 visible objects have no pixels; object `19757` stays `visible=false` while uncovering 68 k px). Reverted; plugin rebuilt from commit `a68ae27`.
- Conclusion: raycast visibility is not enough for large objects; pixel measurement is needed to judge visibility.

### 2026-12-14 — A3: pixel visibility vs raycast (comparison)
- `Measure-PixelOwnership.ps1`: field `pixel_visible` (uncovered pixels ≥ 200 above noise) and an `agreement` summary.
- Result `build/pixel-owner/20261214-181608`: agreement 8/11. Engine names 11/11.
- Disagreements: `19757`, `19756` — raycast occluded, pixels uncovered 71 k and 54 k (raycast hits invisible collision geometry); `21026` — raycast visible, pixels 113 against noise 1361.
- Caveat: hiding an object can change lighting and shadows; the measurement does not separate this.

### 2026-12-14 — A2: reparenting after save and reopen
- New test `scripts/offline/Invoke-ReparentIdTest.ps1`: child under P1 → `reparent_object` under P2 → save → reopen → save → reopen.
- Result `build/stable-ids/reparent-20261214-181953`: child ID `vob:23291` unchanged, parent is P2 (`vob:23290`), P1 (`vob:23289`) keeps its ID; save differences 0 and 0. Test copies removed after the run.
- Remaining: integration with the native engine.

### 2026-12-14 — C3 stage 1: furnishing a location copy and checking it in the engine
- `scripts/native/Prepare-FurnishTest.ps1`: on the `S3_PLACE.ZEN` copy (table) adds a `zCVobLight`, a `zCVobSound` and a `zCVobStartpoint` next to the table; saves to a new file `S3_FURN_TEST.ZEN`; after offline reopen the identifier, type and position match (result `build/furnish-test/20261214-184115`, 0 save differences).
- Test bug found and fixed: the source world already held old objects `ZB_FURN_LIGHT` and `ZB_FURN_CHEST` (other position); the name-based check picked the old light. The check now uses the identifier returned by `add_object`.
- `scripts/native/Invoke-FurnishEngineCheck.ps1`: opens in the engine; position match in `preview`: 3/3 with the right class (`build/furnish-test/engine-20261214-184648`); the frame shows the table.
- Caveat: the light and the sound have no visible representation in the frame; checked structurally only.

### 2026-12-14 — C3 stage 1b: trigger and mover in the location copy
- Added `zCTrigger` (ZB_FURN_TRIG) and `zCMover` (ZB_FURN_MOVER) to the `Prepare-FurnishTest.ps1` plan. Offline after save and reopen: 5/5 match (0 save differences; `build/furnish-test/20261214-185236`).
- Engine (`build/furnish-test/engine-20261214-185851`): 5/5 found by position with the right class.
- Caveat: the trigger is not linked to the mover; mover behaviour in the game was confirmed earlier (B3); here only the structure.

### 2026-12-14 — C3 stage 1c: linking the trigger to the mover
- `Prepare-FurnishTest.ps1`: the trigger's `target` set to `ZB_FURN_MOVER` (`set_property`, field `target`). Offline after save and reopen: matches (`build/furnish-test/20261214-190458`, 0 save differences).
- Engine (`build/furnish-test/engine-20261214-191116`): 5/5 found by position with the right class. The engine does not show `target` in `vob_info`, so the link is checked offline only.
- First attempt wrong: the `set_property` parameter is `field`, not `property`.

### 2026-12-14 — C3 stage 2: choosing the spot from data
- `scripts/offline/Find-PlacementSpot.ps1`: 7×7 grid (step 200) around the anchor `ZB_FRAME_TABLE`; ground and readiness via `model_preview`; 1 ready spot `(30231.7, 5191.5, -15022.9)` (`build/placement/20261214-*`). The same spot as the manual choice in stage A5.
- Caveat: sparse grid and one hit; does not prove it is the best spot. Judging from the image is not done yet.

### 2026-12-14 — B11: extreme-value test (OW_CROW)
- `scripts/native/Invoke-SoundExtremeTest.ps1`: offline write `radius=100`, `volume=10` for OW_CROW (vob:38). Offline reread after the write: radius 100, volume 10 (write correct, differences 0). Result: `build/points45/sound-extreme/…`.
- Engine after loading the save: `sound_state` radius 2500, volume 100, exactly the same as the unchanged source and the 1234.5/0.37 save.
- Conclusion: the engine does not read `sndRadius`/`sndVolume` from the file for OW_CROW. The engine value does not depend on the saved value. The offline write is correct but has no effect on the engine state. This is an engine or loader limitation, not an offline read error. Other sound VObs were not tested beyond MYSTERY_01 (800/130 in the engine, 2000/60 in the file).


### 2026-12-14 — B11: second sound VOb (MYSTERY_01)
- `Invoke-SoundArchiveCheck.ps1 -Sound MYSTERY_01` on the unchanged NEWWORLD copy. File (offline read): radius 2000, volume 60. Engine (`sound_state` and the `vob_archive` text): radius 800, volume 130.
- Result: for both VObs checked, the engine values differ from the offline read (OW_CROW: 2500/100 vs 3000/80; MYSTERY_01: 800/130 vs 2000/60). The differences are not a constant default, so this does not look like missing loading.
- Not established whether the error is in the offline read or in how the engine loads the value. To check: compare with the raw zCVobSound block in the file, and write an extreme value and read it back in the engine.


### 2026-12-14 — B11: sound, source of the mismatch
- `sound_state` reads the `soundRadius` and `soundVolume` fields of the engine object (plugin code, no read error). The engine archive (`vob_archive OW_CROW` on the source copy, `build/points45/sound-archive`) shows `sndVolume=100` and `sndRadius=2500`. So the readback matches the engine state, not the file.
- Source file (offline read, `list_properties`): `radius=3000`, `volume=80`. Test save: `radius=1234.5`, `volume=0.37` (confirmed offline after the write).
- Conclusion: the engine does not load `sndRadius`/`sndVolume` from the world file for this VOb. The offline write is correct but does not affect the engine state. This is an engine or archive-load limitation, not a plugin bug. Not established whether it applies to all sound VObs. To check: another sound VOb and an extreme value.


### 2026-12-14 — B1 with a dynamic object in frame (unresolved)
- `scripts/native/Invoke-LightItemTest.ps1`: `base` and `mod` saves (light vob:233 with `on=false`), camera 400 units before `ITPO_HEALTH_01` (vob:1086, oCItem, 275 units from the light). Object in frame, projection (800,450) in 1600×900, depth 412. Result: `build/light-item/20261214-005526`.
- Measurement (brightness, mean over pixels at 1440×900, ±80 px window around the object): base_a 17.26; base_b 17.43; mod_a 18.96; mod_b 16.38. The base vs mod difference (+0.32) is smaller than the spread between two shots of the same `mod` save (2.6). Control regions and the whole frame change by 0.1–0.3.
- Conclusion: no effect of switching the light off on the dynamic object is detected. Two shots per save are too few, because the spread between shots exceeds the expected effect. Resolving it needs more shots per save (e.g. 8, as in `Invoke-LightAveragingTest.ps1`) or engine time stabilisation.


### 2026-12-14 — B1, 8 shots per save (same save pair)
- `Invoke-LightItemTest.ps1 -SaveRun build/light-item/20261214-005526 -Shots 8` (saves reused, no new copies; result `build/light-item/20261214-010226`).
- Brightness in a 160×160 px window around the object: base mean 17.55 (sd 1.05), mod 17.34 (sd 0.71). Difference mod−base −0.21 ±0.45 (t = −0.47). Control region: 24.60 vs 24.37.
- Conclusion: switching light vob:233 off has no detectable effect on the dynamic object; the upper bound is about 1 brightness level. The earlier +1.6 with 2 shots was noise. B1 closed with this caveat.


### 2026-12-14 — A3: visibility in `preview` (camera → object ray)
- `preview` gains `visible` (true/false/null) and `occluder` (name of the occluding VOb or "geometry"). Computed with `TraceRayNearestHit` from the camera to the object centre, with a 10% margin; occluded = a geometry or other VOb hit more than 2 units nearer.
- Test (`build/preview-test/20261214-005056`): 24 objects checked by two methods (`visible` from `preview` and `pick` at the screen centre). Agreement 24/24. Pose 1: 12 occluded. Pose 2: `ITPL_MUSHROOM_02` visible (both methods), the other 11 occluded by terrain.
- Limits: agreement shows the ray is not blocked, not that the object was drawn (small items are not recognisable in the frame). Render state has not been compared with pixels yet. A3 stays partial.


### 2026-12-14 — stage 3, A1: the `preview` command (first increment)
- New plugin command `preview <file.tga> [max]` (`src/native/plugin/zenbridge_plugin.cc`): one frame (as `shot`) and a list of VObs walked through `globalVobTree` with the projected centre on screen, world position (`pos`), depth, `has_visual` and the bounding box rectangle, computed only when the whole box is in front of the camera. The list goes to `System\zenbridge-preview.json`.
- Test `scripts/native/Invoke-PreviewFunctionalTest.ps1` (one session, two poses, result `build/preview-test/20261214-001233`):
  - P1 (the original pose): of 12 probed objects, all 12 are occluded by geometry (the ray hits at about 4100 units while the objects are at 6000–9000). Conclusion: projection is not visibility; an explicit visibility field is needed (A3).
  - P2 (camera 250 units from `ITPL_MUSHROOM_02`): the object is at the screen centre (800,450), `depth` 250, and `pick` returns the same VOb at 242.5 units — mapping consistent at one point. The other 11 probed objects are behind terrain.
- The frames are real (10,502 and 15,467 colours), but **the resolution does not match**: the plugin viewport is 1600×900, the TGA is 1440×900. It is not yet known whether screen coordinates must be scaled. Open in A6.
- Limits: mapping checked at one point of one pose; visibility on the image not confirmed by eye (the small object is not recognisable in the frame). tree_index is not a stable identifier (A2).
- Housekeeping: interim `preview-test` runs moved to `DO_USUNIECIA` (manifest `build/cleanup/manifest-preview-20261214.txt`); the latest run with results is kept. The working copy `S3_PREVIEW.ZEN` (75 MB) stays as one copy with a fixed name.

### 2026-12-14 — cleanup of test saves, disk rules and a cleanup script
- Owner consent (2026-12-13) carried out: removed test saves `sandbox/save-test/{light,rotation,hierarchy,mob-noscript,subtree-zone,prefab}` (1.5 GB in total) and the work copies `S3_*.ZEN` in `_work`. Manifest of files: `build/cleanup/manifest-20261213.txt`. Results (`result.json`, logs, screenshots in `build/`) were kept. Free space on C: rose from 1.92 to 3.89 GB.
- Process note: the removal was done directly (`rm`), not through `DO_USUNIECIA` as AGENTS.md item 10 requires. Further removals go only through that route.
- Push: branch `claude/project-thread-yuynq2` pushed to origin as a fast-forward (`2750272..d509656`). `main` untouched, no force push.
- Personal data: three files (`docs/HANDOVER_PL.md`, `scripts/tools/offline-mover-probe.sh`, `scripts/tools/offline-save-verify.sh`) contained a local Windows path with the user name. It is replaced with relative paths (commit `d509656`). Older versions of these files in the history still contain it; removing it from history would require rewriting the branch, which was not done.
- New rules: AGENTS.md and AGENTS.en.md item 11 (standing consent to clean up the agent's own reproducible artefacts when conditions (a)–(d) are met) and item 12 (limiting copies). GOAL.md and GOAL.en.md, section 5: an unanswered question is not repeated every turn, a disk blocker does not stop independent work, unresolved stage details do not block later stages.
- Script `scripts/tools/Clear-TestArtifacts.ps1`: preview by default; `-Apply` moves candidates to `DO_USUNIECIA` on the Desktop and writes a manifest in `build/cleanup/`. Excluded from candidates: `stage2`, `stage3`, `waypoint-height` (evidence for earlier results), `S2_*`, `WPH_*`, original worlds and kept directories. Preview today: no candidates to move.

### 2026-12-13 — points 4–5: reading VOb class fields (offline, no writes)
- Probe `build/light-probe/points45_probe.ps1` on NEWWORLD: `zCMover` (56), `zCTrigger` (13), `oCTriggerScript` (19), `zCTriggerList` (19) expose fields in `list_properties` (e.g. `target`, `speed`, `fire_delay_sec`, `function`). `oCMobDoor` (190) and `oCMobContainer` (159) expose mob fields (`locked`, `key`, `contents`). `zCVobSound` (499), `zCPFXController` (16: `pfx_name`, `kill_when_done`, `initially_running`), `zCVobAnimate` (14: only `start_on`).
- **Gap:** `zCCamTrj_KeyFrame` (23) returns an empty field list in `list_properties`. Keyframes are read through the archive (B4 confirmed), but the offline backend does not expose their fields. This is a missing capability to add in the offline backend.

### 2026-12-13 — B6: no NPC in the source world (read-only check)
- World `NEWWORLD` (source, 23,288 VObs, `build/light-probe/npc_types_probe.ps1`): there are many mobs (`oCMobInter` 463, `oCMobSwitch` 21, `oCMobWheel` 1, `oCMobBed` 7), but `find_vobs` with type `oCNpc` returns 0 and the `oCNpc` class is not among the 25 most common types.
- Conclusion: the B6 test (a mob used by an NPC) cannot run on this world without adding an NPC. Two routes: an NPC added to a save (needs disk space), or native NPC spawning in the running game (needs a new command in the plugin).

### 2026-12-13 — music zone and far-plane zone: read in the engine (stage 2, point 3)
- **`oCZoneMusic` `vob:46`** (original, `build/archive-test/20261213-233958`): the engine matches offline — position (20063.709; 3288.251; −21110.752), `enabled`=1, `priority`=1, `reverbLevel`=−3.219, `volumeLevel`=1.0, `loop`=1.
- **`zCZoneVobFarPlane` `vob:1687`** (same run): `vobFarPlaneZ`=6500 and `innerRangePerc`=0.7 match offline; position matches.
- This is a comparison of stored values only, with no field change and no image effect assessed. The meaning of `range_center` (fog range) is still open; `reference/apis/gothic-api/ZenGin/Gothic_II_Addon/API/zZone.h` names the field `fogRangeCenter` but does not describe its meaning.
- The archive script `Invoke-ArchiveFunctionalTest.ps1` gained an `-EngineWorld` parameter (default `S3_ARC.ZEN`) so an existing work copy in `_work` can be overwritten instead of creating a new one (saves about 72 MB per run).

### 2026-12-13 — B1 attempts without new saves: light on world geometry
- **Light `vob:15741` (dynamic), camera 20 units from the light, wall 70 units away** (`build/fog-test/20261213-233335`): on 25.13 (shots 24.8–25.7), off 25.08 (24.5–25.8). Difference 0.05, noise ±0.4. No detectable effect.
- **MYLIGHT `vob:233`, pose of the first light test (camera 400 units before the light)** (`build/fog-test/20261213-233549`, saves `sandbox/save-test/light/20261213-203502`): on 26.39, off 26.29. Difference 0.10, noise ±0.3. No detectable effect.
- **Hypothesis to check (not confirmed):** dynamic lights may light only dynamic objects (NPCs, items), while world geometry has lighting baked in at compile time. A test would need a dynamic object in the frame (a save with a new object, which needs disk space).

### 2026-12-13 — child position and zone effect on the image (stage 2, points 2–3)
- **Child of the copy in the engine (point 2):** the copied light's child `vob:1432` is at (32588.633; 4018.857; −19097.594) in the engine, matching offline within 0.001 units, and its range is 600 as in the original (`Invoke-ArchiveFunctionalTest.ps1` on `build/archive-test/20261213-232859`, save `sandbox/save-test/subtree-zone/20261213-231552`). Confirmed for one child.
- **Effect of zone `zCZoneZFog` `vob:1237` on the image (point 3, confirmed, direction not settled):** `Invoke-FogFunctionalTest.ps1` (`build/fog-test/20261213-233056`): camera at the zone centre looking along +X. Original (range_center 4500): frame luminance 20.32 (shots 20.30–20.33). Changed to 3000: 25.05 (all shots 25.05). Difference 4.7 levels, noise negligible. The modified save also contains a duplicate light several thousand units from the camera; it should not be visible, but an influence is not excluded. The direction of the change is opposite to the naive expectation (smaller range → brighter frame); the meaning of `range_center` in the engine needs checking.
- **Open in stage 2:** NPC use (B6), B1 in a view with clear lighting, zones `oCZoneMusic` and `zCZoneVobFarPlane`, the meaning of the fog range.

### 2026-12-13 — prefabs, subtree copy, zone, averaged B1 (stage 2, points 2–3)
- **Prefab (point 2, confirmed for the root):** `export_prefab` of the light `vob:417` (with one child) to a ZEN file, then `import_prefab` at a position 600 units further along Z. Binsafe save with no differences. The engine (archive): root at the import position (30914.623; 4126.786; −19869.5), range 300 as in the original; offline: one child in both the prefab and the import. The child position in the engine was not checked. `scripts/native/Invoke-PrefabFunctionalTest.ps1`, `build/prefab-test/20261213-232003`.
- **Subtree copy (point 2, confirmed for the root):** `duplicate_object` of the same light with offset (0, 0, 300). In the engine the copy is at the original position plus the offset, range 300; offline the copy has one child. `scripts/native/Invoke-SubtreeZoneFunctionalTest.ps1`, `build/subtree-zone-test/20261213-231552`, archive `build/archive-test/20261213-231757`.
- **Zone zCZoneZFog (point 3, property write confirmed):** `vob:1237`, `range_center` 4500 → 3000 offline; the engine shows `fogRangeCenter=3000`. The effect of the fog on the image was not tested; `oCZoneMusic` and `zCZoneVobFarPlane` were not tested.
- **B1, averaged (not settled, no effect detected):** 8 shots per save at the same pose, using the existing saves from `build/light-test/20261213-224031` (`Invoke-LightAveragingTest.ps1`, `build/light-avg/20261213-232406`). Window luminance around the centre: base 17.08 (frame-to-frame spread 0.74), mod 16.92 (0.74). Difference 0.16 ± 0.37 (standard error). **At this pose no effect of switching light `vob:15741` on the image was detected.** This does not show that the light has no effect; at this view the effect is below detectability. To do: a view in which this light is the clear source.
- **Open in stage 2:** use by an NPC (B6), the position of the child of the copy and of the prefab in the engine, the fog effect on the image, zones `oCZoneMusic` and `zCZoneVobFarPlane`, B1 in a view with clear lighting.

### 2026-12-13 — rotation and hierarchy (stage 2, points 1–2); correction of the light findings (B1, B6)
- **Correction of the screenshot analysis (B1):** the earlier entry "flat frames, B1 blocked" was an error in my analysis. The scripts set `bpx = bpp//8`, but `read_tga` already returns bytes per pixel, so the comparisons worked on a single pixel. The real data has thousands of colours (e.g. `build/light-test/20261213-224031`: about 13,500 colours in the full frame). In the 220 px window around the frame centre (the raycast point): the noise between two shots of the same pose (`base_a` vs `base_b`) is 5.7 per pixel on average (sum of channels), and the light on/off effect (`base` vs `mod`) is 4.5–4.8. The signed mean changes sign between pairs (+2.3, then −2.5), so the effect is not reproducible above the noise. **B1 not settled, not blocked.** The earlier flickering-flame finding from the previous session is consistent with these measurements.
- **Camera poses (B1):** a raycast from the position of `vob:15741` gives 6 hits at 358–461 units. The `normal` field returned by the raycast is zero (the engine does not fill it with flags 0), so it cannot choose a pose. The camera stands 100 or 250 units before the hit point, toward the light.
- **Rotation (point 1 of the order, confirmed):** `scripts/native/Invoke-RotationFunctionalTest.ps1`. `vob:15741` rotated offline by 90° around the Y axis. The offline matrix after rotation (`[0,0,1; 0,1,0; -1,0,0]`, rows) is identical to the `trafoOSToWSRot` read by the engine from the archive (difference 0). Before rotation the matrix was the identity.
- **Hierarchy (point 2, confirmed for one child):** `scripts/native/Invoke-HierarchyFunctionalTest.ps1`. `EVT_XARDAS_SECRET_01` reparented offline under `EVT_VINOKELLEREI_MOVER` (`reparent_object`), binsafe save with no differences. The engine (`vob_info`) reports parent `EVT_VINOKELLEREI_MOVER`, and the world position matches offline (difference 0.0003 units, from rounding to 3 decimals). After reopening the save offline, the parent and position are the same. **Open:** subtree copy, prefabs and zones in the engine.
- **VOb identifiers:** not stable between save and reopen. `EVT_XARDAS_SECRET_01` is `vob:1197` in the source and `vob:15686` in the save. The hierarchy test finds objects by name after reopening. This confirms the need for identifiers independent of the save (A2, stage 3).
- **B6, separating the script (partial):** `Invoke-MobFunctionalTest.ps1 -NoOnStateScript` creates a save copy with an empty `on_state_change_function` for `vob:15685` (`build/mob-test/20261213-224955`; the original still has `EVT_VINOSKELLEREI_FUNC`). A state change 0→1 still moves `EVT_VINOKELLEREI_MOVER` 2→1→0 (within about 4.6 s). The movement comes from the object→mover link (`mob_target`), not from the script. **Open:** use by an NPC (`in_use`, animation) and other effects of the script.
- **Free space on C:** 3.46 GB at the start of this part, 2.44 GB at the end. This is below the 5 GB warning threshold in AGENTS.md and above the 2 GB threshold. Each world save is about 72 MB. I am not running more world-saving tests until space is freed.

### 2026-12-13 — cutscene camera fully matches keyframes (B4); light flag in the engine (B1, partial)
- **Cause of the B4 residual:** the camera clock and the camera position were read in two separate commands. The engine processes frames in between; at about 2000 units/s this gives hundreds of units of error. `cscam_state` now returns `act_time_cam` and `cam_pos` in one response (`cam_pos` is the game camera position; `vob_pos` and `trafo_cs_ws_pos` are diagnostics). `Invoke-CutsceneFunctionalTest.ps1` reads both from the same response.
- **Result:** run 22:00 (`build/cutscene-test/20261213-220015`, 0–30 s, 31 samples, `started` 1 throughout, ends on the last keyframe). Camera position vs a Hermite spline through the 19 keyframes (Cartesian tangents, tension/bias/continuity 0): mean error 0.040 units, max 0.112. Linear interpolation gives 61 units mean, 189 max. The earlier 78–1744 unit residuals came from measurement latency, not the clock or the matrix. **B4 confirmed.** The `trafoCStoWS` offset is ruled out (its translation vector is about 0.5 units).
- **Light (B1):** chose `vob:15741` (range 700, no colour or range animation, no fire object nearby). Saves `base` (on=true) and `mod` (on=false) verified offline (`build/light-probe/verify_mod.ps1`). **Engine:** archive of the object (`Invoke-ArchiveFunctionalTest.ps1` on the saves): `turnedOn` 1 in base (`build/archive-test/20261213-221433`), 0 in mod (`20261213-221553`); range 700 in both. The flag reaches the engine.
- **Image (B1, not settled):** the screenshots in `build/light-test/20261213-220719` are very dark (mean about 15/29/42 in BGR, centre pixel (0,0,1)). Base/mod difference and base/base noise are zero in the window around the light projection. The camera (300 units in front of the light, raised) looked at unlit geometry, so zero difference does not show that the light has no effect. To do: a camera pose facing a lit surface (e.g. raycast from the light to a surface).
- **Disk note:** at the start of this part C: had 3.46 GB free (below the 5 GB warning in AGENTS.md, above the 2 GB suspension threshold). The tests wrote two NEWWORLD saves of about 72 MB each.

### 2026-12-13 — engine archive (B7), in-range sound (B5), camera clock (B4), selection by position
- **Object selection:** VOb names are not unique (e.g. 172 objects containing `MYLIGHT`, 3 named `OW_CROW` in NEWWORLD). The plugin finds the first match by name, which can be another object. New commands select by position: `sound_state_at`, `vob_archive_at`, `mob_state_at`.
- **B5 correction (sound):** the earlier `is_running` 0 was for `OW_CROW` selected by name (`sound_state`), not `vob:38`. Selecting by position (`sound_state_at`, run 21:46, `build/sound-test/20261213-214627`) gives radius 3000 and volume 80, matching offline and the archive. That sound is outside the player's range (about 9300 units) and does not play.
- **In-range sound:** `OW_WINDCAVE3` (`vob:1359`, radius 2500, volume 50), player inside its range (distance 1869). Run 21:50 (`build/sound-test/20261213-215040`): `is_running` 1 in all 8 samples. **Confirmed:** ambient sound plays within the player's range.
- **Player teleport:** `hero_move` (`SetPositionWorld` on `oCNpc::player`) did not move the player to the requested position; the in-range sound was used instead.
- **Engine archive (B7):** `vob_archive_at` (zCArchiverGeneric, ASCII_PROPS, file `System\zenbridge-vob-archive.txt`, read-only). Comparison with offline (run 21:39, `build/archive-test/20261213-213929`): light `vob:233` range 250, position difference 4·10⁻⁵ units; `vob:222` range 350, position difference 3.8·10⁻⁵ units. Run 21:43 (`build/archive-test/20261213-214310`): sound `vob:38` position difference 4.8·10⁻⁵ units, `sndRadius` 3000, `sndVolume` 80; camera `vob:21964` position difference 8.6·10⁻⁷ units, `totalTime` 30. **Confirmed:** the engine archive gives properties matching offline for three classes. Coverage of all classes: stage 5.
- **Archiver crash:** the first `vob_archive` version hung the game after the write (destructor after `Close()`). The files are written correctly; archiver and buffer objects are not freed (a few hundred KB leaked per call, test copy only).
- **Camera clock (B4):** run 21:52 (`build/cutscene-test/20261213-215232`). Distance of the camera position to the keyframe path: with `act_time_cam` 78–1744 units, with `csTime` 303–4761 units. The playback clock is therefore probably `act_time_cam`. Hermite interpolation with Cartesian tangents does not change the result (mean 956 units in both). **Not explained:** the remaining 78–1744 units (candidates: the `trafoCStoWS` matrix of the cutscene camera, keyframe motion types).
- **Light (B1):** the test selects the object by `vob:233` and its position, so the name ambiguity does not affect it. Result still inconclusive.
- Native logs without errors in all runs of this part.

### 2026-12-13 — interactive object state in the game: wheel `oCMobWheel` (stage 2, B6, partial)
- Native plugin: `mob_state_at <x> <y> <z>` (read-only: nearest `oCMobInter` within 150 units, fields `state`, `state_num`, `state_target`, `tmp_state`, `npcs_current`, `in_use`, `timer_end`; when nothing is found: `mobs_seen`, `nearest_any_pos`, `wheels_seen`, `wheel_pos`) and `mob_set_state_at <x> <y> <z> <n>` (`SetTempState` + `SetStateToTempState`; test copy only).
- Object: `vob:15685` (`MOBNAME_WHEEL`, `state_count` 16, target `EVT_VINOKELLEREI_MOVER`, parent `LEVEL-VOB` at (0,0,0)). Test `scripts/native/Invoke-MobFunctionalTest.ps1`, NEWWORLD copy, run 21:28 (`build/mob-test/20261213-212843`).
- **Confirmed:** state 0 before; after `mob_set_state_at ... 1` the state is 1 and holds over the 6 s window. Mover `EVT_VINOKELLEREI_MOVER` changed state 2→1→0. Native log without errors.
- **Not confirmed / limits:** the change was applied directly by the engine, not by an NPC. It is not separated whether the mover motion comes from the `on_state_change` function (Daedalus script) or from the state change itself. NPC use (`in_use`, animation) not tested.
- **Tooling note:** `get_object`/`find_vobs` return positions in a locale with decimal commas. An early run misread `29163,564453125` as three coordinates; the correct position is `29163.56 3129.70 28784.27` (matches the engine).
- Field `state_num` is the number of states (`state_count`), not the current state; the test verdict uses `state`.

### 2026-12-13 — particle effects and ambient sound in the game (stage 2, B5, partial)
- Native plugin: `pfx_state` and `pfx_trigger` (zCPFXControler; particle count from the `firstPart` list), `sound_state` (zCVobSound, read-only: `soundIsRunning`, `soundVolume`, `soundRadius`).
- **Particles:** test `scripts/native/Invoke-PfxFunctionalTest.ps1`, controller `EVT_ADDON_TROLLPORTAL_PFX_CONTROLLER_EDGES_01` (file `STARGATE_EDGES.PFX`), NEWWORLD copy, run 21:13 (`build/pfx-test/20261213-211332`). Before the call the instance exists, 0 particles, `start_on` 0. After `pfx_trigger` the particle count rises 35→545 in 6 s. Native log without errors. **Confirmed:** the trigger starts the effect's emission.
- **Sound:** test `scripts/native/Invoke-SoundFunctionalTest.ps1`, `OW_CROW`, run 21:09 (`build/sound-test/20261213-210927`). `start_on` 1, but `soundIsRunning` 0 in all 8 s samples. **Not confirmed.** To check: range (player outside the radius), an audio device in the test environment, the sound file.
- **Discrepancy:** for the same entry, offline (`ZB_P(VSound, radius)` in `src/offline/class_properties.cc`) gives radius 3000 and volume 80; the engine gives 2500 and 100. Not explained: whether offline reads the right file field, or the engine changes the value on load.
- Not done: stopping the effect (`kill_when_done`), visual check of particles, sound test with the player near the source.

### 2026-12-13 — cutscene camera playback in the game (stage 2, B4, partial)
- Native plugin: `cscam_state <name>` (read-only: `started`, `paused`, `csTime`, `totalTime`, keyframe counts of position and target) and `cscam_trigger <name>` (calls `OnTrigger`; test copy only). Fields from `zCsCamera.h`.
- Test `scripts/native/Invoke-CutsceneFunctionalTest.ps1`, camera `TIMEDEMO` (NEWWORLD copy, no world save). Run 21:00 (log `build/cutscene-test/20261213-210015`).
- Confirmed: after the call `started` 0→1; `csTime` rises monotonically from 0.2 to 10.94 s in a 12 s window, `totalTime` 30 s. Native log without errors.
- The engine camera position (`cam_info`, run 21:04, `build/cutscene-test/20261213-210441`) compared with the keyframes (`build/cutscene-test/keyframes-TIMEDEMO.json`, 19 keyframes, 0–30 s), linear interpolation: the camera follows the same path in the same order, but lags in time. At `csTime` 1.83 s it is near keyframe time ~0.6 s; at 3.71 s near ~1.6 s; at 5.62 s near ~3.1 s (distance up to 4480 units). At 0.03 s the match is good (102 units). **Hypothesis:** the camera playback clock is not the same as `csTime` (scaling or smoothing). **Not confirmed:** timing agreement of the position and playback to the end of the scene.

### 2026-12-13 — trigger activation in the game confirmed: runtime counter and target (stage 2, B2)
- Native plugin: `trigger_state <name>` (read-only: target, `numCanBeActivated`, delays) and `trigger_fire <name>` (calls the trigger's `OnTrigger`; test copy only).
- Test `scripts/native/Invoke-TriggerFunctionalTest.ps1`, trigger `EVT_DOOR_PALSECRETCHAMBERTRIGGER` (target: mover `EVT_DOOR_PALSECRETCHAMBER`, limit 1). Run 20:52 (log `build/trigger-test/20261213-205218`).
- Confirmed: after the call the target goes from state 2 (closed) to 1 (opening), then 0 (open). Native log without errors.
- The runtime counter `countCanBeActivated` (offset 0x164 in `zCTrigger`) drops 1→0 after the call; `next_time_triggerable` is set to 2600 (re-activation lock). The earlier read used `numCanBeActivated` (0x14C), the maximum, hence 1→1. Hypothesis resolved. Run 20:55: `build/trigger-test/20261213-205511`.

### 2026-12-13 — mover motion confirmed in the game (stage 2, B3)
- Native plugin: `mover_state <name>` (read-only: `moverState`, `actKeyframe`, `nextKeyframe`, `actKeyframeF`, keyframe count, `moveSpeed`, lock) and `mover_trigger <name>` (calls the mover's `OnTrigger`; test copy only). Fields from `zVobMisc.h` (`zCMover`).
- Test `scripts/native/Invoke-MoverFunctionalTest.ps1` on a NEWWORLD copy (no world save), mover `EVT_XARDAS_SECRET_01`: before the call state 2 (closed); after it state 1 (opening), `actKeyframeF` from 0.03 to 1.0 in about 11 s, then state 0 (open) at 1.0. Run 20:47 (log `build/mover-test/20261213-204707`). Native log without errors.
- Confirmed: the mover moves between keyframes and completes its cycle in the engine. Not checked: trigger behaviour (B2).

### 2026-12-13 — overarching goal ZenBridge 1.0, stage numbering, default BIN_SAFE
- Added [GOAL.en.md](GOAL.en.md) (Polish authoritative: [GOAL.md](GOAL.md)): the overarching goal of completing ZenBridge 1.0, working principles and release criteria. `CLAUDE.md` points to AGENTS and GOAL.
- Updated AGENTS, PROJECT, DECISIONS, PROJECT_STATUS and ROADMAP. Removed the instruction to stop and ask the owner for tasks outside a stage; historical entries kept.
- Stage numbering 1–5 approved by the owner (GOAL.en.md section 6). The older numbering is development history.
- Default format of `save_experimental` changed from `binary` to `binsafe` (`src/offline/command_api.cc`, `src/offline/world_session.hh`). The test that needs BINARY passes the format explicitly (`tests/offline/offline_tests.cc`). Build of `zenbridge-offline` and tests: exit code 0. Offline tests: 99/99 cases, 43,060/43,060 assertions (run on the binary built at 20:25; local log `build/offline-tests-binsafe-default.log`).
- Added `scripts/native/Invoke-LightFunctionalTest.ps1` (in-game light functional test). Run twice; **result inconclusive**. The `on=false` save is confirmed in the file (read through the backend), but the base vs mod image difference does not exceed base vs base noise: run 20:28 (camera 400 units from the light, outside its 250-unit range): window 310 px vs noise 298 px; run 20:35 (camera 150 units): window 972 px vs noise 1469 px, full frame 1185 vs 2645. Cause to investigate: base screenshots differ from each other more than the light effect (hypothesis: scene animation between shots; the stage-3 OFF/OFF2 control gave 0 px in a different pose). Local evidence: `build/light-test/20261213-202821` and `build/light-test/20261213-203502`.

### 2026-12-13 — stage 3: view, projection, picking, raycast, bounding box, image mapping (in the engine)
- `duplicate_object`: the default keeps the names unchanged (`name_mode: keep`); new optional modes `unique` (`NAME_1`...), `prefix` (`name_prefix` + name) and `map` (explicit `name_map`); name conflicts return `name_conflict` before the world changes. `remap_references: true` rewrites internal text references in the copied subtree (for example a trigger's `target`). Test `duplicate_object naming modes and reference remapping inside the copied subtree`. Full offline suite: 99/99 PASS (43060 assertions).
- Native plugin: `cam_own`, `cam_info`, `cam_look`, `project`, `pick`, `raycast`, `pick_grid`, `vob_bbox`, `vob_place`, `vob_add_named`. `project` now transforms the point with `camMatrix` before `zCCamera::Project` (a bug found by the experiment: the earlier projection returned meaningless values).
- Screenshot (`shot`): two frames are rendered before the front-buffer copy (stability); a clean image also needs `screen_clear` (blocking the menu alone is not enough).
- Experiment `scripts/native/Invoke-Stage3Experiment.ps1 -CameraPose` (test copy of NEWWORLD, pose in the start room): 39/39 PASS, including `image_projection_mapping` — horizontal scale 1440/1600, centre error 3–6 px. The earlier pose was inside a rock (it hid the objects); the render control is `scripts/native/Invoke-Stage3RenderControl.ps1`. Fixed the noise shot order (OFF2 was an ON shot).
- Disk: free space on C: fell below 5 GB (4.38 GB after removing superseded saves and screenshots from working runs, through `DO_USUNIECIA`).
- Open: model preview (not started); reading classes without declarations (fog, particle controller, mover controller) — see `docs/KNOWN_LIMITATIONS.md`.

### 2026-12-13 — stage 2: rotation, hierarchy, subtree copy, VOb classes (in the engine)
- Native plugin: `vob_info` returns orientation vectors (`right`, `up`, `at`), the parent, and fields for lights, sounds, triggers, movers, cutscene cameras and interactive objects.
- Experiment `scripts/native/Invoke-Stage2Experiment.ps1` (NEWWORLD, test copy): 74 checks PASS in one run. Confirmed the orientation convention (engine vectors = columns of the matrix written offline), world positions under hierarchy and reparent, subtree copy with offset, and class field values.
- Finding: `duplicate_object` keeps the source name (decision pending).
- Limitation: fog zones, particle controller, mover controller, camera trajectory frames and light flags are not read in the engine (no declarations in the Addon headers). Details: HANDOVER_PL.md §18.

### 2026-12-13 — stage 1: stabilisation (mesh-change history, tests, BIN_SAFE validator, waypoint height)
- The mesh-change flag (`mesh_dirty_`) is now derived from the operation history (`push_mesh_op`, flag `mesh` in `Op`): undo, redo and rollback_edit revert it. A failed validation does not change it. A mutation interrupted midway sets `mesh_uncertain_` (`MeshMutationGuard`), which blocks a save that would keep MeshAndBsp. `set_material` edits a working copy, so a validation error leaves no partial colour change.
- Test `mesh guard follows the operation history` (5 subcases) and a corrected expectation for a pending edit (`edit_active`).
- Offline tests: 98 cases; three consecutive full runs: 98/98 PASS. The earlier unstable cases had two causes: `os.replace` returned WinError 5 (client and test server now retry via `replace_file`), and a verifier time limit (not seen in three runs).
- Independent BIN_SAFE structure validator: `scripts/validate/binsafe_validate.py` (no ZenKit; the MeshAndBsp section is a raw block with chunks up to 0xB060). 15 tests in `tests/tools/test_binsafe_validator.py`; four real game saves (OLDWORLD, NEWWORLD, ADDONWORLD with preserved MeshAndBsp, and an edit-cycle save) are valid.
- Waypoint height (NEWWORLD test copy; `scripts/native/Invoke-WaypointHeightExperiment.ps1`, result `build/waypoint-height/20261213-153004`): the readback after save matches the set positions (≤ 0.00013). The engine does not change the 6 existing waypoints (≤ 0.0023). For the test points: above the floor the engine sets height to floor + 50 (P10, P100); on the floor and below it keeps the position (P0, P50, M50); M10 does not fit the simple rule (see HANDOVER §17). Regression pattern: `tests/native/waypoint-height-baseline.json`.
- Native harness: image metrics moved to a diagnostic list (`Add-Diagnostic`, field `diagnostics`); the verdict uses engine-state checks only. Thresholds unchanged.
- Open finding: ZenKit reports "Mesh: 1 bytes overflowed in section b020" (MATERIAL) while writing; the tests do not detect it. For stage 4.

### 2026-12-13 — full edit cycle in the game and mesh write guard
- Full edit cycle (`scripts/native/Invoke-EditCycle.ps1`): move, rename and reposition a VOb, add a VOb with an existing visual, change `show_visual`, add and remove a test object, WayNet (points and an edge), BIN_SAFE save, and load in the original engine for NEWWORLD, OLDWORLD and ADDONWORLD. All VOb checks pass; the engine VOb count rises by 1.
- Open: the Y offset of the WayNet point in NEWWORLD and OLDWORLD (hypothesis: point under the floor).
- New native plugin commands: `vob_info <name>` and `waypoint_info <name>` (read-only).
- Backend: saving a session with a changed mesh is blocked by default (`mesh_reserialization_blocked`); `allow_mesh_reserialization` is for roundtrip tests only. `mesh_preserved` requires a non-empty original buffer and no mesh change (flag `mesh_dirty_`).
- Found: ZenKit serialization after load is not deterministic (uninitialized data); comparing fingerprints or serializations cannot decide the preservation. Details in [HANDOVER_PL.md](docs/HANDOVER_PL.md) §16 (Polish, authoritative).
- Offline tests: 97 cases; two cases are unstable in full runs (file lock and verifier timeout) and pass when run alone.

### 2026-12-13 — preserving the MeshAndBsp block; in-game load of saves
- ZenKit (patch `patches/zenkit/0007`): `World::load` keeps the original MeshAndBsp section bytes; `World::save` writes them unchanged when `preserve_raw_mesh_and_bsp` is set (default off).
- `save_experimental` sets the flag only if the in-memory `mesh` and `bsp` fingerprints equal the source; the response contains `mesh_preserved`. Editing the mesh still re-serializes the section.
- Static test: bsdump shows the same size (69 146 243 B) and hash (`B4CC770ACBC37A5D`) of the MeshAndBsp section as the source for NEWWORLD.
- Confirmed in-game (test copy): NK OLDWORLD, NEWWORLD and ADDONWORLD saves with the preserved MeshAndBsp open in the original engine; the earlier `sSize<READ_BUFFER_SIZE` assertion in `zCArchiverBinSafe::SkipChunk` did not occur. Adding and removing a VOb works.
- Native harness: world-list validation, modal-dialog detection while waiting for a response, video-mode logging, plugin-log reset before each run. Cause of earlier hangs: a modal `D3DXERR_INVALIDMODE` dialog at 1680x1050 (the test copy uses 1600x900).
- Known limitation: the harness image metrics (`control_without_object_matches_baseline`, `world_image_not_white`, `control_repeatable`) also fail on the unmodified original without any save; they need review.
- Not yet done: structural BIN_SAFE validator, save and reopen after a VOb edit in the game.

### 2026-12-13 — disk cleanup and BIN_SAFE save
- Disk-space rules in [AGENTS.en.md](AGENTS.en.md) (10 rules, PL and EN).
- `save_experimental` writes BIN_SAFE (`format: "binsafe"`) with the `write_header()` fix; NK OLDWORLD, NEWWORLD and ADDONWORLD pass ZenBridge verification (`differences: 0`). Byte-level differences from the source (bool, `colorAniList`, `zCCamTrj_KeyFrame` version) are documented in [HANDOVER_PL.md](docs/HANDOVER_PL.md) §8.15 (Polish, authoritative); the in-game load was not run.
- Drive C: free space went from 3.98 GB to 8.29 GB by removing verified duplicates and temporary leftovers; unique native-test files were archived in `sandbox/native-regression/_archive_engine-test/`.
- Stale worktree entry `eq9gdp-fc8` removed after verification.
- The `alphaFunc` test now covers BINSAFE; the `bad_alloc` came from a missing `write_header()` (confirmed by a negative control). Offline test suite 97/97.
### 2026-12-12 — branch integration (stage 2)
- Branch claude/project-thread-yuynq2 was created from claude/project-thread-eq9gdp by merging claude/project-thread-qyf0co and claude/project-thread-05y4en (no conflicts); main was not changed.
- Recovered the uncommitted change in scripts/acceptance-ps7-extended.ps1 (extra VDF files and multiple DAT files); not yet verified on world copies.
- The offline x64 build (Release) passes; ctest 96/96 doctest cases, including the agent example and Python client tests.
- The native x86 build (src/native) produces ZenBridgeNative.dll (i386) without compile errors.
- scripts/verify-toolchain.ps1 is saved with a UTF-8 BOM so that Windows PowerShell 5.1 parses it.
### 2026-12-12 — closing the cloud stage
- Handover document `docs/HANDOVER_PL.md` / `HANDOVER_EN.md`, branch integration instructions, refreshed README, status, limitations, installation and parity matrix.
- Saving: a mismatched verification returns a per-field difference histogram and object identities; `keep_failed` keeps the file for diagnosis.
- The Windows package contains sources (repository, patched ZenKit, nlohmann/json), build scripts and tests; builds without network.

### 2026-12-12 — offline backend, stage 11
- Validation separates pre-existing data from new edits: rotation-matrix deviation in an original world is informational only (`rotation_drift`); only corrupt matrices (NaN, degenerate, absurd scale) block. Edits may not worsen a matrix beyond its baseline (+1e-4). Original matrices are never normalised.
- A WayNet self-edge is a warning and does not block saving; nothing is removed automatically.
- Several DAT files at once (`script_load` with a list, `script_load_dir`, `script_list`, `script_unload`); `asset_mount_game` mounts game and addon VDF/MOD archives; `check_visuals` tells PFX apart.
- New commands: `changeset_create`, `changeset_apply` (change set independent of ZEN saving), `generate_model` (experimental).
- 50k-VOb performance test, per-type class-property cache, `REVISION.txt` in the Windows package.

### 2026-12-12 — offline backend, stage 10
- Session ids carry a random per-process epoch; an id from a lost worker yields `unknown_session` with `stale_session`.
- New commands: `dependency_graph`, `navigation_analysis`, `suggest_waypoints`, `populate_region`, `export_region_prefab`, `import_obj_model` (experimental); `import_prefab` gains a name prefix and conflict handling (with reference rewriting).
- The `IBackend` conformance suite covers real edits, and `compare_backends` runs one script against two backends.
- Common Python client (`examples/agent/zenbridge_client.py`) for the offline backend and a proposed native file transport.
- Performance tests and a 3D model study ([docs/research/2026-12-12-modele-3d.md](docs/research/2026-12-12-modele-3d.md)).

### 2026-12-12 — offline backend, stage 9
- Atomic batches reject non-reversible and edit-history commands; auxiliary session state (selections, light presets) is restored.
- The CLI is a supervisor plus worker process: a parser crash or hang yields a JSON error (`worker_crashed`, `worker_timeout`) and a new worker starts on the next request.
- New commands: `scatter_objects`, `array_objects`, `diagnose_world`, `repair_world`, `script_instance_to_daedalus`; region targets (`box`, `sphere`) in queries.
- `IBackend` interface and conformance suite for the native backend ([docs/NATIVE_INTEGRATION.en.md](docs/NATIVE_INTEGRATION.en.md)).
- Removed pycache files from the repository, extended `.gitignore`.

### 2026-12-12 — offline backend, stage 8 (stabilisation)
- Fixes from an independent code review: safe `batch` (no dangling session pointer; atomic batches reject non-undoable and cross-session commands), strict isolated open (`verifier_unavailable`, file-change check), mandatory backup before save, LeakSanitizer in CI, memory-limit test that requires an applied limit, acceptance script with response timeout and unique output names.
- World fingerprint covers the full BSP, geometry, features, lightmaps and a hash of each VOb's full ZenKit serialisation (ASan found the archive header date, now excluded).
- New commands: `script_load`, `script_find`, `check_world_scripts`, `script_instance` (Daedalus via ZenKit, VM in a child process).
- More class properties (message filter, code master, mover controller, earthquake, fog colour, NPC).
- Random editing sequence test, AI agent examples (`examples/agent`), portable Windows workflow.

### 2026-12-11 — offline backend, stages 4–6
- 90 commands ([docs/COMMANDS_OFFLINE.md](docs/COMMANDS_OFFLINE.md), Polish): WayNet analysis/merge/rename, VOb relations (reparent, references, safe rename, groups, copy between worlds), atomic `batch` with `dry_run`, journal/replay, paging, protocol versioning, VDF catalog with priorities and safe extraction, polygon/material editing, bbox and mover keyframes, collision queries with a grid index for raycast.
- Save goes through a temporary file with child-process verification and atomic rename; optional source backup with checksum; file-size limit on open.
- Release criterion for 1.0 recorded (functional equivalence with Spacer II) with [docs/SPACER_PARITY_MATRIX.en.md](docs/SPACER_PARITY_MATRIX.en.md).
- Synthetic tests only (62 cases); CI on Linux, ASan/UBSan and Windows/MSVC. Not tested on real worlds; save stays experimental and disabled by default.

### 2026-12-11 — offline backend (src/offline)
- Added [docs/OFFLINE_BACKEND.en.md](docs/OFFLINE_BACKEND.en.md) (summary; the Polish `docs/OFFLINE_BACKEND.md` is authoritative): read-only world sessions, queries, edit sessions with change reports, JSON command interface (24 commands).
- Added [scripts/fetch-zenkit.sh](scripts/fetch-zenkit.sh): repeatable fetch of ZenKit `b2fb9e19`, submodules and `patches/zenkit/`, with a git tree check.
- Experimental save is off by default, writes only to new files and refuses worlds without geometry.
- 12 synthetic tests pass on Linux/GCC 13. Not tested on real worlds or on Windows.

### 2026-12-11 — preparation for cloud work
- Added [docs/CLOUD_HANDOFF.en.md](docs/CLOUD_HANDOFF.en.md) (EN; the Polish `docs/CLOUD_HANDOFF.md` is authoritative): project state, research results, tasks possible without the game, publication rules.
- Added locations and revisions of references and Union API dependencies to [docs/REFERENCE_SOURCES.lock.json](docs/REFERENCE_SOURCES.lock.json) (Gothic API, Union API, Detours, zlib, ogg, vorbis) with licences.
- Third engine test attempt (plugin with a `CGameManager::Run` hook, intro videos disabled in the copy): the plugin loaded, but no game loop was observed; OLDWORLD was neither loaded nor saved. Negative result, cause unknown: [docs/research/2026-12-11-engine-test-attempt.md](docs/research/2026-12-11-engine-test-attempt.md).
- Fixed the ZenKit patch path in this entry and removed a private path from the test prototype.

### 2026-12-11 — ZenKit write fixes, SpacerNET exports and matrix
- Seven ZenKit write defects fixed in a research copy (patch 
research/zenkit-probe/zenkit-write-fixes.patch); round-trip of 6 worlds reads without errors.
- Still open: dataRaw records, camera originalPose, chunks B020 and C000.
- Analysed 180 exports and 104 UI callbacks of SpacerNET_Union, ASCII_PROPS, operation split and the v1 plan (report: docs/research/2026-12-11-zenkit-fixes-and-matrix.en.md).
- The Union runtime is not installed; it needs owner approval for the submodule downloads.

### 2026-12-11 — save differences and native Spacer.NET saving
- Located the causes of all ZenKit 1.3.0 save differences and separated data loss from representation, order and identifier changes.
- Analysed native world loading, property editing (ASCII_PROPS) and saving in SpacerNET_Union; described no-fork adaptation options and a ZenKit + ZenGin hybrid.
- Updated the architecture recommendation: a custom lossless writer is not a foregone conclusion.
- Report: `docs/research/2026-12-11-native-save-spacernet.md`.

### 2026-12-11 — test worlds and ZenKit research
- Extracted Gothic II worlds (NotR and classic) from `Worlds*.vdf` with GothicVDFS 2.6 into `sandbox/worlds/` with SHA-256 and provenance; original archives unchanged.
- Built ZenKit 1.3.0 out of tree and the research prototype `research/zenkit-probe/` (zkprobe, independent bsdump, round-trip script).
- Confirmed error-free reading of 6 full worlds; showed that `World::save()` changes data and is not idempotent; found a save crash on MSVC (research patch).
- Added the research report (`docs/research/`), architecture recommendation (`docs/ARCHITECTURE.md`) and the owner's preference in `docs/DECISIONS.md`.
- Local `main` fast-forwarded to the preparation commit.

### 2026-12-11 — environment preparation completed
- Added direction documents [PROJECT.md](PROJECT.md) / [PROJECT.en.md](PROJECT.en.md) and expanded [AGENTS.md](AGENTS.md) (+ [AGENTS.en.md](AGENTS.en.md)): start/resume procedure, preserving results, open-source research, world safety, hypotheses vs. confirmed results, no publishing without approval.
- Renamed the English README to `README.en.md` (`*.en.md` convention).
- Added dependency and license docs (`docs/DEPENDENCIES*.md`), EN versions of environment, testing, safety and backlog docs; ROADMAP rewritten in Polish.
- Recorded safe world-editing requirements (`docs/SAFETY*.md`) as design requirements.
- Added `scripts/verify-toolchain.ps1` — automatic discovery and check of the shared x86 toolchain. Passed: VS Build Tools 17.14.46, MSVC 14.44.35207, Windows SDK 10.0.22621, CMake 3.31.9, Ninja 1.12.1.
- Documented environment layout, setup, moving and backup (`docs/ENVIRONMENT*.md`).
- Moved local CMake 4.5.1/Ninja 1.13.2 copies, their archives, the bootstrapper and the offline Build Tools layout (1.57 GiB) out of the project into `ZenBridge - DO USUNIĘCIA` with a manifest; system tools replace them.
- Preserved and incorporated earlier uncommitted results (DevBridge toolchain audit, Build Tools and G2MDK install attempts, Gothic/Union API download).

### 2026-12-10 — project preparation
- Polish set as the primary project language.
- Local Gothic copy and reference project checkouts prepared, excluded from Git.
- User and developer requirements separated.
- Public repository published (preparation docs).
- Architecture, build system and license remain open.
