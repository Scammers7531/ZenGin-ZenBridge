# Cloud handoff

> **Historical document.** It describes an earlier stage of the project and is not a current guide. Current state: [README](../README.en.md), [PROJECT_STATUS.en.md](PROJECT_STATUS.en.md), [APP.en.md](APP.en.md).

[Polska wersja (obowiązująca)](CLOUD_HANDOFF.md)

> **Historical document (2026-12-11), predates the offline backend.** Current handover: [HANDOVER_EN.md](HANDOVER_EN.md).

State as of 2026-12-11. This document lets an agent that only has this GitHub repository continue ZenBridge without access to the owner's computer and without repeating the research. The Polish version is authoritative; if they differ, follow the Polish text. Read first: [AGENTS.en.md](../AGENTS.en.md), [PROJECT.en.md](../PROJECT.en.md) and [PROJECT_VISION.md](PROJECT_VISION.md).

## 1. Goal and binding vision

ZenBridge is an **independent, public editor of Gothic worlds designed primarily for AI agents**: a programmatic counterpart of Spacer. It is not only a ZEN parser, a console tool, a ZenKit version, a Spacer.NET fork, or a DevBridge extension.

Fundamental requirements that must be kept:
- **3D preview** rendered preferably by ZenGin; camera, selection and screenshots available programmatically.
- Every significant function available programmatically; basic operations work without image analysis.
- One interface for the agent; backends (offline, native) are an internal detail.
- Integrate existing, proven, licence-compatible solutions instead of implementing them from scratch.

Full description: [PROJECT_VISION.md](PROJECT_VISION.md). A hybrid architecture is preferred but **not decided** ([ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md)).

**Do not start new implementation** without the owner's approval. The current stage is preparation and research.

## 2. Repository state

