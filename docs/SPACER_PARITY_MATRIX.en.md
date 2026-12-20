# Spacer II functional parity matrix

[Polish version (authoritative)](SPACER_PARITY_MATRIX.md)

As of 2026-12-19, working branch after the geometry, compilation, rain and transactional save stages. Audit 2026-12-19: every path cited by the matrix exists in the repository; PL and EN statuses match row by row. Release criterion for 1.0: functional equivalence with Spacer II for Gothic II Night of the Raven, available programmatically to AI agents. The classic GUI is not being recreated.

The list of areas is derived from the `Extern_*` exports of the SpacerNET_Union plugin (`5b83682d`). **Hypothesis:** Spacer.NET covers the functions of Spacer II; the list has not been compared with the original Spacer documentation yet.

## Statuses

- ✅ available in the API, the main workflow confirmed in the original Gothic II
- 🟢 available in the API, tested automatically or on copies of real worlds; no systematic in-game test of the area
- 🟡 partially available
- ⬜ not available in this beta

A status describes the whole area compared with Spacer. ✅ does not mean that every object class or every world has been checked.

| # | Area | Status | State |
|---|---|---|---|
| 1 | Open, save, merge worlds | 🟡 | `open_world`, verified `save_world`; edit–save–reopen in the game on three worlds. Copying objects from another world: `copy_from_world`. No level-mesh merging |
| 2 | World (BSP, portals) and light compilation | ✅ | `compile_geometry` and `compile_lighting` on the original engine. In the game: modifying OLDWORLD (38/38 sectors), NEWWORLD (154/154) and ADDONWORLD (74/74), a house with portals from scratch, an uncompiled world (`scripts/app/scenario_geometry.py`) |
| 3 | Create and remove VObs, classes | 🟡 | Adding and removing many classes offline. No mod classes unknown to ZenKit; `oCNpc` only in minimal form |
| 4 | Property editing | 🟡 | `list_properties`, `set_property` for supported classes. Not every field of every class; not every one checked in the game |
| 5 | Selection | 🟡 | Selection sets (`select`) and picking an object from the image (`pick`, `observe`). Fewer filters than in Spacer |
| 6 | Move, rotate, undo/redo | ✅ | In the game: move and rotate with live sync, undo/redo, save and reopen |
| 7 | Hierarchy | 🟢 | `reparent_object` and subtree operations. A single reparent was checked in the game; no systematic test of deep subtrees |
| 8 | VOb search and names | 🟢 | Search by name, type, model, radius and box; references, renaming. No game needed |
| 9 | Bounding box | 🟢 | Read and edit through properties, `measure_object` |
| 10 | WayNet and freepoints | ✅ | Points, connections, analysis, paths; saved and read back in the game. The engine corrects a point's height to the ground |
| 11 | Materials and polygon selection | 🟡 | Reading and editing materials, finding polygons, the material under a pixel via `pick`. Changing the materials of level faces through `geometry_set_material` and compilation; `P:`, `PN:`, `PI:`, `GHOSTOCCLUDER` are preserved. No editor for every level-material property Material groups (G-15) confirmed in the game: save and reload (2026-12-19). |
| 12 | Visuals check, VDF | 🟢 | `check_world_assets`, `asset_mount_game`, `asset_list`, `asset_info` |
| 13 | Lights and light presets | 🟡 | Light properties, ZenBridge's own presets. Spacer preset files are not supported; no static-light recomputation |
| 14 | Particle effects | 🟡 | VObs with effects, reading definitions from DAT, emission state in the game. No PFX definition editor GUI: the “Efekty” tab (preview, state, emitter fields, stop) checked in the browser (2026-12-19); particle counts in the GUI not confirmed visually. |
| 15 | Movers | 🟡 | Keyframes, keyframes following transformations, state and motion in the game. Not every key-editor operation |
| 16 | Cameras and camera paths | 🟡 | Full control of the preview camera; `zCCSCamera` data and starting a cutscene. No full spline editor |
| 17 | 3D view, render modes, screenshots | 🟡 | Preview in the original engine, screenshots, perception, model preview. Spacer's render modes (wireframe etc.) are not exposed |
| 18 | Triggers | 🟡 | References, firing in the game (`engine_trigger_fire`). No full trigger-collision tooling |
| 19 | Spawn and NPCs | 🟡 | Spawning an NPC in the running game (`engine_npc_spawn`), read access to Daedalus scripts. No Spacer spawn lists |
| 20 | UV and mesh polygons | 🟡 | `geometry_set_uv`, `geometry_move_vertices` and compilation; offline UV analysis. No Spacer-level UV fitting tools |
| 21 | Sound, music, time, rain, grass | 🟡 | Sound zones and sources in the data, sound state in the game. No rain or grass controls Intermediate rain does not hold: a written weight returns to 0 in the next frame (2026-12-19); a hook on the sky update is needed. |
| 22 | Settings and macros | 🟡 | An agent's own script and compound single-revision operations take the place of macros. No equivalent of every Spacer option |
| 23 | World comparison, reports | 🟢 | `compare_with`, change sets, validation. No game needed |
| 24 | Prefabs | ✅ | Subtree export and import; an imported light prefab is confirmed in the game after save and reopen |
| 25 | Mods and resources | 🟡 | Reading VDF/MOD archives. No mod management and no saving of worlds with mod classes |

