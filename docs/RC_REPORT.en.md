# ZenBridge 1.0 RC readiness report

[Wersja polska](RC_REPORT.md) — the Polish version is authoritative.

State: 2026-12-24, branch `claude/project-thread-yuynq2`. This is a **candidate**, not a release: there is no tag, no GitHub release and no merge to `main`. Evidence labels: **[game]** — the real Gothic II NK on a test copy; **[suite]** — the real offline backend without the game; **[test]** — unit tests.

## 1. Assessment

**This report is being updated (2026-12-24).** The program code changed after the regression in section 3, so its results and the package described below belong to an older version. Do not hand them over for the audit; a new full regression and a new package are in progress.

Once they are done, the candidate should be ready for an independent code audit and for a practical test on a GO3 copy. It is not ready to be released as 1.0: the audit, the GO3 test and the owner's decision come first. Open limitations are in section 4.

**Do not use earlier packages with `-Recreate`:** their installer could delete the original game (bug P1, fixed 2026-12-22, [INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md)).

## 2. What was closed in the RC stage

| Item | Result | Evidence |
|---|---|---|
| A05 saving without the mesh (`save_world uncompiled`) | works | `scenario_uncompiled_indoor.py` 25/25 **[game]** |
| A13 `mode=indoor` compile | works; indoor sectors have no names | same |
| F05 `STATIC_LIGHT_NO_PORTAL` | agrees with the engine for 2750/2750 static lights of NEWWORLD; the difference on small worlds is described in section 4 | `diag_light_sectors.py` 19/19 **[game]** |
| I04 Spawn tab, `spawnlist_spacernet.txt` | works; collects the spawns of `STARTUP_NEWWORLD` from the game scripts | `suite_scripts.py` **[suite]**, GUI |
| I06 `oCNpc` in ZEN | works; the earlier "engine blocker" was an error in the written layout | `scenario_npc_zen.py` 21/21 **[game]** |
| H16 saving PFX (`script_patch_dat`) | works without a Daedalus compiler, within the limits in section 4 | `scenario_pfx_dat.py` 12/12 **[game]** |
| G-14 time, rain, rendering, range | repeated | 15/15, 14/14, 13/13, 9/9 **[game]** |
| G-18 PFX preview | repeated | 22/22 **[game]** |
| P2 persistence of the regional compile | confirmed | house 220/220, grid 292/292 **[game]** |
| Effects of API commands in the engine | confirmed | `scenario_api_engine.py` 52/52 **[game]** |
| H11, H13, B07: camera key from the view, dialogue cameras, align to ground | works | `suite_world.py` **[suite]**, camera scenario 24/24 **[game]** |
| Optional command parameters that nothing tested | checked, the program bugs found were fixed | `suite_params.py` 81/81 **[suite]**, camera scenario **[game]** |
| Object fields in the game's memory | 383 of 386 fields in 40 classes match, 3 exceptions on the engine's side (section 4); `anim_mode`, `bias`, `ambient` fixed on the way | `scenario_engine_fields.py` 8/8 **[game]** |
| Editing commands checked only without the game before | confirmed after the edit, undo, redo, and after saving and reopening; finding the ground fixed on the way (leaves without collision) | `scenario_api_world_edits.py` 83/83 **[game]** |
| Materials and UV of a compiled mesh (`set_material`, `set_polygon_material`, `set_polygon_uv`, `transform_uv`) | saved without extra consent and working in the game, also after saving and reopening; the rest of the mesh and the vertex colours unchanged. Lightmap integrity confirmed by an independent read from engine memory and from the game's save; the test detects one deliberately changed bit (the first version compared only the number of maps) | `scenario_mesh_edits.py`: OLDWORLD and NEWWORLD 71/71 together **[game]** |
| Models and archives made by the program (`generate_model`, `import_obj_model`, `asset_create_archive`) | the game reads them; `.MSH` works in particle effects, while an ordinary object needs `.MRM` | `scenario_generated_assets.py` 11/11 **[game]** |
| G-07 unknown classes | kept in BIN_SAFE and in the game | `scenario_g07_engine.py` 14/14, with `--structure` 17/17 **[game]** |
| F09 sky controller | not a gap compared with Spacer II | [SPACER2_MENU.md](SPACER2_MENU.md) (Polish) |
| P1 the installer could delete the game | fixed, gated in CI | 49/49 in PowerShell 5.1 and 7, [INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md) |
| Licence | MIT, licence texts of the components in the package | `LICENSE`, `THIRD_PARTY_NOTICES.md` |
| Opening the geometry workshop (NEWWORLD, 460 thousand faces) | sped up from 87 s to 46 s, with the stage and time shown. Reading OBJ has a fast path for triangles with the same result as before. What remains: mesh export 21.5 s, reading 24 s | [GUI_AUDIT.en.md](GUI_AUDIT.en.md), test `test_geometry_read_obj`, commit `d0e4481` |
| Failed restoring of `Gothic.ini` | explained and fixed, see "Restoring `Gothic.ini`" in section 3 | `scenario_stability.py` 26/26 **[game]** |
| GUI | audit of all tabs, three bugs found and fixed | [GUI_AUDIT.en.md](GUI_AUDIT.en.md) |

