# ZenBridge 1.0 RC readiness report

[Wersja polska](RC_REPORT.md) — the Polish version is authoritative.

State: 2026-12-22, branch `claude/project-thread-yuynq2`. This is a **candidate**, not a release: there is no tag, no GitHub release and no merge to `main`. Evidence labels: **[game]** — the real Gothic II NK on a test copy; **[suite]** — the real offline backend without the game; **[test]** — unit tests.

## 1. Assessment

The candidate is ready for an independent code audit and for a practical test on a GO3 copy. It is not ready to be released as 1.0: the audit, the GO3 test and the owner's decision come first. Open limitations are in section 4.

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
| P2 persistence of the regional compile | confirmed | 216/216 and 291/291 **[game]** |
| Effects of API commands in the engine | confirmed | `scenario_api_engine.py` 52/52 **[game]** |
| H11, H13, B07: camera key from the view, dialogue cameras, align to ground | works | `suite_world.py` **[suite]**, camera scenario 15/15 **[game]** |
| F09 sky controller | not a gap compared with Spacer II | [SPACER2_MENU.md](SPACER2_MENU.md) (Polish) |
| P1 the installer could delete the game | fixed, gated in CI | 49/49 in PowerShell 5.1 and 7, [INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md) |
| Licence | MIT, licence texts of the components in the package | `LICENSE`, `THIRD_PARTY_NOTICES.md` |
| GUI | audit of all tabs, three bugs found and fixed | [GUI_AUDIT.en.md](GUI_AUDIT.en.md) |

## 3. Regression on the candidate code

All rows are runs from 2026-12-22 on the final code of the program, the plugin and the offline backend (commit `4958239`). Later commits do not change `src/` or `patches/`, only the installer, helper scripts, tests and documentation.

| Test | Result |
|---|---|
| `scenario_geometry.py`: OLDWORLD, house, edits, materials, occluder | 98/98 **[game]** |
| `scenario_geometry.py --only newworld,addonworld` | 34/34 **[game]** |
| `acceptance-real-worlds.py` (OLDWORLD, NEWWORLD, ADDONWORLD) | 3/3 **[suite]** |
| `scenario_region_light.py` | 10/10 **[game]** |
| `diag_region_memory.py` (30 repetitions in one process) | 163/163 **[game]** |
| `diag_region_polygons.py`, tile grid, with the negative control | 291/291 **[game]** |
| `diag_region_polygons.py`, house, with the negative control | 220/220 **[game]** |
| `scenario_agent.py` (agent work on NEWWORLD, undo/redo, save) | 68/68 **[game]** |
| `scenario_api_engine.py` | 52/52 **[game]** |
| Dialogue cameras and camera keys | 15/15 **[game]** |
| `scenario_stability.py` (game and server crashes, `Gothic.ini`) | 26/26 **[game]** |
| `scenario_modder.py` | 13/13 **[game]** |
| `scenario_convert_object.py`, `scenario_material_group.py` | 15/15, 6/6 **[game]** |
| `scenario_compile_progress.py`, `scenario_g20_external_3ds.py` | 18/18, 17/17 **[game]** |
| `scenario_uncompiled_indoor.py`, `diag_light_sectors.py` | 25/25, 19/19 **[game]** |
| `scenario_npc_zen.py`, `scenario_npc.py`, `scenario_pfx_dat.py` | 21/21, 13/13, 12/12 **[game]** |
| `scenario_time_rain.py`, `scenario_rain_hold.py`, `scenario_render_view.py`, `scenario_view_range.py`, `scenario_pfx_preview.py` | 15/15, 14/14, 13/13, 9/9, 22/22 **[game]** |
| Six API suites: queries, editing, assets, world, scripts, geometry | 113, 243, 84, 109, 78, 100 **[suite]** |
| `ctest` (offline backend, unknown classes, transactional save; program) | 2/2 **[test]** |
| Installer safety, PowerShell 5.1 and 7 | 49/49 in both **[test]** |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, Windows package | green for commit `4ed4fd6` (the last change in the package apart from documentation) |

Coverage: 214 API commands, each with evidence in the game or in a test suite (`scripts/app/command_coverage.py`).

The "house" diagnostic first gave 218/219. The negative control picked a region where the engine changes nothing, so there was nothing to detect. After correcting the choice of region the whole run was repeated. `ctest` and the installer tests were repeated after the last installer change; the game tests were not, because the program and plugin code did not change.

## 4. Open limitations

