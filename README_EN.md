# ZenBridge

**AI-oriented world editor and automation toolkit for Gothic and ZenGin.**

ZenBridge is an independent project being prepared to help AI agents and modders inspect, create, and edit Gothic worlds. Its first target is Gothic II: Night of the Raven. It is not a fork of Spacer.NET, and it is not yet an editor: this repository currently contains project planning and preparation material only.

## Project status

**Preparation stage. No editor features, command interface, or ZEN writer have been implemented or verified.** The technical audit of existing tools and the architecture decision are still future work. The project has no selected software license yet; public visibility alone does not grant reuse rights. See [Project status](docs/PROJECT_STATUS.md), [known limitations](docs/KNOWN_LIMITATIONS.md), and [licensing notes](docs/DECISIONS.md).

## Vision

ZenBridge aims to provide dependable, documented tools that an agent can use through a predictable interface, without requiring a particular AI provider or the author's local environment. The eventual scope may include world structure and VOb editing, WayNet work, validation, safe writes, backups, and undo. These are goals, not available features. See [the project vision](docs/PROJECT_VISION.md) and [feature plan](docs/FEATURES.md).

## Current contents

- Project vision, requirements, roadmap, decisions, safety principles, and future user guidance in [`docs/`](docs/).
- A local Gothic II test copy under `game/` and local source checkouts under `reference/`. These are intentionally excluded from Git and must not be redistributed.
- No ZenBridge implementation or bundled third-party dependency at this stage.

## Portability and game files

Contributors should use their own Gothic installation. Configure game paths locally; never hard-code a developer's Windows account, desktop, or game path in public code or documentation. Do not modify the original game installation. Work on disposable copies and back up a world before changing it. The local `game/`, `reference/`, `backups/`, `build/`, and `logs/` directories are excluded from Git.

## Contributing

Read [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md), and [the safety rules](docs/SAFETY.md) before proposing changes. Check for existing solutions and their licenses before implementation. Preserve source attribution and do not copy code with unclear reuse terms. There is no final architecture, implementation language, build system, or project license decision yet.

## License

**No project license has been selected.** Do not assume permission to use, modify, or redistribute this project or any locally stored reference source. A license decision is deferred until the planned license audit.

## Language

Polish is the primary language of ZenBridge. See [README.md](README.md) for the authoritative Polish version. English translations are optional and secondary.
