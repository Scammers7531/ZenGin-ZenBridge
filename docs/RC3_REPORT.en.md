# Report on the candidate 1.0.0-rc.3

[Polska wersja](RC3_REPORT.md)

Date: 2027-01-02. RC3 fixes the visual class error of new `.3DS` objects from RC1 and RC2, and a falsely good result of `engine_load_check` found in the audit of 2027-01-01, before the release. Labels: **[game]** real Gothic II NotR on a test copy, **[package]** the real offline program without the game, **[test]** automated test.

**Compatibility with GO3 is not confirmed yet.** We did not have the original world. The test has to be done on that world itself.

## What changed

Full list: [CHANGELOG.en.md](../CHANGELOG.en.md). Repairing worlds from RC1 and RC2: [REPAIR_RC_WORLDS.en.md](REPAIR_RC_WORLDS.en.md).

- New ordinary `.3DS` objects have the class `zCProgMeshProto`. `zCMesh` stays only on `zCVobLevelCompo`.
- The program detects and repairs objects saved by older versions, and a new mismatch blocks saving.
- `engine_load_check` loads in the game exactly the file that was saved, and gives `ok: true` only when it has evidence.

The integrity check has not been weakened.

## `engine_load_check`: a falsely good result (P2)

**Reproduction [game].** The real program from the RC2 package saved OLDWORLD with three new tables. The code before the fix (`c459411`) gave for the same file:

| Engine log | `ok` | `log_lines` | Errors |
|---|---|---|---|
| works | `false` | 368 | 3 class errors |
| does not work | **`true`** | **0** | none |

**Fix.** The result `passed` needs all of these:

- the plug-in sends a one-time error mark through the engine before and after loading, and the log receives both;
- the SHA-256 of the loaded file equals that of the checked file, and the file did not change meanwhile;
- the engine sees at least as many objects as the file has (the game loads an empty file without any error);
- there are no engine errors and no windows.

Missing evidence gives `unverified`, an error gives `failed`. Both have `ok: false`.

**Results after the fix [game]:**

| File or condition | Result |
|---|---|
| OLDWORLD from RC2 with defective objects | `failed`, class error |
| the same world after `repair_world` and saving | `passed` |
| original OLDWORLD, NEWWORLD (2 versions), ADDONWORLD, DRAGONISLAND | `passed`, 0 errors |
| log switched off or taken over by another zSpy | `unverified` |
| empty file | `unverified` |
| random file, truncated file, header only | `failed` |
| locked file, missing file, file changed after saving; unsaved changes | refused before the game starts |

The checked ZEN files, the game saves and `Gothic.ini` stayed unchanged.

## Visual classes

40 different `.3DS` models chosen from the 202 used in OLDWORLD got the same class as the original objects, and the engine loaded the saved world without an error. Whole scenario: 20/20 **[game]**.

## Tests

| Test | Result |
|---|---|
| Regression in the game, 54 items (`scripts/app/regression.py`) | 53 passed at once, 1 after a correction of a test script, see below |
| Program tests **[test]** | 460 tests, all passed (1 skipped) |
| CI: Linux GCC, Linux ASan/UBSan, Windows MSVC, Windows package | green for commit `6bee06e`; the release commit must be green before publication |
| OLDWORLD, NEWWORLD, ADDONWORLD: saved and read again **[package]** | 3/3 |

The regression ran from 2027-01-01 17:11 to 2027-01-02 01:24 on commit `6bee06e`. The offline backend and the plug-in in the package are the same files as in the regression. Only test scripts, their test and documentation changed after it. The results of checking the finished package and its SHA-256 are in the release description, because the package contains this report.

### What did not pass on the way

Every game run in the regression now has the engine log on, and an error, a window or an unconfirmed log fails the item. This stricter check showed problems that used to count as success.

| Run | Result | Cause |
|---|---|---|
| first (`e8cfdf5`) | 33/53 | 14 items: the error `BSP leaf destroyed` during compilation, a **program error**, fixed; one of them also had a model missing on purpose. 2 items: only models missing on purpose, allowed solely in their own items. 1: mover measurement. 3: missing test files or Blender |
| second (`c459411`) | 48/48 of those executed | stopped, because the P2 audit changed the code |
| third (`6bee06e`) | 53/54 | `scenario_concurrency.py`: the scenario had 46/46, but the log check reported 2 of 7 game runs. The scenario kills the game on purpose and they had no time to confirm the log |
| repeated after the correction | `scenario_concurrency.py` 46/46, `scenario_stability.py` 26/26 | both unconfirmed runs are on the list of games killed by the scenario; only the missing last confirmation of a game killed by the scenario itself is skipped; errors and windows still count |

## Known limitations

[KNOWN_LIMITATIONS.en.md](KNOWN_LIMITATIONS.en.md). In addition:

- `passed` says that the world loaded without a reported error. It does not check gameplay, scripts or looks.
- `engine_load_check` needs a copy of the game with the plug-in.
- When a regression scenario kills the whole program together with the game, the log of that one run is lost and is not judged.
- Saving worlds is experimental, so work on copies. Not tested on a fresh Windows 11.
