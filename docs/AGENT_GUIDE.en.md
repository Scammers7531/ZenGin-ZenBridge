# Guide for AI agents: building a location with ZenBridge

[Polska wersja](AGENT_GUIDE.md) (authoritative)

ZenBridge replaces Spacer II for an AI agent: editing a Gothic II Night of the Raven world (objects, WayNet, lights, zones, sound, triggers, movers, level geometry with BSP, portal and lighting compilation) through one JSON command interface, with a preview from the original engine. You click nothing: everything is a command. This is the working guide; the full program description is in [APP.en.md](APP.en.md) (Polish: [APP.md](APP.md)), limits in [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) (Polish).

## 1. Start

```powershell
.\zenbridge.cmd stdio
```

It reads one JSON command per line and answers with one line. Request: `{"command": "open_world", "params": {"path": "worlds/NEWWORLD.ZEN"}}`. Response: `{"ok": true, "result": {...}}` or `{"ok": false, "error": {"code": "...", "message": "...", "details": {...}}}`. Alternative: `.\zenbridge.cmd serve` (HTTP on `127.0.0.1`, token on the first line) and the same JSON in `POST /api`. A ready Python client is `examples/agent/zenbridge_app_client.py` (the `ZenBridge` class, `call("command", param=...)`). The other examples in `examples/agent/` talk directly to the offline engine (a different protocol), not to this interface.

Run `Install-ZenBridge.cmd` before first use (see [USER_GUIDE.en.md](USER_GUIDE.en.md)). The original worlds are in `worlds/` (`NEWWORLD.ZEN` is Khorinis from the Night of the Raven add-on).

## 2. Rules you must not break

- You work on a **copy**: `open_world` copies the file into the session, and you store the result with `save_world` (a new file in `work/saves/`, verified by re-reading). You never change the originals in `worlds/` or the game installation.
- Do not start Gothic or editors by hand and do not edit game files outside ZenBridge. `refresh_preview` runs the preview.
- Every change is a revision; `undo`/`redo` reverts it. Saving does not clear the `undo` history, so you can save in stages.
- Do not guess: when a command returns an error, read `message` and `details`; do not repeat it without changing the parameters.

## 3. Discovering commands

`command_count` in `describe` gives the number of commands (258 in this version). `describe` with no parameters returns the groups, `{"group": "perception"}` the commands of a group, `{"command": "evaluate_placement"}` the schema of one command. Start with the groups `perception`, `queries`, `editing`, `geometry`.

## 4. Working loop

1. **Look around**: `open_world`, `refresh_preview` (first preview about 45 s), `observe` (PNG frame + objects in view with identifiers, positions and pixel rectangles), `frame_view` (camera on an object or area), `find_near`, `find_in_box`, `raycast`, `surroundings`.
2. **Plan** from data: `navigation_analysis`, `evaluate_placement`, `placement_check`.
3. **Change**: single commands or compound operations (one revision, one `undo`). Use `dry_run` first where the command has it.
4. **Verify**: `refresh_preview`, `observe`/`screenshot`, `object_visibility` (is the object really visible), `pick` (what is under a pixel), `waypoint_path`, `engine_hero_walk` (can the character walk it), `validate_world`.
5. **Save**: `save_world` with a name. The result contains `verified` and the verification details.

Image and data agree: pixel `(0, 0)` is the top-left corner of the frame; `pick` and `project_points` convert pixels to the world and back; identifiers (`vob:<n>`) are stable within a session and, thanks to the `<world>.zbids.json` table, across saves.

## 5. Recipes

**Objects.** `asset_mount_game` (once per session) and `asset_list` (`contains`, `extension`) show models and textures from the game archives. `preview_model` shows a model without adding it. `evaluate_placement` returns the position once placed on the ground and the problems (slope, floating, collisions, no headroom). Then `add_object` (`type`, `name`, `visual`, `position`, `rotation`), `list_properties`/`set_property` for class fields, `rotate_object`, `move_object`, `reparent_object`. Bulk placement: `scatter_objects`, `array_objects`, `populate_region` (always `dry_run` first). Prefabs: `export_region_prefab`, `import_prefab`.

