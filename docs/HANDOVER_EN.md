# ZenBridge handover document (offline backend)

> **Historical document.** It describes an earlier stage of the project and is not a current guide. Current state: [README](../README.en.md), [PROJECT_STATUS.en.md](PROJECT_STATUS.en.md), [APP.en.md](APP.en.md).

[Polish version](HANDOVER_PL.md) — the Polish version is authoritative; this is a faithful but compact translation.

State: end of the cloud stage, 2026-12-12. Branch: `claude/project-thread-eq9gdp`. The exact final commit and the Windows package are named in the final report and in `REVISION.txt` inside the package. This document lets the next AI agent (or human) continue **without access to earlier conversations**; the repository is the only source of continuity. Read [AGENTS.en.md](../AGENTS.en.md), [PROJECT_VISION.md](PROJECT_VISION.md) (Polish) and [SAFETY.en.md](SAFETY.en.md) first.

Reliability labels: **confirmed** (result on real Gothic data, or CI/ASan on synthetic data — always say which), **static test**, **hypothesis**. No label means not confirmed.

## 1. State in one paragraph

ZenBridge is meant to be an independent Gothic II NK world editor driven programmatically by AI agents (1.0 criterion: full functional equivalence with Spacer II, GUI not required; Spacer II is the minimum, not the maximum). The cloud stage produced the **offline backend**: `zenbridge-offline` (C++20, ZenKit) with a JSON interface (126 commands), sessions, editing with undo/redo, analysis, experimental saving and change sets. **The native backend (3D view through ZenGin, camera, screenshots) is not part of this branch**; the local agent develops it on separate branches. **1.0 has not been announced** and is not near: world saving is not confirmed on real worlds (§9) and the Spacer II parity matrix has many gaps (§10).

## 2. Architecture

```
AI agent ──JSON (stdin/stdout or one request as argument)──► zenbridge-offline (supervisor)
                                                              │ JSON Lines
                                                              ▼
                                                  worker process (world, sessions, edits)
                                                              │ child processes with time/memory limits
                                                              ▼
                      isolated ZEN read · save verification · Daedalus VM (ZenKit)
```

- `src/offline/` (~10.6k lines): `cli_main.cc`, `command_api.*` (registry of 126 commands, schemas, `batch`, `journal`/`replay`), `world_session.*` (queries, edits, undo/redo, save, analysis), `world_changeset.cc`, `world_navigation.cc`, `class_properties.*` (typed properties of ~30 VOb classes), `vob_types.*` (factory for 44 classes), `fingerprint.*`, `waynet_analysis.*`, `asset_catalog.*`, `script_catalog.*`, `model_import.*` (OBJ→MSH, procedural models), `backend.*` (`IBackend`, conformance, `compare_backends`), `process.*`.
- **Isolation:** the parser can hang or crash on hostile files (confirmed on truncated ZEN files). The CLI is therefore supervisor + worker: a crash or timeout yields a JSON error (`worker_crashed`, `worker_timeout`) and a fresh worker starts on the next request; session ids carry a process epoch (`ses_<epoch>_N`) and stale ids give `unknown_session` with `stale_session`. World opening and save verification run in child processes with time and memory limits.
- **Sessions and edits:** editing only after `begin_edit`; each bulk command is one undo step; `batch` with `atomic=true` rolls back on error, `dry_run=true` reports and rolls back. Non-undoable commands (saves, exports, mounting) are rejected in atomic batches (`kNotUndoable` in `command_api.cc`).
- **Saving:** `save_experimental` writes only to a NEW file via a temp file, mandatory backup of the source, validation before saving, re-read in a child process and fingerprint comparison, rename only on match. Off by default (`enabled=true`).
- **Backend contract:** [NATIVE_BACKEND_CONTRACT.en.md](NATIVE_BACKEND_CONTRACT.en.md), [NATIVE_INTEGRATION.en.md](NATIVE_INTEGRATION.en.md), `IBackend` in `src/offline/backend.hh`.

## 3. Implemented functionality (126 commands; full list: [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md), generated)

Everything below is **tested synthetically only** (Debug: 96 test cases / ~42.4k assertions; ASan+UBSan+LSan; Linux/Windows CI) unless §9 says otherwise.

