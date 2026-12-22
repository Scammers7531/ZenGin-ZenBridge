# Installer safety

[Wersja polska](INSTALLER_SAFETY.md) — the Polish version is authoritative.

Report on the fix of the P1 blocker (2026-12-22) and the rules now in force.

## The problem

`Install-ZenBridge.ps1 -Recreate` could delete the original game and other user data. Every earlier package with `-Recreate` has this bug and must not be used.

1. **No ancestor check.** The installer rejected a `-Target` equal to the game or inside it, but not a directory containing it (e.g. `-Target D:\Games` with the game in `D:\Games\Gothic II`). `Remove-Item -Recurse -Force` then removed the whole directory without checking where it came from.
2. **The directory checked could differ from the one deleted.** Validation resolved a relative path against the process directory, deletion against the current PowerShell location (found while fixing).
3. **Similar operations in other scripts** (table below).

## Rules after the fix

Code: `scripts/portable/ZenBridge-PathGuard.ps1` (next to the installer in the package; the installer does not run without it).

- **Real directories are compared.** Windows resolves junctions, symlinks, `subst`, 8.3 names and letter case; the directory's number on disk is compared as well. The check works both ways: the target cannot be the game, its ancestor or its descendant. Union source files are treated the same way.
- **Protected places:** drive roots, Windows, Program Files, ProgramData, user profiles and their main folders (Desktop, Documents, AppData…), OneDrive, the temporary directory, the ZenBridge directory. Inside ZenBridge only `game-copy` and `game-copy-<name>` are allowed.
- **`-Recreate` requires proof of origin:** the manifest `ZENBRIDGE_GAME_COPY.txt` (every file with size and SHA-256, the directory's location and number) and a matching record in `config\local.game-copies.json` of the same ZenBridge installation. `Gothic2.exe` alone proves nothing.
- **One unknown, changed, missing or busy file means refusal.** Everything is checked first; only then is anything removed.
- **There is no recursive deletion.** Each file is locked, checked and removed through the same handle, so it cannot be swapped after the check. Directories are removed only when empty; a file added at the last moment stays. The target directory is locked until the installation ends.
- **An interrupted installation** writes no manifest. The installer does not remove the unfinished copy and says where it is.

**What this means for users:** after the preview has been used once, the copy contains new files (preview worlds among them), so `-Recreate` will usually refuse. This is intended. The safe way is a new directory: `-Target "C:\ZenBridge-game-2"`. Copies created by older versions have no manifest and will not be recreated either.

## Refusal codes

| Code | Meaning |
|---|---|
| `overlaps_game`, `overlaps_source`, `overlaps_zenbridge` | the target overlaps the game, the Union files or ZenBridge (either way) |
| `drive_root`, `protected` | drive root, system directory or user profile |
| `target_is_link`, `target_is_file`, `path_invalid`, `path_ambiguous` | the target is a link or a file, the path is malformed, or what it points to cannot be determined |
| `manifest_missing`, `manifest_invalid`, `manifest_location`, `manifest_mismatch`, `receipt_missing` | no proof that this is an untouched copy made by this installation |
| `unknown_files`, `file_changed` | the copy holds something the installer did not create, or a file was changed or is in use |
| `target_busy`, `target_changed` | the directory cannot be locked or changed meanwhile; nothing was removed |
| `appeared_during_removal` | a file appeared during removal: it was kept, but verified files of the old copy may already be gone |

## Other scripts

| Script | Before | Now |
|---|---|---|
| `scripts/native/New-NativeTestGame.ps1` | `-Target X -Recreate` deleted any directory | target only inside `sandbox\`; the old copy is moved aside (renamed), not deleted |
| `scripts/package-portable-app.py`, `scripts/package-portable.py` | deleted `--out/--name` unchecked | remove only an unchanged package matching its checksums; `--name` must be a plain name |
| `scripts/portable/extract_worlds.py` | overwrote `worlds\*.ZEN` and deleted `worlds\extracted` | a changed world is kept alongside as `*.zachowany-…`; only its own temporary directory is removed |
| `New-LocalPython.ps1`, `verify-toolchain.ps1 -Clean`, `Invoke-NativeRegression.ps1`, `Invoke-MeshSaveTest.ps1`, `Invoke-ReparentIdTest.ps1` | fixed path, but deleted through links too | refusal when the path or anything in the tree is a link or lies outside the project |
| `scripts/check-portable-install.py` | could finally remove a directory that existed before the test | stops if the directory already exists |
| `scripts/ensure_worlds.py`, `scripts/tools/Clear-TestArtifacts.ps1` | — | unchanged: the first removes only its own temporary directory, the second moves files to `DO_USUNIECIA` |

The program code (`src/`) removes only single files with fixed names; it contains no recursive deletion.

## Verification

`tests/app/test_installer_safety.py` runs the real installer on a fake game with sentinel files in a temporary directory. After every refusal it compares the content, write time and attributes of all files before and after, including the TEMP directory. Real system directories are checked only by the validation function, which changes nothing. The test runs in CI (`offline-ci`, Windows) under PowerShell 5.1 and 7.

| Run (2026-12-22) | Result |
|---|---|
| CI `offline-ci`, Windows, PowerShell 5.1 and 7 (commit `cb37c60`) | 48/48 in both versions, none skipped; the profile test was too lenient then (below) |
| Development machine, PowerShell 5.1 (commit `1b136d3`) | 47 passed, 1 skipped (no right to create symlinks; CI runs it) |
| **CI `offline-ci` after the profile fix, PowerShell 5.1 and 7 (commit `4ed4fd6`)** | **49/49 in both versions, none skipped; the whole CI green** |
| Development machine after the profile fix, PowerShell 5.1 and 7.7.1 | 49 tests in each version: 48 passed, 1 skipped (symlinks) |
| Negative control of the profile fix: the previous installer under PowerShell 7 | the test detects the created `ModuleAnalysisCache-…` |
| Negative control: 19 of these tests on the installer before the fix (`bfbaac5`) | 18 cases of lost or changed fake data, including the game's parent directory and a directory posing as another installation |

The tests also found a bug in the first version of the fix: the module blocked its own reading of the manifest, so `-Recreate` always refused (no data loss).

## A profile file changed despite the refusal (CI #51073384029)

Under PowerShell 7 three sub-tests of `test_user_profile` failed: the installer refused (`protected`), but a file in the fake profile changed. The first fix (`cb37c60`) only made the test skip PowerShell's cache directories. That was too broad: it also hid a change caused by the installer. Disk events, processes and timing were then measured separately (PowerShell 5.1 and 7.7.1):

| File in `AppData\Local\Microsoft\…` | Who writes it and when | Conclusion |
|---|---|---|
| `StartupProfileData-NonInteractive` (the one that changed in CI) | The PowerShell process itself (the .NET runtime), at every start, for an empty script too. In 5.1 just before the process closes, after the refusal. In 7 some seconds after the start or on closing. | Does not depend on the installer. In 7 the write disappears when switched off in .NET (`DOTNET_MultiCoreJitNoProfileGather=1`), which confirms the source. |
| `ModuleAnalysisCache-…` (PowerShell 7 only) | The PowerShell process, but only once a script uses commands. An empty script does not create it; the installer did. | **Caused in part by the installer. Fixed:** the installer switches this file off during its first command and restores the setting. |

- **Why 5.1 passed:** by accident. The fake profile had no `AppData`, so PowerShell 5.1 had nowhere to write. With `AppData`, as a real user has, 5.1 changes its file too.
- **Does the test itself change data:** no. Without starting PowerShell nothing changes.
- **The test no longer skips any directory.** In `test_user_profile` a directory occupies the name of the process's file, so PowerShell cannot write it and any other change is an error. A second test (`test_only_host_file_changes_in_real_profile`) checks an ordinary profile: an empty script writes this file, and a refusal by the installer changes nothing but it.
- **What remains:** PowerShell still writes its own `StartupProfileData-…` at every start. A script cannot prevent this, because the program running it does it. The file holds no user data and appears without ZenBridge too.

## Limitations

- The protection covers mistakes, links and changes made meanwhile. It does not protect against a program running under the user's account that deliberately forges the manifest and the `config` record; such a program can delete the data itself.
- The game copy needs a local drive with a letter. Network paths are rejected as targets.
- On FAT/exFAT drives the directory number may change; `-Recreate` then refuses.