**WayNet and freepoints.** `add_waypoint`, `connect_waypoints`, `waypoint_path`, `suggest_waypoints` (`apply=true` adds in one step), `navigation_analysis` (coverage, obstacles). The engine corrects a point's height to the ground. Point names must be unique; freepoint names start with `FP_`.

**Lights.** Add a `zCVobLight` (range, colour, `is_static`). Static lights affect lightmaps only after `compile_lighting` (quality `low`, `mid`, `hi`); dynamic ones work at once. `light_preset_create`/`light_preset_apply` carry sets of settings.

**Zones, sound, music.** The classes `zCZone*`/`oCZone*` (fog, music), `zCVobSound`, `zCVobSoundDaytime`; values through `set_property`. Sound state in the game: `engine_sound_state`.

**Triggers, movers, interactive objects.** `zCTrigger`/`zCMover`/`oCMobInter` and derived classes; links through the `target` and `vob_target` fields. `dependency_graph` gives the map of links; behaviour in the game: `engine_trigger_fire`, `engine_mover_state`. After a change, check the chain in the game, not only in the data.

**Level geometry.** The mesh of a compiled world is cut by the BSP, so you edit a **workspace**: `geometry_open` (from the current world or `{"empty": true}`), `geometry_add_box`, `geometry_add_faces`, `geometry_add_portal`, `geometry_set_material`, `geometry_set_uv`, `geometry_transform`, `geometry_move_vertices`, `geometry_import_obj`, `geometry_remove`, `geometry_validate`, then `compile_geometry` (mesh, BSP, portals, sectors and lighting as one revision). A portal is a pair of faces `P:A_B` and `P:B_A` in the opening between sectors (`geometry_add_portal` creates both); the outside is an empty name. Compile times: a house a few seconds, OLDWORLD about 3 minutes, NEWWORLD about an hour (set a suitable `timeout`). Check the result in the game: `refresh_preview`, `raycast`, `engine_hero_walk`.

**Consistency with scripts.** `script_load_dir`, `check_world_scripts`, `check_world_assets` detect references to non-existent instances, models and textures. Run them before saving.

### A new world from a seed: WorldBuilder (1.5, under construction)

A whole island with terrain, a river, a settlement, a port, a forest, furnished houses, a crypt, a cave, a ruin, WayNet and lighting. The order of commands:

1. `new_world {"name": "ISLAND"}`: a plan needs an empty world.
2. `wb_types`: the fields and ranges of a specification. The only type is `island`; `seed` is required, and `radius`, `peak`, `houses` and `features` are optional.
3. `wb_plan {"spec": {"type": "island", "seed": 52}}`: about 2 minutes; progress from a second connection: `operation_progress`. If `problems` is not empty, change the seed or the parameters; `wb_apply` refuses such a plan. Keep `plan` and `goals`.
4. `wb_plan_view {"plan": "..."}`: a PNG map with relief, the river, roads and buildings, up to about 40 s at `size` 1000. Look at it before you build.
5. `wb_apply {"plan": "...", "lighting": "mid"}`: builds in the engine, about a minute. One `undo` removes all of it.
6. `wb_check`: `ok` must be `true`. Run it **before** your own changes, because it compares the number of objects with the plan. `diagnose_findings` above zero with `ok: true` means warnings: their kinds are in `diagnose_codes`, and `diagnose_world` returns the text. **Run `save_world` right after it**: until then the world exists only in the session. If the program is interrupted, call `recover_session` before you open or create another world. Plans do not survive closing the program: after `open_world`, repeat `wb_plan` with the specification from the field `worldbuilder.spec` and you get the same `plan` for `wb_check` and `wb_playtest`.
7. `refresh_preview`, then `wb_playtest`: the character walks to every goal, about 8–10 minutes. A failed route names the waypoint and the place where the character stopped; `goals` repeats only chosen routes.
8. `engine_set_time {"hour": 12, "minute": 0}`, `set_camera`, `screenshot`: look at the settlement, the shore and the interiors. Passing checks does not mean that the world looks good.
9. Your own changes with the ordinary commands (objects, NPCs, geometry), then `save_world` and `mod_build`.

