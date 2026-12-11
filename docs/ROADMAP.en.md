# Technical backlog (ROADMAP)

[Wersja polska](ROADMAP.md) — the Polish version is authoritative.

**Direction plan, not a schedule.** Order and scope require owner approval. General direction: [PROJECT.en.md](../PROJECT.en.md). Current state: [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Stage 0 — environment preparation (complete)

- [x] Project layout, repository, PL/EN language policy.
- [x] Byte-identical Gothic II 2.6 test copy.
- [x] Local copies of reference projects and Gothic/Union API.
- [x] Shared x86/x64 toolchain verified (`scripts/verify-toolchain.ps1`).
- [x] Direction docs, agent rules, safety, dependencies, portability.
- [x] Full ZEN worlds in `sandbox/worlds/` (GothicVDFS 2.6; SHA-256 and provenance).
- [ ] ~~G2MDK in a test copy~~ — not needed for world extraction; returns with Spacer tests.

## Stage 1 — audit (mostly done 2026-12-11)

- [x] ZEN variants: full worlds BIN_SAFE, prefabs ASCII.
- [x] ZenKit: reading confirmed on 6 worlds; writing lossy (see [research](research/2026-12-11-zenkit-worlds.en.md)).
- [x] Independent BIN_SAFE reader (`research/zenkit-probe/bsdump`) cross-checked with ZenKit.
- [x] ZenKit / Union API / Spacer.NET comparison and recommendation ([ARCHITECTURE.md](ARCHITECTURE.md)).
- [ ] Verify round-trip outputs in Spacer and the game on a separate copy (needs approval).
- [ ] ZenKit ASCII/BINARY writing and mod worlds (optional).

## Stage 2 — owner decision

- [ ] Choose architecture, language, build system and license; record in [DECISIONS.md](DECISIONS.md).
- [ ] Approve dependencies and add them to `THIRD_PARTY_NOTICES.md`.

## Stage 3 — read-only analysis (proposed first implementation stage)

- [ ] ZenBridge skeleton (x64 CLI, JSON output), ZenKit pinned as a dependency.
- [ ] World reading, structure export, VOb queries, statistics.
- [ ] Automated tests on copies of real worlds.

## Stage 4 — validation and comparison

- [ ] Structure, reference, WayNet and engine-version validation.
- [ ] Diff of two worlds.

## Stage 5 — safe editing

- [ ] Requirements from [SAFETY.en.md](SAFETY.en.md): backup, separate output, report, verification, rollback.
- [ ] Own lossless archive-level writer (unchanged parts copied byte for byte) instead of `World::save()`.
- [ ] Basic VOb operations; write→read test preserving unchanged data.
- [ ] Check output in Spacer and in game on the test copy (with approval).

## Stage 6 and later

- Extended editing (WayNet, special classes), bulk operations, fragment import/export.
- Optional engine back end (Union, x86) for world/light compilation and geometry.
- Distribution without a compiler, user docs, compatibility tests; optional DevBridge cooperation.
