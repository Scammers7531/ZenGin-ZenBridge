# GUI audit against the API and Spacer II

[Wersja polska](GUI_AUDIT.md) — the Polish version is authoritative.

Status: 2026-12-22, audit completed. Sections 1–3 describe the state of 2026-12-19. Since then the **Spawn** tab and a 3DS/OBJ import screen in the Geometry tab were added, and there are 214 commands. Practical results: section 4 and "Audit completed".

## 0. State of 2026-12-25 (answer to A-05)

Sections 1–4 describe the earlier state and remain as history. Currently:

| Set | Number |
|---|---|
| the program's own commands (`api.ZENBRIDGE`) | 105 |
| commands of the running engine (`catalog.ENGINE`) | 31 |
| offline commands exposed through the API | 107 |
| **total in `describe`** | **243** |

**The new "Narzędzia" (Tools) tab** (`src/app/zenbridge/web/tools.js`) has 65 forms in 10 groups: geometry (creating, changing, UV), lighting, editing many objects, engine objects, movers and triggers, cutscene camera, world in the preview, worlds and mods. None needs a command name or JSON:

- a coordinate field can be filled with the point the camera looks at or with the position of the selected object,
- the scope of a change (objects by conditions, faces by material, numbers or area) can be viewed before running it with "Pokaż, co obejmie"; objects are then outlined in the preview,
- a wrong value is refused with the field name, an empty scope cannot cover the whole world by accident, and an operation without effect says that nothing changed,
- after a crash of the program the header offers "Odzyskaj przerwaną pracę" (recover interrupted work).

**Checked in the browser on 2026-12-25** with the auditor's reproduction task: empty workshop, room, portal between sectors, moving faces with a scope preview, UV with a wrong and a correct value, undo; moving many objects and an exact undo; a name conflict when merging and merging with a prefix. No command or JSON had to be typed. **2026-12-26, on the program from the RC package:** the four "Obiekty silnika" (engine objects) forms: creating a teleport, a list of 7 objects, changing a field with Polish letters, removal, undo, refusal of a wrong number; the saved file was checked separately. The bugs found (a misleading message after removal, a truncated list, a repository path in the world field) were fixed. For every form the parameters it sends were compared with the API; the `PanelTools` test in CI also guards this.

**Checked with the running game (Khorinis, 2026-12-25):** a screenshot with boxes and the WayNet, the scope preview (4 objects outlined in the frame), moving them by 60 units, refreshing the preview and undo. The difference report showed exactly these 4 objects and, after the undo, no difference.

**Not checked:** usability with a person who does not know the program.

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

The most important gap for a modder is **geometry**: the workshop has compile and summary, but 3DS/OBJ import and export, adding boxes and portals, and transforms are only available through the generic form. A 3DS/OBJ import screen was added on 2026-12-21; the other operations are still in the generic form.

## 3. Comparison with Spacer II

The full list of Spacer II features and their statuses is in [SPACER_PARITY_AUDIT.en.md](SPACER_PARITY_AUDIT.en.md) (143 items, sections A–K). For the GUI part the same criterion applies: a feature counts as covered when it can be performed from the GUI (a dedicated screen or the generic form) and its result has been checked in the game or in the browser.

Gaps listed on 2026-12-19 and their state:

- 3DS import from a file (G-20 verified in the game through the API): **done**, the screen checked in the browser on 2026-12-21,
- browsing and choosing a command by group with its description (section 4): **checked**,
- visual confirmation of PFX particles in the Effects tab (the field settings are checked in the GUI): the particle view is confirmed by `scenario_pfx_preview.py` (22/22), not by the GUI session.

Items deliberately outside the GUI (➖ in the Spacer II audit): window settings, sound, `.pml` material filters, helper files `SpacerNet_Locations.txt`, `HideList.txt`, `WindObjects.txt`.

## 4. Practical browser tests

Status: **completed on 2026-12-21** (see the end of this document); the 2026-12-20 part (in the built-in browser, a local server on 127.0.0.1, the NEWWORLD working copy in `sandbox/worlds`, no save to disk). No other engine run was active; results below.

Scope:

1. Commands tab: every group can be selected, each command has a form with parameter descriptions; run five commands from different groups (read, write, wrong parameter).
2. Effects tab: PFX preview with a field override, stop with preset restore, a screenshot with visible particles.
3. Assets tab: search, preview of a model in the engine.
4. Geometry tab: workshop from the current world, summary, `vertex` compile.
5. Changes tab: the journal after an edit and its contents.

Results (2026-12-20):

