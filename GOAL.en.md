# ZenBridge overarching goal

[Polish version](GOAL.md) — the Polish version is authoritative.

This document is the permanent, overarching goal of the project. It binds every AI agent (regardless of provider, model or session) and every contributor. Established by the owner's decision of 2026-12-13. It does not depend on conversation memory: the repository is the only source of continuity.

## 1. Overarching goal

**Completing ZenBridge 1.0**: full functional equivalence with the original Spacer II for Gothic II Night of the Raven, with programmatic access for AI agents, a 3D preview and one unified interface for the agent (one interface; the offline and native backends are internal details).

The release criteria for 1.0 are described in [docs/DECISIONS.md](docs/DECISIONS.md) (decision of 2026-12-11) and in [PROJECT.en.md](PROJECT.en.md). This document does not replace them; it binds them to the work.

## 2. Principles

1. The overarching goal of the project is ZenBridge 1.0 (section 1).
2. All intermediate stages, prototypes, tests and development versions only serve that goal. They are not goals in themselves.
3. Finishing a single stage does not finish the task. The agent proceeds to the next stages on its own until the ZenBridge 1.0 criteria (section 4) are met.
4. The agent does not ask the owner for consent to implement standard functionality within the approved scope (section 3). It asks only when an action goes beyond the approved scope or is irreversible and external (section 5).
5. If a single technical problem blocks a given functionality, the agent documents the problem (with evidence and what has been ruled out), moves on to other possible work, and returns to the open problem later. It does not end a session because of one blocker.
6. When work resumes in a new session, the agent reads in order: this document, [AGENTS.en.md](AGENTS.en.md), [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md), [docs/SPACER_PARITY_MATRIX.md](docs/SPACER_PARITY_MATRIX.md), [docs/ROADMAP.md](docs/ROADMAP.md) (task queue), and `git status` / `git log`. It then continues implementation from where the previous session ended.
7. ZenBridge 1.0 may be declared ready only once the functional, testing, write-safety, documentation and portability criteria (section 4) are actually met. Requirements must not be lowered to finish faster.
8. Resource limits, disk space, safety of original files, licences and the real constraints of the environment continue to apply unchanged (see [AGENTS.en.md](AGENTS.en.md)).

## 3. Approved scope

The approved scope is the full Spacer II for NK scope described in [docs/SPACER_PARITY_MATRIX.md](docs/SPACER_PARITY_MATRIX.md) (25 areas), delivered through the stages in section 6. Standard functionality within that scope does not require separate consent.

Out of scope (requires an owner decision): changing the implementation language or build system, choosing a licence, an installer and public release, using data other than the installed game copies, changes to DevBridge, GO3, GO3 DEV and other projects.

## 4. ZenBridge 1.0 criteria

Each criterion requires evidence that follows the evidence rules in [AGENTS.en.md](AGENTS.en.md) (hypothesis / static test / confirmed).

- **Functional:** every area of the Spacer II matrix is confirmed in the original Gothic II NK (not only in synthetic tests), or is explicitly excluded from scope by an owner decision.
- **Testing:** offline unit tests and in-game tests pass on the test copy; functional tests of objects (triggers, movers, cameras, lights, sounds, particles, interactions) are run in the engine.
- **Write safety:** a world save passes structural verification and an in-game check on a copy; original worlds and the installation are not modified; backups carry checksums.
- **Documentation:** PL (authoritative) and EN; the matrix, queue and project status match the real code and results.
- **Portability:** a portable package is built and smoke-tested on a clean directory; the package contains no game data and no private paths.
- **Preview and interface:** the 3D preview and programmatic camera are available to the agent; one interface serves both the offline and native backends; a reference end-to-end location-editing cycle, driven by image and structured data, is completed without manual handling.

## 5. When to ask the owner

The agent stops and asks only when:
- an action goes beyond the scope in section 3, or needs a decision recorded in [docs/DECISIONS.md](docs/DECISIONS.md) as belonging to the owner;
- an action is irreversible or external: publication (other than an ordinary push to the working branch), PRs, tags, releases, GitHub changes, software installation, system changes, permanent deletion outside `DO_USUNIECIA`;
- access is needed that the agent does not have (for example installing the game or Spacer outside the test copy).

Each such question contains one concrete decision and does not block work that is independent of it.

Rules added 2026-12-13 (after the owner's decision on cleanup):
- A question that has no answer is not repeated every turn as the same message. The agent records the blocker in [docs/ROADMAP.en.md](docs/ROADMAP.en.md) with the concrete decision needed, and returns to the question only when new information appears or the owner asks.
- A blocker that needs disk space does not stop work that does not need it (documentation, analysis of reads, scripts, code review). That work is done and committed locally.
- Unresolved details of a stage do not hold back moving to the next stage. They go to the task queue in the ROADMAP and are revisited later.

## 6. Stages

The stage numbering 1–5 is approved by the owner (2026-12-13). The older numbering from earlier documents (for example "stage 11" or "stage 5 — native acceptance") is development history and no longer applies. The status of each stage is in [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

1. **Stabilisation** — correctness of reading, writing and tests in the offline backend; structural validation.
2. **Objects** — rotation and orientation in the engine; hierarchy, subtrees, prefabs; lights, sounds, zones; triggers, movers, keyframe animation, cutscene cameras, interactive objects; particle effects and other VOb classes. Each class: read, write and an in-game functional test.
3. **World preview for AI agents** — one command returning an image, camera parameters, image size, a list of objects with their identifiers, screen coordinates and bounding boxes; stable identifiers independent of names; separation of real visibility from raycast hits; automatic camera placement near a chosen object; model preview before placement; verification of the image mapping at several camera poses and resolutions.
4. **Geometry and compilation** — repair of MeshAndBsp serialisation; explanation of the ZenKit warning `Mesh … b020`; world, BSP and lighting compilation through the original ZenGin functions.
5. **Practical environment** — unified agent interface (offline and native backends, automatic start, opening a world, executing operations); resources (TEX, MDS/MDL, MRM, PFX), mods and VDF; spawn and NPCs; a reference location-editing cycle with verification after save; portable package.

The order is recommended, not blocking: the agent may work on several stages in parallel as long as it does not change the same files without coordination through the queue.

## 7. Working rules for a session

- Before changing anything, check whether the function already exists (code, documentation, results).
- Batch operations into larger test runs; do not start Gothic more often than needed; do not repeat full tests on all three worlds without need.
- After each change, update the Polish documentation first, then the English one, the change history and the queue.
- Commit with the project author and without model stamps. Publish only as section 5 allows.
- When ending a session, leave the repository in the state described in `docs/PROJECT_STATUS.md`, with the next step in `docs/ROADMAP.md`.
