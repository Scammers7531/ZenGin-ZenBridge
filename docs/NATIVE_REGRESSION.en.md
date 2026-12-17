# Native backend regression procedure (stage 5)

Polish version (binding): [NATIVE_REGRESSION.md](NATIVE_REGRESSION.md). This English text is a translation; in case of difference the Polish text applies.

This document describes the repeatable procedure: open a world, render, add a VOb, take shots before and after adding and after removal, and what is confirmed versus not.

## Status as of 2026-12-12

| Function | Status | Evidence |
|---|---|---|
| Open world (OLDWORLD, NEWWORLD from Worlds_Addon) | confirmed | runs 220427 and 220753, `open_world` and `state_world_loaded` PASS |
| Render and screenshot (TGA 1600x900) | confirmed | `render`, `shot_world`, `world_image_structured` PASS |
| Add VOb in front of camera (`vob_in_front`) | confirmed | `vob_in_front` PASS, position in response, `visual_set` true |
| VOb count change in the same engine tick | confirmed | `total_before` / `total_after` (+1), `vob_count_plus_one` PASS |
| Remove added VOb (`vob_remove_added`) | confirmed | `total_after` equals the count before adding, `vob_removed` PASS |
| Object present in the shot (manual review) | confirmed by hand | `*_02_added.png` from runs 220427 (OLDWORLD) and 220753 (NEWWORLD): object visible in frame |
| Image metric (`added_vob_visible`, `control_repeatable`, `control_without_object_matches_baseline`) | **unconfirmed** | runs gave BŁĄD (see below); not used as evidence |
| `freeze_world on|off` | implemented, **not** a full freeze | pauses `oCWorldTimer::Timer`; control shots still differ |
| VOb bounding box in the response | **not implemented** | plugin reports position and `visual_set`, no bbox |

### Why the image metric is unconfirmed

- Run 220427 (OLDWORLD): two control shots taken with the world frozen differ in 1.45 % of pixels, spread over the whole frame. The shot after removal differs from the control by 3.05 %.
- Run 220753 (NEWWORLD): the two control shots are repeatable (0.24 %), but the shot after removal differs from the control by 46 %. The scene state (NPC and camera positions) differed from the control shots.
- The `added_vob_visible` check returned PASS in run 220427, but the change covered the whole frame, so it does not prove the object is present.
- The image checks are therefore logged as PASS/FAIL, but their result is not treated as confirmation. Thresholds were not tuned after the runs.

Source of the differences: scene state does not depend only on `oCWorldTimer` (probably also the engine clock, animation and game logic). By the owner's decision, `zCTimer` was not changed and no hooks were added for this metric alone.

## Command order (recommended sequence)

Each world runs separately (`-Worlds` takes one world per call):

1. `ping` (wait for the reply; Union and menu startup can take several minutes)
2. `open <name>.ZEN`
3. `state` (check `world_name` and `camera`)
4. `suppress_menu on`
5. `screen_views`, `screen_clear` (removes menu views)
6. `list_vobs` (saved as `vobs-before.txt`; index of the first `oCMobDoor` is the object to add)
7. `render`
8. `freeze_world on` (partial; see above)
9. `shot <NAME>_01_ctrl_a.tga`, `shot <NAME>_01b_ctrl_b.tga`
10. `vob_in_front <distance> <index>` (distance 400; response: `pos`, `visual_set`, `total_before`, `total_after`)
11. `shot <NAME>_02_added.tga`
12. `vob_remove_added` (response: `total_before`, `total_after`)
13. `shot <NAME>_03_removed.tga`
14. `freeze_world off`
15. `state`, `list_vobs`

Script: `scripts/native/Invoke-NativeRegression.ps1 -Worlds <NAME>.ZEN`. Before the first run, `scripts/native/New-NativeTestGame.ps1` builds the test copy.

## Test copy and its limits

