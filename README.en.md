# ZenGin ZenBridge

[Wersja polska](README.md) — the Polish version is authoritative.

**A future tool for AI agents to inspect, edit and verify ZenGin (Gothic II) worlds.**

ZenBridge is an independent project meant to let AI agents and modders inspect, edit and check Gothic worlds — ZEN files — through a predictable, documented interface, similar in purpose to the Spacer editor but designed for automation. The first target is Gothic II: Night of the Raven. It is not a fork of Spacer.NET or any other editor.

## Project status

**Preparation stage. ZenBridge does not yet contain any working feature** — no editor, command interface, parser or ZEN writer. The development environment, documentation and research material are prepared. Architecture, implementation language and license are not chosen.

- Mission and direction: [PROJECT.en.md](PROJECT.en.md)
- Detailed status: [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md)
- Backlog: [docs/ROADMAP.en.md](docs/ROADMAP.en.md)
- Known limitations: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)

## Planned capabilities

Eventually: world and VOb structure inspection, search, validation, VOb and WayNet editing, world comparison and safe writing with backup and rollback. **These are plans, not available features.** See [docs/FEATURES.md](docs/FEATURES.md) and [safety rules](docs/SAFETY.en.md).

## ZenBridge and DevBridge

[ZenGin DevBridge](https://github.com/Scammers7531/ZenGin-DevBridge) diagnoses and tests the running game; ZenBridge targets world analysis and editing. They may complement each other, but neither requires the other.

## Requirements

- **End user of a future release:** Gothic II: Night of the Raven 2.6, G2MDK 2.6 and 2.6a update (design assumption; no release yet). No compiler needed.
- **Developer:** Windows, Visual Studio Build Tools 2022 (MSVC x86/x64, Windows SDK), CMake ≥ 3.24, Ninja, Git, PowerShell 7. Setup and toolchain check: [docs/ENVIRONMENT.en.md](docs/ENVIRONMENT.en.md).

## Repository layout

`docs/` documentation · `scripts/` environment scripts · `src/`, `tests/`, `tools/`, `examples/`, `third_party/` — prepared, empty until the architecture decision. Local `game/`, `reference/`, `sandbox/`, `backups/`, `build/` and `logs/` are Git-ignored and never published.

## Game files and portability

Use your own Gothic installation and never modify the original — work on copies. Keep local paths in `config/local.*`. The repository does not and must not contain game files, worlds or mods.

## Contributing

Read [AGENTS.en.md](AGENTS.en.md), [PROJECT.en.md](PROJECT.en.md), [CONTRIBUTING.md](CONTRIBUTING.md) and [the safety rules](docs/SAFETY.en.md) first. Dependencies and licenses: [docs/DEPENDENCIES.en.md](docs/DEPENDENCIES.en.md).

## License

**No project license has been selected.** Do not assume permission to use, modify or redistribute this project or the reference material.

## Language

Polish is the primary language; English versions (`*.en.md`) are translations. The Polish version wins on conflict.
