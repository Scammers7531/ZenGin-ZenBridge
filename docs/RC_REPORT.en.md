# ZenBridge 1.0 RC readiness report

[Wersja polska](RC_REPORT.md) — the Polish version is authoritative.

State: 2026-12-27. This is a **candidate**, published as [1.0.0-rc.1](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1) (Pre-release), not the stable 1.0. Evidence labels: **[game]** — the real Gothic II NK on a test copy; **[suite]** — the real offline backend without the game; **[test]** — unit tests.

## 1. Assessment

The independent audit of candidate `1d578bc` (2026-12-25) produced 8 findings. All were checked in the code and closed: [answer to the audit](AUDIT_RESPONSE_2026-12-25.en.md). The acceptance test on a GO3 copy has not taken place yet and did not block publishing the candidate. The stable 1.0 needs that test and the owner's decision. Open limitations are in section 4.

**Do not use earlier packages with `-Recreate`:** their installer could delete the original game (bug P1, fixed 2026-12-22, [INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md)).

## 2. What was closed in the RC stage

Added after the audit: merging worlds and meshes, mods, camera paths, editing mover keys, 11 engine object classes, safe saving of worlds with errors, constant preview memory, regional lighting without a seam and the "Narzędzia" (Tools) tab ([CHANGELOG.en.md](../CHANGELOG.en.md)). The table describes the state before the audit, with results from the latest regression.

| Item | Result | Evidence |
|---|---|---|
| A05 saving without the mesh (`save_world uncompiled`) | works | `scenario_uncompiled_indoor.py` 25/25 **[game]** |
| A13 `mode=indoor` compile | works; indoor sectors have no names | same |
| F05 `STATIC_LIGHT_NO_PORTAL` | agrees with the engine for 2750/2750 static lights of NEWWORLD; the difference on small worlds is described in section 4 | `diag_light_sectors.py` 19/19 **[game]** |
| I04 Spawn tab, `spawnlist_spacernet.txt` | works; collects the spawns of `STARTUP_NEWWORLD` from the game scripts | `suite_scripts.py` **[suite]**, GUI |
| I06 `oCNpc` in ZEN | works; the earlier "engine blocker" was an error in the written layout | `scenario_npc_zen.py` 21/21 **[game]** |
| H16 saving PFX (`script_patch_dat`) | works without a Daedalus compiler, within the limits in section 4 | `scenario_pfx_dat.py` 16/16 **[game]** |
| G-14 time, rain, rendering, range | repeated | 15/15, 16/16, 13/13, 9/9 **[game]** |
| G-18 PFX preview | repeated | 22/22 **[game]** |
| P1 the compile silently reverted material changes | fixed. All 12 material fields survive further compiles, world swaps, saving, reopening and a restart; references from meshes, models, decals and effects are correct, object counts do not grow after compiles and names in the save do not change. The negative control recreates the original bug and the test detects it | `scenario_material_state.py` 49/49 **[game]** |
| Materials without a texture | the compile no longer gives them a texture that does not exist, and `texture=""` really removes it | same |
| Plugin leaks (region lightmaps, camera, hero) | fixed | `diag_region_polygons.py`, `scenario_material_state.py` **[game]** |
| P2 persistence of the regional compile | confirmed | house 226/226, grid 300/300 **[game]** |
| Effects of API commands in the engine | confirmed | `scenario_api_engine.py` 52/52 **[game]** |
| H11, H13, B07: camera key from the view, dialogue cameras, align to ground | works | `suite_world.py` **[suite]**, camera scenario 27/27 **[game]** |
| Optional command parameters that nothing tested | checked, the program bugs found were fixed | `suite_params.py` 81/81 **[suite]**, camera scenario **[game]** |
| Object fields in the game's memory | 383 of 386 fields in 40 classes match, 3 exceptions on the engine's side (section 4); `anim_mode`, `bias`, `ambient` fixed on the way | `scenario_engine_fields.py` 8/8 **[game]** |
| Editing commands checked only without the game before | confirmed after the edit, undo, redo, and after saving and reopening; finding the ground fixed on the way (leaves without collision) | `scenario_api_world_edits.py` 83/83 **[game]** |
| Materials and UV of a compiled mesh (`set_material`, `set_polygon_material`, `set_polygon_uv`, `transform_uv`) | saved without extra consent and working in the game, also after saving and reopening; the rest of the mesh and the vertex colours unchanged. Lightmap integrity confirmed by an independent read from engine memory and from the game's save; the test detects one deliberately changed bit (the first version compared only the number of maps) | `scenario_mesh_edits.py`: OLDWORLD and NEWWORLD 71/71 together **[game]** |
| Models and archives made by the program (`generate_model`, `import_obj_model`, `asset_create_archive`) | the game reads them; `.MSH` works in particle effects, while an ordinary object needs `.MRM` | `scenario_generated_assets.py` 11/11 **[game]** |
| G-07 unknown classes | kept in BIN_SAFE and in the game | `scenario_g07_engine.py` 14/14, with `--structure` 19/19 **[game]** |
| F09 sky controller | not a gap compared with Spacer II | [SPACER2_MENU.md](SPACER2_MENU.md) (Polish) |
| P1 the installer could delete the game | fixed, gated in CI | 49/49 in PowerShell 5.1 and 7, [INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md) |
| Licence | MIT, licence texts of the components in the package | `LICENSE`, `THIRD_PARTY_NOTICES.md` |
| Opening the geometry workshop (NEWWORLD, 460 thousand faces) | sped up from 87 s to 46 s, with the stage and time shown. Reading OBJ has a fast path for triangles with the same result as before. What remains: mesh export 21.5 s, reading 24 s | [GUI_AUDIT.en.md](GUI_AUDIT.en.md), test `test_geometry_read_obj`, commit `d0e4481` |
| Failed restoring of `Gothic.ini` | explained and fixed, see "Restoring `Gothic.ini`" in section 3 | `scenario_stability.py` 26/26 **[game]** |
| GUI | audit of all tabs, three bugs found and fixed | [GUI_AUDIT.en.md](GUI_AUDIT.en.md) |

