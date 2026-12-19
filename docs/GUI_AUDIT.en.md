# GUI audit against the API and Spacer II

[Wersja polska](GUI_AUDIT.md) — the Polish version is authoritative.

Status: 2026-12-19. The static part is done; practical browser tests are recorded separately in section 4.

## 1. Where the command counts come from

The figures in this document come from the code, not from memory. They differ because they measure different sets:

| Set | Count | Contents |
|---|---|---|
| `api.ZENBRIDGE` (`src/app/zenbridge/api.py`) | 75 | the public API specification: commands with description and parameters, in 7 groups |
| `catalog.ENGINE` (`src/app/zenbridge/catalog.py`) | 27 | simulation commands of the running Gothic II engine (time, rain, PFX, player camera, NPCs, waypoints) |
| offline commands from `backends.offline_exposed()` | 101 | commands of the offline backend (`zenbridge-offline.exe`) exposed by the API: read, edit, geometry, export |
| **`describe` (total)** | **203** | the sum of the three above; this is what the Commands tab in the GUI shows |

The earlier figure of “201” was the total before two intermediate rain-intensity commands (`engine_rain_hold`, `engine_rain_hold_off`) were added. The figure “75” is not wrong: it is the size of the public specification, not the number of commands in the GUI.

The **Commands** tab in the GUI (`src/app/zenbridge/web/index.html`, function `ensureCommands`) fetches every group through `describe` and builds a form from each parameter description. So each of the 203 commands is reachable from the GUI, even without a dedicated screen.

## 2. Coverage: dedicated screens versus the generic form

The GUI has five tabs and a camera bar: **Changes** (the world change journal), **Assets** (asset tree, preview in the engine), **Geometry** (geometry workshop, compile, summary), **Commands** (a form for every API command), **Effects** (PFX preview).

A static comparison of the names called in `index.html` (`call("…")`) with `api.ZENBRIDGE`:

- command names called directly by the dedicated screens: 44;
- commands from `api.ZENBRIDGE` without a dedicated call: 39 of 75 (reachable through the Commands tab);
- called by the GUI but absent from `ZENBRIDGE`: `asset_info`, `asset_list`, `asset_mount_game`, `asset_mounts` (served by the offline asset catalogue) and `engine_pfx_preview`, `engine_pfx_preview_stop`, `engine_pfx_preview_state`, `engine_pfx_emitter` (engine catalogue).

Gaps by group (commands without a dedicated screen, still reachable through the generic form):

| Group | Count without a screen | Commands |
|---|---|---|
| geometry | 17 | `geometry_add_box`, `geometry_add_faces`, `geometry_add_portal`, `geometry_discard`, `geometry_export_obj`, `geometry_faces`, `geometry_import_3ds`, `geometry_import_obj`, `geometry_move_vertices`, `geometry_remove`, `geometry_set_material`, `geometry_set_uv`, `geometry_transform` and the other commands of this group; `compile_cancel`, `compile_progress` |
| perception | 6 | `evaluate_placement`, `frame_view`, `measure_object`, `object_visibility`, `observe`, `project_points` |
| objects | 6 | `check_world_textures`, `container_set_items`, `copy_from_world`, `light_presets_export_engine`, `light_presets_import_engine`, `mover_key` |
| engine state | 4 | `engine_find`, `engine_live_find`, `engine_spawn_state`, `engine_waypoint` |
| session | 3 | `close_world`, `compare_with`, `new_world` |
| preview | 2 | `set_camera`, `set_resolution` |
| WayNet | 1 | `set_waypoint` |

The most important gap for a modder is **geometry**: the workshop has compile and summary, but 3DS/OBJ import and export, adding boxes and portals, and transforms are only available through the generic form. A dedicated 3DS import screen still has to be added (see section 3).

## 3. Comparison with Spacer II

The full list of Spacer II features and their statuses is in [SPACER_PARITY_AUDIT.en.md](SPACER_PARITY_AUDIT.en.md) (143 items, sections A–K). For the GUI part the same criterion applies: a feature counts as covered when it can be performed from the GUI (a dedicated screen or the generic form) and its result has been checked in the game or in the browser.

Gaps to close in the GUI (to be done in this part of the audit):

- 3DS import from a file (G-20 is verified in the game through the API; there is no import screen),
- browsing and choosing a command by group with its description (exists; needs practical checking in the browser, section 4),
- visual confirmation of PFX particles in the Effects tab (the field settings are checked in the GUI, the particle view is not).

Items deliberately outside the GUI (➖ in the Spacer II audit): window settings, sound, `.pml` material filters, helper files `SpacerNet_Locations.txt`, `HideList.txt`, `WindObjects.txt`.

## 4. Practical browser tests

Status: **to be run after the in-game regression series** (the tests need a running engine on the test copy, so they cannot run in parallel with the regression).

Scope:

1. Commands tab: every group can be selected, each command has a form with parameter descriptions; run five commands from different groups (read, write, wrong parameter).
2. Effects tab: PFX preview with a field override, stop with preset restore, a screenshot with visible particles.
3. Assets tab: search, preview of a model in the engine.
4. Geometry tab: workshop from the current world, summary, `vertex` compile.
5. Changes tab: the journal after an edit and its contents.

Results and screenshots will be added here once the tests are run.
