# Known limitations

[Wersja polska](KNOWN_LIMITATIONS.md) — the Polish version is authoritative and more detailed (measurements and causes).

As of 2027-01-01, version 1.0.0-rc.3 (a candidate, not a stable release). **Worlds in which RC1 or RC2 created `.3DS` objects have to be repaired:** [REPAIR_RC_WORLDS.en.md](REPAIR_RC_WORLDS.en.md). The RC1 test on the GO3 mod on 2026-12-29 found blocked saving; the fix is in RC2 and the test on the original GO3 has yet to be repeated: [RC1_GO3_REPORT.en.md](RC1_GO3_REPORT.en.md). Comparison with Spacer II: [SPACER_PARITY_MATRIX.en.md](SPACER_PARITY_MATRIX.en.md).

## Saving worlds

- **Saving is experimental.** `save_world` writes a new file and verifies it by reading it again. Edit, save and reopen was checked in the game on the three original worlds; not every VOb class, mod worlds or long sessions. Keep backups.
- A save is not byte-identical to the original.
- **Worlds above about 65 thousand objects** (Archolos, for example) can only be saved as ASCII. BIN_SAFE has no room for that many field names, so such a save ends with the error `format_limit`.
- **Objects of classes unknown to ZenKit** are carried over byte for byte in a BIN_SAFE save, and a second, independent reader checks this on every save. They have their own commands (`unknown_objects`, `set_unknown_field`, `remove_unknown_object`). In ASCII and BINARY such a save is refused. Classes added by a mod's plugin cannot be created.
- **A world read with losses cannot be saved, previewed or compiled** until you accept the exact list of losses (`source_integrity`, `accept_source_losses`). BINARY files hold no field names, so there only a wrong object size is detected, not a renamed field.
- One open world at a time. The `undo` history survives saving, a backend crash and killing the program (`recover_session`), but not closing the world. Only the last interrupted session can be recovered.

## Geometry and compilation

- Compiling needs Gothic II with the plugin. It was checked in the game on OLDWORLD, ADDONWORLD, NEWWORLD and small test worlds. On a slow computer (two 1.65 GHz cores, 3.8 GB RAM) NEWWORLD takes about an hour with lighting, ADDONWORLD about 30 minutes, OLDWORLD about 3 minutes.
- Saving a large world in the engine after lighting is sometimes very slow (once 79 minutes for NEWWORLD). It is not a hang: wait or use `compile_cancel`. While compiling, other commands wait in a queue; only `compile_progress`, `operation_progress` and `compile_cancel` answer at once.
- `compile_geometry` compiles the **whole** mesh again: polygon division, the BSP tree and lightmaps are new. Degenerate polygons are dropped. Recomputed lighting does not reproduce the original lightmaps pixel for pixel.
- **`compile_lighting` with `region` gives a provisional result.** There is no seam at the border, but light outside the region predates the changes, and it is not faster than a full relight. `save_world final=true` and `mod_build` refuse until the whole world is relit.
- **Collision on the shared edge of triangles** (a property of the engine, also without ZenBridge): a ray or a character that hits exactly the line where two triangles meet can pass through. Measured on a flat 4×4 m roof: yes at a point on the diagonal, no longer 0.1 cm beside it. Place start points, waypoints and teleports beside the diagonal and the edges of faces.
- A world whose BSP tree has a single leaf cannot be loaded by Gothic; `compile_geometry` refuses it (`geometry_too_simple`).
- A sector is created only when the walls of the room share edges with the portal; otherwise `sector_not_created` is reported.
- `set_material`, `set_polygon_material`, `set_polygon_uv` and `transform_uv` change a compiled mesh only in a `binsafe` save. Portal, sector and `GHOSTOCCLUDER` materials need the geometry workshop and `compile_geometry`.
- Material colour works only without a texture. The look of waves and reflections was not judged.
- `STATIC_LIGHT_NO_PORTAL` judges the BSP leaf at the light's position; on small worlds the engine can be stricter.
- `oCNpc`: a world stores only the script instance. NPC behaviour in longer play was not checked.
- `script_patch_dat` changes values in a `.DAT` file and creates instances from a pattern; it is not a Daedalus compiler. Only `PARTICLEFX.DAT` was checked in the game.

## 3D preview and perception

- It needs Windows, a separate copy of Gothic II: Night of the Raven with Union, and the plugin (included in the package; built by yourself from the repository). The installer creates the game copy; it bundles neither the game nor Union.
- The game copy must be in a path with ASCII characters only and without a tilde. ZenBridge itself can stay in a path with other characters.
- `-Recreate` rebuilds only a copy unchanged since installation; after the preview was used it refuses and needs a new folder. This protects your data ([INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md)).
- The engine needs an ordinary, non-minimized window.
- Only moves, rotations, removals and adding a simple `zCVob` sync live. Other changes need a full reload (Khorinis: about 22 s).
- On Khorinis 59 of 23,288 objects have no unambiguous counterpart in the engine; `pick` returns no id for them.
- `observe` samples the frame with a grid of rays, so very small or openwork objects may be missing. `object_visibility` may judge an object seen only against an animated background as occluded. `evaluate_placement` uses bounding boxes, not triangles.
- `engine_fog` and `engine_vegetation` change only the preview, not the saved world.
- The sky sometimes flashes, so a single screenshot can be brighter or red; repeat it.

## Data and engine

- A trigger's touch works only with `cd_dynamic=true` and only while the character moves (`trigger_test` explains why a trigger will not react).
- Some fields are ignored or read only in part by the engine itself: `preset_name`, `zCCSCamera.ease_last`, `zCVobLight.on` (a dynamic light from a file shines anyway), `zCVobLight.range_animation_scale` (first value only).
- `generate_model` and `import_obj_model` make `.MSH`, not `.MRM`: they work as particle shapes, not as ordinary world objects. A solid from OBJ or 3DS can be added through the geometry workshop.
- With NEWWORLD open the offline backend uses about 200–260 MB, about 330–350 MB while saving.

## Project

- Game scenarios do not run in CI (they need Gothic II); they are run locally.
- The package was not tested on a fresh Windows 11, and the panel was not tried by a person who does not know the program.
- The GUI, the command descriptions in `describe` and error messages are in Polish.
- The Microsoft Visual C++ 2015-2022 libraries (x64 and x86) must be installed; the package does not contain them, the installer and `zenbridge.cmd` check for them.
- ZenBridge's own code is MIT; third-party components and assets keep their own licences ([notices](../THIRD_PARTY_NOTICES.md)).