- **1. Commands: done.** `status` (group session) returns the world, 23288 objects and 2959 WayNet points. `open_world` without `path` returns a clear error, "brak wymaganego parametru: path" (missing required parameter: path). `add_object` (group objects) in the working copy: `vob:23289`, revision 2, status "unsaved changes". The group selector works for all 14 groups.
- **5. Changes: done.** The journal shows both commands with time, source GUI, JSON parameters and revision number (`open_world` rev 1, `add_object` rev 2).
- **2. Effects: partly.** The world preview loaded in the engine ("engine: running", 23230 objects bound). The `SNOW` effect with the override `{"ppsValue": 400, "ppsIsLooping": 1}` was applied (`visual_set: true`, `overrides: 2`). **No particles were seen visually**: the frame is dark (a night scene), and after `engine_set_time` to 12:00 the preview is still dark. This is the same problem that is open in G-18 (`docs/SPACER_PARITY_MATRIX.en.md`). Stopping with preset restore has not been checked in the GUI yet.
- **Note on the test input:** typing JSON into the override field through the `form_input` tool gave the text `[object Object]` (an artefact of the test tool, not the application). Typing the text with the keyboard works correctly.
- **3. Assets: partly, GUI bug fixed.** The search returns assets (`NW_HARBOUR_BARREL_01.MRM`); selecting one shows its JSON metadata. The "Preview in engine" button stayed disabled after the engine started, because its state was computed only when the asset was clicked (while the preview was `none`). Fix: `refreshAssetButtons()` in `web/index.html`, called on every state refresh; in the test the button became enabled without re-clicking the asset. The render completes (`Model NW_HARBOUR_BARREL_01.MRM: [79.84,110.78,79.84]`). Second defect, framing: `perception.preview_model` used to lift the model above the camera, and the engine draws only what lies in the world's BSP tree, so the saved frame (`sandbox/zenbridge/screens/gui-asset.png`) was sky only. **Fixed:** the model now stands on the surface the camera looks at (a `raycast` along the view direction), pulled back by its own radius toward the camera; lifting stays as a fallback. The frame `sandbox/zenbridge/screens/gui-asset.png` shows the barrel in front of the camera on the cobblestones (47376 px rendered).
- **4. Geometry: partly.** "State" before the workshop is opened returns `no_geometry_workspace` with the hint `geometry_open` (correct behaviour). "Workshop from the current world" ends with the message "Warsztat otwarty." (workshop open). **Measured 2026-12-20: 87 s** on NEWWORLD (460,413 faces, 652 materials, 154 portal sectors). Cause: `geometry_open` exports the whole world to OBJ through the engine (`export_mesh_obj`) and parses it in Python (`geometry.read_obj`); the split between the two stages was not measured. The GUI shows only "Otwieram warsztat geometrii…" with no progress. To resolve: progress reporting or a shorter path for large worlds. The `vertex` compile from the GUI was not run in this series; it is covered by `scenario_geometry` (126/127) and `scenario_compile_progress` (18/18).
- **Shutdown:** the "Zakończ" (End) button in the GUI ended the server; the process exited, `Gothic.ini` was restored (the `.zenbridge-backup` copy removed), no engine processes remain.
- **Effects update:** the later scripted test `scenario_pfx_preview` (run `20261220-010535`, 22/22) confirmed the visible SNOW particles (6312 pixels changed against the baseline), so the note above about no visible particles applies only to the GUI frame.

## Audit completed (2026-12-21)

Built-in browser, local server, NEWWORLD from the working copy and new test worlds, engine running on the test copy. Scope: the Spawn, Geometry, Effects, Assets and Changes tabs, adding an object, undo/redo, saving, exit.

- **Spawn: done.** New group, functions `STARTUP_NEWWORLD` and `STARTUP_NEWWORLD_PART_XARDAS_01`, loading scripts from the game copy (8 files), collecting the group: 1096 NPCs, 133 items, 639 points (some calls are doubled because `STARTUP_NEWWORLD` itself calls `PART_XARDAS_01`). Deleting the group works.
- **Geometry: done.** Workshop from the current world on NEWWORLD: 46 s (was 87 s); split: mesh export 21.5 s, OBJ read 24 s. The overlay shows the stage and time. Empty workshop, `.3ds` import (12 faces), negative scale refused, `vertex` compile of five solids in 134 s (66 s mesh, 67 s lighting, both stages include a game start), preview and verified save.
- **Effects: done.** `FIRE` with field overrides: the engine preset changed during the preview and was identical to the original after stopping. The only particle reading was 0, so emission is confirmed by `scenario_pfx_preview.py`, not by this GUI session.
- **Assets: done.** Search, metadata, model preview in the engine.
- **Objects: done.** Add, undo, redo (0/1 object), verified save, exit.

Found and fixed:

1. **A world with a single BSP leaf** (one simple solid, 12 faces): compiling with lighting crashed the engine on load (c0000005, 0x0052DFF0) and failed only after 236 s. It is now refused with `geometry_too_simple` before lighting, leaving the world unchanged (test `SingleLeafWorld`). Five solids (24 nodes) compile correctly.
2. **The first screenshot of a small world showed the game menu** although the preview state was "current": the engine had not drawn a frame after hiding the menu. A short wait after the first load was added; the frame now shows the world.
3. Multi-line fields and scrollbars were white on the dark background: styles fixed.
