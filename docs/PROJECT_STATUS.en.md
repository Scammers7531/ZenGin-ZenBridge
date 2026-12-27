# Project status (English mirror)

[Wersja polska](PROJECT_STATUS.md) — the Polish version is authoritative. This mirror covers the current state and the recent history; older sections of the Polish file are not mirrored.

**Overarching goal: completing ZenBridge 1.0 ([GOAL.en.md](../GOAL.en.md)). The stable 1.0 is not declared; the candidate [1.0.0-rc.1](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1) is published.** Known problems and plan: [HANDOVER_EN.md](HANDOVER_EN.md) and the queue [ROADMAP.en.md](ROADMAP.en.md). Parity matrix: [SPACER_PARITY_MATRIX.en.md](SPACER_PARITY_MATRIX.en.md).

Evidence labels follow [AGENTS.en.md](../AGENTS.en.md): **confirmed** (running engine or real data, with procedure), **static check** (code, build, validator), **hypothesis**.

## State as of 2026-12-27 (candidate 1.0.0-rc.1 after the independent audit, published as a Pre-release)

Results and limitations: [RC_REPORT.en.md](RC_REPORT.en.md). Answer to each audit finding: [AUDIT_RESPONSE_2026-12-25.en.md](AUDIT_RESPONSE_2026-12-25.en.md).

- **Audit:** 8 findings (A-01–A-08) checked in the code and closed.
- **Equivalence with Spacer [game]:** 25 of 25 areas with proof from the game; of 143 functions 107 are confirmed in the game, 25 by a test, 11 are not relevant to an agent ([SPACER_PARITY_AUDIT.md](SPACER_PARITY_AUDIT.md), Polish).
- **Full regression 2026-12-26/27 on commit `4b93eab`:** 55 items, all passed at the first attempt, including compiling OLDWORLD, NEWWORLD and ADDONWORLD and 30 and 100 world swaps.
- **RC package:** built from `4b93eab`, checked in isolation (22/22) and in a real installation (20/20 [game]), SHA-256 `28f135fb…`. For publication it was rebuilt with the version number and documentation of 1.0.0-rc.1; the program, offline engine and plugin are unchanged. The checksum of the published package is on the release page.
- **Public RC1 package checked on 2026-12-27 [game]:** downloaded anonymously from the release, SHA-256 `8adb7985…` matches, installed in a cleaned environment outside the repository. The `stdio` mode, HTTP and the panel passed the cycle open, edit, preview, save, reopen; no process loaded a module from outside the package and Windows, and the 435 files of the original game did not change. Two small panel flaws found there were fixed after RC1 ([CHANGELOG.en.md](../CHANGELOG.en.md)).
- **Command evidence:** 243 commands, each with a checked effect; 61 critical operations have every required level ([API_TESTS.en.md](API_TESTS.en.md)).
- **Left before the 1.0 release:** the acceptance test on a GO3 copy and the owner's decision.

## State as of 2026-12-25 (before the audit, commit `1d578bc`)

Full readiness report with results and auditor instructions: [RC_REPORT.en.md](RC_REPORT.en.md).

- **Closed since 2026-12-21 [game]:** A05 and A13 (`scenario_uncompiled_indoor.py` 25/25), F05 (`diag_light_sectors.py` 19/19), I06 (`oCNpc` in ZEN, `scenario_npc_zen.py` 21/21), saving PFX to `.DAT` (`scenario_pfx_dat.py` 12/12), effects of API commands in the engine (`scenario_api_engine.py` 52/52), G-14 and G-18 repeated (15, 14, 13, 9 and 22 checks).
- **Two program bugs were fixed after the first regression** (fields `anim_mode`, `bias`, `ambient`; ground taken from tree leaves, [CHANGELOG.en.md](../CHANGELOG.en.md)). That is why it was repeated in full.
- **GUI:** audit of all tabs completed ([GUI_AUDIT.en.md](GUI_AUDIT.en.md)), progress of long operations, NEWWORLD workshop opens in 46 s.
- **P1 materials fixed [game]:** the compile no longer reverts changed material properties; test with a negative control, `scenario_material_state.py` 49/49. Three plugin leaks and materials without a texture fixed as well ([CHANGELOG.en.md](../CHANGELOG.en.md)).
- **Full regression 2026-12-24/25 on commit `1d578bc`:** 46 tests, all passed at the first attempt. It includes compiling OLDWORLD, NEWWORLD and ADDONWORLD in the game.
- **Coverage:** 214 API commands, each with evidence in the game (159) or in a test suite (55) (`scripts/app/command_coverage.py`). Every editable object field was compared with the game's memory (`scenario_engine_fields.py`: 383 of 386 match, exceptions in [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md)). `suite_params.py` (81) checks the optional parameters; the program bugs it found are fixed.
- **P1 fixed:** the installer can no longer delete the game or other data ([INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md)), gated in CI for PowerShell 5.1 and 7.
- **G-10:** a visible edge can appear on the region boundary; recompile a world for release in full ([KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md), Polish).
- **Left before the 1.0 release:** an independent code audit, a practical test on a GO3 copy, fixes after them and the owner's release decision.

