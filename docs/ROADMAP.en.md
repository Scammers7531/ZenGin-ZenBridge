# Technical backlog (ROADMAP)

[Wersja polska](ROADMAP.md) — the Polish version is authoritative.

> Status 2026-12-13: the task queue below is binding and follows [GOAL.en.md](../GOAL.en.md) (stages 1–5). The 2026-12-11 plan is kept as history at the end of this file. Earlier offline-backend stages 4–11 (cloud, 2026-12-12): [QUEUE_PL.md](QUEUE_PL.md) (Polish).

## Owner decisions

- **2026-12-17, disk space:** consent to delete duplicated world copies and reproducible output of finished tests, to convert TGA screenshots to PNG after verification, and to use a minimal test copy of the game. Out of scope: the original installation, source code, unsaved changes, research material, test evidence, Codex, system files, build tools. Standing rules: AGENTS.en.md, disk space management, point 13.

## Integration status (2026-12-16)

The integration stage ordered by the owner on 2026-12-16 (one program with a GUI and an agent interface) is done; see [APP.en.md](APP.en.md) and [PROJECT_STATUS.en.md](PROJECT_STATUS.en.md). Next stages, named by the owner as separate tasks: geometry compilation and portals, preserving unknown fields, an extended image-analysis system.

## Agent API stage status (2026-12-16)

The stage ordered by the owner on 2026-12-16 (complete API, world perception, syncing without a full reload) is done in the program described in [APP.en.md](APP.en.md). It covers items A1–A6 below at the program level (`observe`, `object_visibility`, `frame_view`, `preview_model`, `evaluate_placement`, mapping at three resolutions) and C1–C2. The A and C entries keep the history of the work on the plugin alone.

## Task queue (binding from 2026-12-13)

Order follows the owner's instruction of 2026-12-13. Stage numbering follows [GOAL.en.md](../GOAL.en.md) section 6. Each task ends with a [CHANGELOG.en.md](../CHANGELOG.en.md) entry, an update to [PROJECT_STATUS.md](PROJECT_STATUS.md) and evidence per [AGENTS.en.md](../AGENTS.en.md). After a task is finished, the agent moves on to the next one.

> **State 2026-12-22.** The `[~]` entries in sections A–D keep the history of the work on the plugin alone, with "Open" as of the entry date. A1–A6, C1–C3 and D1–D3 are done in the program; evidence: section 4 of the [audit](V1_AUDIT_2026-12-20.en.md) and [RC_REPORT.en.md](RC_REPORT.en.md). Research details that do not block 1.0 remain unexplained: deep subtrees in the engine (B9), the meaning of the fog `range_center` (B10) and the sound radius of `OW_CROW` (B11).

### A. World preview for AI agents (stage 3) — completion
- [~] A1. The `preview` command returns a frame and a list of VObs with projected screen position, world position and bounding box (CHANGELOG 2026-12-14). Mapping consistent at one point (`pick`). Open: resolution scale 1600×900 vs 1440×900 (A6), no visibility field (A3), stable IDs (A2).
- [~] A2. Stable object identifiers independent of names. Owner decision (2026-12-14): **a helper table beside the world** (`<world>.zbids.json`), without changing the ZEN format. Implemented in the offline backend and checked (CHANGELOG 2026-12-14): renaming and moving keep the identifier; duplicate names at different positions keep theirs; two objects with the same name and position do not get the old identifiers (23,276 of 23,294 NEWWORLD objects keep their identifier after save and reopen). Hierarchy: children with the same name and position under different parents keep their identifiers (test `Invoke-HierarchyIdTest.ps1`). Reparenting after save and reopen: a child moved from P1 to P2 keeps its identifier and both parents keep theirs (test `Invoke-ReparentIdTest.ps1`, 2026-12-14). Not yet: integration with the native engine.
- [~] A3. Distinguishing visibility from raycast hits: `preview` reports `visible`/`occluder` (camera → object centre); matches `pick` 24/24 (CHANGELOG 2026-12-14). Pixel-based visibility (2026-12-14, `scripts/native/Measure-PixelOwnership.ps1`, threshold 200 px above noise): agreement with raycast 8/11. Disagreements: two large objects (`tree_index 19757`, `19756`) are occluded per raycast but uncover 71 k and 54 k px (raycast hits collision geometry not drawn in the image); one object (`21026`) is visible per raycast but uncovers only 113 px against 1361 px noise. Caveat: hiding a large object can change lighting and shadows, which the measurement does not separate. Open: resolving visibility from pixels inside `preview` (without manual hiding), stable mapping by ID (A2), lights without a visual.
- [~] A4. Automatic object framing: `cam_pose <name> <azimuth> <elevation> <distance>` (plugin) places the camera around the bounding-box centre, computed through the object's orientation. `scripts/native/Invoke-AutoFrame.ps1` tries 8 directions × 2 elevations × 4 distances, rejects views blocked by geometry, confirms by pixels and checks occlusion (15 samples projected from the camera, rejected above 25%). No view = `no_unoccluded_view`. Checked on the image: the chest (6/12), the NPC in the tunnel (12/12), a table in a house (5/12, `S3_FRAME.ZEN`) — good frames. Rotated objects (the table rotated about 48° around the vertical; the stone rotated on all axes): table unchanged choice; outdoor stone 0/12 with `no_unoccluded_view` — the negative case works. Open: a fully occluded object (no scenario found yet), framing of large objects in open terrain (the stone needs a view outside the clutter).
- [~] A5. Model preview before placement: `model_preview` (offline backend, read-only) returns the MRM bbox after rotation and translation, vertex count, missing textures, collisions with VObs (only those with collision enabled), polygons and ground. Verified in the engine: the spot (30232, 5191.4, −15023) in `S3_FRAME.ZEN` is `ready=true`; a table placed there in the test copy `S3_PLACE.ZEN` matches `vob_bbox` (≤ 0.01) and is framed without sinking into the floor (`build/auto-frame/20261214-172302`). Open: image preview without placing the object, character models (MDM/MDL) without a bbox.
- [x] A6. Image mapping checked in three resolutions and several camera poses (`scenario_agent.py`, 68/68 in the game). Original entry: one pose, 1600×900. New: viewport 1600×900 vs TGA 1440×900 — to establish whether screen coordinates must be scaled (CHANGELOG 2026-12-14).