A building from another world: `wb_fragment`, then `wb_transplant`. A window or door in an existing wall: `geometry_open`, `wb_openings`, `wb_cut_opening`, `compile_geometry`. What WorldBuilder cannot do yet: [roadmap](worldbuilder/ROADMAP.en.md).

### Map: task → command

| Task | Commands |
|---|---|
| New, empty world | `new_world`, then `geometry_open {"empty": true}`, `geometry_add_box`, `compile_geometry` |
| Which classes can I create and what fields they have | `list_classes` (no parameters: the list; `{"name": "zCMover"}`: fields and initial values), `list_properties` for an existing object |
| Find objects | `find_objects` (`category`: lights, sounds, mobs, triggers, movers, zones, particles, items, markers, cameras; `types`; `where` on fields), `find_near`, `find_in_box`, `get_hierarchy` |
| Add and set an object | `add_object` (new objects get engine default values; `defaults=false` turns that off), `set_property`, `move_object`, `rotate_object`, `place_on_ground` |
| Many objects at once | `bulk_set_property`, `bulk_move`, `array_objects`, `scatter_objects`, `populate_region`, `group_objects`, `reparent_object`, `rename_object` |
| Zone, music, sound, fog | `add_object` with class `oCZoneMusic`, `zCZoneZFog`, `zCZoneVobFarPlane`, `zCVobSound`; in-game state: `engine_sound_state` |
| Door, chest, bed, fire | `add_object` with class `oCMobDoor`, `oCMobContainer`, `oCMobBed`, `oCMobFire`, `oCMobInter`; `dependency_graph`, `engine_mob_state` |
| Secret passage | `zCTrigger` + `zCMover` (fields `target`, `vob_target`, `keyframes`), test: `engine_trigger_fire`, `engine_mover_state` |
| WayNet and freepoints | `add_waypoint`, `connect_waypoints`, `suggest_waypoints`, `waynet_analysis`, `waypoint_path`, `freepoint_report` |
| Lighting | `add_object` with `zCVobLight`, `light_preset_apply`, `compile_lighting` |
| Geometry | `geometry_*`, `compile_geometry`; materials: `set_material`, `set_polygon_material`, `set_polygon_uv` |
| Game assets | `asset_mount_game`, `asset_list`, `asset_info`, `preview_model`, `asset_thumbnail`, `asset_extract` |
| See the world | `refresh_preview`, `set_camera`, `frame_view`, `observe`, `screenshot`, `pick`, `object_visibility` |
| Check it will work | `validate_world`, `diagnose_world`, `check_world_assets`, `check_world_scripts`, `placement_check`, `raycast`, `engine_hero_walk` |
| Follow or cancel a long compile | from a second HTTP connection: `compile_progress`, `compile_cancel` (not possible over stdio during the compile) |
| Check that the world's material textures exist | `asset_mount_game`, then `check_world_textures` |
| Check the world like the Spacer error report | `script_load_dir`, then `check_spacer_rules` (`severity`, `rules`); `container_set_items`, `mover_key` for fixes |
| Search like the Spacer filters | `find_objects` (`filter`, `name_regex`, `types` with derived classes, `where`), `pick` with `filter` also for invisible objects |
| Merge worlds | `merge_world` (`dry_run` first; `prefix` on a name conflict), `geometry_import_world` for the mesh |
| Mover step by step | `mover_edit_key`, `move_object` with `keep_keyframes=true`, in the game `engine_mover_goto` |
| Touch trigger | `trigger_volume`, `trigger_test` (why it will not fire), `trigger_chain` (order of events) |
| Cutscene camera | `camera_frame_from_view`, `camera_set_frame`, `camera_retime`, `camera_path` (path and collisions) |
| Texture faces | `geometry_map_uv` |
| See data on a screenshot | `annotate_view`; `engine_fog` and `engine_vegetation` uncover the terrain |
| Build a mod | `compile_lighting` of the whole world, `save_world final=true`, `mod_build` |
| Undo, compare, save | `undo`, `redo`, `history_log`, `compare_with`, `save_world` (`format`: binsafe, binary, ascii; `allow_class_loss`) |

