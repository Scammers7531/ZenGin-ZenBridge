# Answer to the independent audit of ZenBridge 1.0 RC

[Wersja polska](AUDIT_RESPONSE_2026-12-25.md) (authoritative)

The audit covered commit `1d578bc`. This document answers each finding separately and describes commit `4b93eab`. The candidate is published as [1.0.0-rc.1](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1) (Pre-release). The stable ZenBridge 1.0 is **not released**, and the GO3 copy was not changed.

Evidence labels: **[game]** the real Gothic II NotR on a test copy, **[suite]** the real backend without the game, **[test]** automated tests in CI.

| Finding | Was the auditor right? | State |
|---|---|---|
| A-01 equivalence with Spacer | yes | completed: 25 of 25 areas have proof from the game |
| A-02 saving despite parser errors | yes, and the problem was larger | fixed |
| A-03 memory growth | yes | fixed, with an assertion in the test |
| A-04 seam of regional lighting | yes | seam removed; a region is still not faster |
| A-05 gaps in the panel | yes | completed |
| A-06 a call is not proof | yes | evidence counted separately on six levels |
| A-07 false errors of the matrix check | yes | fixed |
| A-08 exception for ZEN files in the package | yes | fixed |

## A-01: equivalence with Spacer II

- The [audit of 143 functions](SPACER_PARITY_AUDIT.md) (Polish) was updated against the code and Spacer itself: 107 items confirmed in the game, 25 confirmed by a test (the result does not depend on the game), 11 not relevant to an agent. No partial or missing items remain.
- The [matrix of 25 areas](SPACER_PARITY_MATRIX.en.md): every area has proof from the game.
- Everything the audit named was added: merging worlds and meshes, class and material fields, movers, camera paths, triggers, UV, selection filters, fog, grass, mods and assets.
- The list of object classes was taken from the **engine itself**, not from documentation. It revealed 11 classes that Spacer could create and ZenBridge could not (for example the teleport and the reverb zone). They were added and checked in the game.
- The few deliberate exclusions are described in section 7 of the function audit. No requirement was removed.

Evidence: `scenario_editing_tools.py` 63/63, `scenario_modder.py` 14/14 **[game]**; `check_spacer_audit.py --results` checks the audit against the results.

## A-02: saving despite parser errors

The auditor was right, and the cause was wider than described: the program also saved worlds with an unknown section, with swapped fields, and truncated BINARY files.

- Every unexplained read error blocks saving, preview, compilation, copying and import by default. Consent can only be given to a **specific list of losses that was shown**.
- On opening, the file is compared field by field on raw bytes, so an unknown field of a known class is detected although the reading library says nothing about it.
- Objects of classes unknown to ZenKit are carried over byte for byte, and a second, independent reader checks this on every save.
- The first version of this fix broke saving worlds with unknown classes. CI detected it, and it was fixed before anything reached a package.

Evidence: `test_damaged_worlds.py` 215/215 (ASCII, BINARY, BIN_SAFE), `test_unknown_classes.py` 255/255 **[test]**; `scenario_g07_engine.py` 14/14 + 19/19 **[game]**.

## A-03: memory growth

The cause was two leaks of the **engine itself** when a world is swapped. It was neither a cache nor fragmentation: memory grew by about 28 MB per pair of worlds without end.

- The plugin releases this data after every load.
- The test has a threshold and a control that detects the leak when it is deliberately restored.
- If memory still exceeded 1200 MB, the program restarts the game by itself before the next load. The world and its change history live in a separate process, so nothing is lost.

Evidence: `scenario_world_reloads.py`, 30 reloads: 10/10, with a control that detects the restored leak (about +28 MB per load), 100 reloads: 4/4, memory change +0.18 MB (OLDWORLD) and −0.19 MB (NEWWORLD) per load **[game]**.

## A-04: regional lighting

- The seam was removed: at the border of the region old and new light are blended on the lightmaps themselves. In an unfavourable place of OLDWORLD a sharp border gives a difference of up to 128 levels; with the transition band it is 0 on all 170 lightmap edges.
- Maps outside the band do not change. Inside the region none of the 347 maps differs from a full relight by more than a shift of one texel.
- The latter was not true until 2026-12-26: 10 maps had old or placeholder light and our test let it through. The bug and the test were fixed.
- **It is not faster.** The engine recomputes the whole world anyway (OLDWORLD, one run: region 29–33 s, whole world 24–26 s); we claim no speed-up.
- The result is marked as provisional, also in a file next to the save. A final save (`final=true`) and building a mod are refused until the whole world is relit.