### B. Functional object tests (stage 2)
- [x] B1. No effect detected, including with a dynamic object (oCItem `ITPO_HEALTH_01`, 8 shots per save: difference −0.21 ±0.45 brightness levels, CHANGELOG 2026-12-14); upper bound about 1 level. Closed with this caveat. Light: the `on` flag reaches the engine (archive of `vob:15741`). No effect on the image detected in three poses (difference 0.05–0.10 against noise ±0.3–0.4; CHANGELOG 2026-12-13). Hypothesis: dynamic lights do not change the lighting of world geometry. To check: a dynamic object in the frame (needs a save, so disk space).
- [x] B2. Trigger activation — confirmed in the game: runtime counter `countCanBeActivated` 1→0, re-activation lock (`next_time_triggerable` 2600), signal to target (mover 2→1→0). Reading the maximum (`numCanBeActivated`) is not the counter (CHANGELOG 2026-12-13).
- [x] B3. Mover motion between keyframes — confirmed in the game (`mover_state`, `mover_trigger`; state 2→1→0, keyframe 0→1; CHANGELOG 2026-12-13).
- [x] B4. Cutscene camera playback — start and full playback confirmed (`TIMEDEMO`, 0–30 s): the camera position is a Hermite spline through the keyframes on the `act_time_cam` clock, mean error 0.04 units, max 0.11 units (CHANGELOG 2026-12-13).
- [x] B5. Sounds and particle effects (PFX) — PFX emission after a trigger (35→545 particles in 6 s); ambient sound plays within the player's range (`OW_WINDCAVE3`: `is_running` 1 in 8 samples); not playing outside the range. Stopping the effect (`kill_when_done`) not tested (CHANGELOG 2026-12-13).
- [~] B6. NPC usage: the original worlds store no `oCNpc` in ZEN (type filter: 0); a Daedalus script inserts NPCs (`Wld_InsertNpc`). Earlier an `oCNpc` saved to ZEN made the engine exit (`Invoke-NpcTest.ps1`); the cause (savegame field layout) was fixed on 2026-12-22 and it works in the game (`scenario_npc_zen.py` 21/21). Works on default ranges (`Invoke-NpcSpawnTest.ps1`, 2 of 2): `hero_teleport` (`oCNpc::ResetPos`), a queue entry (`InsertInList`), NPC `BAU_901_BAUER` at `TOT`. Persistence (`Invoke-NpcListTest.ps1`, two opens in separate processes): a spawn list `<world>.zbnpc.json` beside the ZEN inserts the NPC on each open; the ZEN file does not change. Open: the NPC's behaviour in the game, judging body and textures, replacing the queue entry, lists with several NPCs.
- [x] B7. General property read through the engine's archive mechanism — `vob_archive_at` (zCArchiverGeneric, ASCII_PROPS) returns properties matching offline for a light (range 250 and 350, position within 4·10⁻⁵ units), a sound (radius 3000, volume 80) and a cutscene camera (totalTime 30). Coverage of all classes: stage 5 (CHANGELOG 2026-12-13).
- [x] B8. Object rotation and orientation in the engine (stage 2, point 1) — offline `rotate_object` (90° around Y) matches the `trafoOSToWSRot` read from the engine archive (difference 0; `Invoke-RotationFunctionalTest.ps1`; CHANGELOG 2026-12-13).
- [~] B9. VOb hierarchy (stage 2, point 2) — confirmed in the engine: reparenting of one child (parent and position), subtree copy (root), prefab (root and range). Open: child positions in the engine, subtrees with several children.
- [~] B10. Zones (stage 2, point 3) — `zCZoneZFog` `range_center`: written offline and read in the engine (`fogRangeCenter`); changing the range changes the frame luminance by 4.7 levels (noise negligible), direction to be explained. `oCZoneMusic` (vob:46) and `zCZoneVobFarPlane` (vob:1687): values match offline and in the engine; image effect not assessed. Open: the meaning of `range_center`.
- [~] B11. Points 4–5 in the engine (2026-12-14): trigger and PFX match the write. Sound: the engine does not load `sndRadius`/`sndVolume` from the file for `OW_CROW` (2500/100 in the engine, 3000/80 in the file; the engine archive confirms). Open: whether this applies to all sound VObs (CHANGELOG 2026-12-14).