## 6. Time and resources

First preview about 45 s, full reload about 22 s (`sync.mode: full`), live change 0.1–0.4 s (`sync.mode: live`). After a WayNet change, a property change or a compound operation the preview reloads in full. One world at a time. A session holds about 200–350 MB; save and close (`shutdown`) after the work.

Notes from testing:
- Old objects inside new geometry: neither `compile_geometry` nor `geometry_validate` warns that objects of the original world stand inside a new building (for example a tree growing through the floor). After compiling, run `find_in_box` over the building's box and remove or move whatever stands there; `find_overlaps` compares only pairs of objects, not an object against geometry.
- Lighting: verify with images (`observe` before and after), not with the `lightmaps` count alone, which can differ between runs. A room without portals (`outdoor` mode) is a poor place for such a measurement; rooms with portals and lights at default values do light up (scenario `scenario_geometry --only house`).
- `asset_mount_game` (needs an open world; a relative path counts from the program folder, and `status.game_dir` gives the game copy) does not mount `_work/Data/Worlds` or `Meshes`: they are working folders ZenBridge overwrites on preview and compile. A mounted file would be locked and `refresh_preview` would fail with `engine_file_busy`.
- The default time limit of `compile_geometry` and `compile_lighting` grows with the size of the world, so it usually need not be given. Your own `timeout` is in seconds; exceeding it gives `compile_timeout` and leaves the world unchanged.
- After each compile an intermediate `geometry-*.ZEN` file stays in `work/session` (up to about 75 MB for NEWWORLD); it goes away when the world is closed or another one is opened.
- Beds in the original worlds have class `oCMobDoor` or `oCMobInter` with a `BEDHIGH_*` visual; the class `oCMobBed` exists but the originals do not use it there. When making beds, check how the original does a similar one.
- `raycast` returns `normal` facing the ray (terrain from above: up); the raw polygon normal is in `polygon_normal`.
- Right after the program restarts, the verifier process sometimes failed to start for a few seconds (`verifier_unavailable`); `open_world` therefore retries once after 3 s, and if the error comes back, retry after 5 s.

## 7. Errors and recovery

`status` reports the preview state (`current`, `stale`, `failed`, `engine_down`). `backend_recovered` means the backend crashed and the session was rebuilt: changes made before the crash are kept, but the command that triggered it must be repeated deliberately. `compile_failed` leaves the world unchanged. `unsaved_changes` on `open_world`: save or use `discard=true`. `engine_down`: `refresh_preview` starts the game again.

- `format_limit`: the world has too many objects for BIN_SAFE (above about 65 thousand). Save it with `format: "ascii"`.
- `fields_would_be_lost`, `reader_errors_unresolved` on saving, previewing or compiling: the file has data the program cannot keep. `source_integrity` lists it. Repair the file or knowingly accept these losses with `accept_source_losses`; `allow_class_loss` does not bypass this.
- `light_not_final`: the world has lighting recomputed only in a region. Run `compile_lighting` without `region`.
- `status.recoverable` after the program starts: the previous session was interrupted with unsaved changes. `recover_session` restores it together with the `undo` history. Do this before `open_world`.

## 8. What ZenBridge does not do

See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) and [SPACER_PARITY_MATRIX.en.md](SPACER_PARITY_MATRIX.en.md): among others, a level material's colour cannot be set (the engine computes it from the texture), lighting after recompilation does not reproduce the original lightmaps pixel for pixel, and objects of classes unknown to ZenKit are kept only in the `binsafe` format; `set_unknown_field` changes their fields. Classes the engine knows but `add_object` does not (for example the teleport `zCTriggerTeleport`) are created by `add_engine_object`. When a task needs a function outside the list, say so in the report instead of working around the limit.

## 9. Final report

After the work give: what changed (`compare_with` against the original), which checks you ran in the engine and with what result, what you could not verify, and the path of the saved world.