## State as of 2026-12-21 (1.0 candidate in preparation; release not declared)

- **P2 from the audit of commit `230afe7` closed [game]:** persistence of the regional compile result alone (save without a full compile and reopen from disk) confirmed on the house (216/216) and on a tile grid with feature boundaries (291/291), with proof of order in the calls and in the plugin log and a negative control of the proof. Details: [CHANGELOG.en.md](../CHANGELOG.en.md) 2026-12-21.
- **API test suites [suite]:** six offline suites (queries 113, editing 243, assets 84, world 109, scripts 78, geometry 100 checks) with independent oracles; description and limits: [API_TESTS.en.md](API_TESTS.en.md). Command coverage: `scripts/app/command_coverage.py`. The engine simulation commands (`engine_*`) were checked in the game on 2026-12-22 (section above).
- **New 1.0 features:** A05 (`save_world uncompiled`), I04 (Spawn tab, `spawnlist_spacernet.txt`), F05 (`STATIC_LIGHT_NO_PORTAL`), A13 (`bsp_summary.mode`), `script_patch_dat` (PFX/instances without a compiler; in-game compatibility unconfirmed), operation progress in the GUI, 3DS/OBJ import in the GUI. A05, A13 and F05 still need a game scenario (`scenario_uncompiled_indoor.py` written, not run).
- **NEWWORLD and ADDONWORLD regression on the new plugin [game]:** 34/34.
- **Static check:** `tests/app` (including `test_datpatch` 19, `test_region_persistence` 28, `test_region_compare` 67), `ctest` 2/2.
- **Open on 2026-12-21, closed by 2026-12-22 (section above):** oCNpc and PFX save in the game (probe `diag_npc_template.py` written, not run), G-14 and G-18 as repeatable scenarios, an in-game API scenario for the `engine_*` commands, finishing the GUI tab audit, measuring geometry workshop opening on NEWWORLD, the RC package and installer.

## State as of 2026-12-20 (G-10 closed)

- **G-10 confirmed in the game:** regional light compilation: 0.0 outside the region, the inside matches the full compile within noise, no map leak over 30 repetitions, save and reopen unchanged (after the 2026-12-21 fix of feature memory corruption on save: house `mid` 131/131, `vertex` 118/118, tile grid 180/180, memory with interleaved regions and saves 163/163, scenario 10/10, real world OLDWORLD in `vertex` mode 65/65). Details and limits (the region is not faster than a full compile): [CHANGELOG.en.md](../CHANGELOG.en.md), [SPACER_PARITY_MATRIX.en.md](SPACER_PARITY_MATRIX.en.md).
- **Static check:** `tests/app` 283/283.

## State as of 2026-12-20 (1.0 session: tests, disk space)

- **Static test:** `tests/app` 210/210 (portable Python `build/tools-python/python.exe`); matrix audit 25/25 (CHANGELOG 2026-12-20).
- **Disk space (after the 2026-12-20 audit):** 5,563 MB free on C: (the 5 GB minimum from the task is reached; the 2 GB threshold in AGENTS.md item 7 is exceeded). In this part about 1.6 GB of reproducible artifacts were verified and removed (`20261220-batch-C/D/E`, manifests in `build/cleanup/`). Cause not established: free space rose by about 3.7 GB around 12:11 (see CHANGELOG). Reaching 8–10 GB needs owner decisions; one combined question is in [ROADMAP.en.md](ROADMAP.en.md), consents section.
- **Not confirmed in this part:** G-10 (lighting inside the box and map leaks), G-18 (repeatable PFX test), G-14 (full rain verification), browser GUI audit, in-game regressions, candidate 1.0. State and evidence from the previous part: the section below and [HANDOVER_2026-12-18.en.md](HANDOVER_2026-12-18.en.md).