- Repository: `https://github.com/Scammers7531/ZenGin-ZenBridge`
- Working branch for the agent: `claude/project-thread-05y4en` (required by the project's rules).
- `origin/main` previously pointed at `2ab2604`. The preparation commits are listed below; use `git log` on the branch for the latest commit.
- Game files, worlds, backups, logs and `sandbox/` output are in `.gitignore` and **are not in the repository**. Never add them.

Key commits (oldest first):

| Commit | Content |
|---|---|
| `cd98f54` | Environment preparation and cleanup |
| `d01f5c8` | Test worlds (provenance only, no files) and ZenKit read research |
| `ffc95f4` | Analysis of ZenKit write defects and native saving in SpacerNET_Union |
| `4f5bc9a` | ZenKit write fixes as a patch, SpacerNET exports, feature matrix |
| `b7e27b0` | Vision documentation (PL/EN) |
| `365d16b`, `c605278`, `8c92209`, `7dd7410` | Three engine test attempts (negative result) |

## 3. Research results (confirmed and static tests)

Each claim is marked **confirmed** (result on real data), **static test** (code, documentation or build analysis) or **hypothesis** (not tested).

### 3.1 ZenKit reading
- **Confirmed:** ZenKit 1.3.0 (MIT) reads 6 full Gothic II worlds (NK: NEWWORLD, OLDWORLD, ADDONWORLD; G2: NEWWORLD, OLDWORLD, DRAGONISLAND) without warnings. Object counts match the independent reader `bsdump` (`research/zenkit-probe/bsdump.cc`).
- Details: [docs/research/2026-12-11-zenkit-worlds.en.md](research/2026-12-11-zenkit-worlds.en.md).

### 3.2 ZenKit writing and fixes
- **Confirmed:** `World::save()` without fixes changes data. On Windows the `strftime` patch (MSVC) is required.
- Seven write defects were fixed in a research copy. Patches to apply (`git am`, `git format-patch` format, two parts: MSVC strftime and the seven write fixes): [patches/zenkit/](../patches/zenkit/), with the ZenKit MIT licence and a description in the [README](../patches/zenkit/README.md). The older `research/zenkit-probe/*.patch` files (`diff -ruN`) are kept for history and do not apply cleanly with `git apply`.
- **Confirmed:** after the fixes, the number of differing dump lines fell from 15,158 to 63 (NK OLDWORLD), from 20,249 to 73 (NK ADDONWORLD), from 43,148 to 235 (NK NEWWORLD). G2: OLDWORLD 63, NEWWORLD 219, DRAGONISLAND 110.
- **Open:** `dataRaw` records (14–49 records), `originalPose` and header version of `zCCamTrj_KeyFrame`, chunk `B020` (1-byte overflow warning and header length), `C000` (BSP hash), bool representation (`0xFFFFFFFF` → `1`), and the difference between passes 1 and 2. See [docs/research/2026-12-11-zenkit-fixes-and-matrix.en.md](research/2026-12-11-zenkit-fixes-and-matrix.en.md), section 3.
- **Static test:** the patch passes `patch -p1 --dry-run` on a clean copy of `reference/ZenKit` (full `src/` and `include/` trees).

### 3.3 SpacerNET_Union and native saving
- **Static test:** 180 `Extern_*` exports and 104 UI callbacks (`GetProcAddress`) were grouped by function. The `ASCII_PROPS` mechanism is described as a universal property-editing interface.
- Analysis of native saving and adaptation without a fork: [docs/research/2026-12-11-native-save-spacernet.en.md](research/2026-12-11-native-save-spacernet.en.md).
- SpacerNET_Union needs `v140_xp` (not installed) and files from its binary release (`zwe_controller.dll`, `SpacerNET.patch`), which are not in the repository. Do not install old compiler sets just to build all of Spacer.NET.

### 3.4 Native engine attempt (negative)
- **Confirmed:** Union API was built out of tree (x86, MSVC 14.44, CMake 3.31.9, Ninja 1.12.1; 65 steps without errors). Nothing was written to `reference/`.
- **Confirmed:** in a copy of the game, the test plugin loaded and installed a Detours hook, but **the game loop was never observed** in three attempts (the last one with intro videos disabled). OLDWORLD was not loaded and no native save was performed, so **there is no comparison with ZenKit**.
- Cause unknown (hypotheses: a block before the game loop; a wrong hook function). Details and next steps: [docs/research/2026-12-11-engine-test-attempt.md](research/2026-12-11-engine-test-attempt.md).

### 3.5 Feature matrix and operation split
- Matrix of existing projects, operation split (offline, native, both) and the v1 plan (M0–M6): [docs/research/2026-12-11-zenkit-fixes-and-matrix.en.md](research/2026-12-11-zenkit-fixes-and-matrix.en.md), sections 8–10.

## 4. Reference projects and dependencies

Full list with revisions and licences: [docs/REFERENCE_SOURCES.lock.json](REFERENCE_SOURCES.lock.json). Description: [docs/REFERENCE_PROJECTS.md](REFERENCE_PROJECTS.md).

| Project | Repository | Commit | Licence (observed) | Notes |
|---|---|---|---|---|
| ZenKit | https://github.com/GothicKit/ZenKit | `b2fb9e190ba81fa7bc8a2ac6cefe8083623d8d89` | MIT | Declared `vendor/mio` is missing in the reference copy |
| SpacerNET_Union | https://github.com/postm1/SpacerNET_Union | `5b83682d65c322ad6478383aed7670026f9ba881` | MIT | Needs `v140_xp` and binary release files |
| SpacerNET_Interface | https://github.com/postm1/SpacerNET_Interface | `d5dac5bbf858b69cb69c82be35c41a27e4d5f08e` | MIT | C# frontend |
| phoenix-studio | https://github.com/GothicKit/phoenix-studio | `016bef00bcb1717eee8882b5990efce9129cd186` | MIT | CLI tools on ZenKit; submodules CLI11, fmt, json, phoenix, stb |
| gothic-api | https://gitlab.com/union-framework/gothic-api.git | `6e554b0acb199c9544037fb7136e07fad44a2fc4` | BSD-3-Clause | Addresses and headers for Gothic II NotR; do not copy to `src/` without an audit |
| union-api | https://gitlab.com/union-framework/union-api.git | `167c5573653a8d89c1fee01865b1ac4502935e3f` | BSD-3-Clause | Source to build; no DLL or loader in the repository |
| Detours | https://github.com/microsoft/Detours.git | `e4bfd6b03e50de46b47abfbd1e46b384f0c5f833` | MIT | union-api submodule |
| zlib | https://github.com/madler/zlib.git | `51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf` | zlib | union-api submodule |
| ogg | https://github.com/xiph/ogg.git | `e1774cd77f471443541596e09078e78fdc342e4f` | BSD-3-Clause (Xiph.org) | union-api submodule |
| vorbis | https://github.com/xiph/vorbis.git | `bb4047de4c05712bf1fd49b9584c360b8e4e0adf` | BSD-3-Clause (Xiph.org) | union-api submodule |
| AST-World-Editor | https://github.com/Siemekk/AST-World-Editor | `dfb5e3aeeb841cc2cf0245fa0dfd3f4aa974ca05` | **no licence** | Do not reuse or redistribute without permission |
| UnionProject | https://github.com/Gratt-5r2/UnionProject | `4ae1fc51bd962e72ed2a0b1d3da92084517db996` | **no licence** | Template, not the official SDK; do not reuse |

Local tools (to reproduce, not stored in the repository): Visual Studio Build Tools 2022 (MSVC 14.44.35207, SDK 10.0.22621), CMake 3.31.9, Ninja 1.12.1. See [docs/ENVIRONMENT.md](ENVIRONMENT.md).

Files in `reference/` are ignored by Git. Fetch the copies from the listed repositories at the listed revisions.

## 5. What must not be published

- Game files (`game/`, `Worlds*.vdf`, `.ZEN` files extracted from the game), backups, logs containing game data, screenshots from the game.
- **G2MDK** and Gothic II installers (`reference/installers/`).
- Private paths, personal names, e-mail addresses and credentials.
- Reference code copied into `src/` without a licence audit.
- Materials without a licence (AST-World-Editor, UnionProject).

Before every push: check `git diff --stat` and search the changes for `C:\`, `game/`, `sandbox/`, `*.vdf`, `*.ZEN`, `*.exe`, `*.dll`.

## 6. Tasks possible without a local Gothic installation

These tasks need neither `game/` nor running the game. **None of them has been started.** Each needs the owner's approval before implementation.

1. **JSON schema for world data** (design only): objects (VObs), WayNet and materials, based on `gothic-api` classes and ZenKit documentation.
2. **Build ZenKit with the patch** in the cloud (x64): clone ZenKit at `b2fb9e19`, apply `patches/zenkit/*.patch` (`git am`), run ZenKit tests. Build verification only, no game data.
3. **Generator of synthetic test worlds** (ZEN created from scratch) for write regression tests, without game files.
4. **Licence review** of dependencies and an update of `THIRD_PARTY_NOTICES.md` based on `REFERENCE_SOURCES.lock.json`.
5. **API documentation skeleton for agents** (command descriptions, not implementation), following [AI_USAGE.md](AI_USAGE.md).
6. **Review and extension of the feature matrix** (section 10 of the report) for areas not yet examined.

Tasks that need the game (confirming writes in the engine, testing the 3D preview, round-trip on real worlds) need the owner's computer and approval. Do not attempt them in the cloud.

## 7. Open decisions for the owner

- Approval for another engine test with a confirmed loop cause, or closing this track.
- Upstream submission of ZenKit fixes (a PR in someone else's repository).
- Architecture, language, build system and licence of ZenBridge (milestone M0 in the report).
- Source and rights of the Union SDK (not established).

## 8. How to start in the cloud

1. `git fetch origin && git checkout claude/project-thread-05y4en`.
2. Read [AGENTS.en.md](../AGENTS.en.md), [PROJECT_STATUS.md](PROJECT_STATUS.md), [CHANGELOG.en.md](../CHANGELOG.en.md) and this document.
3. Check whether the task fits the current stage. If not, ask the owner.
4. Work only on `claude/project-thread-05y4en`. Do not push to `main` without approval.
5. Mark claims as hypothesis, static test or confirmed. A build alone does not confirm a feature.
