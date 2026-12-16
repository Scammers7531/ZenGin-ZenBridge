# ZenGin ZenBridge

[Wersja polska](README.md) — the Polish version is authoritative.

**An independent world editor for Gothic II (ZenGin) designed for AI agents.**

ZenBridge is an independent project meant to let AI agents and modders inspect, edit and check Gothic worlds — ZEN files — through a predictable, documented interface, similar in purpose to the Spacer editor but designed for automation. The first target is Gothic II: Night of the Raven. It is not a fork of Spacer.NET or any other editor.

## Project status

**The offline backend (`zenbridge-offline`) works; 1.0 has not been announced.** It edits Gothic II: Night of the Raven `.ZEN` files without the game through a JSON interface for AI agents (129 commands): queries, editing with undo/redo and atomic batches, WayNet, navigation, procedural placement, VDF/MOD assets, Daedalus scripts, prefabs, simple models, change sets independent of ZEN saving, validation and repair. **World saving is experimental and off by default** — not confirmed on real worlds (see [known limitations](docs/KNOWN_LIMITATIONS.md)). The 3D view through ZenGin (native backend) is developed on separate local-agent branches and is not part of this branch.

Apart from reading and validating three Night of the Raven worlds, everything was tested **on synthetic data only** (Linux/Windows CI, ASan). Details: [docs/HANDOVER_EN.md](docs/HANDOVER_EN.md).

- **Start here (taking over):** [docs/HANDOVER_EN.md](docs/HANDOVER_EN.md) · branch integration: [docs/INTEGRATION_BRANCHES.en.md](docs/INTEGRATION_BRANCHES.en.md)
- Mission: [PROJECT.en.md](PROJECT.en.md) · queue of stages: [docs/QUEUE_PL.md](docs/QUEUE_PL.md) (Polish)
- Spacer II parity matrix: [docs/SPACER_PARITY_MATRIX.en.md](docs/SPACER_PARITY_MATRIX.en.md)
- Commands: [docs/COMMANDS_OFFLINE.md](docs/COMMANDS_OFFLINE.md) · for AI agents: [docs/AI_USAGE.md](docs/AI_USAGE.md) (Polish)
- Known limitations: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)

## Quick start (the ZenBridge program)

One program with a GUI and a single interface for AI agents: world editing, WayNet, undo/redo, verified saving and a 3D preview rendered by the original Gothic II engine. Checked in the game on a copy of Khorinis. Requirements and full instructions: [docs/APP.en.md](docs/APP.en.md).

```powershell
.\zenbridge.cmd
```

## Quick start (offline backend)

```sh
scripts/fetch-zenkit.sh                       # pinned ZenKit + patches
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build --parallel
ctest --test-dir build --output-on-failure
build/src/offline/zenbridge-offline '{"command":"capabilities"}'
```
A ready Windows package (program, docs, examples, sources with dependencies for an offline rebuild, checksums) is built by the `offline-portable-windows` workflow. See [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Target capabilities (1.0)

Full functional equivalence with Spacer II for Gothic II NK, fully programmatic: 3D view with programmatic camera and screenshots (ZenGin), world compilation, editing of all classes, WayNet, assets and safe saving with backup. Part is done offline (synthetically), part needs the native backend — see the [matrix](docs/SPACER_PARITY_MATRIX.en.md) and [docs/FEATURES.md](docs/FEATURES.md).

## ZenBridge and DevBridge

[ZenGin DevBridge](https://github.com/Scammers7531/ZenGin-DevBridge) diagnoses and tests the running game; ZenBridge targets world analysis and editing. They may complement each other, but neither requires the other.

## Requirements

- **End user of a future release:** Gothic II: Night of the Raven 2.6, G2MDK 2.6 and 2.6a update (design assumption; no release yet). No compiler needed.
- **Offline-backend developer:** CMake ≥ 3.20, a C++20 compiler (GCC 13 or MSVC 2022), Git, Python 3. The native (x86) backend additionally needs 32-bit MSVC, Union API and Gothic API ([docs/ENVIRONMENT.en.md](docs/ENVIRONMENT.en.md)).

## Repository layout

`src/offline/` offline backend · `tests/offline/` tests · `docs/` documentation · `scripts/` build, packaging, acceptance · `patches/zenkit/` ZenKit patches · `examples/agent/` agent examples · `.github/workflows/` CI. `src/native/` (native backend) is developed by the local agent on separate branches. Local `game/`, `reference/`, `sandbox/`, `backups/`, `build/` and `logs/` are Git-ignored and never published.

## Game files and portability

Use your own Gothic installation and never modify the original — work on copies. Keep local paths in `config/local.*`. The repository does not and must not contain game files, worlds or mods.

## Contributing

Read [AGENTS.en.md](AGENTS.en.md), [PROJECT.en.md](PROJECT.en.md), [CONTRIBUTING.md](CONTRIBUTING.md) and [the safety rules](docs/SAFETY.en.md) first. Dependencies and licenses: [docs/DEPENDENCIES.en.md](docs/DEPENDENCIES.en.md).

## License

**No project license has been selected.** Do not assume permission to use, modify or redistribute this project or the reference material.

## Language

Polish is the primary language; English versions (`*.en.md`) are translations. The Polish version wins on conflict.
