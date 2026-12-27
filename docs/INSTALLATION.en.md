# Installation

[Wersja polska](INSTALLATION.md) — the Polish version is authoritative.

## Portable package (Windows x64)

One folder holds everything the program needs (Python, the program, the offline engine, the 3D preview plugin, documentation, the installer). Game assets are not included. The program files are not digitally signed, so Windows may warn before running them.

1. Download `zenbridge-1.0.0-rc.1-windows-x64.zip` from the [v1.0.0-rc.1 release](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1). Compare the checksum from PowerShell (`Get-FileHash .\zenbridge-1.0.0-rc.1-windows-x64.zip`) with the `.sha256` file next to the package.
2. Unpack it to any folder.
3. Run `Install-ZenBridge.cmd` (or `Install-ZenBridge.ps1 -GamePath <game folder> [-UnionFrom <Union folder>]`). The installer makes a copy of the game in `game-copy\`, extracts the worlds to `worlds\` and writes `config\local.zenbridge.json`.
4. `zenbridge.cmd` (GUI), `zenbridge.cmd stdio` or `zenbridge.cmd serve` (agent).

Details, requirements (including Union 1.0m, which ZenBridge does not bundle) and troubleshooting: [USER_GUIDE.en.md](USER_GUIDE.en.md). The package is built by `scripts/package-portable-app.py`.

## From the repository (developers)

The program runs from a cloned repository: [README.en.md, "Getting started"](../README.en.md#getting-started) and [APP.en.md](APP.en.md) (modes, path configuration). The offline backend from CI (`offline-portable-windows`) works once `ZENBRIDGE_OFFLINE_EXE` is set.

## Gothic data

Use your own installation of Gothic II: Night of the Raven 2.6 and work on copies. Do not copy game files into the repository. The 3D preview needs a game copy with Union 1.0m (the installer prepares it).
