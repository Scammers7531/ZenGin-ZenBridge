# Dependencies, reference material and licenses

> **As of 2026-12-22:** ZenBridge is under the MIT licence. The audit of the components bundled in the package is complete: [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md). Microsoft Detours is under MIT. The text below is historical.

[Wersja polska](DEPENDENCIES.md) — the Polish version is authoritative.

As of 2026-12-21: ZenBridge's own code is licensed under [MIT](../LICENSE). The offline backend uses ZenKit and nlohmann/json (MIT); the native plugin uses Union API and Gothic API (BSD-3-Clause). See [third-party notices](../THIRD_PARTY_NOTICES.md) for revisions and exceptions. The table below preserves the historical inventory from 2026-12-11, when no product dependency had been approved. License identification below is preliminary (root license file, header); a full audit — history, assets, distribution terms — belongs to the audit stage.

## Development tools (system-wide, shared)

Not distributed with ZenBridge; each developer installs them from official sources.

| Tool | Version | Purpose | License |
|---|---|---|---|
| Visual Studio Build Tools 2022 (MSVC 14.44, Windows SDK 10.0.22621) | 17.14.46 | Windows x86/x64 compiler and headers | Microsoft Build Tools license (accepted by the owner as an individual developer); redistribution only per Microsoft terms |
| CMake | 3.31.9 | build configuration | BSD 3-Clause |
| Ninja | 1.12.1 (bundled with Build Tools) | build execution | Apache 2.0 |
| Git | 2.56.1 | version control | GPL v2 |
| PowerShell | 7.7.1 | scripting | MIT |

## Research tools (local, `tools/local/`, ignored)

| Tool | Version / source | Purpose | License |
|---|---|---|---|
| GothicVDFS | 2.6 (mod), Nico Bendlin; `http://www.bendlins.de/nico/gothic2/GothicVDFS.zip`; exe SHA-256 `DB383973D0F7D198F971767D330D42D4042CBC9C8186B43D85A19AAC3D286A20`; unsigned | world extraction from VDF (CLI `/X`) | BSD 3-Clause (ReadMe.txt); VDFS format © TRIACOM |
| ZenKit (research copy in `build/research/zenkit-src`) | 1.3.0, `b2fb9e1`, with MSVC `strftime` patch | reading and write-testing worlds | MIT |

**ZenKit as a future dependency:** reading — recommended candidate; `World::save()` writing — not usable without fixes (see [research](research/2026-12-11-zenkit-worlds.en.md)). Final approval belongs to the owner.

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
