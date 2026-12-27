# ZenGin ZenBridge — mission and project direction

[Wersja polska](PROJECT.md) — the Polish version is authoritative.

## Purpose of this document

Direction document for AI agents and people developing ZenBridge. Every agent must read it before starting or resuming work (see [AGENTS.en.md](AGENTS.en.md)). It describes goals, boundaries and maturity criteria. **It is not a release schedule** — the direction plan requires owner approval. Owner decisions in [docs/DECISIONS.md](docs/DECISIONS.md) take precedence, then this document.

## Mission

ZenBridge is meant to be an independent tool that lets AI agents **inspect, edit and verify ZenGin worlds**, in particular Gothic II: Night of the Raven ZEN files. It should eventually give agents capabilities comparable to the Spacer editor, through a predictable, documented, machine-readable interface designed for automation rather than mouse work.

## Intended uses

- World inspection: structure, VOb hierarchy, classes and properties, WayNet, resources, format variants.
- Search and reporting: object queries, statistics, error and inconsistency detection.
- Controlled editing: add, remove, move and change VOb properties; edit WayNet and freepoints.
- Bulk, repeatable operations driven by an agent, with a full change report.
- World comparison (diff) before and after editing.
- Validation of structure and compatibility with the engine version.
- Later, optionally: working with DevBridge to check changes in the running game.

## Project boundaries

- ZenBridge is independent; it is not a fork of Spacer.NET, ZenKit or another editor.
- It does not diagnose the running game — that is DevBridge's job.
- It does not distribute game files, worlds, mods or copyrighted assets.
- It does not require a specific AI vendor, model, account, API key or the author's computer.
- A 3D world view (preferably rendered by ZenGin) is a fundamental requirement; recreating the full classic Spacer UI is not required. (Supersedes "A classic GUI is not an early priority" — owner decision 2026-12-11, see the Polish [PROJECT.md](PROJECT.md) and [docs/PROJECT_VISION.md](docs/PROJECT_VISION.md).)
- It does not edit original installations or user worlds in place by default (see [safety](docs/SAFETY.en.md)).

## Technology assumptions

As of 2026-12-11. Historical entry: at that time architecture, language, build system and license were not selected. The license is now MIT ([LICENSE](LICENSE)).

- User platform: Windows; first game target: Gothic II: Night of the Raven 2.6 with G2MDK 2.6/2.6a.
- Options under consideration: an offline tool reading/writing formats directly; a native ZenGin/Union plugin; a hybrid with a stable agent interface and one or more back ends. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- A shared, verified Windows x86/x64 toolchain (MSVC, Windows SDK, CMake, Ninja) is available — see [docs/ENVIRONMENT.en.md](docs/ENVIRONMENT.en.md). Its availability does not decide on C++.
- The agent interface should be local, deterministic, schema-described and vendor-neutral.
- Reusing existing solutions (e.g. ZenKit, Spacer.NET) is allowed only after a technical and license audit, preserving provenance.

## Responsibilities: AI agent vs. ZenBridge

| AI agent | ZenBridge |
|---|---|
| Understands the user's task, plans changes, selects operations. | Exposes explicit, documented read and write operations. |
| Decides whether the result meets the design goal. | Guarantees technical correctness: validation, format consistency, backups. |
| Interprets reports and proposes fixes. | Returns structured reports: what changed, what was skipped, what is invalid. |
| Obtains the user's approval for changes. | Works read-only by default; writing needs an explicit target and mode. |
| Does not modify world files bypassing ZenBridge. | Makes no design decisions for the agent or user. |

## Relationship with DevBridge

- **DevBridge** — diagnostics and testing of the running game (Union plugin, JSON file protocol).
- **ZenBridge** — analysis and editing of game worlds.

They may complement each other in the future, but **neither may strictly depend on the other**. ZenBridge does not copy DevBridge code and does not modify its repository or testbed. Only system-wide development tools are shared. See [docs/DEVBRIDGE_REFERENCE.md](docs/DEVBRIDGE_REFERENCE.md).