## 3. Regression on the candidate code

A full regression, 40 tests one after another, from 2026-12-23 18:35 to 2026-12-24 04:49, on commit `63d5eb2`. The program, plugin and offline backend were the same throughout (SHA-256 taken at the start and the end) and are the same files as in the package. Later commits change only documentation and the script of one test.

**39 tests passed at once, one did not:** `scenario_cameras.py`, 21/22. The test looked for a slope with a ray that hit a tree leaf without collision. It had passed before because the program made the same mistake and put the object in the tree crown. After the program was fixed the object stood on the ground, while the test still expected the leaf. The test was corrected and extended (an object under a tree must stand on the ground reported by the engine): 24/24, and it fails on the program from before the fix. Only this test was repeated.

The previous full regression (38 tests on `0265081`, 2026-12-22/23) passed completely but did not detect the two bugs fixed in `63d5eb2`. A green result therefore does not prove there are no bugs.

| Test | Result |
|---|---|
| `scenario_geometry.py`: OLDWORLD, house, edits, materials, occluder | 98/98 **[game]** |
| `scenario_geometry.py --only newworld,addonworld` | 34/34 **[game]** |
| `acceptance-real-worlds.py` (OLDWORLD, NEWWORLD, ADDONWORLD) | 3/3 **[suite]** |
| `scenario_region_light.py` | 10/10 **[game]** |
| `diag_region_memory.py` (30 repetitions in one process) | 163/163 **[game]** |
| `diag_region_polygons.py`, tile grid, with the negative control | 292/292 **[game]** |
| `diag_region_polygons.py`, house, with the negative control | 220/220 **[game]** |
| `diag_region_boundary.py` (boundary measurement on OLDWORLD, see section 4) | 10/10 **[game]** |
| `scenario_g07_engine.py` (unknown classes), with `--structure` | 14/14, 17/17 **[game]** |
| `scenario_agent.py` (agent work on NEWWORLD, undo/redo, save) | 68/68 **[game]** |
| `scenario_api_engine.py` | 52/52 **[game]** |
| `scenario_cameras.py`: dialogue cameras, keys, object placed by pixel, alignment to a slope, object under a tree | 24/24 **[game]** (after correcting the test) |
| `scenario_engine_fields.py`: every field of every class in the game's memory | 8/8 **[game]** |
| `scenario_api_world_edits.py`: effects of editing commands, undo, redo, save and reopen | 89/89 **[game]** |
| `scenario_stability.py` (game and server crashes, `Gothic.ini`) | 26/26 **[game]** |
| `scenario_modder.py` | 13/13 **[game]** |
| `scenario_convert_object.py`, `scenario_material_group.py` | 15/15, 6/6 **[game]** |
| `scenario_compile_progress.py`, `scenario_g20_external_3ds.py` | 18/18, 17/17 **[game]** |
| `scenario_uncompiled_indoor.py`, `diag_light_sectors.py` | 25/25, 19/19 **[game]** |
| `scenario_npc_zen.py`, `scenario_npc.py`, `scenario_pfx_dat.py` | 21/21, 13/13, 12/12 **[game]** |
| `scenario_time_rain.py`, `scenario_rain_hold.py`, `scenario_render_view.py`, `scenario_view_range.py`, `scenario_pfx_preview.py` | 15/15, 14/14, 13/13, 9/9, 22/22 **[game]** |
| Seven API suites: queries, editing, assets, world, scripts, geometry, params | 113, 243, 84, 109, 78, 100, 81 **[suite]** |
| `ctest` (offline backend: 165 cases, unknown classes, transactional save; program: 221 tests) | 2/2 **[test]** |
| All `tests/app` tests (PowerShell 5.1), run on 2026-12-24 | 397, 1 skipped **[test]** |
| Installer safety, PowerShell 7 | 49 tests, 1 skipped (symlinks need privileges); in CI 49/49 in 5.1 and 7 **[test]** |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, Windows package | green for commits `63d5eb2` and `115efda` |