| Area | Commands (examples) |
|---|---|
| Sessions, protocol, introspection | `open_world`, `close_world`, `capabilities`, `describe_command`, `backend_info`, `batch`, `journal`, `replay`, `begin_edit`/`commit_edit`/`rollback_edit`, `undo`, `redo`, `changes` |
| Queries | `world_summary`, `find_vobs`, `get_hierarchy`, `get_object`, `find_near`, `find_in_box`, `surroundings`, `list_properties`, `find_references`, `dependency_graph`, `select` |
| VOb editing | `set_property`, `move_object`, `rotate_object`, `rotate_group`, `add_object` (44 classes), `remove_object`, `duplicate_object`, `rename_object`, `reparent_object`, `group_objects`, `copy_objects`, bulk operations, camera key frames |
| Placement, procedural | `place_on_ground`, `placement_check`, `raycast`, `find_overlaps`, `array_objects`, `scatter_objects`, `populate_region` (forests, bushes, camps) |
| WayNet | analysis, paths, `suggest_waypoints`, `navigation_analysis`, add/connect/merge/rename, export/import, freepoints |
| Geometry and materials | `geometry_summary`, `geometry_analysis`, `uv_analysis`, polygon/UV/material editing, `export_mesh_obj` (no vertex editing) |
| Lights | ZenBridge-side preset library (`light_preset_*`), JSON export/import |
| Assets | `asset_mount`, `asset_mount_game`, `asset_*`, `check_world_assets` (VDF/MOD; TEX/MRM/MDL/MDH/MDM/MAN via ZenKit) |
| Daedalus scripts | `script_load` (several DATs), `script_load_dir`, `script_list`, `script_unload`, `script_find`, `script_instance` (ZenKit VM in a child process), `check_world_scripts` |
| Validation, repair | `validate_world` (codes, `counts`, `informational`), `diagnose_world`, `repair_world` (safe repairs only by default) |
| Diff and change transfer | `compare_worlds`, fingerprint, `changeset_create`/`changeset_apply` ([CHANGESET.md](CHANGESET.md), Polish) |
| Prefabs and models | `export_prefab`, `export_region_prefab`, `import_prefab` (name prefix, conflicts), `import_obj_model` (OBJ→MSH), `generate_model` (boxes, walls with openings, stairs, ramps, cylinders) — models experimental |
| Saving | `save_experimental` (experimental, off by default; `keep_failed` for diagnosis) |
| Client and conformance | `examples/agent/zenbridge_client.py`, `run_conformance`, `compare_backends` |

## 4. Build, run, test

**From the package (no network, nothing from the cloud):** `zenbridge-offline-windows-x64.zip` contains the program, docs, examples, scripts, `source/` (sources at the revision in `REVISION.txt` + patched ZenKit + nlohmann/json) and `SHA256SUMS`. Rebuild with `build-from-source.ps1` (Windows, VS 2022) or `build-from-source.sh`. **Confirmed (synthetic CI-style run):** build and test from the unpacked `source/` with `FETCHCONTENT_FULLY_DISCONNECTED=ON` passed on Linux/GCC (Debug, 1/1 ctest); the Windows variant is the same CMake, exercised by the package CI.

**From the repository:**
```sh
git clone https://github.com/Scammers7531/ZenGin-ZenBridge && cd ZenGin-ZenBridge
git checkout claude/project-thread-eq9gdp
git config core.autocrlf false          # Windows: otherwise the ZenKit patches fail
scripts/fetch-zenkit.sh                  # ZenKit b2fb9e19 + patches/zenkit (Git Bash on Windows)
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release   # Windows: -G "Visual Studio 17 2022" -A x64
cmake --build build --parallel
ctest --test-dir build --output-on-failure       # about a minute (Debug)
python3 scripts/gen-offline-commands-doc.py      # after changing the command catalogue
```
ASan: a separate build dir with `-fsanitize=address,undefined`; run with `ASAN_OPTIONS=detect_leaks=1`. Python tests (`tests/offline/*.py`) run under CTest.

**Running:** `zenbridge-offline "{\"command\":\"capabilities\"}"` or JSON Lines on stdin. For agents: [AI_USAGE.md](AI_USAGE.md) (Polish) and `examples/agent/`.

**CI:** `.github/workflows/offline-ci.yml` (Linux GCC, Linux ASan/UBSan/LSan, Windows MSVC) and `offline-portable-windows.yml` (package; `workflow_dispatch`, `v*` tags, pushes changing packaging files). Project rule: free runners only; group changes to limit CI runs.

## 5. How an AI agent talks to the backend

