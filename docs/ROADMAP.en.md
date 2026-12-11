# Technical backlog (ROADMAP)

[Wersja polska](ROADMAP.md) — the Polish version is authoritative.

**Direction plan, not a schedule.** Order and scope require owner approval and may change after the audit. General direction: [PROJECT.en.md](../PROJECT.en.md). Current state: [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Stage 0 — environment preparation (conditionally complete)

- [x] Project layout, repository, PL/EN language policy.
- [x] Byte-identical Gothic II 2.6 test copy.
- [x] Local copies of reference projects and Gothic/Union API.
- [x] Shared x86 toolchain verified (`scripts/verify-toolchain.ps1`).
- [x] Direction docs, agent rules, safety, dependencies, portability.
- [ ] Full ZEN worlds available for testing (extracted from VDF or G2MDK).
- [ ] G2MDK 2.6 + 2.6a installed in a separate test copy (needs UAC and owner approval).

## Stage 1 — audit (proposed first real stage)

- [ ] Extract worlds from `Worlds.vdf`/`Worlds_Addon.vdf` into `sandbox/` with an open-source tool (e.g. an out-of-tree build of ZenKit/phoenix-studio) and list ZEN variants (ASCII, binary, binsafe).
- [ ] Assess ZenKit: ZEN read/write coverage, VOb classes, versions, quality, submodule licenses.
- [ ] Assess Spacer.NET (Union + C#): architecture, interface, agent controllability.
- [ ] Assess Gothic API / Union API for the native plugin option.
- [ ] Static test: read a world with two independent tools and compare.
- [ ] Report recommending architecture (offline / plugin / hybrid), language, build system, license.

## Stage 2 — owner decision

- [ ] Choose architecture, language, build system and license; record in [DECISIONS.md](DECISIONS.md).
- [ ] Approve dependencies and add them to `THIRD_PARTY_NOTICES.md`.

## Stage 3 — read-only analysis

- [ ] ZenBridge skeleton and agent interface (e.g. CLI with JSON output).
- [ ] World reading, structure export, VOb queries, statistics.
- [ ] Automated tests on copies of real worlds.

## Stage 4 — validation and comparison

- [ ] Structure, reference, WayNet and engine-version validation.
- [ ] Diff of two worlds.

## Stage 5 — safe editing

- [ ] Requirements from [SAFETY.en.md](SAFETY.en.md): backup, separate output, report, verification, rollback.
- [ ] Basic VOb operations; write→read test preserving unchanged data.
- [ ] Check output in Spacer and in game on the test copy (with approval).

## Stage 6 and later

- Extended editing (WayNet, special classes), bulk operations, fragment import/export.
- Distribution without a compiler, user docs, compatibility tests.
- Optional DevBridge cooperation.
