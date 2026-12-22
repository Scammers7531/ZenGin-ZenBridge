# Decisions (English mirror)

[Wersja polska](DECISIONS.md) — the Polish version is authoritative. This mirror covers the decisions added on 2026-12-13. Earlier decisions (2026-12-10 and 2026-12-11) are recorded in the Polish file and remain in force unless stated otherwise there.

## Overarching goal: completing ZenBridge 1.0 — owner decision (2026-12-13)

**Status: in force.** The overarching goal of the project is completing ZenBridge 1.0 under the release criterion of 2026-12-11. Principles, scope and criteria are in [GOAL.en.md](../GOAL.en.md) (Polish authoritative: [GOAL.md](../GOAL.md)).

Consequences:
- completing a stage does not complete the task; the agent moves on to the next stages on its own;
- standard functionality within the approved scope needs no separate consent;
- a single blocker is documented and work moves on to other possible tasks;
- the 1.0 criteria must not be lowered to finish sooner;
- disk limits, safety of originals, licences and real environment constraints still apply unchanged.

This replaces the earlier instruction to stop between stages in [AGENTS.en.md](../AGENTS.en.md) and [PROJECT.en.md](../PROJECT.en.md), which has been removed from those documents. Earlier decisions stay in the history.

## Stage numbering 1–5 — owner decision (2026-12-13)

**Status: in force.** Stages: 1 — stabilisation of the offline backend; 2 — objects (functions, VOb classes, in-game functional tests); 3 — world preview for AI agents; 4 — geometry and compilation (MeshAndBsp, b020, BSP and lighting through ZenGin); 5 — practical environment (agent interface, resources, mods, spawn, portable package). The older numbering (for example "stage 11" or "stage 5 — native acceptance") is development history. Details: [GOAL.en.md](../GOAL.en.md) section 6.

## Default format of experimental saves — BIN_SAFE (2026-12-13)

**Status: in force from the code change of this date.** The default format of `save_experimental` is **BIN_SAFE** (`format = "binsafe"`), matching the original worlds. Until now the default was ZenKit BINARY, which the command documentation also listed as the default ([COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md)). The `binary` and `ascii` formats remain available when requested explicitly. The change covers the default in the command layer (`src/offline/command_api.cc`) and in the session (`src/offline/world_session.hh`); the test that needs BINARY passes the format explicitly. Verification of the change: build and offline tests (result in [CHANGELOG.en.md](../CHANGELOG.en.md)).

## Project licence: MIT – owner decision (confirmed 2026-12-22)

**Status: in force.** ZenBridge code is under the MIT licence ([LICENSE](../LICENSE)). Earlier documents said "licence not selected"; this entry replaces them. Audit of 2026-12-22: every component bundled in the package is under MIT, BSD-3-Clause, zlib or PSF, all compatible with MIT; their texts are in `third_party/licenses` and in the package ([THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)).