### C. Practical agent interface (stage 5)
- [~] C1. One interface for the offline and native backends. Done (2026-12-14): reopening a world in the same game process without a restart (`open S3_FRAME.ZEN` → `open S3_FURN.ZEN`: the old world is gone, the new one is visible, the engine runs). Open: NPC and hero state after a reload, offline → native sync after every edit, one interface for both backends.
- [x] C2. Automatic start, opening a world and executing operations: done by the program and used by every in-game scenario (`scenario_agent.py`, `scenario_modder.py`).
- [~] C3. A reference complete location-editing cycle from image and structured data, verified after save. Stage 1 (2026-12-14): a table, light, sound, start point, trigger and mover (`Prepare-FurnishTest.ps1`); the trigger's `target` is the mover (matches offline after save and reopen); all five keep identifier, type and position after save; in the engine (`Invoke-FurnishEngineCheck.ps1`) each is found by position with the right class; the frame shows the table. Stage 2 (2026-12-14): the spot is chosen from data by `scripts/offline/Find-PlacementSpot.ps1` (grid around the anchor, `model_preview` readiness: 1 of 49 candidates, nearest ready spot); it is the same spot as the earlier manual choice (sparse grid, step 200, one hit). Open: denser grid and judging the spot from the image, linking the trigger in the engine, save and reopen of the whole location in the engine, not only a test copy.

### D. Geometry and compilation (stage 4)
- [~] D1. Repair MeshAndBsp serialisation when the mesh changes. Writing without a geometry change matches the original in every chunk length and block size, passes BIN_SAFE and opens in the engine (CHANGELOG 2026-12-14). Open: re-serialising an edited geometry; padding in `Date` (0xB000) and lightmap texture order (0xB026) differ.
- [~] D2. Explain the ZenKit warning `Mesh … b020` (MATERIAL chunk). Cause found and patched (patches 0008 and 0010). Open: confirm the warning disappears in zkprobe with the current patch set.
- [~] D3. Compile world, BSP and lighting through the original ZenGin functions. Static lighting at `hi` quality: the save from `save_world_compiled` has a `MeshAndBsp` block of 12,830,376 B against 12,848,028 B in the original (0.14% difference), passes BIN_SAFE, opens in the original engine and renders correctly. Geometry to OBJ: `export_mesh_obj` works (48,332 vertices, 86,927 faces). Level-geometry round trip: the engine does not load `zCVobLevelCompo` VOBs from a compiled world. An uncompiled world saved by the engine (`save_world`) cannot be opened by the offline backend (`world_parse_failed`), so a level VOB cannot be added offline. Open: reading uncompiled worlds in ZenKit (no MeshAndBsp block), or adding the level VOB in the engine; lightmap values against the original.

- [x] D4. G-10 regional light compilation: confirmed in the game 2026-12-20 (0.0 outside the region; the inside matches the full compile within noise; no leak over 30 repetitions; save and reopen). Not faster than a full compile. See CHANGELOG 2026-12-20.

### E. Closing stage 1 and portability (stages 1, 5)
- [x] E1. Full offline test run again after the default format change to BIN_SAFE — 99/99, 43,060/43,060 assertions (static check; CHANGELOG 2026-12-13).
- [x] E2. Portable package (`scripts/package-portable-app.py`) built and tested in isolation (22/22) and with a real installation (20/20, with `-Recreate`), 2026-12-26 ([RC_REPORT.en.md](RC_REPORT.en.md)).
- [x] E3. Spacer II matrix (PL and EN) updated with the results of stages 2–3.

