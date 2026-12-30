# ZenGin ZenBridge — Gothic II ZEN world editor for AI agents (1.0.0-rc.2)

[Polski](README.md) · **English** (translation; the Polish version is authoritative)

[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE) [![CI](https://github.com/Scammers7531/ZenGin-ZenBridge/actions/workflows/offline-ci.yml/badge.svg?branch=main)](https://github.com/Scammers7531/ZenGin-ZenBridge/actions/workflows/offline-ci.yml)

**A world editor for Gothic II: Night of the Raven, designed first and foremost for AI agents.**

An agent opens a world, looks around it, rearranges objects, checks the result in the original game engine and saves it — through a single JSON command interface, with no clicking and no simulated mouse. A human can watch the agent work in an optional GUI.

> **This is a release candidate, [1.0.0-rc.2](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.2), not the stable 1.0.** It fixes the errors that kept RC1 from saving worlds made in the Spacer, such as the GO3 mod. It passed the regression in the game, but the test on the original GO3 has not been repeated yet. World saving is experimental. Work on copies only. See [limitations](#limitations).

![ZenBridge GUI: the Khorinis object tree, a 3D preview from the original Gothic II engine and three barrels added through the API](docs/images/zenbridge-gui.jpg)

ZenBridge is a programmatic alternative to Spacer II for Gothic modding. [Getting started](#getting-started) · [AI usage](docs/AI_USAGE.en.md) · [API](docs/APP.en.md) · [Compatibility](docs/COMPATIBILITY.en.md)

## What it does

| | |
|---|---|
| **One API** | 243 commands behind a single interface (stdio, or HTTP on `127.0.0.1`). An agent discovers them itself with `describe`. |
| **World editing** | VObs (add, remove, move, rotate, properties, hierarchy, prefabs, bulk operations) and the WayNet (points, connections, analysis, paths). |
| **Level geometry** | Editing faces, materials, UV, portals and sectors, merging worlds and meshes; the mesh, BSP and lighting are compiled by the original engine. |
| **Special objects** | Triggers, movers, camera paths, zones, NPCs and classes created by the engine itself; assembling a mod (`mod_build`). |
| **3D preview** | Rendered by the original Gothic II engine, not an approximation. PNG screenshots that state which world revision they show. |
| **Camera** | Programmatic camera placement and movement, automatic framing of an object or area. |
| **Object recognition in the image** | `observe` returns a frame with the visible objects and their ids, `pick` tells what is under a pixel, `object_visibility` tells whether an object is occluded. |
| **Models and placement** | Preview a model before adding it, evaluate a spot (ground, slope, collisions, clearances), put objects on the ground. |
| **Live sync** | Moves, rotations, deletions and adding a simple object reach the running game in a fraction of a second, without reloading the world. |
| **Safety** | Work on a copy, undo/redo, saving to a new file with a backup and verification by re-reading it, session recovery after a program or game crash. A world read with errors is never saved silently. |
| **GUI (optional)** | A browser page for watching the agent and for manual debugging. The agent does not need it. |

Editing, the WayNet, queries and saving work **without the game**. Gothic II is needed for the 3D preview and perception.

## Screenshots

| Five barrels placed automatically with `evaluate_placement`: on the ground, no intersections | A frame from `observe`: along with it the agent gets the barrel's id, its pixel rectangle and the distance |
|---|---|
| ![Five barrels placed automatically on a forest road near Khorinis](docs/images/zenbridge-rozmieszczanie.jpg) | ![A barrel at a fork in the road in a frame from the observe command](docs/images/zenbridge-observe.jpg) |

The screenshots come from ZenBridge running against a copy of Gothic II: Night of the Raven. The game artwork visible in them belongs to its rights holders (Gothic II: Piranha Bytes / THQ Nordic) and is shown only to illustrate how the tool works. The repository contains no game files. ZenBridge is not affiliated with the game's developer or publisher.

## Getting started

**The easiest way: the ready-made package (Windows 10 or 11, x64).**

1. Download `zenbridge-1.0.0-rc.2-windows-x64.zip` from the [v1.0.0-rc.2 release](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.2) and unpack it to any folder.
2. Run `Install-ZenBridge.cmd`. The installer makes a separate copy of your game and does not change the original. The 3D preview needs Union 1.0m.
3. Run `zenbridge.cmd`.

Details: [installation](docs/INSTALLATION.en.md), [user guide](docs/USER_GUIDE.en.md). The package contains neither game files nor Union.

**The steps below are for building from the repository.**

You need Windows 10 or 11. There are two stages: **A** is enough to edit worlds, **B** adds the 3D preview.

### A. World editing (no game needed)

Install [Git](https://git-scm.com/download/win), [Python 3.10+](https://www.python.org/downloads/windows/) (available as `python`), [CMake 3.20+](https://cmake.org/download/) and [Visual Studio 2022 Build Tools](https://visualstudio.microsoft.com/downloads/) with "Desktop development with C++".

In PowerShell:

```powershell
git clone -c core.autocrlf=false https://github.com/Scammers7531/ZenGin-ZenBridge.git
```

```powershell
cd ZenGin-ZenBridge
```

```powershell
& "$env:ProgramFiles\Git\bin\bash.exe" scripts/fetch-zenkit.sh
```

```powershell
cmake -S . -B build -G "Visual Studio 17 2022" -A x64
```

```powershell
cmake --build build --config Release --parallel
```

That's it. Start the program:

```powershell
.\zenbridge.cmd
```

A GUI opens in your browser. Enter the path to a **copy** of a `.ZEN` file and click "Otwórz" (Open; the GUI is in Polish). The game's worlds are packed in VDF archives; a tool such as GothicVDFS extracts them.

> Without a compiler: the [offline-portable-windows](https://github.com/Scammers7531/ZenGin-ZenBridge/actions/workflows/offline-portable-windows.yml) workflow builds a ready `zenbridge-offline.exe` (downloading the artifact requires a GitHub login). Unpack it and point the `ZENBRIDGE_OFFLINE_EXE` environment variable at it before running `zenbridge.cmd`.

### B. 3D preview in the original engine

From the repository this stage is manual (in the package the installer does it). It is aimed at people familiar with Gothic modding.

1. Prepare a **separate copy** of Gothic II: Night of the Raven 2.6 with Union 1.0m installed. Run it once by hand so the game finishes its first-run setup, and set `playLogoVideos=0` in its `System\Gothic.ini`.
2. Build the 32-bit plugin. It needs two SDKs (both BSD-3-Clause), at pinned revisions:

   ```powershell
   git clone https://gitlab.com/union-framework/union-api.git reference/apis/union-api
   ```

   ```powershell
   git -C reference/apis/union-api checkout 167c5573653a8d89c1fee01865b1ac4502935e3f
   ```

   ```powershell
   git -C reference/apis/union-api submodule update --init --recursive
   ```

   ```powershell
   git clone https://gitlab.com/union-framework/gothic-api.git reference/apis/gothic-api
   ```

   ```powershell
   git -C reference/apis/gothic-api checkout 6e554b0acb199c9544037fb7136e07fad44a2fc4
   ```

   ```powershell
   cmake -S src/native -B build/integration-native-x86 -G "Visual Studio 17 2022" -A Win32
   ```

   ```powershell
   cmake --build build/integration-native-x86 --config Release
   ```

3. Point ZenBridge at the game copy in `config\local.zenbridge.json`:

   ```json
   { "game_dir": "C:/Games/Gothic2-Test" }
   ```

4. Run `.\zenbridge.cmd`, open a world and click "Odśwież podgląd" (Refresh preview). The program installs the plugin into the game copy and starts the game in a window. The first preview takes about 45 seconds.

ZenBridge refuses to start the engine from the `game/` directory of the repository, which is reserved for the untouchable original. Stage B is verified on the development machine; it has not been independently tested on a clean one yet — if something does not match, [open an issue](https://github.com/Scammers7531/ZenGin-ZenBridge/issues).

## Connecting an AI agent

ZenBridge is not tied to any model or vendor. Any agent that can run a program or send an HTTP request will do (for example Claude Code, Codex, Cursor, or your own script).

**The easiest way:** open your agent in the `ZenGin-ZenBridge` directory and paste:

```text
You can use ZenBridge, a Gothic II world editor. Run `.\zenbridge.cmd stdio` as a process
and talk to it: one JSON command per line on stdin, one JSON response per line on stdout.
Start with {"command": "describe"}. Documentation: docs/APP.en.md.
Work on copies of worlds only. Task: <describe what it should do>
```

The protocol itself:

```json
{"command": "describe"}
{"command": "open_world", "params": {"path": "C:/copies/NEWWORLD.ZEN"}}
{"command": "find_objects", "params": {"name_contains": "BARREL", "limit": 5}}
{"command": "move_object", "params": {"id": "vob:12", "position": [0, 100, 0], "relative": true}}
{"command": "refresh_preview"}
{"command": "observe"}
{"command": "save_world", "params": {"name": "my-change"}}
{"command": "shutdown"}
```

A response is always `{"ok": true, "result": {...}}` or `{"ok": false, "error": {"code": "...", "message": "..."}}`. Command descriptions and error messages are currently in Polish; command and parameter names are in English.

**Over HTTP:** `.\zenbridge.cmd serve` prints `{"url": "...", "token": "..."}` on its first line; commands are sent as `POST <url>api` with the `X-ZenBridge-Token` header. To watch the agent in the GUI, run `.\zenbridge.cmd` without arguments and give the agent the address and token the program prints.

ZenBridge has no MCP server mode.

## Test results

| What was checked | How | Result |
|---|---|---|
| Full regression of the candidate: 55 items, including compiling the three original worlds, 100 world swaps and game crashes | Gothic II on a test copy, [RC report](docs/RC_REPORT.en.md) | **55/55** |
| Independent audit: 8 findings | [answer to the audit](docs/AUDIT_RESPONSE_2026-12-25.en.md) | all closed |
| Effect of each of the 243 commands and refusal of wrong input | `scripts/app/command_coverage.py` | **243/243**, refusals 237/237 |
| Basic agent workflow: open, preview, edit, WayNet, undo/redo, save, reopen, killing the backend and the game mid-session | Gothic II, a copy of Khorinis, `scripts/app/scenario.py` | **54/54** |
| Perception, live sync, occlusion, automatic placement, simulation | Gothic II, a copy of Khorinis, `scripts/app/scenario_agent.py` | **68/68** |
| Pixel → world point → pixel agreement (1600×900, 4 cameras, 48 points) | same | median **0.00 px**, p95 0.01 px |
| Edit → save → reopen in the game, five consecutive cycles on three worlds | `scripts/native/Invoke-EditCycle.ps1` | **19/19** in every cycle |
| Automated tests of the backend and the program | CI: Linux GCC, Linux ASan/UBSan, Windows MSVC | [current status](https://github.com/Scammers7531/ZenGin-ZenBridge/actions) |

The in-game scenarios need Gothic II, so they run locally, not in CI.

## Performance

Khorinis (over 23,000 objects), one development machine, single runs of `scripts/app/benchmark.py`:

| Operation | Time |
|---|---|
| Preview refresh after moving an object | **0.21 s** |
| Full preview reload (changes that cannot be applied live) | 22.3 s |
| First preview, including game start | 42.2 s |
| World save with verification by re-reading | 30.3 s |
| Offline backend memory (working / peak after save) | 258 / 334 MB |

## Limitations

- **World saving is experimental.** Every save is a new file and is verified, but not every object class and not every world has been checked in the game. Keep backups.
- **Trying RC1 on a large mod (GO3) revealed blocked saving.** RC2 fixes it ([report](docs/RC1_GO3_REPORT.en.md)), but this still has to be confirmed on the original GO3. Not tested on a fresh Windows 11.
- Compiling geometry and lighting needs the 3D preview. A large world takes long: NEWWORLD about an hour on a slow computer.
- Lighting recomputed only in a region is provisional and not faster than a full relight. Before the final save the program requires relighting the whole world.
- Objects of classes unknown to ZenKit (e.g. from mods) are carried over unchanged in the default save format. When that is not possible, the program refuses to save rather than lose data.
- Only simple changes sync live; the rest need a full preview reload (about 22 s on Khorinis).
- About 0.3% of Khorinis objects cannot be unambiguously matched to an object in the engine; `pick` returns no id for them.
- One open world at a time. The `undo` history survives saving.
- The 3D preview needs Windows, your own game and Union. The panel and messages are in Polish.

Full list: [docs/KNOWN_LIMITATIONS.en.md](docs/KNOWN_LIMITATIONS.en.md).

## Before the stable 1.0

What remains is a repeated test on a mod copy (GO3), any fixes it brings and the release decision. Criteria: [GOAL.en.md](GOAL.en.md), comparison with Spacer II: [parity matrix](docs/SPACER_PARITY_MATRIX.en.md).

## How it is built

- `src/app/` — the ZenBridge program: unified API, session, preview, perception (Python, standard library only);
- `src/offline/` — the `zenbridge-offline` backend: reading, editing and saving ZEN files (C++20, [ZenKit](https://github.com/GothicKit/ZenKit); 143 low-level commands, of which the program exposes the relevant ones in its API);
- `src/native/` — the plugin for the original engine (C++, Union API).

An agent only talks to the program; it does not need to know the other two components.

## Related project

[ZenGin DevBridge](https://github.com/Scammers7531/ZenGin-DevBridge) controls gameplay and automates mod testing inside Gothic II. ZenBridge edits ZEN worlds; DevBridge tests gameplay in a separately prepared game. They are independent: neither requires the other. Together they can support an agent-driven edit → test → review workflow; integration is not a turnkey end-to-end modding system.

## FAQ

**Can AI edit Gothic II worlds?** Yes: use the unified JSON API (`stdio` or local HTTP), start with `describe` and open a copy of a ZEN file.

**Does ZenBridge replace Spacer II?** For an agent's work, yes: all 25 areas have evidence from the game, and the [parity matrix](docs/SPACER_PARITY_MATRIX.en.md) describes the differences and deliberate exclusions. It is still a candidate, not a stable release.

**Do I need Gothic II or Union?** Not for offline editing; both are needed for the 3D preview and compilation ([compatibility](docs/COMPATIBILITY.en.md)). The installer is in the [package](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.2).

## Documentation

- [AI usage](docs/AI_USAGE.en.md) · [compatibility](docs/COMPATIBILITY.en.md) · [contributing](CONTRIBUTING.en.md) · [security](SECURITY.en.md)
- [1.0 candidate report](docs/RC_REPORT.en.md) · [answer to the audit](docs/AUDIT_RESPONSE_2026-12-25.en.md)
- [The ZenBridge program and its API](docs/APP.en.md)
- [Project status](docs/PROJECT_STATUS.en.md) · [known limitations](docs/KNOWN_LIMITATIONS.en.md) · [changelog](CHANGELOG.en.md)
- [Spacer II parity matrix](docs/SPACER_PARITY_MATRIX.en.md)
- [Offline backend commands](docs/COMMANDS_OFFLINE.md)
- [Safety rules](docs/SAFETY.en.md) · [dependencies](docs/DEPENDENCIES.en.md)

## License

The project's code is open source under the permissive [MIT license](LICENSE).

Anyone may use the code free of charge, copy, modify and extend it, create forks, completely repurpose the project, combine it with other software, and publish, redistribute or sell their own versions — including for commercial and closed-source use. No additional permission from the author or publication of your own modifications is required. When distributing the code or substantial portions of it, retain the copyright notice and the full MIT license text.

You are not limited to the project's original vision. We encourage experimentation and using this technology for your own purposes.

The MIT license does not cover third-party components, logos or Gothic II assets; their own terms apply. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Language

Polish is the primary language of the project; English versions (`*.en.md`) are translations. The Polish version wins on conflict.