1. **G-10, region boundaries.** A **visible edge** can appear on the boundary: the light inside the box is recompiled, outside it is the original. Measured on OLDWORLD with two deliberately unfavourable boxes, the contrast rose from 0 to 65 levels of 255 in one and from 56 to 121 in the other. Outside the box only corners sharing a feature with the inside changed (31 and 24 of 469,894). A regional compile is not faster than a full one. This does not fully meet the original criterion. A region is fit for trials; a world for release needs a full compile. Details (Polish): [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
2. **F05.** The rule judges the BSP leaf at the light's position, the engine the first leaf of the object. On the test house the engine reported two more lights than the rule.
3. **`script_patch_dat`** changes only fields assigned in the instance constructor from a constant that nothing else uses. It refuses the other cases. New effects need a Daedalus compiler.
4. **`oCNpc`:** only the instance is stored in a world. NPC behaviour in longer play was not checked.
5. **The preview has no fog toggle**, which Spacer II had. The saved world is not affected.
6. **Classes unknown to ZenKit:** saving such a world is refused; the data is not preserved.
7. **Saving is not byte-identical to the original.** The match is structural and is checked on every save.
8. **Union** is not in the package (licence); the installer takes it from the user's files. The Visual C++ 2015-2022 libraries (x64 and x86) must also be installed; the installer checks for them, but the warning was not tried on a computer without them.
9. **Game tests do not run in CI.** CI covers the offline backend and static tests on Linux (including ASan/UBSan) and Windows.
10. **`-Recreate` refuses after the preview was used**, because the game adds files to the copy. Give a new `-Target` directory then.
11. **The look of PFX effects and lighting** should be judged by a person; the tests check data and a change of the image, not aesthetics.
12. Other limitations (Polish): [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 5. Package

`python scripts/package-portable-app.py --out build/dist-rc --zip` builds `zenbridge-portable.zip` (12,791,649 B, 116 files including `SHA256SUMS.txt`). The package is local only and not published. Built from commit `d6d87a5` after a green CI. SHA-256 (also in `zenbridge-portable.zip.sha256`):

`cf544fc800f562d1022ce92b0266aee8a1f1989faef415829590c8c4bb6b4c39`

A rebuild gives a different ZIP checksum (file dates); compare the contents through `SHA256SUMS.txt`.

- `check-portable-isolated.py`: 22/22. A path with a space and "ąę", checksums, no game files or private data, stdio, HTTP with and without the token, GUI.
- `check-portable-install.py`: 20/20 **[game]**. A real installation from the original game (read only, verified), Gothic started from the installer's copy, object added, screenshot, save and reopen. `-Recreate` on the copy made by this test: untouched, it is recreated (PowerShell 7); after the preview was used, both 5.1 and 7 refuse without changing any file.
- **Found by this test:** Union refuses to start the game from a path with Polish characters or a tilde. The installer now refuses such a place before copying and suggests `-Target`, and the program returns `game_path_unsupported`. The ZenBridge package can be in a path with Polish characters; the game copy cannot.

## 6. Instructions for an independent auditor

1. **Code and build.** `scripts/fetch-zenkit.sh` fetches ZenKit at a pinned revision, applies 17 patches and checks the tree hash. Then `cmake -S . -B build` and `ctest` (details: [ENVIRONMENT.en.md](ENVIRONMENT.en.md)).
2. **Where to start reviewing.** Saving: `src/offline/world_session.cc` (verification and world fingerprint). Program: `src/app/zenbridge/core.py`, `geometry_ops.py`, `datpatch.py`. Plugin: `src/native/plugin/zenbridge_plugin.cc`. Format patches: `patches/zenkit/`.
3. **Tests without the game.** `build\tools-python\python.exe -I scripts\app\suite_<name>.py` for `queries`, `editing`, `assets`, `world`, `scripts`, `geometry`. Rules and oracles: [API_TESTS.en.md](API_TESTS.en.md).
4. **Tests in the game.** They need a test copy (`scripts/native/New-NativeTestGame.ps1`). Run one scenario at a time. Each writes `result.json` and restores the plugin and `Gothic.ini`.
5. **Looking for false passes.** The G-10 diagnostics have the longest history of them: `region_compare.py`, `diag_region_polygons.py` and their tests `tests/app/test_region_*.py`. Every scenario should have a check that fails when the change is reverted.
6. **Package.** `scripts/check-portable-isolated.py <zip>` unpacks it into a path with Polish characters and checks the checksums, absence of game files, stdio, HTTP and the GUI.
7. **Installer.** Review `scripts/portable/ZenBridge-PathGuard.ps1` and `Install-ZenBridge.ps1`, run `build\tools-python\python.exe -I tests\app\test_installer_safety.py` (fake directories only) and try to find a way to delete a file outside the copy. Rules: [INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md).
8. **Test on GO3** only on a copy. ZenBridge saves to a new file, but a copy protects against operator error.