## State as of 2026-12-16 (geometry and compilation stage, working branch)

- **Confirmed in the game** (`scripts/app/scenario_geometry.py`): through the API an agent modifies level geometry, compiles the mesh, BSP, portals and lighting, saves the result and reopens it in the original Gothic II — on a copy of OLDWORLD, on a house built from scratch and on an uncompiled world. Scope and limits: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) (Polish).
- **Confirmed in the game (2026-12-17):** every edit operation (material, UV, moving, OBJ, removal), material properties through recompilation and saving, `GHOSTOCCLUDER` in rendering. A combined run of five parts without OLDWORLD: 76/76.
- **Confirmed in the game (2026-12-17):** recompilation through the API also on the largest worlds: NEWWORLD (461k polygons, 154 sectors, 7,880 lightmaps) and ADDONWORLD (316k, 74 sectors, 5,586 lightmaps) — all sectors kept with their names, save verified with no differences, 23,288 / 10,134 objects and 2,959 / 1,510 waypoints untouched, the new box visible with its texture, hit by a ray and blocking the hero. Run `--only newworld,addonworld`: 34/34, about 90 minutes. The first attempt found a bug: one of NEWWORLD's 1,400 materials is named with an 89-character path from the developers' disk, and the workspace allowed 63 characters (limit now 255, regression test).
- **Limitations revealed by these tests:** the compiler discards degenerate polygons (two single-triangle sector materials of NEWWORLD disappear); recomputed lighting differs from the original (ADDONWORLD brighter). Details: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
- **Static check:** source-geometry tests in `tests/app/`, a regression test for ZenKit patch 0016 in `tests/offline/`.
- **Open for later stages:** preserving unknown classes and fields, distribution, an independent modding test by another agent.

## State as of 2026-12-16 (Public Beta)

- Revision `1f65fc1` with cleaned-up documentation is published on `main` as a **Public Beta**: a development version to try out. No tag and no release; 1.0 is not declared.
- How to run it: [README.en.md](../README.en.md). Limitations: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) (Polish).
- Further work (level geometry and compilation) happens on the working branch and is not part of the beta.

## State as of 2026-12-16 (agent API stage)

- **Confirmed in the game** (copy of Khorinis, `scripts/app/scenario_agent.py`): a frame with camera, revision and object identifiers; pixel ↔ point mapping at four cameras and at 1600×900, 1280×720 and 1024×768; telling a visible object from an occluded and an out-of-frame one; automatic framing; model preview; placement evaluation and automatic placement of five objects on the ground; syncing simple changes without reloading the world; simulation commands. Measurements in [CHANGELOG.en.md](../CHANGELOG.en.md).
- **Static check:** every offline-backend and plugin command is either exposed or excluded with a reason (`src/app/zenbridge/catalog.py`, tests in `tests/app/`, also in CI).
- **Open for later stages:** geometry compilation and portals, preserving unknown fields, distribution, an independent modding test by another agent.

## State as of 2026-12-16 (integration stage)

- **Confirmed:** ZenBridge runs as one program ([APP.en.md](APP.en.md)). The full agent scenario in Gothic II on a copy of Khorinis (open, preview, object and WayNet editing, undo/redo, save, reopen, backend and engine crash, shutdown) passes: `scripts/app/scenario.py`, 54/54. The GUI was checked by hand in a browser, including selecting an object by clicking the frame.
- **Static check:** program tests with fake backends (`tests/app/`) and with the real backend on a synthetic world.
- **Open for later stages:** geometry compilation and portals, preserving unknown fields, image analysis for agents, refreshing the preview without reloading the whole world.

## State as of 2026-12-16 (foundation stabilization)

- **Confirmed:** five consecutive edit–save–reopen cycles in Gothic II, 19/19 each (NEWWORLD ×3, OLDWORLD, ADDONWORLD, on copies); offline acceptance 3/3 on the original worlds; in the engine also undo/redo (`zCVob`, `zCMover`), a prefab, a reparent and the plugin's `save_world` (ZB-17, ZB-18).
- **Static check:** offline suite 136/136 cases, 44,349 assertions (without the `stage 11: performance` case).
- **Audit ZB-01–ZB-30:** every finding has a fix; details in [CHANGELOG.en.md](../CHANGELOG.en.md), 2026-12-16, limits in [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) (Polish).
- **Open for later stages:** preserving unknown classes and fields on save, level-geometry compilation and portals, full backend integration, the AI preview, a portable environment, the remaining areas of the parity matrix.

