# ZenBridge 1.0 RC readiness report

[Wersja polska](RC_REPORT.md) — the Polish version is authoritative.

State: 2026-12-22, branch `claude/project-thread-yuynq2`. This is a **candidate**, not a release: there is no tag, no GitHub release and no merge to `main`. Evidence labels: **[game]** — the real Gothic II NK on a test copy; **[suite]** — the real offline backend without the game; **[test]** — unit tests.

## 1. Assessment

The candidate is ready for an independent code audit and for a practical test on a GO3 copy. It is not ready to be released as 1.0: the open points are in section 4, and two of them need an owner decision.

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
| Effects of API commands in the engine | confirmed | `scenario_api_engine.py` 40/40 and 15/15 **[game]** |
| GUI | audit of all tabs, three bugs found and fixed | [GUI_AUDIT.en.md](GUI_AUDIT.en.md) |

The results in this table, except the `oCNpc` row, are from before ZenKit patch 0017 and the GUI fixes. The regression in section 3 covers the areas those changes could affect.

## 3. Regression on the candidate code

Each row is a run from 2026-12-21/22. The plugin and the offline backend did not change after these runs. After the geometry regression only the Python program (check of the game copy path), the installer and tests changed; unit tests and the installation test in section 5 cover those changes.

| Test | Result |
|---|---|
| `scenario_geometry.py`: OLDWORLD, house, edits, materials, occluder | 98/98 **[game]** |
| `scenario_geometry.py --only newworld,addonworld` (compile, save, collision, sectors, WayNet) | 34/34 **[game]** |
| `scenario_region_light.py` (regional lighting) | 10/10 **[game]** |
| `scenario_agent.py` (agent work on NEWWORLD, undo/redo, save) | 68/68 **[game]** |
| `scenario_stability.py --cycles 5` (game and server crashes, `Gothic.ini`) | 26/26 **[game]** |
| `scenario_modder.py` (modder workflow, class loading) | 13/13 **[game]** |
| `scenario_convert_object.py`, `scenario_material_group.py` | 15/15, 6/6 **[game]** |
| Six API suites | 113, 243, 84, 94, 78, 100: all passed **[suite]** |
| `acceptance-real-worlds.py` (OLDWORLD, NEWWORLD, ADDONWORLD: read, save, verify) | 3/3 **[suite]** |
| `ctest` (offline backend, unknown classes, transactional save; program) | 2/2 **[test]** |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, Windows package | green for commit `9d75373` (the last C++ change) |

**Not repeated on the final code:** the long G-10 memory test (163/163 in the previous stage, region compile code unchanged) and the full G-10 diagnostics on the house and the tile grid (216/216 and 291/291 from 2026-12-21; since then only the plugin's diagnostic commands changed).

## 4. Open limitations

1. **G-10, region boundaries.** A corner on the region boundary that shares a feature with a corner inside may keep the old colour or take the inside colour. A regional compile is not faster than a full one. This does not fully meet the original criterion; it is a documented limit.
2. **F05.** The rule judges the BSP leaf at the light's position, the engine the first leaf of the object. On the test house the engine reported two more lights than the rule.
3. **`script_patch_dat`** changes only fields assigned in the instance constructor from a constant that nothing else uses. It refuses the other cases. New effects need a Daedalus compiler.
4. **`oCNpc`:** only the instance is stored in a world. NPC behaviour in longer play was not checked.
5. **F09 (sky controller) and H13 (dialogue camera presets)** are not done. They wait for an owner decision on whether they belong to 1.0.
6. **Classes unknown to ZenKit:** saving such a world is refused; the data is not preserved.
7. **Saving is not byte-identical to the original.** The match is structural and is checked on every save.
8. **Union** is not in the package (licence); the installer takes it from the user's files. ZenBridge itself has no licence chosen yet.
9. **Game tests do not run in CI.** CI covers the offline backend and static tests on Linux (including ASan/UBSan) and Windows.
10. Other limitations (Polish): [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 5. Package

`python scripts/package-portable-app.py --out build/dist-rc --zip` builds `zenbridge-portable.zip` (about 12 MB, 99 files, `SHA256SUMS.txt` inside). The package is local only and not published.

- `check-portable-isolated.py`: 19/19. A path with a space and "ąę", checksums, no game files or private data, stdio, HTTP with and without the token, GUI.
- `check-portable-install.py`: 16/16 **[game]**. A real installation from the original game (read only, verified), Gothic started from the installer's copy, object added, screenshot, save and reopen.
- **Found by this test:** Union refuses to start the game from a path with Polish characters or a tilde. The installer now refuses such a place before copying and suggests `-Target`, and the program returns `game_path_unsupported`. The ZenBridge package can be in a path with Polish characters; the game copy cannot.

## 6. Instructions for an independent auditor

1. **Code and build.** `scripts/fetch-zenkit.sh` fetches ZenKit at a pinned revision, applies 17 patches and checks the tree hash. Then `cmake -S . -B build` and `ctest` (details: [ENVIRONMENT.en.md](ENVIRONMENT.en.md)).
2. **Where to start reviewing.** Saving: `src/offline/world_session.cc` (verification and world fingerprint). Program: `src/app/zenbridge/core.py`, `geometry_ops.py`, `datpatch.py`. Plugin: `src/native/plugin/zenbridge_plugin.cc`. Format patches: `patches/zenkit/`.
3. **Tests without the game.** `build\tools-python\python.exe -I scripts\app\suite_<name>.py` for `queries`, `editing`, `assets`, `world`, `scripts`, `geometry`. Rules and oracles: [API_TESTS.en.md](API_TESTS.en.md).
4. **Tests in the game.** They need a test copy (`scripts/native/New-NativeTestGame.ps1`). Run one scenario at a time. Each writes `result.json` and restores the plugin and `Gothic.ini`.
5. **Looking for false passes.** The G-10 diagnostics have the longest history of them: `region_compare.py`, `diag_region_polygons.py` and their tests `tests/app/test_region_*.py`. Every scenario should have a check that fails when the change is reverted.
6. **Package.** `scripts/check-portable-isolated.py <zip>` unpacks it into a path with Polish characters and checks the checksums, absence of game files, stdio, HTTP and the GUI.
7. **Test on GO3** only on a copy. ZenBridge saves to a new file, but a copy protects against operator error.