## 3. Regression on the candidate code

A full regression, 55 items one after another, from 2026-12-26 19:15 to 2026-12-27 2:59, on commit `4b93eab`. **All of them passed at the first attempt.** The program, plugin (`3b876a7d…`), offline backend (`6e07b77b…`), sources and original worlds were the same at the end as at the start (SHA-256). Later commits change documentation only.

This is the third full regression after the audit. The two before it were green too (54 of 54), yet bugs were found and fixed after each, so everything was repeated:

- after `07ef9ab`: the regional lighting test was too lenient and let through 10 of 347 maps with wrong light;
- after `5ec0b5e`: a new test with several clients at once showed that the journal attributed another client's change to a read, and that repeating the lighting after a game crash always failed.

A green result does not prove there are no bugs. After the green regression of `1d578bc` the audit and new tests found, among others, saving of truncated worlds, two engine leaks and a mover that never moved.

| Test | Result |
|---|---|
| `scenario_geometry.py`: OLDWORLD, house, edits, materials, occluder | 99/99 **[game]** |
| `scenario_geometry.py --only newworld,addonworld` | 34/34 **[game]** |
| `scenario_material_state.py`: materials after compiles and world swaps, with the negative control | 49/49 **[game]** |
| `scenario_mesh_edits.py`: materials and UV of a compiled mesh, lightmaps, OLDWORLD and NEWWORLD | 71/71 **[game]** |
| `scenario_generated_assets.py` | 11/11 **[game]** |
| `scenario.py`: the basic edit, preview and save run | 54/54 **[game]** |
| `acceptance-real-worlds.py` (OLDWORLD, NEWWORLD, ADDONWORLD) | 3/3 **[suite]** |
| `scenario_region_light.py`, `diag_region_world.py` (OLDWORLD) | 10/10, 65/65 **[game]** |
| `diag_region_memory.py` (30 repetitions in one process) | 163/163 **[game]** |
| `diag_region_polygons.py`, tile grid, with the negative control | 300/300 **[game]** |
| `diag_region_polygons.py`, house, with the negative control | 226/226 **[game]** |
| `diag_region_boundary.py` (boundary measurement on OLDWORLD, see section 4) | 10/10 **[game]** |
| `scenario_g07_engine.py` (unknown classes), with `--structure` | 14/14, 19/19 **[game]** |
| `scenario_agent.py` (agent work on NEWWORLD, undo/redo, save) | 68/68 **[game]** |
| `scenario_api_engine.py` | 52/52 **[game]** |
| `scenario_cameras.py`: dialogue cameras, keys, object placed by pixel, alignment to a slope, object under a tree | 27/27 **[game]** |
| `scenario_editing_tools.py`: Spacer functions and 11 engine classes | 63/63 **[game]** |
| `scenario_acceptance.py`: agent acceptance task | 22/22 **[game]** |
| `scenario_region_seam.py`: border of regional lighting | 29/29 **[game]** |
| `scenario_world_reloads.py`: 30 and 100 swaps of large worlds | 10/10, 4/4 **[game]** |
| `scenario_engine_fields.py`: every field of every class in the game's memory | 8/8 **[game]** |
| `scenario_api_world_edits.py`: effects of editing commands, undo, redo, save and reopen | 83/83 **[game]** (89 before: six checks guarded a refusal that has been lifted; `scenario_mesh_edits.py` now checks those edits) |
| `scenario_stability.py` (game and server crashes, `Gothic.ini`) | 26/26 **[game]** |
| `scenario_concurrency.py` (several clients at once, killed game and server, session recovery) | 46/46 **[game]** |
| `scenario_modder.py` | 14/14 **[game]** |
| `scenario_convert_object.py`, `scenario_material_group.py` | 15/15, 6/6 **[game]** |
| `scenario_compile_progress.py`, `scenario_g20_external_3ds.py` | 18/18, 17/17 **[game]** |
| `scenario_uncompiled_indoor.py`, `diag_light_sectors.py` | 25/25, 19/19 **[game]** |
| `scenario_npc_zen.py`, `scenario_npc.py`, `scenario_pfx_dat.py` | 21/21, 13/13, 16/16 **[game]** |
| `scenario_time_rain.py`, `scenario_rain_hold.py`, `scenario_render_view.py`, `scenario_view_range.py`, `scenario_pfx_preview.py` | 15/15, 16/16, 13/13, 9/9, 22/22 **[game]** |
| Eight API suites: queries, editing, assets, world, scripts, geometry, params, refusals | 113, 243, 84, 109, 78, 100, 81, 249 **[suite]** |
| `ctest` (offline backend: 173 cases, unknown classes, damaged worlds, command effects and refusals; program: 240 tests) | 2/2 **[test]** |
| All `tests/app` tests (PowerShell 5.1) | 428, 1 skipped (a symlink needs privileges) **[test]** |
| Installer safety, PowerShell 7 | 49 tests, 1 skipped (symlinks need privileges); in CI 49/49 in 5.1 and 7 **[test]** |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, Windows package | green for commit `4b93eab` |