- Request `{"command","params","id"?}`; response `{"ok":true,"result":…}` or `{"ok":false,"error":{"code","message","details"}}`; protocol 1.
- Capability discovery: `backend_info` and `capabilities`. Never guess commands.
- Typical flow: `open_world` → queries → `begin_edit` → edits (`dry_run`/atomic `batch` first) → `validate_world` → `commit_edit` → `save_experimental` to a NEW file → re-open and `compare_worlds`.
- Errors have stable codes (`unknown_session`, `invalid_params`, `rotation_corrupt`, `verification_failed`, `unsupported_by_backend`, `worker_crashed`, …).

## 6. Key technical decisions

| Decision | Rationale |
|---|---|
| ZenKit as the format layer with 12 patches (`patches/zenkit/`) | MIT; reads all test worlds; a custom parser would be redundant. Patches: MSVC strftime, 15 write defects, empty BSP/leaf pointers, ASCII, camera `originalPose` transposition, material `alphaFunc` written as enum (0006). |
| Save only to a new file, verify in a separate process, mandatory backup | ZenKit saving is lossy on real worlds; originals are never overwritten. |
| Saving off by default | Not confirmed on real worlds (§9). |
| Supervisor + worker | Resilience to parser hangs/crashes. |
| Pre-existing data ≠ new edits (validation) | Original Night of the Raven worlds carry rotation-matrix deviations; blocking saves for pre-existing data was a bug. See the Polish [research note](research/2026-12-12-walidacja-danych-zastanych.md). **Never normalise** original matrices. Thresholds are hypotheses. |
| WayNet self-edge = warning | Present in the original OLDWORLD; originals are not deleted automatically. |
| Change-set identity = type+name | Independent of indices and ZEN saving. |
| No ZenGin code in this branch | `src/native/` and local-agent components are out of scope. |
| ZenBridge licence | MIT ([LICENSE](../LICENSE)), owner decision. |

## 7. Dependencies, revisions, licences, own patches

| Dependency | Revision | Licence | Notes |
|---|---|---|---|
| ZenKit | `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89` (1.3.0) + 12 patches; patched tree `81b8927d735c64d91647de40981824b0b113f4b2` | MIT | `scripts/fetch-zenkit.sh`; in the package: `source/reference/ZenKit` without tests |
| nlohmann/json | `9cca280a4d0ccf0c08f47a99aa71d1b0e52f8d03` (v3.11.3) | MIT | FetchContent; in the package `source/third_party/json` (used automatically) |
| doctest | from the ZenKit submodule | MIT | tests only |
| Tools: CMake ≥ 3.20, GCC 13 / MSVC 2022, Python 3 | — | — | not distributed |