## History: state as of 2026-12-13 (stages from GOAL.md)

> Historical record. Some of the gaps listed here have been closed since.

**Stage 1 — stabilisation of the offline backend (in progress)**
- Backend `zenbridge-offline`: 126 commands. Offline test set: 99 cases, 99/99 PASS, 43,060/43,060 assertions, re-run after the default-format change to BIN_SAFE (**static check**; see [CHANGELOG.en.md](../CHANGELOG.en.md), 2026-12-13).
- BIN_SAFE validator `scripts/validate/binsafe_validate.py`: 15/15 tests (**static check**).
- The default format of `save_experimental` is **BIN_SAFE** (changed 2026-12-13, see [DECISIONS.en.md](DECISIONS.en.md)). `binary` and `ascii` remain available when requested.
- Open: ZenKit warning `Mesh: 1 bytes overflowed in section b020` (MATERIAL chunk) on save; BIN_SAFE byte differences from the original (HANDOVER §8.16): bool, `colorAniList`, version of `zCCamTrj_KeyFrame`.

**Stage 2 — objects (in progress)**
- **Confirmed in the game — ambient sound within the player's range** (`OW_WINDCAVE3`, NEWWORLD): `is_running` 1 in 8 samples. The earlier zero was for another object with the same name (selection by name), not a read error. **Confirmed:** the engine archive (`vob_archive_at`) gives values matching offline for a light, a sound and a camera (B7). See [CHANGELOG.en.md](../CHANGELOG.en.md), 2026-12-13.
- **Confirmed in the game — full cutscene camera playback matching keyframes** (`TIMEDEMO`, 0–30 s): the camera position is a Hermite spline through the keyframes on the `act_time_cam` clock, mean error 0.04 units. Earlier residuals came from latency between two reads. See [CHANGELOG.en.md](../CHANGELOG.en.md), 2026-12-13.
- **Object rotation (stage 2, point 1):** confirmed. The offline matrix after rotation is identical to the engine reading (difference 0).
- **Hierarchy (stage 2, point 2, partial):** confirmed in the engine: reparenting of one child (parent and position), subtree copy (root), prefab (root and range). Open: child positions in the engine, subtrees with several children.
- **Zones (stage 2, point 3, partial):** writing `range_center` of the `zCZoneZFog` zone is confirmed in the engine (`fogRangeCenter`) and changes the frame luminance by 4.7 levels (noise negligible; direction to be explained). `oCZoneMusic` and `zCZoneVobFarPlane`: values match offline and in the engine (image effect not assessed). Open: the meaning of `range_center`.
- **Light (B1, not settled):** the `on` flag reaches the engine (`turnedOn` 1→0 in the archive). No effect on the image detected in three poses (difference 0.05–0.10 against noise ±0.3–0.4). Hypothesis to check: dynamic lights do not change the lighting of world geometry; a test needs a dynamic object in the frame.
- **Mover after a wheel state change (B6):** the mover movement does not depend on `on_state_change_function` (confirmed with a copy that has an empty function). Open: use by an NPC.
- **Free space on C:** 2.44 GB (below the 5 GB warning, above 2 GB). I am not running world-saving tests until space is freed.
- **Confirmed in the game — interactive object state change** (wheel `MOBNAME_WHEEL`, NEWWORLD): state 0→1 set by the engine and held; the linked mover `EVT_VINOKELLEREI_MOVER` changed state 2→1→0. **Not confirmed:** whether the motion comes from the `on_state_change` script, and NPC use. See [CHANGELOG.en.md](../CHANGELOG.en.md), 2026-12-13.
- **Confirmed in the game — particle emission after a trigger** (`STARGATE_EDGES.PFX`, NEWWORLD): the instance exists before the call; after `pfx_trigger` the particle count rises 35→545 in 6 s. **Not confirmed:** ambient sound (`OW_CROW`: `soundIsRunning` 0 with `start_on` 1) and the radius and volume discrepancy between offline and engine. See [CHANGELOG.en.md](../CHANGELOG.en.md), 2026-12-13.
- **Confirmed in the game** (test copy; `Invoke-Stage2Experiment.ps1`, 74 checks PASS): orientation convention, hierarchy, subtree copy, read of light range, sound, trigger, mover `stay_open_time`, cutscene camera and interactive object fields. This is **reading** of properties, not a functional test of behaviour.
- **Confirmed in the game** (`Invoke-EditCycle.ps1`): a full edit cycle for NEWWORLD, OLDWORLD and ADDONWORLD — move, rename and reposition, add a VOb with an existing visual, `show_visual`, add and remove an object, WayNet; BIN_SAFE save and read in the original engine. Open: Y offset of a WayNet point (hypothesis: point below the floor).
- **Confirmed in the game — cutscene camera playback start** (`TIMEDEMO`, NEWWORLD): `started` 0→1, `csTime` rises monotonically (0.2→10.9 s in 12 s). The camera follows the keyframe path but lags in time (hypothesis: a different playback clock). **Not confirmed:** timing agreement of the position and playback to the end (30 s). See [CHANGELOG.en.md](../CHANGELOG.en.md), 2026-12-13.
- **Confirmed in the game — trigger signal to target** (`EVT_DOOR_PALSECRETCHAMBERTRIGGER` → mover `EVT_DOOR_PALSECRETCHAMBER`): target goes 2→1→0. The runtime activation counter `countCanBeActivated` 1→0 and the re-activation lock are confirmed in the second run. See [CHANGELOG.en.md](../CHANGELOG.en.md), 2026-12-13.
- **Confirmed in the game — mover motion** (`EVT_XARDAS_SECRET_01`, NEWWORLD copy; `Invoke-MoverFunctionalTest.ps1`): after `mover_trigger` state 2→1 (opening), keyframe 0→1 in about 11 s, then state 0 (open). See [CHANGELOG.en.md](../CHANGELOG.en.md), 2026-12-13.
- **Light behaviour test** (`scripts/native/Invoke-LightFunctionalTest.ps1`, `on=false` on `MYLIGHT`): the change is confirmed in the save file, but the **image result is inconclusive** — the noise between base screenshots exceeds the difference after switching the light off (two runs, see [CHANGELOG.en.md](../CHANGELOG.en.md), 2026-12-13). To investigate: screenshot stability.
- **Not done:** the other functional in-game tests: trigger activation, mover motion between keyframes, cutscene camera playback, sound, particle effects, interactions.
- Missing declarations (fog, particle controller, mover controller, camera keyframes, light static flags): see [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) (Polish only; English mirror pending).