- The game source `game\` is read-only. Copy: `sandbox\native-regression\game` (ignored by git).
- Union overlay: `sandbox\union-overlay` (SHA-256 sums in `sandbox\union-overlay.sha256`).
- Plugin: `build\integration-native-x86\Release\ZenBridgeNative.dll`, copied to `System\Autorun`.
- `Gothic.ini` in the copy: `playLogoVideos=0`, `gameAbnormalExit=0`, `idComputerName` and `idUserName` matching this computer (otherwise the game blocks on the "first run" dialog).
- The copy is minimal (about 1.2 GB): no launcher mods, dialogue recordings or videos. To bring them in: `New-NativeTestGame.ps1 -Restore Speech,Video,Launcher`. Confirmed 2026-12-17: a copy built from scratch with the script starts the game and passes the `uncompiled` part of the geometry scenario.
- The plugin's `shot` command writes TGA; after analysis the scripts losslessly convert the screenshots to PNG (`Convert-Shots.ps1`) and delete the TGA.
- NEWWORLD source: `Worlds_Addon\_WORK\DATA\WORLDS\NEWWORLD\NEWWORLD.ZEN` (SHA-256 `b4dac867…`).

## Run results (2026-12-12)

| Run | World | Overall | Notes |
|---|---|---|---|
| 220427 | OLDWORLD | BŁĄD | `control_repeatable` 1.45 %, `control_without_object_matches_baseline` 3.05 % (image metric) |
| 220753 | NEWWORLD | BŁĄD | `world_image_not_white` FAIL (mean brightness 27.3 against threshold 30), `control_without_object_matches_baseline` 46 % |

All structural checks (ping, open, add, VOb count change, removal, shots, engine state) passed in both runs.

## Split of criteria (from 2026-12-13)

The run verdict (`passed`) depends only on engine-state checks: `Assert-Check` (world opened, VOb and waypoint
properties read back, VOb count, no modal dialogs). Image metrics are **diagnostic** (`Add-Diagnostic`, the
`diagnostics` field in `result.json`, `DIAG` lines in the log). They do not affect the verdict.

Diagnostic: `world_image_not_white`, `world_image_structured`, `control_repeatable`,
`control_without_object_matches_baseline`, `added_vob_visible`, `added_image_not_white`.

Thresholds (0.5 %, 1 %, luma) are unchanged and are not tuned after a run. A reliable visual test needs a
controlled camera and geometry data (VOb bbox, projection to screen); until then the image is not evidence.

## Next steps

- Decide whether the image metric should use a region predicted from the object's position and size (needs projection to screen and a bbox from the plugin), or stay with structural checks and manual review.
- Add the VOb bounding box to the plugin response.
- Rebuild the test copy from scratch with the script.

## Stage 3: view, projection, picking, raycast, bounding box (2026-12-13)

Script: `scripts/native/Invoke-Stage3Experiment.ps1` (test copy, one NEWWORLD save with four test VObs). Helper: `scripts/native/stage3_image_diff.py` (compares ON/OFF screenshots with the engine projection). Result of the last run: `build/stage3/20261213-191107/result.json` — 39 checks, 38 PASS, 1 FAIL (`image_projection_mapping`, see below).

New plugin commands (all run on the engine thread):
- `cam_own` — creates an own camera VOb (sleeping, no AI, added to the world) and connects the game camera to it. The old game VOb is not removed. Pattern: AST-World-Editor `CEditCamera`.
- `cam_info` — camera position (`GetCamPos`), the camera VOb's at-vector, FOV and viewport.
- `cam_look px py pz tx ty tz` — places the camera VOb and points it at the target, then `Activate()`.
- `project x y z` — world point to screen: `camMatrix * p` (camera space) first, then `zCCamera::Project`; returns `screen`, `depth`, `in_view`.
- `pick px py maxdist` — scene pick under a pixel (`PickScene`, `traceRayReport`).
- `raycast ox oy oz dx dy dz flags` — ray `origin → origin+dir` (`TraceRayNearestHit`); the length of `dir` is the range. Flags from `zWorld.h` (the script uses `164` = VOB_BBOX + STAT_POLY + POLY_NORMAL).
- `pick_grid cols rows maxdist` — pixel grid over the viewport; counts VOb picks (visibility in the picking sense, not in rendering).
- `vob_bbox <name>` — local bounding box (`GetBBox3DLocal`) and its eight corners in the world.
- `vob_place <name> x y z` — sets a VOb position (test helper; disables physics).
- `vob_add_named x y z <source> <name>` — new VOb with the visual of the VOb named `<source>`, added to the world (registered in the current sector).
- `shot` — now renders two frames before copying the front buffer (screenshot stability: OFF/OFF2 noise = 0 px in run 191107).

Confirmed in the engine (`confirmed`, run 191107):
- Camera: `cam_look` + `cam_info` match the requested position (difference 0.00004) after `cam_own`. Without `cam_own` the game moves the camera between commands (`camera_pose` FAIL, e.g. position 30057, 4824, 5396 instead of 37896, 6039, 32778).
- Projection: a point on the camera's view axis (C + 400·at) lands at the viewport centre (800, 450). Points in front of the camera have `depth > 0`.
- Picking a pixel from the projection returns the correct VOb for each of the four test objects.
- Raycast from the camera towards a VOb hits that VOb (four objects, distance 362–380 units).
- Bounding box: the eight corners in the world contain the VOb centre; projected corners give a screen rectangle that contains the projected centre (four objects).
- Clean screenshot: `suppress_menu` alone is not enough — the menu and HUD are screen views. `screen_clear` is needed (as in the regression). After it the screenshot shows the world (`build/stage3/20261213-175339/shot.png`).

Not confirmed:
- **Image-to-projection mapping** (`image_projection_mapping`, FAIL). The new VObs with the `OW_MISC_WALL_TORCH_01.3DS` visual do not change the image: ON−OFF difference inside the object windows = 0 px. Picking and raycast results are consistent, but the objects are not visible in the screenshot. Cause not established. Hypotheses to test: (a) the own camera VOb is not registered in the camera's BSP sector; (b) the torch visual is not drawn from this camera; (c) the screenshot buffer is 1440×900 while the viewport is 1600×900 (`Gothic.ini`), a mismatch that is not documented. A control run with the game camera (`-GameCamera`) was not possible because the game moves the camera.
- Occlusion: `pick_grid` counts VObs that are not visible in the screenshot (objects from the file, moved outside their sector, are still picked). Picking visibility is not render visibility.

Other limitations found:
- The stored position after `vob_place` does not always equal the requested one (differences of tens of units in runs with physics). The test uses the `vob_info` read-back, not the requested value.
- A dark mass in the centre of one frame (run 175339): `pick` probes at pixels it covers returned static geometry without a VOb name (distances 567 and 1218 units). Not established whether that is this mass, or whether it is visual-only geometry without collision.

## Render control for stage 3 VObs (2026-12-13)

Script: `scripts/native/Invoke-Stage3RenderControl.ps1` (test copy, one Gothic launch per run). Each phase: OFF shot, OFF2 shot (noise), `vob_in_front` or `vob_add_named`, ON shot, then `vob_remove_added` or moving the VOb out of frame. Changes are counted in a ±120 px window around the object's projection.

| Run | Phase | Camera | Addition | Change in window (noise) |
|---|---|---|---|---|
| 192838 | A | game camera (player start) | `vob_in_front` 400, oCMobDoor visual | 16302 (94) |
| 192838 | B | own VOb (`cam_own` + `cam_look` to the game camera pose) | `vob_in_front` 400, oCMobDoor | 37038 (281) |
| 193117 | C | own VOb, same pose as B | `vob_add_named` 400 from `ZB_S3_A` (torch) | 1807 (73–159) |
| 193336 | C | stage 3 pose (37896, 6039, 32778) | `vob_add_named` 400 from `ZB_S3_A` | 43 (136 whole frame) |
| 193533 | C | stage 3 pose | `vob_add_named` 150 from `ZB_S3_A` | 2 (2 whole frame) |

Run 192616 is invalid: `cam_own` creates its VOb at (0,0,0), and without `cam_look` the camera looked at an unstable scene (OFF/OFF2 noise 25672 px). Do not use it as evidence.

Conclusions (control results, checked on the screenshots):
- The own camera does not block rendering: the object added by `vob_in_front` is visible in pose B (`ctrl_B_on.png` shows a block of crates in the centre that is absent from `ctrl_B_off.png`).
- The `vob_add_named` path with the torch visual draws the object (run 193117).
- In the stage 3 pose the object does not appear at 400 or 150 units. The reference shot (`ctrl_C_off.png`, run 193336) shows a large dark mass in the centre that covers the projection point. At 150 units the object is still not visible, so the mass must be closer than 150 units. The identity of the mass is not established (it is not verified whether it is a VOb from the file or visual-only world geometry).
- Conclusion: the stage 3 objects are most likely occluded by a near mass, not affected by the camera or the add path. The sector hypothesis is not needed to explain this data, but it is not excluded. To check: a projection above the mass, or identifying the mass with `pick` directly in front of it.

## Image-to-projection mapping for stage 3: confirmed in an unoccluded pose (2026-12-13)

Cause of the earlier FAIL: the test pose (the waypoint anchor, camera 900 units away) was inside a rock. The dark mass in the centre of the frame is static geometry closer than 150 units (the nearest VOb in the world list is 606 units away). Objects behind it were not visible in the control either (`Invoke-Stage3RenderControl.ps1`, runs 193336 and 193533). The player-start room (30057, 5396, -15494) is clear; the torch control draws an object there (1807 px against noise up to 159).

Done: `Invoke-Stage3Experiment.ps1 -CameraPose '30057.5254 5396.3394 -15494.1543 29505.6 5272.3 -16318.7'` (run `build/stage3/20261213-194905`, 39 checks PASS).

Procedure fix (found in this run): the OFF2 "noise" shot was taken after the objects were restored, so it was an ON shot. The restore now comes after OFF2. Run 194409 (wrong order) is not evidence.

Result (windows ±40 px around the predicted point, 6400 px):

| Object | ON−OFF | OFF−OFF2 (noise) | Centre error (scaled), px |
|---|---|---|---|
| ZB_S3_C | 1188 | 0 | 3.36 |
| ZB_S3_A | 1368 | 0 | 5.95 |
| ZB_S3_B | 1469 | 0 | 5.21 |
| ZB_S3_D | 1277 | 0 | 5.88 |

- Identity hypothesis (x_image = x_view): 0 objects found.
- Horizontal scale 1440/1600 hypothesis (x_image = 0.9 · x_view, y unchanged): 4 found, error ≤ 6 px. This scale explains the previously open "1440 vs 1600" question (the capture is narrower than the viewport).
- Tolerance of the `image_projection_mapping` check: 8 px, set before this run and not fitted to the result.
- `build/stage3/20261213-194905/on.png` shows the four objects (torch visual) on the walls at the predicted positions.

Status: **confirmed** (result on in-game screenshots, procedure as above). Scope: horizontal scale 0.9 in one pose on four objects; this does not prove the mapping for other positions or resolutions.