Do not use code from unlicensed projects (AST World Editor, UnionProject). See [DEPENDENCIES.en.md](DEPENDENCIES.en.md), [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## 8. Known bugs, limitations, unfinished work

1. **Save verification ends with `verification_failed` for ADDONWORLD and NEWWORLD** (local agent report, build `fc8ecbd`). Cause unknown. Diagnostics added in the final commit: the error carries `differences_by_field`, `total_differences`, the first 50 differences with object type/name, and `keep_failed=true` keeps the file as `<output>.verification_failed`. **Next agent's first step:** repeat the save of these two worlds with `keep_failed=true` on the current package and read the histogram.
2. `check_world_scripts` reported 100% missing after loading 7 DAT files. **Hypothesis:** in `fc8ecbd` each `script_load` replaced the previous catalogue; later commits accumulate catalogues (synthetic test). Not confirmed on real DATs.
3. Saving is not confirmed in Spacer/game; ZenKit drops unknown VOb classes with their subtree (guard `unknown_classes_would_be_lost`); no BSP/light compilation; no world-mesh vertex editing.
4. `generate_model`/`import_obj_model`: the MSH passes ZenKit reading (the former "1 bytes overflowed in section b020" log came from ZenKit's writer and is fixed by patch 0010); in the game it works as the shape of a particle effect, while an ordinary object needs MRM (2026-12-24). MRM, animations, TEX↔TGA, PFX from `.DAT` are not implemented.
5. `asset_mount_game` mount order reflects a hypothesis about the engine.
6. Rotation thresholds (`rotation_corrupt`, 1e-3, +1e-4) are hypotheses; wanted data: `informational.rotation_drift.max_deviation`.
7. Performance: `changeset_create` of two 50k-VOb worlds ≈ 10 s in Debug (JSON serialisation); other operations < 2 s. No long-session/memory tests beyond edit/undo cycles.
8. ASCII save: patch 0004, synthetic data only.
9. English documents are condensed translations; Polish prevails.

## 9. Confirmed on real worlds vs synthetic only

**Confirmed on real Gothic II NK worlds** (sources: local agent reports on `claude/project-thread-qyf0co`, research of 2026-12-11): ZenKit reads 6/6 full worlds; `zenbridge-offline` opens OLDWORLD/ADDONWORLD/NEWWORLD copies; validation on `fc8ecbd` gave 58/235/211 matrix errors (original data), after the fix 1/0/0 (the OLDWORLD WayNet self-edge, now a warning); editing 3 objects works on all three; asset resolution 252/255, 309/321, 369/383 (12 archives mounted, extension heuristics); unpatched ZenKit saving is lossy.

**Synthetic only (CI/ASan):** everything else, including saving (apart from the negative evidence above), undo/redo, change sets, WayNet, navigation, prefabs, models, Daedalus, performance, the Windows package (built and smoke-tested in CI; running it by the local agent is pending).

**Never checked:** opening saved output in Spacer/Gothic, MSH compatibility with the engine, mods beyond NK.

## 10. Spacer II parity matrix

Full: [SPACER_PARITY_MATRIX.en.md](SPACER_PARITY_MATRIX.en.md) (25 areas; the function list comes from SpacerNET_Union `Extern_*` exports — a **hypothesis** that it covers Spacer II). After stage 11: **O** (offline, synthetic) 10 · **C** (partial) 11 · **N** (needs the engine) 3 · **B** (blocked) 1. "O" does not mean Gothic compatibility. True gaps versus Spacer II are unknown until Spacer II documentation is reviewed and tested locally.

## 11. Prioritised work towards 1.0

1. **Saving on real worlds:** diagnose `verification_failed` (§8.1), then save → re-read → `compare_worlds` → open in Spacer/Gothic (test copies only). Only confirmed saving may stop being "experimental".
2. Re-run acceptance on the package (`script_load_dir`, `asset_mount_game`); collect `rotation_drift`; tune thresholds.
3. Native integration ([INTEGRATION_BRANCHES.en.md](INTEGRATION_BRANCHES.en.md)): common response contract, ids, `backend_info`; 3D view, camera, screenshots, picking.
4. Review Spacer II (G2MDK docs, local install); complete the matrix; implement offline gaps.
5. World compilation (BSP/lights) through the engine; geometry editing; compiled-world saving.
6. Assets: TEX↔TGA, materials, MDS/MDL/MAN, PFX definitions from `.DAT`, MRM; verify MSH in game.
7. Unknown VOb classes on save; mods.
8. Spawn/NPC (Daedalus + engine externals).
9. Long-session and memory tests; faster JSON serialisation for very large worlds.
10. Installer/release (owner decisions), full English docs.

## 12. Taking over without access to earlier conversations

1. Read in order: [AGENTS.en.md](../AGENTS.en.md) → [PROJECT.en.md](../PROJECT.en.md) → vision ([PROJECT_VISION.md](PROJECT_VISION.md)) → this document → [DECISIONS.md](DECISIONS.md) → [SAFETY.en.md](SAFETY.en.md) → [INTEGRATION_BRANCHES.en.md](INTEGRATION_BRANCHES.en.md) → [AI_USAGE.md](AI_USAGE.md) → [QUEUE_PL.md](QUEUE_PL.md) → [CHANGELOG.en.md](../CHANGELOG.en.md).
2. Check `git status`, `git log`, remote branches. Do not rewrite history; no force push; do not modify `main` without the owner's approval (Jan, `Scammers7531`).
3. Build and run the tests (§4). Expected: Debug 96/96 cases. Fix failures first.
4. Start with §8.1 and §11.1. Local real-world test results have top priority.
5. Standing rules: never modify original worlds (save to new files only; work on copies in `sandbox/`); do not publish game data, secrets or binaries other than our own package; do not use unlicensed code; do not announce 1.0; label every claim; never treat a function as Gothic-compatible on synthetic tests alone; never auto-normalise original matrices; never auto-delete original data.
6. Pitfalls: C++20 range-for over a temporary JSON (`f()["x"]`) dangles — bind to a local first (ASan caught it three times); avoid `near`/`far` identifiers on Windows; do not commit build dirs; regenerate `COMMANDS_OFFLINE.md` after catalogue changes; commit messages in English, author only the approved GitHub noreply address, no model-identifying trailers.
7. When done, update this document, [QUEUE_PL.md](QUEUE_PL.md), both changelogs and the parity matrix.

## 13. Cloud-stage statistics (offline)

96 commits on the branch since `682f997` (2026-12-11 → 2026-12-12), 75 files changed, ~17.5k lines added (`src`: ~10.7k; tests: 3.7k lines in `offline_tests.cc`), 126 commands, 96 test cases (~42.4k assertions); stages 4–11 are recorded in [QUEUE_PL.md](QUEUE_PL.md).

## 14. State at the end of 2026-12-12 and how to resume (English summary)

The Polish document [HANDOVER_PL.md](HANDOVER_PL.md) §8, §9 and §14 is binding; this is a summary.

- Branch `claude/project-thread-yuynq2` (integration branch; `main` untouched). Latest commits: `a2aca6a` (ZenKit patch 0006 for `alphaFunc`, diagnostics), `1815fdb` (native regression docs), `ab415c9` (`freeze_world`, WIP), `880c806` (native regression scripts).
- Save (stage 6): NEWWORLD and ADDONWORLD pass re-read verification with no differences after patch 0006. Not confirmed: byte equality (outputs are smaller than the originals), `dataRaw`, opening in the game. OLDWORLD fails verification on one mover property (`lerp_mode`, value 132198264 in the source, outside the `MoverLerpType` range); the writer blocks the save as designed. A decision on format (BINSAFE) or normalization is open.
- Native backend (stage 5): the procedure runs on OLDWORLD and NEWWORLD; object presence was judged by hand on screenshots. The image metric is unconfirmed (the no-object control does not match on NEWWORLD). `freeze_world` pauses only `oCWorldTimer::Timer`, not a full freeze. The plugin does not report the VOb bounding box.
- Unresolved: the BINSAFE variant of the `alphaFunc` round-trip test throws `bad_alloc` (cause not investigated; the test covers BINARY only).
- Resume in a local Claude Code session: follow the steps in HANDOVER_PL.md §14 (checkout the branch, run `New-LocalPython.ps1`, rebuild and run `ctest`, then the save and regression scripts on local copies only).

## 18. Stage 2 (batches 1 and 2), status 2026-12-13

Mirror of HANDOVER_PL.md §18 (the Polish text is authoritative).

**Confirmed in the engine** (Gothic II NK, test copy, one NEWWORLD save with test objects, BIN_SAFE, re-read and `vob_info`; result `build/stage2/20261213-165056/result.json`, 74 checks PASS; script `scripts/native/Invoke-Stage2Experiment.ps1`):
- Rotation (`rotate_object`, two composed rotations): the engine's `Right`, `Up`, `At` vectors match columns 0, 1, 2 of the 3x3 matrix the backend writes (column j = `rotation[j]`, `rotation[3+j]`, `rotation[6+j]`). The row convention gives 7 mismatches; the column convention none.
- Hierarchy (`add_object` with `parent_id`): engine parent matches; the stored position is the engine's world position (difference <= 0.0005, from the engine's 3-decimal output).
- Reparent (`reparent_object`): world position unchanged, engine parent = new parent.
- Subtree copy (`duplicate_object`): the child copy has the copied parent; the whole subtree shifts by the offset; the original is unchanged.
- Light (`zCVobLight`): range 777 read back. Sound (`zCVobSound`): name and radius.
- Trigger (`zCTrigger`), mover (`zCMover`), cutscene camera (`zCCSCamera`), interactive object (`oCMobInter`): fields read back and matched.

**Finding:** `duplicate_object` keeps the source name (confirmed offline). The test renames copies after duplication because `vob_info` finds the first VOb with a given name. Decision pending: unique names for copies.

**Not confirmed in the engine** (no declarations in the Gothic API Addon headers): fog zone and far-plane zone, particle effect controller (`zCPFController`), mover controller (`VMoverController`), camera trajectory frames (list not read), static/dynamic light flags, `VSoundDaytime`, zone music (partly). Offline save and re-read work for these, but that is not engine confirmation.

**Next step:** owner decision on reading classes without declarations (manual offsets from binary analysis, or extended headers). Stage 3 (agent world preview) not started.

## 19. Stage 3 (view, projection, picking, raycast, bounding box), status 2026-12-13

**Confirmed in the engine** (Gothic II NK, test copy, one NEWWORLD save with four test VObs; result `build/stage3/20261213-191107/result.json`, 39 checks: 38 PASS, 1 FAIL; script `scripts/native/Invoke-Stage3Experiment.ps1`):
- **Free camera**: `cam_own` (own sleeping camera VOb without AI, pattern from AST-World-Editor) + `cam_look` + `cam_info`; the position matches the request (difference 0.00004). Without `cam_own` the game moves the camera between commands.
- **World to screen projection**: `project` transforms the point with `camMatrix` (camera space) before `zCCamera::Project`. A point on the view axis lands at the viewport centre (800, 450). Source: the `GetProjection` helper in `z3d.h`.
- **Picking a pixel**: `pick` returns the correct VOb for each of the four test objects (projection and picking agree).
- **Raycast against geometry and VObs**: `raycast` with flags `164` (VOB_BBOX, STAT_POLY, POLY_NORMAL) hits the correct VOb (distance 362–380). The length of the direction vector is the ray range.
- **Bounding box**: `vob_bbox` gives eight corners in the world; the VOb centre lies inside the box; the projected corners form a screen rectangle that contains the projected centre (4 objects).
- **Clean image**: `suppress_menu` alone is not enough; the menu and HUD are screen views, so `screen_clear` is needed. The screenshot (`build/stage3/20261213-175339/shot.png`) shows the world without menu or overlays.
- **Screenshot stability**: `shot` renders two frames before copying the front buffer; the noise between unchanged screenshots is 0 px.
- **Visibility by picking** (`pick_grid`, 57600 samples): counts VObs hit by the grid. This is not render visibility (see below).

**Image to projection mapping: confirmed** in an unoccluded pose (`docs/NATIVE_REGRESSION.en.md`, “Image-to-projection mapping for stage 3”): horizontal scale 1440/1600 (0.9), centre error 3–6 px, four objects; run 194905, 39/39 PASS.

**Previous state (closed):**
- **Image to projection mapping** (`image_projection_mapping`): in the test pose the stage 3 objects do not change the screenshot (ON−OFF ≈ 0 px), although picking and raycast hit them. The render control (`docs/NATIVE_REGRESSION.en.md`, section “Render control”): the same own camera VOb and the same add paths draw objects in another pose (door 37038 px, torch 1807 px against noise up to 281 px). In the stage 3 pose a large dark mass covers the projection point in the centre, even at 150 units. Most likely cause: occlusion. The mass is not identified. The sector hypothesis is not needed to explain the data but is not excluded.

**Technical findings** (to keep):
- `zCCamera::Project` takes a point in camera space; the output is viewport pixel coordinates.
- A VOb loaded from the file and moved with `SetPositionWorld` stayed in its original sector; it was not drawn once moved outside it (hypothesis, not confirmed).
- `vob_add_named` (new VOb with the source visual, added to the world): VObs added by `vob_in_front` in the regression were drawn; the reason for the difference is not established.
- The stored position after `vob_place` does not always equal the requested one (differences of tens of units with physics); the test reads back with `vob_info`.

**Duplicate_object (closing the Stage 2 finding):** the default keeps names unchanged; the `unique`, `prefix`, `map` and `remap_references` options are implemented in `src/offline/world_session.cc` and `command_api.cc`; test `duplicate_object naming modes and reference remapping inside the copied subtree`; full offline suite 99/99 PASS (43060 assertions). Described in `docs/COMMANDS_OFFLINE.md` (Polish only).

**Disk:** free space on C: is below 5 GB (4.38 GB) after deleting 24 saves and 49 screenshots from working runs (through `DO_USUNIECIA`, after checking names). Evidence kept: `result.json` of each run, the save and screenshots of run 191107, and screenshots 174851 (menu) and 175339 (clean world).

**Not started / open:**
- Model preview (Stage 3 priority) — not done.
- Reading classes without declarations (fog, particle controller, mover controller, camera keyframes, light flags) — see section 18 and `docs/KNOWN_LIMITATIONS.md`.
- Functional tests of triggers, movers and cameras (field values alone are not enough).
- Stage 4 (geometry, materials, compilation, ZenKit warning `Mesh: 1 bytes overflowed in section b020`) and Stage 5 — not started.

**Next step:** identify the dark mass in the stage 3 pose (pick directly in front of it, or move the object above it) and confirm occlusion; then repeat the mapping test. Earlier wording: find out why new VObs with a visual are not drawn (a test with the game camera through another mechanism, or `vob_in_front` with the oCMobDoor visual from the regression, and a sector comparison). Until the image mapping is confirmed, state only "projection and picking confirmed in the engine".