### Consent and owner decisions (from 2026-12-14)
- Consent: regular ordinary push to the branch `claude/project-thread-yuynq2` within GOAL.en.md. No push to `main`, no force push, no tags, releases or PRs without separate consent. Pushed the existing commits (`b86011e..14ea57d`).
- A2 decision: a helper table beside the world (see the A2 item above).
- **Disk (2026-12-20, state after the audit):** 5,563 MB free on C: (the 5 GB minimum from the task is reached; details in CHANGELOG). Reaching 8–10 GB needs owner decisions, one combined question: (1) will you delete `DO_USUNIECIA\install-test-game-copy-20261220` by hand (1.22 GB; the safety guard blocks its removal, the agent does not bypass it)? (2) do you agree to `powercfg /h off` (hiberfil.sys 1.56 GB; needs administrator rights and disables hibernation)? (3) may the Codex cache `.cache\codex-runtimes` (1.2 GB, regenerable, outside the ZenBridge artifact scope) be cleared? `SoftwareDistribution` (1.2 GB) and `Package Cache` (0.54 GB) need administrator rights. Asked once.

### Outside the queue (owner decision required)
- Language, build system, licence and installer — see [DECISIONS.en.md](DECISIONS.en.md) (GOAL.en.md section 5).

## History: direction plan from 2026-12-11

**Direction plan, not a schedule.** Order and scope require owner approval. General direction: [PROJECT.en.md](../PROJECT.en.md). Current state: [PROJECT_STATUS.md](PROJECT_STATUS.md).

### History, stage 0 — environment preparation (complete)

- [x] Project layout, repository, PL/EN language policy.
- [x] Byte-identical Gothic II 2.6 test copy.
- [x] Local copies of reference projects and Gothic/Union API.
- [x] Shared x86/x64 toolchain verified (`scripts/verify-toolchain.ps1`).
- [x] Direction docs, agent rules, safety, dependencies, portability.
- [x] Full ZEN worlds in `sandbox/worlds/` (GothicVDFS 2.6; SHA-256 and provenance).
- [ ] ~~G2MDK in a test copy~~ — not needed for world extraction; returns with Spacer tests.

### History, stage 1 — audit (plan of 2026-12-11)

- [x] ZEN variants: full worlds BIN_SAFE, prefabs ASCII.
- [x] ZenKit: reading confirmed on 6 worlds; writing lossy (see [research](research/2026-12-11-zenkit-worlds.en.md)).
- [x] Independent BIN_SAFE reader (`research/zenkit-probe/bsdump`) cross-checked with ZenKit.
- [x] ZenKit / Union API / Spacer.NET comparison and recommendation ([ARCHITECTURE.md](ARCHITECTURE.md)).
- [ ] Verify round-trip outputs in Spacer and the game on a separate copy (needs approval).
- [ ] ZenKit ASCII/BINARY writing and mod worlds (optional).

### History, stage 2 — owner decision

- [ ] Choose architecture, language, build system and license; record in [DECISIONS.md](DECISIONS.md).
- [ ] Approve dependencies and add them to `THIRD_PARTY_NOTICES.md`.

### History, stage 3 — read-only analysis (plan of 2026-12-11)

- [ ] ZenBridge skeleton (x64 CLI, JSON output), ZenKit pinned as a dependency.
- [ ] World reading, structure export, VOb queries, statistics.
- [ ] Automated tests on copies of real worlds.

### History, stage 4 — validation and comparison

- [ ] Structure, reference, WayNet and engine-version validation.
- [ ] Diff of two worlds.

### History, stage 5 — safe editing

- [ ] Requirements from [SAFETY.en.md](SAFETY.en.md): backup, separate output, report, verification, rollback.
- [ ] Own lossless archive-level writer (unchanged parts copied byte for byte) instead of `World::save()`.
- [ ] Basic VOb operations; write→read test preserving unchanged data.
- [ ] Check output in Spacer and in game on the test copy (with approval).

### History, stage 6 and later

- Extended editing (WayNet, special classes), bulk operations, fragment import/export.
- Optional engine back end (Union, x86) for world/light compilation and geometry.
- Distribution without a compiler, user docs, compatibility tests; optional DevBridge cooperation.

## After 1.0

- **1.5 WorldBuilder:** separate branch `development/1.5-worldbuilder`, [roadmap](worldbuilder/ROADMAP.en.md).