## Summary

| Status | Number of areas | Areas |
|---|---|---|
| ✅ | 4 | 2, 6, 10, 24 |
| 🟢 | 5 | 7, 8, 9, 12, 23 |
| 🟡 | 16 | 1, 3, 4, 5, 11, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 25 |
| ⬜ | 0 | — |

What separates this from 1.0 is mainly preserving unknown classes and fields (3, 25) and finishing the partial areas.

## Correction and state after the function audit (2026-12-17)

**Correction.** The "⬜ 0" row above is about the 25 broad areas, not functions. At the level of single Spacer functions there is a gap: the [audit](SPACER_PARITY_AUDIT.md) (143 items, Polish only) found ✅ 43, 🟢 41, 🟡 29, ⬜ 18, ➖ 12 (not relevant to an agent). The matrix also did not say that a world with a class unknown to ZenKit loses its objects, with their subtree, on save.

**Closed after the audit** ([test] = automated test, [game] = in Gothic II):

| Gap | State |
|---|---|
| G-01 default values of new objects | [test] and [game]: lights with default values only light rooms (the "house" scenario, 32/32); a new trigger and mover survive a save and the mover moves when fired (`scenario_modder`) |
| G-02 loading classes in the engine | [game]: the engine loads 43 of the 44 classes created by `add_object` and finds them by name (`scenario_modder --only classes`); `oCNpc` is out of scope (a minimal NPC in ZEN makes the engine exit, ROADMAP B6) |
| G-04 Spacer error report rules | `check_spacer_rules`, about 40 rules [test]; no material or sector rules |
| G-05 new world from scratch | `new_world` [test] |
| G-06 saving with unknown classes | BIN_SAFE: objects of unknown classes kept byte for byte (see G-07) [test]; `allow_class_loss` needed only for a structural change, for ASCII/BINARY and without a source file [test] |
| G-07 unknown-class objects (save) | `preserve_unknown_objects` (BIN_SAFE): objects of unknown classes with their children, references and `childsN` counters [test]; with known objects added and removed the units stay in place (matched by session id, `spliced`) [test]: 3 `G-07*` cases, a real NEWWORLD copy with a known object added and a leaf removed (0 differences). Removing a unit's parent is refused without class-loss consent. In the game: named objects and a structural change (a known object added and removed) checked in the engine: `scenario_g07_engine.py --structure` 17/17 (after the counter fix, see CHANGELOG). Object count reconciliation for NEWWORLD: backend 23,288, engine 23,415, difference 127 fully explained (`scripts/app/reconcile_counts.py`: +136 `oCVisualFX` effects created by the engine, −16 `zCVobLevelCompo` outside the vob tree, net 0 for PFX through a different spelling `zCPFXControler`, +3 lights, +3 vobs, +1 NPC added on load). Two loads of the same source give the same total; only the positions of animated objects differ. The earlier spread of 15,889–15,892 was not reproduced. |
| G-08 search by field | `find_objects(category, types, where)` [test] |
| G-12 mover keyframes | `mover_key` [test]; the tester confirmed in game a mover copied from an original [game] |
| G-13 save formats | `save_world(format)`; no save without mesh |
| G-09 asset checks (part) | `check_world_textures` (material textures) [test] and sounds/items in `check_spacer_rules` after `script_load_dir` [test]; no `world_asset_manifest` |
| G-16 engine light presets | `light_presets_import_engine`/`light_presets_export_engine` [test]; the original file (11 presets) is read |
| G-17 convenience | `add_object(at)`, automatic waypoint names and connecting [test]; `bulk_reparent`, `bulk_rename` (pattern `{n:0W}`, atomic) [test]; class conversion (`convert_object`) [test + engine]: id, position and children stay, fields the new class lacks need consent (`conversion_would_lose_fields`), undo within an edit session; exposed in the app API; in the engine `scripts/app/scenario_convert_object.py` 15/15 |
| G-19 container contents | `container_set_items` [test] |
| G-03 class fields (part) | `behavior`, `mode`, `volume_type`, `targets` [test] |
| G-03 base VOb properties | `far_clip_scale`, `bias`, `ambient`, `anim_strength`, `sprite_camera_facing_mode`, `anim_mode`, `dynamic_shadows`: stored, range-validated and saved with verification [test]; `sound_material` does not exist in ZenKit; decal fields (`visual_decal`) still open |
| G-03 decal fields | `decal_dimension`, `decal_offset`, `decal_two_sided`, `decal_ignore_daylight`, `decal_alpha_weight`, `decal_alpha_func`, `decal_tex_ani_fps` (zCDecal only) [test: verified save round trip] |
| G-18 PFX preview (part) | `engine_pfx_preview`, `engine_pfx_preview_stop`, `engine_pfx_preview_state`, `engine_pfx_emitter`: a preset effect from PARTICLEFX.DAT in the world; 23 emitter fields overridden only in the preview and restored on stop [game: `scripts/app/scenario_pfx_preview.py`, 21/21]; zero particles at ppsValue 0, sweep 40 → 0 and 500 → 9 after 12 s [game]; visual confirmation in a screenshot done (2583 red pixels with the effect, 0 without; 22/22, `build/app-pfx-preview-scenario/20261219-061521`; the frame is visible in the game); re-confirmed 2026-12-20 (`build/app-pfx-preview-scenario/20261220-010535`, 22/22): 6312 pixels changed against the baseline frame, and the screenshot was viewed: glowing particles in the test override colour (`visTexColorRGBAStart` red), the baseline frame without them. The red-pixel meter was replaced by a changed-pixel count because SNOW is not red (run 20261220-122510 failed on the meter, not on the effect). The darkness does not depend on the time of day (diagnostic `scripts/app/diag_sky_refresh.py`, 2026-12-20, outdoors at the scenario site: 12:00 → 3.73/5.12/9.84, midnight → 3.76/5.15/9.91; `sky_refresh` changes nothing). Interiors lit by torches do not depend on the clock either. The NEWWORLD copy in the test folder has baked lightmaps on 10,034 of 461,283 polygons and stored vertex features (711,615) (`geometry_summary`, no engine). The hypothesis that outdoor lighting is stored in the file and does not change with the clock fits the measurement but is not confirmed in the engine code (open, separate from the effect). GUI: the “Efekty” tab (preview, state, emitter fields with overrides, stop with preset restore) checked in the browser on OLDWORLD (SNOW, ppsValue 40 applied); particle counts in the GUI not confirmed visually; writing PARTICLEFX.DAT out of scope (Daedalus compiler) |
| G-08 spatial search (extension) | `find_in_box(intersect)` and `find_overlaps(area_min/area_max)` [test]: match by bbox and area filter |
| G-03 class fields (oCItem) | `amount` and `flags` accept only 0, because ZEN does not store them; before, saving the world was refused [test] |
| Queries after edits (no G number) | `raycast` and `evaluate_placement` after a mesh swap and after object edits [test] (N13, N16) |
| G-15 material group | `geometry_set_material` with `properties.group` (a name or 0..6) → engine compile (`mesh_compile`, `zCMaterial::matGroup`) → save → reload: WOOD group = 3, unchanged material = 0 [game: `scripts/app/scenario_material_group.py`, 6/6] |
| G-14 time of day | `engine_set_time(hour, minute)`: the hour is set and read back in the engine [game] (7:30 and 23:05; `scripts/app/scenario_time_rain.py`) |
| G-14 rain (part) | `engine_set_rain(weight, smooth_seconds)`: switch on and smooth fade-out [game] (fade-out after switching on confirmed; `smooth_seconds` is in real seconds, see below). Intermediate intensity: `engine_rain_hold(weight)` / `engine_rain_hold_off` (the plugin holds the effect weight at every RenderBlit) [game: `scripts/app/scenario_rain_hold.py`, 14/14, 2026-12-19]: values 0, 0.3, 0.7 and 1 read back in every frame; the sky greys monotonically (blue minus red in the sky band 27.3 → 19.7 → 8.7 → −2.0). Rain particle emission is non-linear (at 0.3 almost no drops). An immediate switch-off (`engine_set_rain` with weight 0 and 0 s) closed on 2026-12-19: the plugin moves the fade window into the past and clears the weight and `raining` (`scripts/app/scenario_time_rain.py`, 14/14, reading 0 and `raining` 0). The unit of `smooth_seconds` closed on 2026-12-20: the engine takes the time as a fraction of a game day (larger values are clamped to 1), so the plugin converts real seconds through a game day of about 6000 s. Measured (`scripts/app/scenario_rain_units.py`): the masterTime rate is 1/6000 per second; fades of 5 s and 20 s lasted 5.09 s and 20.08 s; `scripts/app/scenario_time_rain.py`, 15/15. The fade shape is not linear: the engine holds weight 1 up to about 70 % of the window, then drops to 0 (measured, not assumed). Writing the `outdoorRainFXWeight` field directly (`scripts/app/scenario_rain_direct.py`) does not hold: the engine overwrites it, so a hook was needed |
| G-14 render mode and class visibility | `engine_render_mode(mode)` (`SetPolyDrawMode`) and `engine_class_visibility(classes, visible)` (`showVisual` of VOBs of a class) [game: `scripts/app/scenario_render_view.py`, 13/13]; wire mode changes 1.44 M pixels, hiding zCVob 152 k; restoration within the scene's noise |
| G-14 view range | zone `zCZoneVobFarPlaneDefault` / region: field `vob_far_plane_z` (set by `set_property`, saved and read back after reload) [game: `scripts/app/scenario_view_range.py`, 8/8, 2026-12-19]: a VOB 1700 cm from the camera disappears at a 1200 cm range (frame change 0.044 → within noise), the near VOB stays. The range does not change BSP geometry (tested on a box and a region: change 0.0000) |
| G-20 read 3DS | `geometry_import_3ds`: write→read keeps positions, area and materials [test]. A file from Blender 2.79 (built-in Autodesk 3DS exporter, `scripts/external/blender/`): bounds, area, materials, UV and face orientation match the model [test]; in the game the character stands on the import as on a native box, textures show via UV; compile and save verified by the engine (`scripts/app/scenario_g20_external_3ds.py`, 17/17, 2026-12-19). Limitation: Blender 2.79 writes object vertices already in world space and also writes the object matrix; the reader applies the matrix as the specification says, so objects with translation/rotation must have transforms applied before export (Apply transforms) [documented] |

