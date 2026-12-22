# ZenBridge: user guide

[Polska wersja](USER_GUIDE.md) (authoritative)

ZenBridge is a world editor for Gothic II: Night of the Raven built for AI agents (a Spacer II replacement), with a graphical preview from the original engine. The agent works through the command interface ([AGENT_GUIDE.en.md](AGENT_GUIDE.en.md)); you can watch its work in a browser.

## Requirements

- Windows 10/11 (64-bit), about 2 GB of free disk space.
- Gothic II: Night of the Raven 2.6 (your own copy; ZenBridge contains no game assets).
- **Union 1.0m** for the 3D preview and compilation. If your game has it, the installer uses it from there; if not, give a folder with the Union files (`-UnionFrom`) or put them in `union\`. Union is a separate Gothic community program; ZenBridge does not bundle it.
- Without the game and Union, offline editing works: objects, WayNet, saving, analysis and validation of worlds.

## Installation

1. Unpack the package to any folder (e.g. `D:\ZenBridge`).
2. Run `Install-ZenBridge.cmd` (or `powershell -ExecutionPolicy Bypass -File .\Install-ZenBridge.ps1 -GamePath "D:\Games\Gothic II"`). The installer:
   - finds the game (registry, Steam, GOG) or uses `-GamePath`;
   - creates a **copy** of the game in `game-copy\` (about 1.2 GB; without saves, speech, videos and launcher) and never changes the original;
   - adds Union (if needed) and the ZenBridge plugin to the copy;
   - extracts the original worlds (`OLDWORLD`, `NEWWORLD`, `ADDONWORLD`) into `worlds\` with SHA-256 sums;
   - writes `config\local.zenbridge.json`.
   If the ZenBridge folder path has non-Latin characters (such as a `C:\Users\Paweł` profile), give a Latin-only place for the game copy: `-Target "C:\ZenBridge-game"`. Union does not start the game from a path with such characters; ZenBridge itself can stay there.
3. `Install-ZenBridge.ps1 -Check` checks the installation.
4. `-Recreate` rebuilds the game copy, but **only** one created by this same ZenBridge in which nothing has changed since installation. Once you have used the preview, the copy contains new files, so the installer will usually refuse and delete nothing. In that case create the copy in a new directory, e.g. `-Target "C:\ZenBridge-game-2"`; ZenBridge starts using it at once. Delete the old one yourself after checking that it holds none of your worlds or saves. Details: [INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md).

## Running

| Command | Effect |
|---|---|
| `zenbridge.cmd` | GUI in the browser (server on `127.0.0.1` only, access by the token in the address) |
| `zenbridge.cmd serve` | HTTP server for an agent; token on the first line |
| `zenbridge.cmd stdio` | JSON commands one per line (for agents that start a process) |

## GUI

The window shows the world as rendered by the Gothic II engine, the object tree (hierarchy), the properties of the selected object, game resources (models and textures), the WayNet and a change log with revisions, including those made by the agent. The GUI and the agent use the **same** editing system: a change made by one is visible to the other, and Undo/Redo apply to the shared history. The status bar shows whether the preview is current (`current`) or outdated (`stale`).

## Files and safety

- `worlds\` original worlds (read only, do not change).
- `work\saves\` worlds saved by ZenBridge (each verified by re-reading); `work\exports\` helper files; `work\screens\` screenshots.
- To play a saved world, copy the `.ZEN` file to `game-copy\_work\Data\Worlds\` and run it in the game copy, or bring it into your mod the usual way. ZenBridge never puts anything into the original installation.
- Do not publish game files or the worlds from `worlds\`: they contain copyrighted assets.

## Troubleshooting

| Symptom | What to do |
|---|---|
| Installer: "Nie znaleziono Gothic II" (game not found) | give `-GamePath` with a folder containing `System\Gothic2.exe` and `Data\Worlds_Addon.vdf` |
| "Brak Union" (no Union) | give `-UnionFrom` or put the Union files in `union\`, then `-Recreate`; if the installer refuses, give a new `-Target` directory |
| Message `[ZB-SAFE:…]` | the installer refused because it could have deleted or overwritten someone's data; nothing was removed. Codes: [INSTALLER_SAFETY.en.md](INSTALLER_SAFETY.en.md) |
| Preview `engine_down` | `refresh_preview` starts the game again; if that fails, run `Install-ZenBridge.ps1 -Check` |
| Not enough space | the installation needs about 2 GB; screenshots and saves in `work\` can be deleted |
| Compiling a large world takes long | NEWWORLD about an hour on a dual-core computer; that is compute time, not a failure |

Known limits: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) (Polish). Comparison with Spacer II: [SPACER_PARITY_MATRIX.en.md](SPACER_PARITY_MATRIX.en.md).
