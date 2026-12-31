# The ZenBridge program

[Wersja polska](APP.md) — the Polish version is authoritative.

One program for editing Gothic II Night of the Raven worlds, **made first of all for AI agents**. Every function is available through a single command interface; an agent never clicks, recognises GUI elements or simulates a mouse or keyboard. The GUI is for viewing the world, watching the agent work (it refreshes by itself) and manual debugging. The world is edited in the offline backend (`zenbridge-offline`) and the preview is rendered by the original engine with the `ZenBridgeNative.dll` plugin. Neither the user nor the agent starts these components or needs to know their protocols.

## Requirements

- Windows 10/11, Python 3.10+ (no extra packages; the program uses `build/tools/python` if present).
- A built `zenbridge-offline` ([OFFLINE_BACKEND.en.md](OFFLINE_BACKEND.en.md)).
- For the 3D preview: a **test copy** of Gothic II NotR with Union (default `sandbox/native-regression/game`, see `scripts/native/New-NativeTestGame.ps1`) and the built x86 plugin. The program refuses to start the engine from the original installation in `game/`.

Editing, the WayNet and saving also work without the game.

Other paths can be given with `ZENBRIDGE_OFFLINE_EXE`, `ZENBRIDGE_GAME_DIR`, `ZENBRIDGE_PLUGIN_DLL`, `ZENBRIDGE_WORK_DIR`, or in `config/local.zenbridge.json` (keys: `offline_exe`, `game_dir`, `plugin_dll`, `work_dir`). Only one program at a time can use a `work_dir`; a second one exits with code 2 and an error about the directory in use.

## Running it

```powershell
.\zenbridge.cmd
```

Opens the GUI in the browser (the server listens on `127.0.0.1` only and requires the token from the address). Modes for agents:

```powershell
.\zenbridge.cmd serve
```

```powershell
.\zenbridge.cmd stdio
```

`serve` prints `{"url": "...", "token": "..."}` on its first line. `stdio` reads one JSON command per line and answers one per line.

## Agent interface

Request:

```json
{"command": "move_object", "params": {"id": "vob:12", "position": [0, 100, 0], "relative": true}}
```

Response: `{"ok": true, "result": {...}}` or `{"ok": false, "error": {"code": "...", "message": "...", "details": {...}}}`. Error messages and descriptions are in Polish; `code` values and parameter names are stable.

Over HTTP: `POST <url>api` with the `X-ZenBridge-Token` header.

### Discovering commands

There are more than 250 commands (`command_count` gives the exact number), so `describe` works at three levels: without parameters it returns the groups with one-sentence descriptions, `{"group": "perception"}` returns the commands of a group with their parameters, and `{"command": "evaluate_placement"}` the schema of one command.

| Group | Contents | Examples |
|---|---|---|
| `session` | world, saving, history | `open_world`, `save_world`, `undo`, `redo`, `compare_with` |
| `objects` | basic editing | `add_object`, `move_object`, `rotate_object`, `delete_object`, `copy_from_world` |
| `waynet_basic` | WayNet points | `add_waypoint`, `connect_waypoints`, `get_waypoint` |
| `preview` | engine and camera | `refresh_preview`, `engine_load_check`, `set_camera`, `move_camera`, `screenshot`, `set_resolution` |
| `perception` | image and space | `observe`, `pick`, `project_points`, `object_visibility`, `frame_view`, `preview_model`, `evaluate_placement` |
| `geometry` | level geometry and compilation | `geometry_open`, `geometry_add_box`, `geometry_add_portal`, `compile_geometry`, `compile_lighting` |
| `queries` | queries | `find_near`, `find_in_box`, `raycast`, `surroundings`, `placement_check`, `waypoint_path`, `navigation_analysis` |
| `editing` | compound operations | `bulk_move`, `reparent_object`, `import_prefab`, `scatter_objects`, `light_preset_apply`, `set_material` |
| `exports` | auxiliary files | `export_prefab`, `export_mesh_obj`, `asset_thumbnail` (paths are relative to `sandbox/zenbridge/exports/`) |
| `assets` | game assets | `asset_mount_game`, `asset_list`, `asset_info`, `check_world_assets` |
| `scripts` | Daedalus | `script_load`, `script_find`, `script_instance`, `check_world_scripts` |
| `helpers` | session state | `select`, `list_selections`, `light_preset_create` |
| `simulation` | behaviour in the game | `engine_trigger_fire`, `engine_mover_state`, `engine_sound_state`, `engine_cutscene_trigger`, `engine_npc_spawn` |
| `engine_state` | data versus engine | `engine_object`, `engine_find`, `engine_waypoint` |

