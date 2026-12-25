# The original Spacer II menu and ZenBridge

[Wersja polska](SPACER2_MENU.md) — the Polish version is authoritative.

State: 2026-12-22. The earlier audit was based on Spacer.NET. This comparison comes from the resources of `Spacer2.exe` itself (5 menus, 50 dialogs, 38 string tables), read as data without running the program.

## F09: the sky controller is not a gap

- No Spacer II menu, dialog or string mentions the sky, weather or rain. The same search does find its other functions, such as lights and presets, so the result does not come from an empty search.
- The sky names in the executable (`zCSkyControler_Outdoor`, `rainWeight`, `masterTime`) come only from the engine.
- The engine stores the controller only in saved games. It is a momentary state: time, rain strength and timing, lightning. It does not occur once in six game worlds.
- The look of the sky (day colours, sun, moon) is set by the `[SKY_OUTDOOR]` section of `Gothic.ini`, not by a world editor. Spacer.NET only adds switching the rain on.
- ZenBridge has more: `engine_set_time`, `engine_set_rain`, `engine_rain_hold`. Fog in a world is edited through `zCZoneZFog`.

## Main menu

| Spacer II | ZenBridge | State |
|---|---|---|
| Reset, Open ZEN, Save ZEN, Quick Save/Open tmp | `new_world`, `close_world`, `open_world`, `save_world` | present |
| Merge ZEN | `copy_from_world`, `import_prefab` | present |
| Open Mesh, Merge Mesh | `geometry_open`, `geometry_import_3ds`, `geometry_import_obj` | present |
| Save Mesh | `export_mesh_obj` (OBJ instead of 3DS) | present, different format |
| Compile World, Compile Light | `compile_geometry`, `compile_lighting` | present |
| Reparse Script, Call Startupscript | `script_load_dir`, `spawn_collect` (collects the spawns without inserting them into the world) | partial |
| Reload ParticleFX | `engine_pfx_preview` with overrides; a new `PARTICLEFX.DAT` needs a preview restart | partial |
| Information, Analyse World, Analyse Waynet | `world_summary`, `check_spacer_rules`, `diagnose_world`, `waynet_analysis`, `navigation_analysis` | present |
| Play the game | `engine_world_time(frozen=false)` and hero control | present |
| Position, Goto Origin, Toggle Camera-Position | `set_camera`, `move_camera`, `status` | present |
| Wireframe | `engine_render_mode` | present |
| Toggle Invisible Vobs | `engine_class_visibility` (by class) | partial |
| Boundingboxes, Waynet, Cam-Splines | data and position on the frame (`observe`, `project_points`, `measure_object`), and `annotate_view` draws them on the screenshot (since 2026-12-25) | present |
| Fogging | `engine_fog` (since 2026-12-25, preview only) | present |
| Bilinear Filtering, Toggle Sound | none; does not change the world and does not help an agent | missing |
| Presets, object conversion, vob container | light presets, dialogue cameras, `convert_object`, `select` and the `bulk_*` commands | present |
| Let fall down | `place_on_ground` (geometry instead of physics) | present |
| Macros | an agent script over stdio or HTTP | present differently |
| Cutscene-Sequencer, OutputUnits | outside location editing | out of scope |
| Windows, console, panel layout | the classic interface, which we do not recreate ([DECISIONS.en.md](DECISIONS.en.md)) | not applicable |

**Conclusion:** the comparison found no gap in editing or in world data. The only new gap, the fog switch in the preview, was closed on 2026-12-25 (`engine_fog`).