**Stage 3 — world preview for AI agents (partial)**
- **Confirmed in the game** (test copy, 1600×900; stage-3 experiment, 39/39 PASS, run 194905): camera control, projection (`project`), picking (`pick`), raycast, bounding box and its screen projection, pick visibility in the grid `pick_grid`, clean image after `screen_clear`. Image mapping: horizontal scale 0.9 (capture buffer 1440×900), errors 3.36–5.95 px — **one pose only, unoccluded, one resolution**.
- **Not done:** one command returning the image, camera parameters, the object list with identifiers and bounding boxes; stable identifiers independent of names; full separation of render visibility from raycast hits; automatic camera placement near an object; model preview before placement; verification of the mapping at several poses and resolutions.

**Stage 4 — geometry and compilation (not started)**
- Confirmed: unchanged mesh and BSP keep their bytes on save (ZenKit patch `0007`, `mesh_preserved`); changes to materials and UV are saved in `binsafe` (`scenario_mesh_edits.py` in the game), and saving a changed mesh as `ascii` or `binary` is refused (`mesh_reserialization_blocked`).
- Not done: repair of MeshAndBsp serialisation when the mesh changes, explanation of `b020`, BSP and lighting compilation through ZenGin functions.

**Stage 5 — practical environment (not started, with ready parts)**
- Ready: 126 offline commands and 38 native plugin commands (`zenbridge-plugin`); `scripts/native/` harness with modal-window handling.
- Not done: unified agent interface over the offline and native backends, resources (TEX, MDS/MDL, MRM, PFX), mods and VDF, spawn and NPCs, portable package (`dist/` not built), reference location-editing cycle with verification after save.

**Disk space:** last measurement 3.97 GB free on C: (below the 5 GB warning in AGENTS.en.md; above the 2 GB suspension threshold). Measure again before large operations.

## History

The Polish file keeps the full history: the state after the cloud stage (2026-12-12), the preparation state (2026-12-11) and the readiness assessment of that date.
