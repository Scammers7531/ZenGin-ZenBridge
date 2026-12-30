# Testing RC1 on Grupa Oszustów 3: why saving was blocked, and the fixes

[Polska wersja](RC1_GO3_REPORT.md)

State: 2026-12-30, the fixes are in 1.0.0-rc.2 ([RC2 report](RC2_REPORT.en.md)). The report concerns the public `v1.0.0-rc.1` on the Khorinis world of the GO3 mod. The RC1 package, its tag and the GO3 DEV installation are unchanged. Labels: **[game]** real Gothic II NotR on a test copy, **[package]** the real offline program without the game, **[test]** automated test, **[game code]** read from `Gothic2.exe`.

**We did not have the original GO3 world.** We reproduced both differences on a world of similar size (7971 objects, 1408 WayNet points) and checked other mods. Saving GO3 itself has to be repeated on the laptop: [list at the end](#to-repeat-on-the-original-go3).

## Result in short

| Report | What happened | Would it change the game | State |
|---|---|---|---|
| `visualCamAlign` -1 → 255 (7 objects) | the program cut the number to 8 bits | no: the engine reads only two bits of it, and -1, 3 and 255 have the same two | fixed, the file keeps -1 |
| `oCWorld` version 36865 → 64513 | the program did not remember the version of the root object and wrote a constant | not with these two numbers; yes if the file had 0 | fixed, the version from the file stays |
| closing the program deleted the compiled mesh | the session journal pointed to a deleted file | unsaved work was lost | fixed |
| found along the way: a very large world in BIN_SAFE | the program reported a correct save of a file it could not open afterwards | yes, the file had mixed-up field names | fixed; GO3 (7875 objects) is far below the limit |

The integrity check was right: the saved file would have differed from the source. **It has not been weakened**, nothing was added to an ignore list and `allow_class_loss` was not used. Saving changed, not the check of the source.

## `visualCamAlign`

- **Cause.** ZenKit kept the value in an unsigned 8-bit type. An ASCII file from the Spacer has `-1`; the program would have written `255`.
- **Where negative numbers come from [game code].** The engine keeps this field in two signed bits. On saving (0x5FEFC2) it extends the sign, so setting 2 (FULL) is written as `-2` and 3 as `-1`. On loading (0x5FF9C7) it takes only the two lowest bits.
- **Assessment.** The difference is only apparent for the game but real in the file, so the program must keep the exact number.
- **Fix.** ZenKit patch 0021: the full signed number for `visualCamAlign` and `visualAniMode`. The engine stores the second field whole, so cutting it would be a real loss.
- **Check after saving.** BIN_SAFE and BINARY have two bits for this field, so in these formats two bits are compared: -2 and 2 are the same record, while -1 and 1 are still an error. In ASCII the value must be identical.

## The `oCWorld` version

- **Cause.** Reading a world skipped the version number of the root object, and saving wrote the constant `64513` of the original game worlds. Worlds from the Spacer have `36865` (Velaya and Archolos too). Also, version `0` was treated as "unknown" and replaced.
- **Assessment [game code].** `zCWorld::Unarchive` (0x626F3E) only checks whether the version is below 1, and then reads an old data layout. So 36865 and 64513 behave the same, but replacing 0 with another number could break loading.
- **Fix.** ZenKit patch 0022: the number from the file is kept on saving, 0 included.

## Closing and recovering a session

- **Cause.** A normal shutdown with unsaved work left the journal for `recover_session` but deleted the mesh files the journal points to. After a restart the program restored 0 of 2 changes (`recovery_incomplete`).
- **Fix.** The files stay together with the journal. After saving and closing nothing is left.

## The limit of the BIN_SAFE format

- **Cause.** BIN_SAFE numbers field names with 16 bits, and every world object has its own name in it (`childsN`). A world above about 65 thousand objects does not fit into the table and the numbers repeat. The check after saving did not see it, because ZenKit does not check names. Saving Archolos revealed it: 69,572 names, 65,536 numbers.
- **Fix.** Such a save ends with the error `format_limit`, without a file, and points to the `ascii` format. The preview switches to ASCII by itself. Every ASCII and BIN_SAFE save is now also checked by a second reader, independent of ZenKit, the same one that is used when opening.

## What was verified

| Check | Result |
|---|---|
| Reproduction on the program before the fix **[package]** | the same two differences as in GO3, saving blocked |
| The same world after the fix: adding an object, `undo`, `redo`, saving as ASCII and BIN_SAFE, reopening **[package]** | 0 differences, version 36865 and all 7 values kept |
| Preview of the saved world and loading it in the engine **[game]** | 23/23; after loading the source and both saves the game wrote the world itself: 0 differences, and it also writes the values -1 and -2 |
| Saving the unchanged OLDWORLD, NEWWORLD and ADDONWORLD as BIN_SAFE and ASCII **[package]** | 0 differences, versions of all classes unchanged |
| Archolos, a real mod made in the Spacer (69,390 objects), on the program before the fix **[package]** | the same two differences: `-2 → 254` on `SWAMP_GATE` and `36865 → 64513`, saving blocked |
| Archolos after the fix, saved as ASCII and reopened **[package]** | 0 differences, versions of all classes and -2 kept |
| Full offline and program test suite **[test]** | 180/180 offline cases, the other groups without errors |

**Tests that must detect a real data loss [test].** `tests/offline/test_raw_values.py` builds files independently of ZenKit. It checks six values and four root versions in both formats. Saving must still refuse an unknown field, a changed value and a `visualAniMode` value that does not fit into BIN_SAFE. A separate test makes sure the source check still reports `-1 → 255`, `-1 → 0`, `36865 → 64513` and `36865 → 0`. On the old program `test_raw_values.py` ends with 22 failures and `tests/app/test_shutdown_recovery.py` with three.

To repeat the test in the game: `scripts/app/scenario_raw_values.py`.

## Other mods: separate limitations

These worlds still cannot be saved, for reasons other than those in GO3. The program refuses and does not change the file.

- **Velaya:** a difference in the packed data of two arrows (`oCItem`, "PFEIL VON DUMMY-GENERATOR"). Cause not examined.
- **Golden Gate (SAMOA):** one object has a damaged rotation matrix (`rotation_corrupt`). Saving as ASCII is also blocked by the class `zCTouchDamage`, which ZenKit does not know.

## To repeat on the original GO3

1. Open Khorinis: `source_integrity` should return `ok: true`, without the seven objects and without the `oCWorld` version.
2. Add an object, `undo`, `redo`, save under a new name. Expected: `verified: true`.
3. Reopen the saved file and compare the numbers: 7875 objects (plus the added one), 1235 points, 1407 connections, 776 materials, 86 sectors.
4. Look at the saved world in the preview, then in the normal GO3 game.
5. Close the program with an unsaved change, start it again and use `recover_session`.

If step 1 shows other differences, please send the whole `source_integrity` answer. Do not accept them and do not use `allow_class_loss`.
