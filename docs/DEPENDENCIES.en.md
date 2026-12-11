# Dependencies, reference material and licenses

[Wersja polska](DEPENDENCIES.md) — the Polish version is authoritative.

As of 2026-12-11. **ZenBridge currently has no approved product dependency** and bundles no third-party code. ZenBridge's own license is not selected. License identification below is preliminary (root license file, header); a full audit — history, assets, distribution terms — belongs to the audit stage.

## Development tools (system-wide, shared)

Not distributed with ZenBridge; each developer installs them from official sources.

| Tool | Version | Purpose | License |
|---|---|---|---|
| Visual Studio Build Tools 2022 (MSVC 14.44, Windows SDK 10.0.22621) | 17.14.46 | Windows x86/x64 compiler and headers | Microsoft Build Tools license (accepted by the owner as an individual developer); redistribution only per Microsoft terms |
| CMake | 3.31.9 | build configuration | BSD 3-Clause |
| Ninja | 1.12.1 (bundled with Build Tools) | build execution | Apache 2.0 |
| Git | 2.56.1 | version control | GPL v2 |
| PowerShell | 7.7.1 | scripting | MIT |

## Game assets (local, unpublished)

| Asset | Location | Terms |
|---|---|---|
| Gothic II: Night of the Raven 2.6 PL (test copy) | `game/` | publisher's property; local testing only, never publish |
| G2MDK 2.6 and 2.6a (installers) | `reference/installers/` | MDK EULA (accepted by the owner); do not redistribute |
| Mods in `game/launcher/` | `game/launcher/` | third-party material; do not use in tests, never publish |

## Reference projects (local, Git-ignored)

Details and revisions: [REFERENCE_PROJECTS.md](REFERENCE_PROJECTS.md), [REFERENCE_SOURCES.lock.json](REFERENCE_SOURCES.lock.json). All checkouts are clean.

| Project | Relevance | License (preliminary) |
|---|---|---|
| ZenKit | C++ library reading ZenGin formats incl. ZEN and VDF (write coverage to be checked in the audit); format docs in `docs/engine` | MIT |
| phoenix-studio | CLI tools (zdump, zvdfs, …) on the older phoenix library | MIT |
| SpacerNET_Union + SpacerNET_Interface | existing Spacer.NET world editor (C++ Union back end + C# front end) | MIT |
| AST World Editor | experimental editor/plugin | **no license — do not use** |
| UnionProject | Union plugin template | **no license — do not use** |
| Gothic API (`reference/apis/gothic-api`) | ZenGin engine class headers for G1/G2 | BSD 3-Clause |
| Union API (`reference/apis/union-api`) | Union plugin framework | BSD 3-Clause |

### Submodules (preliminary license-file identification)

| Submodule | License (preliminary) |
|---|---|
| phoenix-studio: CLI11 | BSD 3-Clause |
| phoenix-studio: fmt | MIT-like (LICENSE.rst) |
| phoenix-studio: nlohmann/json | MIT |
| phoenix-studio: phoenix | MIT |
| phoenix-studio: stb | MIT or public domain |
| phoenix: doctest, mio, libsquish | MIT |
| phoenix: glm | MIT / Happy Bunny |
| ZenKit: doctest, libsquish | MIT; `vendor/mio` declared but not fetched |
| Union API: Detours | LICENSE.md (Microsoft) — type to be confirmed |
| Union API: zlib | zlib |
| Union API: ogg, vorbis | BSD 3-Clause (Xiph.org) |

## Rules

- No license means no permission to use, modify or redistribute.
- Before adding a dependency: license and submodule audit, owner decision, entries in `THIRD_PARTY_NOTICES.md` and here, pinned revision.
- Reference code is not copied into `src/` during preparation and audit.