## Current status

**Stage: version [1.0.0-rc.1](https://github.com/Scammers7531/ZenGin-ZenBridge/releases/tag/v1.0.0-rc.1) (a release candidate, not the stable 1.0).** ZenBridge is a working program for editing Gothic II: Night of the Raven worlds with AI agents. Before the stable 1.0 come a practical test on a copy of the GO3 mod and the owner's decision. Getting started: [README.en.md](README.en.md). Details: [docs/PROJECT_STATUS.en.md](docs/PROJECT_STATUS.en.md), parity with Spacer II: [docs/SPACER_PARITY_MATRIX.en.md](docs/SPACER_PARITY_MATRIX.en.md).

## Possible future capabilities

This catalogue describes the target scope; the [parity matrix](docs/SPACER_PARITY_MATRIX.en.md) says what works today. See [docs/FEATURES.md](docs/FEATURES.md).

1. Reading ZEN (ASCII/binary/binsafe), detecting variant and version, exporting structure to JSON.
2. Queries: VOb search by class, name, position, property; world statistics.
3. Validation: references, names, WayNet, value bounds, engine-version compatibility.
4. VOb editing: add, remove, copy, transform, properties, hierarchy.
5. WayNet and freepoints: create, connect, rename, detect navigation problems.
6. Special classes: triggers, movers, lights, sounds, zones, items, containers, doors.
7. Safe writing: backup, separate output file, verification, diff, rollback.
8. Bulk and transactional operations, fragment import/export, world merging.
9. Capability descriptions and schemas for agents, operation reports.
10. Optional DevBridge integration.

## Initial direction

**Binding goal and stages: [GOAL.en.md](GOAL.en.md)** (owner decision of 2026-12-13: completing ZenBridge 1.0; stages 1–5; Polish authoritative: [GOAL.md](GOAL.md)). The direction plan below, dated 2026-12-11, is kept as decision history and as a supplement; where it conflicts with GOAL.md, GOAL.md applies. Technical backlog: [docs/ROADMAP.en.md](docs/ROADMAP.en.md).

1. **Audit** of formats and existing tools (ZenKit, phoenix-studio, Spacer.NET, AST World Editor, Gothic/Union API), licenses and dependencies; obtain test worlds from the game copy.
2. **Architecture decision** by the owner: offline / plugin / hybrid, language, build system, license.
3. **Read-only analysis** — the first working, testable stage.
4. **Validation and world comparison.**
5. **Safe editing** with backups, separate output files and verification.
6. **Extended editing** and bulk operations; then distribution and optional DevBridge cooperation.

## Maturity criteria

| Level | Criterion |
|---|---|
| 0 — preparation | Environment, documentation, test copy, test worlds, reference material, ZenKit audit. **Complete.** |
| 1 — analysis | Reads real G2 NotR worlds without writing; results cross-checked with an independent tool; automated tests on copies. |
| 2 — validation | Detects structure and compatibility errors; diffs two worlds; documented agent interface. |
| 3 — editing | Writes to a separate file with backup; write→read preserves unchanged data; world opens in Spacer and in the game on the test copy. |
| 4 — release | Reproducible build, install without a compiler, PL/EN docs, license selected, compatibility tests. |

A level counts as reached only with documented tests on real files. A successful build is not proof of function.

Level 4 is detailed in [GOAL.en.md](GOAL.en.md) (section 4): full functional equivalence with the original Spacer II for Gothic II Night of the Raven, write safety, documentation and portability.

Completing a single level or stage does not finish the work: under GOAL.en.md the agent moves on to the next stages until the 1.0 release criteria are met.

## Continuity rules

- Record research results and decisions in the repository (docs/), not in agent memory.
- Every session ends by updating the [project status](docs/PROJECT_STATUS.md) and [changelog](CHANGELOG.en.md).
- Distinguish hypotheses, static checks and results confirmed on real data.
