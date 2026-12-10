# Local test environment

## Author's local copy

The source installation was the single Gothic II folder found on the author's desktop. It is identified by its included Polish readme as Gothic II: Night of the Raven 2.6 PL. The executable metadata reports `Gothic2.exe` as `2.6 (fix)` and `Spacer2.exe` as `2.6 (mod)`. The installation occupies about 3.99 GB (3.72 GiB) across 435 files when inspected, with about 18.46 GB free on the system drive at that time. The exact local path is recorded only in the ignored preparation report.

It includes `System/Spacer2.exe`, game data archives, `_work/Data/Presets`, and `System/SystemPack.ini` plus `Data/SystemPack.vdf`. No `Union.dll`, `System/Union.dll`, or `System/Autorun/Union.dll` was found in the checked paths. This is evidence of SystemPack-related content, not proof of Union. The game and Spacer were not launched.

The source `_work` contains three `.zen` files: `DialogCams.zen`, `Lensflare.zen`, and `LIGHTPRESETS.ZEN`; these are presets, not evidence that editable full world sources are present. The data archives include `Worlds.vdf` and `Worlds_Addon.vdf`, which contain game assets, but no archive extraction or world-file validation was performed.

## Local test copy

A byte-for-byte file copy was requested and made to the ignored `game/` directory, preserving relative paths and timestamps. Copy verification results are recorded in the local, ignored preparation report under `logs/`. Do not publish this directory. Future edits must use an additional working copy of a world, with backup and validation, rather than modifying the original installation or shared baseline.

## Other users

The published project must not require this local copy. Users should configure their own Gothic II installation; the future installer and validation workflow remain requirements only.