**G-11 NPC spawn — closed in the game:** `engine_npc_spawn` adds the NPC to the world NPC list (1 → 2), an unknown waypoint creates no NPC, and `engine_live_find` finds the spawned NPC by name [game] (11/11 checks, `scripts/app/scenario_npc.py`). `engine_find` reads the snapshot from `refresh_preview` and does not see NPCs spawned after it. A full preview load (`refresh_preview full=true`) re-inserts the recorded spawns into the new game process: 1 of 1 inserted, and the NPC is found after the refresh [game] (13/13 checks, `scripts/app/scenario_npc.py`, 2026-12-18). The spawn list is cleared when the world changes.

**G-10 lighting of a region (2026-12-18 to 2026-12-19, [game] `scripts/app/scenario_region_light.py`):** the plugin bug is fixed (the region command was handled as a whole-world compile, because the `compile_light` prefix also matched `compile_light_region`). Mechanism established from the engine code and a measurement: `zCWorld::GenerateLightmaps` (Addon, 0x0062F3A0) releases the lightmap of every polygon and zeroes the pointer. After a region compile all 17 original lightmaps outside the box lost their reference, and the pointers changed in 43 cases. The plugin restores the original `zCLightMap` pointers with corrected reference counts (AddRef on the original, the new map is released). Result in the game (2026-12-19, 9/10, `build/app-region-light-scenario/20261219-172251`): vertices, maps and map data outside the box are preserved (5/5 checks). **Open, inside the box:** after the region compile 11 of 15 polygons inside the box have no lightmap (the engine did not rebuild them in the regional pass; 4 got a new map), so the difference from a full compile is 12.07 against a threshold of 4.0 (18.1 before the region). **Open, leak:** new maps that no polygon uses are not released, because the engine reference counts are sometimes too low (6 of 26 maps have a count below the number of polygons). **State 2026-12-20 (run `20261220-003539`, 4.53 against a threshold of 4.0; [game]):** a control without a region compile (`scripts/app/diag_region_control.py`, `20261220-083051-control`): the colour change alone does not change the picture (0.0). The interior difference is concentrated in the upper right corner of room 1 (13–18 brightness units) at the boundary x=1014 and in the view through the door (terrain outside the box, as required). The boundary x=1014.5 gives interior 4.52 and room 2 0.5; the boundary x=1015 gives interior 3.7 (passes) but room 2 changes by 5.72 (fails; the change covers the floor and walls of room 2); enlarging the light box by 1500 units gives 4.53 (light reach is not the cause). Conclusion: polygons crossing the boundary are classified as inside as a whole (classification by bounding box), so their part outside the box is recomputed; and the region result for polygons visible from room 2 differs from the full compile. This needs diagnostics at polygon level. **Open.** Remaining: G-11 a full preview refresh does not keep NPCs spawned in the game, G-14 view range and rain intensity, G-15 confirmation of the material group in the game, G-18 GUI of the PFX preview.