Evidence: `scenario_region_seam.py` 29/29 **[game]**.

## A-05: panel

The new "Narzędzia" (Tools) tab has 65 forms in 10 groups. The scope of a change can be viewed on the game image before running it. The auditor's task (import, portal, transformation, conflict, undo) was done in the browser without typing commands or JSON. The four newest forms (engine objects) were checked the same way on the program from the package; three panel bugs found were fixed. Details and gaps: [GUI_AUDIT.en.md](GUI_AUDIT.en.md). Usability with a person who does not know the program was not checked.

## A-06: evidence that commands work

Evidence is counted separately: call, effect, persistence after saving, undo, reading from the engine, refusal. All 243 commands have a checked effect, and the 61 critical operations have every required level. Every command refuses wrong input without changing the world. Rules and limits of these numbers: [API_TESTS.en.md](API_TESTS.en.md).

The new tests found errors that the earlier ones did not, among others a mover that never moved, Polish letters in trigger targets and a misleading difference report. List: [CHANGELOG.en.md](../CHANGELOG.en.md).

## A-07 and A-08

- The matrix check gives the same result in a fresh clone and runs in CI.
- The exception for `.ZEN` was removed. Game assets are recognised by content, not only by name, and the finished ZIP is checked separately.

## Timeouts, crashes, concurrency, checkpoints and history

| Topic | Result | Evidence |
|---|---|---|
| Long operations | the time limit grows with the size of the world (NEWWORLD about 3 h 50 min); exceeding it gives a separate error without a retry. Progress and cancelling work during a compilation | `ctest` **[test]**; `scenario_compile_progress.py` 18/18 **[game]** |
| Game crash | the game killed at three moments of a load and halfway through lighting: the preview returns in a new process. The program retries lighting once by itself; two crashes in a row give a clear error and leave the world unchanged. Bug found and fixed: the retry always failed | `scenario_concurrency.py` 46/46, `scenario_stability.py` 26/26 **[game]** |
| Program crash | the server killed while three clients were making changes: after `recover_session` every confirmed change and the undo history are there | `scenario_concurrency.py` **[game]** |
| Concurrent requests | commands run one after another; no change is lost and the engine shows exactly what the clients asked for. Bug found and fixed: the journal credited another client's change to a read | `scenario_concurrency.py` **[game]**, `test_real_tools.py` **[test]** |
| Checkpoints | saving in stages: undo and redo pass through the saves, and the file of an earlier stage is not overwritten without consent | `test_real_tools.py` **[test]** |
| Edit history | survives a save and a crash of the backend and the program; does not survive deliberately closing the world | `ctest` **[test]**, as above **[game]** |

Limitation: during a compilation other commands wait in the queue; only `compile_progress`, `operation_progress` and `compile_cancel` answer at once.

## Required local tests

| No. | Test | Result |
|---|---|---|
| 1 | installer in PowerShell 5.1 and 7 (junction, symlink, hard link, 8.3, subst, read-only, changed manifest, interruption) | 49 tests in each version: 48 passed, 1 skipped locally (a symlink needs administrator rights); CI ran all 49/49 in both versions (`4ed4fd6`) **[test]** |
| 2 | package: checksums, licences, no game files, path with a space and Polish letters | in isolation 22/22 **[suite]**, a real installation and game 20/20 **[game]**; SHA-256 in [RC_REPORT.en.md](RC_REPORT.en.md) |
| 3 | saving and opening on a GO3 copy | **not done**: a separate acceptance test |
| 4 | damaged ZEN files | passed (A-02) |
| 5 | materials with a negative control, 30 light compilations, lightmap integrity | materials 49/49, 30 light compilations 163/163, maps and mesh 71/71 **[game]** |
| 6 | 30 and 100 reloads | passed (A-03) |
| 7 | full final light and region borders | passed (A-04), full worlds: OLDWORLD 99/99, NEWWORLD and ADDONWORLD 34/34 **[game]** |
| 8 | agent acceptance task | `scenario_acceptance.py` 22/22 **[game]** |
| 9 | matrix check in a fresh clone | passed (CI) |

Full regression on commit `4b93eab`: 55 of 55 items passed at the first attempt ([RC_REPORT.en.md](RC_REPORT.en.md)). CI: green (Windows, Linux, Linux with ASan/UBSan, package).

## What remains open

- The acceptance test on a GO3 copy and the owner's decision about the release.
- The installer tests ran on one Windows 10 computer and on the CI server, not on a fresh Windows 11.
- No person assessed image or sound; the look of material waves and reflections was not assessed at all.
- Remaining limitations: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) (Polish).
