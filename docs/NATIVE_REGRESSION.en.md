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
- **Note:** the current test copy was partly edited by hand (Gothic.ini) before `New-NativeTestGame.ps1` existed. A clean rebuild with the script has not been done yet.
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