Coverage: 214 API commands, 151 called in game scenarios, 63 only in suites without the game (`scripts/app/command_coverage.py`): reads, exports, assets, scripts and the three mesh commands from point 14 of section 4. This counts by command name; `suite_params.py` checks the optional parameters.

### Where the required areas are checked

| Area | In the game | Without the game |
|---|---|---|
| Undo/Redo | `scenario_api_world_edits.py` (23 steps: undone to the initial state and redone, compared in the engine), `scenario_api_engine.py` (move, model, duplicate, bulk removal, group rotation, waypoint: engine state after undo), `scenario_convert_object.py`, `scenario_geometry.py` (house, removed solid), `scenario_agent.py` | `ctest` (including random edit sequences undone to the initial state), suites `editing`, `world`, `geometry` |
| WayNet | `scenario_api_world_edits.py` (import, connecting, removing, merging, renaming, repair, suggested points on the engine's ground), `scenario_api_engine.py` (a new point has a neighbour in the engine, undo removes it), `scenario_npc.py`; in `scenario_geometry.py` the waypoint count of the three original worlds after compile and save | `ctest`, suites `queries`, `editing`, `params` |
| Portals and sectors | `scenario_geometry.py` (house, uncompiled world with `P:`, `PN:`, `PI:`, sectors of the three original worlds), `scenario_uncompiled_indoor.py` | `ctest`, suite `geometry` |
| Collisions | `scenario_geometry.py`: the hero stops at a wall and at a new solid, walks through after the solid is removed and through a material without collision | `ctest`, suite `params` |
| Unknown classes | `scenario_g07_engine.py`, also `--structure` | `ctest` |
| Transactional save | every scenario that saves and reopens, `scenario_stability.py` (crashes) | `ctest`, `acceptance-real-worlds.py` |
| Memory | `diag_region_memory.py` (30 compiles in one process) | CI: ASan/UBSan |

### Failed runs on 2026-12-22

All of them are in the result directories next to the passing repeats.

| Time | Test | Result | Cause | What was done |
|---|---|---|---|---|
| 00:11 | `scenario_npc_zen.py` | 13/17 | program bug: `oCNpc` written in a layout the engine does not read | ZenKit patch 0017 (`9d75373`), 21/21 |
| 06:22 | `suite_world.py` | 108/109, `engine_file_original_pose_is_relative_to_the_camera` | found while dialogue camera support was being written | fixed before commit `4958239`, 109/109 |
| 08:15 | `diag_region_polygons.py`, house | 218/219 | test error: the negative control picked a region where the engine changes nothing | choice of region corrected, 220/220 |
| 20:15 | `suite_params.py` | 69/77 | program bugs (`half_extents`, `suggest_waypoints levels`) and errors in the new test | fixed (`0265081`), 81/81 |
| 20:45 | `suite_params.py` | 77/80 | errors in the new test (list limit, link limit, 3DS axes) | fixed, 81/81 |
| 20:51, 20:58 | `scenario_cameras.py` | 19/21, 21/22 | errors in the extended test (a cutscene camera held the view, empty object box) | fixed, 22/22 |

### Failed runs on 2026-12-23 and 24

| Test | Result | Cause | What was done |
|---|---|---|---|
| `scenario_engine_fields.py`, first runs | 307 of 377 fields at first | program bug: `anim_mode`, `bias`, `ambient` one bit too low; the rest were errors in the new test and engine behaviour | ZenKit patch 0018, exceptions checked and described, 8/8 |
| `scenario_api_world_edits.py`, first runs | 2/3 to 88/89 | program bug: ground on tree leaves; the rest were errors in the new test (waypoint heights, animated light colour, a point on a stump with collision) | fixed, 89/89 |
| `suite_world.py` | 108/109 | the test expected the waypoint on the ground, not at ground + 50 | expectation corrected, 109/109 |
| `scenario_cameras.py` | 21/22, 23/24 | test errors described at the start of this section; the second was too large a threshold for the tree height | 24/24 |

### Restoring `Gothic.ini`

The program backs up `Gothic.ini` of the test copy before starting the game and restores it afterwards. The check `gothic_ini_restored` failed in several runs:

| Run | Cause | Fix |
|---|---|---|
| 2026-12-18, G-07 scenario | program: only the main game process was stopped, and child processes could rewrite the file after it was restored | `stop()` ends all game processes, then restores the file and compares it with the backup (`b83bd3e`) |
| 2026-12-19, killed server | program: the file stayed changed until the next engine start | restored already when the server starts (`7c71338`) |
| 2026-12-21, `20261221-100502-worldregion`, 58/59 | test: the previous run had been killed with `taskkill` and left its backup behind. The test took its baseline checksum from the changed file before the program correctly restored it, so the checksums had to differ | `ini_baseline()` first restores the leftover with the same step as the program and prints a warning. Repeated from a clean state: 65/65 (`20261221-124500-worldregion`) |

That the program itself restores the file, not the test script, is proved by `scenario_stability.py`: in cycle 2 the server is killed while working, and when the next one starts the file has the checksum from before the run. All 5 cycles passed in this regression, and all 20 in the test of 2026-12-19.

One mismatch, from the first run of the NPC scenario, could not be reproduced or explained. It has not come back.

## 4. Open limitations

1. **G-10, region boundaries.** A **visible edge** can appear on the boundary: the light inside the box is recompiled, outside it is the original. Measured on OLDWORLD with two deliberately unfavourable boxes, the contrast rose from 0 to 65 levels of 255 in one and from 56 to 121 in the other. Outside the box only corners sharing a feature with the inside changed (31 and 24 of 469,894). A regional compile is not faster than a full one. This does not fully meet the original criterion. A region is fit for trials; a world for release needs a full compile. Details (Polish): [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
2. **F05.** The rule judges the BSP leaf at the light's position, the engine the first leaf of the object. On the test house the engine reported two more lights than the rule.
3. **`script_patch_dat`** changes only fields assigned in the instance constructor from a constant that nothing else uses. It refuses the other cases. New effects need a Daedalus compiler.
4. **`oCNpc`:** only the instance is stored in a world. NPC behaviour in longer play was not checked.
5. **The preview has no fog toggle**, which Spacer II had. The saved world is not affected.
6. **Classes unknown to ZenKit:** the objects are kept byte for byte in a BIN_SAFE save, but cannot be edited. In ASCII and BINARY, without a source file or after removing the parent object the save is refused.
7. **Saving is not byte-identical to the original.** The match is structural and is checked on every save.
8. **Union** is not in the package (licence); the installer takes it from the user's files. The Visual C++ 2015-2022 libraries (x64 and x86) must also be installed; the installer checks for them, but the warning was not tried on a computer without them.
9. **Game tests do not run in CI.** CI covers the offline backend and static tests on Linux (including ASan/UBSan) and Windows.
10. **`-Recreate` refuses after the preview was used**, because the game adds files to the copy. Give a new `-Target` directory then.
11. **The look of PFX effects and lighting** should be judged by a person; the tests check data and a change of the image, not aesthetics.
12. **Saving a large world after lighting is sometimes very slow.** In the regression of 2026-12-23 the NEWWORLD save took 79 minutes instead of a few, and on 2026-12-24 the whole compile with the save took 54 minutes; both files are correct. The time goes into a lookup inside the engine. Details and the advised `timeout` (Polish): [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
13. **Fields the engine ignores or loads only in part:** `preset_name`, `zCCSCamera.ease_last`, `zCVobLight.range_animation_scale` (first value only).
14. **Edits of a compiled mesh:** saving a changed mesh as `ascii` or `binary` is refused; portal, sector and `GHOSTOCCLUDER` materials cannot be changed with these commands, only in the workshop and through `compile_geometry`. The program makes `.MSH` models, not `.MRM`, so they cannot be used directly as ordinary world objects.
15. Other limitations (Polish): [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 5. Package

`python scripts/package-portable-app.py --out build/dist-rc --zip` builds `zenbridge-portable.zip` (12,797,953 B, 116 files including `SHA256SUMS.txt`). The package is local only and not published. Built from commit `115efda`. SHA-256 (also in `zenbridge-portable.zip.sha256`):

`5bc388b1f659e3ae4974f1bc5b668fd58e698101a24ab739da085bfdf3515203`

A rebuild gives a different ZIP checksum (file dates); compare the contents through `SHA256SUMS.txt`.

- `check-portable-isolated.py`: 22/22. A path with a space and "ąę", checksums, no game files or private data, stdio, HTTP with and without the token, GUI.
- `check-portable-install.py`: 20/20 **[game]**. A real installation from the original game (read only, verified), Gothic started from the installer's copy, object added, screenshot, save and reopen. `-Recreate` on the copy made by this test: untouched, it is recreated (PowerShell 7); after the preview was used, both 5.1 and 7 refuse without changing any file.
- **Found by this test:** Union refuses to start the game from a path with Polish characters or a tilde. The installer now refuses such a place before copying and suggests `-Target`, and the program returns `game_path_unsupported`. The ZenBridge package can be in a path with Polish characters; the game copy cannot.

## 6. Instructions for an independent auditor

1. **Code and build.** `scripts/fetch-zenkit.sh` fetches ZenKit at a pinned revision, applies 18 patches and checks the tree hash. Then `cmake -S . -B build` and `ctest` (details: [ENVIRONMENT.en.md](ENVIRONMENT.en.md)).
2. **Where to start reviewing.** Saving: `src/offline/world_session.cc` (verification and world fingerprint). Program: `src/app/zenbridge/core.py`, `geometry_ops.py`, `datpatch.py`. Plugin: `src/native/plugin/zenbridge_plugin.cc`. Format patches: `patches/zenkit/`.
3. **Tests without the game.** `build\tools-python\python.exe -I scripts\app\suite_<name>.py` for `queries`, `editing`, `assets`, `world`, `scripts`, `geometry`, `params`. Rules and oracles: [API_TESTS.en.md](API_TESTS.en.md).
4. **Tests in the game.** They need a test copy (`scripts/native/New-NativeTestGame.ps1`). Run one scenario at a time. Each writes `result.json` and restores the plugin and `Gothic.ini`.
5. **Looking for false passes.** The G-10 diagnostics have the longest history of them: `region_compare.py`, `diag_region_polygons.py` and their tests `tests/app/test_region_*.py`. Every scenario should have a check that fails when the change is reverted.
6. **Package.** `scripts/check-portable-isolated.py <zip>` unpacks it into a path with Polish characters and checks the checksums, absence of game files, stdio, HTTP and the GUI.
7. **Installer.** Review `scripts/portable/ZenBridge-PathGuard.ps1` and `Install-ZenBridge.ps1`, run `build\tools-python\python.exe -I tests\app\test_installer_safety.py` (fake directories only) and try to find a way to delete a file outside the copy. Rules: [INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md).
8. **Test on GO3** only on a copy. ZenBridge saves to a new file, but a copy protects against operator error.