Evidence for 243 commands (`scripts/app/command_coverage.py --strict`): call and effect 243 of 243, persistence after saving 58 of 58, undo 52 of 52, reading from the engine 102 of 102, refusal of wrong input 237 of 237. The denominator is the number of commands the level applies to. Rules: [API_TESTS.en.md](API_TESTS.en.md). The audit of 143 Spacer functions agrees with the test results (`check_spacer_audit.py --results`).

### Where the required areas are checked

| Area | In the game | Without the game |
|---|---|---|
| Undo/Redo | `scenario_api_world_edits.py` (23 steps: undone to the initial state and redone, compared in the engine), `scenario_api_engine.py` (move, model, duplicate, bulk removal, group rotation, waypoint: engine state after undo), `scenario_convert_object.py`, `scenario_geometry.py` (house, removed solid), `scenario_agent.py` | `ctest` (including random edit sequences undone to the initial state), suites `editing`, `world`, `geometry` |
| WayNet | `scenario_api_world_edits.py` (import, connecting, removing, merging, renaming, repair, suggested points on the engine's ground), `scenario_api_engine.py` (a new point has a neighbour in the engine, undo removes it), `scenario_npc.py`; in `scenario_geometry.py` the waypoint count of the three original worlds after compile and save | `ctest`, suites `queries`, `editing`, `params` |
| Portals and sectors | `scenario_geometry.py` (house, uncompiled world with `P:`, `PN:`, `PI:`, sectors of the three original worlds), `scenario_uncompiled_indoor.py` | `ctest`, suite `geometry` |
| Collisions | `scenario_geometry.py`: the hero stops at a wall and at a new solid, walks through after the solid is removed and through a material without collision | `ctest`, suite `params` |
| Unknown classes | `scenario_g07_engine.py`, also `--structure` | `ctest` |
| Transactional save | every scenario that saves and reopens, `scenario_stability.py` (crashes) | `ctest`, `acceptance-real-worlds.py` |
| Memory | `diag_region_memory.py` (30 compiles in one process), `scenario_material_state.py` (object counts of every engine class after compiles and world swaps) | CI: ASan/UBSan |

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
| `scenario_cameras.py` | 21/22, 23/24 | test error: it took a tree leaf without collision for a slope; the second was too large a threshold for the tree height | 24/24 |
| `scenario.py` | 50/54 | test environment error: read-only preview files, so every load restarted the game | tool fixed, 54/54; tests repeated from the start |
| `scenario_geometry.py` | 97/98 | **P1, program bug:** the compile restored old material properties | fixed (`8f9ac73`), 99/99 |
| `diag_region_polygons.py`, house and grid | 212/220, 280/292 | plugin bug: 1–3 lightmaps per compile stayed in memory. The older, weaker test condition let it through | fixed (`8f9ac73`), 226/226 and 300/300 |
| `scenario_material_state.py`, first runs | 1/3 to 48/49 | program bugs: materials without a texture, camera and hero leaks; the rest were errors in the new test | fixed, 49/49 |
| `scenario_mesh_edits.py`, `scenario_generated_assets.py`, first runs | 2/3 to 43/49, 4/10 to 7/11 | errors in the new tests and their assumptions (colour computed by the engine, `.MSH` unfit for an ordinary object) | corrected, 71/71 and 11/11 |
| CI for `8f9ac73` | red | two new diagnostic plugin commands not classified in the catalogue | `1d578bc`, green |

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

1. **G-10, regional lighting.** There is no seam at the region border any more, but the result is provisional: light outside the region predates the changes, so a world for release needs a full compile (the program enforces it). A regional compile is **not faster** than a full one. Details (Polish): [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
2. **F05.** The rule judges the BSP leaf at the light's position, the engine the first leaf of the object. On the test house the engine reported two more lights than the rule.
3. **`script_patch_dat`** changes only fields assigned in the instance constructor from a constant that nothing else uses. It refuses the other cases. New effects need a Daedalus compiler.
4. **`oCNpc`:** only the instance is stored in a world. NPC behaviour in longer play was not checked.
5. **Fog and plants in the preview:** `engine_fog` and `engine_vegetation` change only the preview, not the saved world.
6. **Classes unknown to ZenKit:** the objects are carried over byte for byte and their fields can be changed, but only in a BIN_SAFE save. In ASCII and BINARY the save is refused.
7. **Saving is not byte-identical to the original.** The match is structural and is checked on every save.
8. **Union** is not in the package (licence); the installer takes it from the user's files. The Visual C++ 2015-2022 libraries (x64 and x86) must also be installed; the installer checks for them, but the warning was not tried on a computer without them.
9. **Game tests do not run in CI.** CI covers the offline backend and static tests on Linux (including ASan/UBSan) and Windows.
10. **`-Recreate` refuses after the preview was used**, because the game adds files to the copy. Give a new `-Target` directory then.
11. **The look of PFX effects and lighting** should be judged by a person; the tests check data and a change of the image, not aesthetics.
12. **Saving a large world after lighting is sometimes very slow.** In the regression of 2026-12-23 the NEWWORLD save took 79 minutes instead of a few, and on 2026-12-24 the whole compile with the save took 54 minutes; both files are correct. The time goes into a lookup inside the engine. Details and the advised `timeout` (Polish): [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
13. **Fields the engine ignores or loads only in part:** `preset_name`, `zCCSCamera.ease_last`, `zCVobLight.range_animation_scale` (first value only).
14. **Edits of a compiled mesh:** saving a changed mesh as `ascii` or `binary` is refused; portal, sector and `GHOSTOCCLUDER` materials cannot be changed with these commands, only in the workshop and through `compile_geometry`. The program makes `.MSH` models, not `.MRM`, so they cannot be used directly as ordinary world objects.
15. **Preview memory** stays constant when worlds are swapped (100 swaps). The plugin releases the engine leaks; above 1200 MB the program restarts the game by itself.
16. **Material colour** works only without a texture; with one, the engine computes it from the image.
17. **A material whose name is also used by an effect mesh** (e.g. `NW_MONASTERY_WALL_82`): the ordinary game loads effect meshes first and may use their version. This follows from the engine code and was not checked in the ordinary game.
18. Other limitations (Polish): [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 5. Package

`python scripts/package-portable-app.py --out build/dist-rc --zip` builds `zenbridge-portable.zip` (13,026,985 B, 124 files including `SHA256SUMS.txt`). Built on 2026-12-27 from commit `4b93eab`, the same one that passed the full regression. The earlier package `32539e38…` is out of date. SHA-256 (also in `zenbridge-portable.zip.sha256`):

`28f135fbeb04672d4748e94030f7b477539f2bc1f6a58771828d9006fbffd145`

A rebuild gives a different ZIP checksum (file dates); compare the contents through `SHA256SUMS.txt`.

**The published package** (`zenbridge-1.0.0-rc.1-windows-x64.zip`) was built from the commit tagged `v1.0.0-rc.1`. It differs from the package above only in the version number and documentation; the offline engine and the plugin are the same files. Both checks below were repeated on it, and its SHA-256 is on the [release page](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1).

- `check-portable-isolated.py`: 22/22. A path with a space and "ąę", checksums, no game files or private data, stdio, HTTP with and without the token, GUI.
- `check-portable-install.py`: 20/20 **[game]**. A real installation from the original game (read only, verified), Gothic started from the installer's copy, object added, screenshot, save and reopen. `-Recreate` on the copy made by this test: untouched, it is recreated (PowerShell 7); after the preview was used, both 5.1 and 7 refuse without changing any file.
- **Found by this test:** Union refuses to start the game from a path with Polish characters or a tilde. The installer now refuses such a place before copying and suggests `-Target`, and the program returns `game_path_unsupported`. The ZenBridge package can be in a path with Polish characters; the game copy cannot.

## 6. Instructions for an independent auditor

1. **Code and build.** `scripts/fetch-zenkit.sh` fetches ZenKit at a pinned revision, applies 20 patches and checks the tree hash. Then `cmake -S . -B build` and `ctest` (details: [ENVIRONMENT.en.md](ENVIRONMENT.en.md)).
2. **Where to start reviewing.** Saving: `src/offline/world_session.cc` (verification and world fingerprint). Program: `src/app/zenbridge/core.py`, `geometry_ops.py`, `datpatch.py`. Plugin: `src/native/plugin/zenbridge_plugin.cc`. Format patches: `patches/zenkit/`.
3. **Tests without the game.** `build\tools-python\python.exe -I scripts\app\suite_<name>.py` for `queries`, `editing`, `assets`, `world`, `scripts`, `geometry`, `params`, `refusals`. Rules and oracles: [API_TESTS.en.md](API_TESTS.en.md).
4. **Tests in the game.** They need a test copy (`scripts/native/New-NativeTestGame.ps1`). Run one scenario at a time. Each writes `result.json` and restores the plugin and `Gothic.ini`.
5. **Looking for false passes.** The G-10 diagnostics have the longest history of them: `region_compare.py`, `diag_region_polygons.py` and their tests `tests/app/test_region_*.py`. Every scenario should have a check that fails when the change is reverted.
6. **Package.** `scripts/check-portable-isolated.py <zip>` unpacks it into a path with Polish characters and checks the checksums, absence of game files, stdio, HTTP and the GUI.
7. **Installer.** Review `scripts/portable/ZenBridge-PathGuard.ps1` and `Install-ZenBridge.ps1`, run `build\tools-python\python.exe -I tests\app\test_installer_safety.py` (fake directories only) and try to find a way to delete a file outside the copy. Rules: [INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md).
8. **Test on GO3** only on a copy. ZenBridge saves to a new file, but a copy protects against operator error.