Every `zenbridge-offline` command and every plugin command is either exposed or excluded with a stated reason in `src/app/zenbridge/catalog.py`. A CI test rejects a new backend command without such a decision. Excluded is, among others, saving the world through the engine (it bypasses verification). Compilation is exposed as `compile_geometry` and `compile_lighting`, not as raw plugin commands.

## A typical session

1. `open_world` with a `.ZEN` file. The program works on a copy; the source file is not modified.
2. `refresh_preview`. The program starts the engine and loads the current revision into it.
3. Look at the place: `frame_view`, `observe`, `find_near`, `raycast`.
4. Choose a model: `asset_mount_game` + `asset_list`, then `preview_model`.
5. Check the place: `evaluate_placement`. It returns the position on the ground and a list of problems.
6. `add_object` with that position, `refresh_preview`, check with `object_visibility` or `observe`.
7. `save_world` with a name: a new file in `saves/` of the data directory (`work/` in the portable version, `sandbox/zenbridge/` in the repository), verified by reading it back.
8. `shutdown`.

## Perception

- **`observe`** returns a PNG frame, camera parameters (position, axes, field of view), resolution, world revision and the objects hit by a grid of rays: identifier, share of the frame, pixel rectangle, distance.
- **`pick`** tells what is under a pixel: an object with its identifier, or world geometry with point, normal and material. **`project_points`** is the inverse. Pixel `(0, 0)` is the top-left corner.
- **`object_visibility`** answers whether an object is actually visible (`visible`, `occluded`, `out_of_view`). The answer comes from pixels: the program compares a frame with the object and one without it.
- **`frame_view`** points the camera at objects or an area, choosing the direction from which the target is least obstructed.
- **`preview_model`** renders a model in the engine without adding it to the world and reports its size.
- **`evaluate_placement`** checks a model at a given place and rotation: ground height and slope, support under the corners, overlaps with objects, distance to walls, headroom.

None of these commands changes world data or the revision.

## Level geometry and compilation

The mesh of a compiled world is cut up by the BSP, so geometry is edited in a **workspace**: a list of flat, convex faces with a material and UVs. The original engine compiles it again, the way Spacer compiles a 3DS file.

1. `geometry_open` opens the workspace from the mesh of the current world, or an empty one with `{"empty": true}`.
2. Changes: `geometry_add_box`, `geometry_add_faces`, `geometry_add_portal`, `geometry_remove`, `geometry_set_material`, `geometry_set_uv`, `geometry_transform`, `geometry_move_vertices`, `geometry_import_obj`. `geometry_undo` reverts a change in the workspace, `geometry_export_obj` writes it to OBJ. The world in the session does not change yet.
3. `geometry_validate` points out what would break the compile (a portal without its pair, a bad portal name, an `S:` prefix in the source).
4. `compile_geometry` compiles the mesh, BSP, portals and sectors, computes lighting from the world's lights (`lighting`: `none`, `vertex`, `low`, `mid`, `hi`) and replaces only the MeshAndBsp section in the session. VObs and the WayNet do not change. The whole thing is one revision: `undo` brings the previous geometry back.
5. `refresh_preview`, `screenshot`, `raycast`, `engine_hero_walk` to check the result, then `save_world`.

After changing only lights, `compile_lighting` is enough. With `region` it relights only the given area with a transition band `feather`; the result is provisional (`lighting.final=false`), and `save_world final=true` and `mod_build` then require a full relight.

Rules the engine's compiler requires:

- `facing` is the side from which a face is visible.
- A portal is a pair of faces in an opening: `P:A_B` visible from sector A and `P:B_A` from sector B; outdoors is the empty name (`P:ROOM1_`, `P:_ROOM1`). `geometry_add_portal` creates both.
- The compiler adds the `S:<SECTOR>_` prefix to interior materials. The source uses names without it.
- A sector floods from its portal across shared face edges, so the faces of a room have to meet. The program closes T-junctions itself.
- A material name means the texture `<NAME>.TGA` by default; another one is given in `geometry_set_material` (`texture`). Properties of materials that exist in the world are carried over by name.

If the game crashes during compilation the result is `compile_failed` with the end of the engine log. The world, the revision and the workspace stay unchanged, and the compile can be repeated in the same session. Compiling OLDWORLD (87k faces, `low` lighting) takes about 3 minutes, a small house a few seconds.

## Revisions and whether the preview is current

Every data change creates a new revision. `undo` returns to the revision before the change. Compound operations (`bulk_move`, `array_objects`, `import_prefab`, …) are one revision and one `undo` step; a call that changed nothing or had `dry_run` creates none. `status` reports `preview.state`:

| State | Meaning |
|---|---|
| `none` | no preview has been loaded yet |
| `current` | the engine shows the current revision |
| `stale` | the world has changed since the last `refresh_preview` |
| `failed` | the engine did not load the preview; the reason is in `preview.error` |
| `engine_down` | the game process is not running; `refresh_preview` starts it again |

`screenshot` and `observe` also return `world_revision`, `preview_revision` and `current`.

## How the preview refreshes

`refresh_preview` has two paths and says in `sync` which one it used:

- **live** (`"mode": "live"`, usually 0.1–0.4 s): when since the last preview objects were only moved, rotated, deleted, or plain `zCVob`s were added. The changes go into the running world and the program checks by reading back from the engine that the state matches the data.
- **full reload** (`"mode": "full"`, about 22 s on Khorinis, with a `reason`): in every other case, e.g. after a WayNet or property change, compound operations, simulation commands, or when an object cannot be addressed unambiguously in the engine. `{"full": true}` forces this path.

## Identifiers and objects in the engine

The engine does not know ZenBridge identifiers. After a full reload the program reads the list of VOBs from the engine and matches them by class, name and position, and it updates the binding on live changes. On the original Khorinis 99.7% of objects match unambiguously. For the rest `pick` and `observe` return `id: null`, and commands that need to address the object fail with `not_addressable`.

## Failures

- **Offline backend:** the session is rebuilt from the working copy and the command log, including unsaved changes. Queries are retried automatically. A change that was in flight during the crash is **not** retried: the agent gets `backend_recovered` and decides.
- **Engine:** `status` reports `engine_down`, preview commands return the same code, and `refresh_preview` starts the game again. Editing and saving work without the engine.
- **Program:** the game is attached to a Windows job object and ends with the program, also if the program crashes. An unsaved world is restored by `recover_session` (in the panel "Odzyskaj przerwaną pracę"), together with the `undo` history; only the last interrupted session is available.

## Limitations

- One open world at a time.
- `save_world` keeps the `undo` history; closing the world clears it.
- The first preview takes about 45 s (game start and world load), a full reload about 22 s. For the time of a verified Khorinis save see the measurements in [CHANGELOG.en.md](../CHANGELOG.en.md).
- `evaluate_placement` computes overlaps on bounding boxes, not on model triangles: it will also report an overlap with the empty inside of a box (e.g. under a table top).
- `observe` samples the frame with a grid of rays (96×54 by default), so very small or see-through objects may be missing from it. `object_visibility` is the authority.
- The engine runs in an ordinary window. Do not minimise or close it by hand; it may be covered and unfocused.
- After a world without fog zones, the engine may draw the previous world's fog in the next world loaded into the same game. Start from a fresh game to compare frames of two worlds.
- Saving remains experimental in the sense described in [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) (Polish).

## Tests

- `python tests/app/test_zenbridge_app.py`: program tests with fake backends (in CI via `ctest`).
- `tests/app/test_real_offline.py`: the program with the real `zenbridge-offline` on a synthetic world (in CI, as a case of the C++ suite).
- `python scripts/app/scenario.py`: the basic work cycle in Gothic II on a copy of Khorinis, including killing the backend and the game mid-session. Result: `build/app-scenario/<stamp>/result.json`.
- `python scripts/app/scenario_agent.py`: perception, live sync, pixel mapping at three resolutions, occlusion, automatic placement, simulation. Result: `build/app-agent-scenario/<stamp>/result.json`.
- `python scripts/app/scenario_geometry.py`: geometry and compilation in Gothic II - modifying a copy of OLDWORLD (including a game crash mid-compile) and a house from scratch with two sectors, portals, lights and a character walking through it. Result: `build/app-geometry-scenario/<stamp>/result.json`.
- `python scripts/app/benchmark.py <label>`: times, phases and memory for preview and save. The scenarios and the benchmark need the test copy of the game.
