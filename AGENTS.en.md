# Instructions for AI agents and contributors

[Wersja polska](AGENTS.md) — the Polish version is authoritative.

These rules are mandatory for every AI agent (regardless of vendor or model) and for people. Do not assume you remember anything from earlier sessions; this repository is the only source of continuity.

**Overarching goal: completing ZenBridge 1.0.** The principles, scope and release criteria are in [GOAL.en.md](GOAL.en.md) (Polish authoritative: [GOAL.md](GOAL.md)). This document describes how to work; GOAL.md states what the work is aiming at. Within an explicitly assigned 1.0 GOAL, finishing a stage does not finish that goal.

## Start according to your task

- **Use ZenBridge, no source changes:** read [README.en.md](README.en.md), [AI usage](docs/AI_USAGE.en.md), [APP.en.md](docs/APP.en.md) and [safety](docs/SAFETY.en.md). No need to read the entire development history.
- **Contribute a focused fix:** check git status/log and the relevant code, tests, [project status](docs/PROJECT_STATUS.en.md), safety and [contributing](CONTRIBUTING.en.md). Read architecture, decisions, parity matrix and history only as needed for the task.
- **Resume the maintainer's 1.0 GOAL:** follow the resume procedure in [GOAL.en.md](GOAL.en.md), including status, parity matrix and roadmap. Check the toolchain before builds. Keep the criteria and safety rules intact.
- Update relevant PL/EN docs and evidence. Do not treat a focused task as permission to continue unrelated work; the continuous GOAL applies when explicitly working on that goal.

## Language
- Polish is the primary language. Keep public docs in PL (`*.md`) and EN (`*.en.md`); update Polish first. Polish wins on conflict.
- Do not translate code identifiers, API names or original license text.

## Project boundaries
- ZenBridge is independent, not a fork. Keep separate history, repository and docs.
- Editor features, the native backend and world writing belong to the ZenBridge 1.0 scope (GOAL.en.md section 3). Carry them out in the stages of GOAL.en.md section 6 without separate approval for each standard feature. Non-experimental writing and release require the criteria of GOAL.en.md section 4.
- Do not decide architecture, language, build system or license without an audit and owner decision.
- Do not depend on DevBridge, a particular AI vendor, agent memory or the author's computer.
- Do not modify DevBridge, its testbed, independent mod installations or other projects.
- Do not change the shared system toolchain without justification and owner approval.

## Preserving earlier results
- Do not delete or overwrite research results, reports, logs or Git history. Do not replace the local repository with a fresh clone.
- Extend existing documents instead of duplicating them.
- Move (never delete) unneeded items to a folder outside the project, with a manifest of original locations and reasons. When in doubt, leave it.

## Verify before implementing
- Before implementing a feature, check whether ZenBridge already has it and confirm it works.
- Before solving hard problems (formats, compression, encoding, world writing), research existing open-source solutions: scope, version, technology, license. See [docs/REFERENCE_PROJECTS.md](docs/REFERENCE_PROJECTS.md).
- Do not copy reference code into `src/` without a license audit and owner decision. Do not modify copies in `reference/`.
- Preserve provenance and license terms. No license means no permission.

## Autonomy
- Within granted permissions, work independently: research, test on copies, document.
- Do not stop after finishing a stage or after a single error. Document a blocked function (with evidence and what has been ruled out), move on to other possible work, and return to the problem (GOAL.en.md section 2).
- Irreversible or external steps (publishing, push, tags, deletion, system changes, software installation) require explicit owner approval.
- Never bypass system protections (UAC, permissions, policies) or agent-environment safeguards.
- Stop only processes started for the task.

## World safety
- Never modify the original Gothic installation or original worlds. Work on copies in `sandbox/` or other ignored work folders.
- Back up before every world write (`backups/`) and verify the backup by checksum.
- Write to a separate test file; never overwrite the input.
- After writing, check the result's structure and diff it against the original. Details: [docs/SAFETY.en.md](docs/SAFETY.en.md).
- Do not run Gothic or Spacer unless the task explicitly allows it — and then only from the test copy.

## Tests and data
- Keep tests separate from production assets. The `game/` copy is read-only; experiment on additional copies.
- Keep machine-specific paths in Git-ignored local config (`config/local.*`).
- Never publish game files, worlds, mods, backups, generated data, logs or credentials.

## Result integrity
Label every claim as:
- **hypothesis** — untested assumption;
- **static check** — code/doc/header analysis, successful build;
- **confirmed** — result obtained on real data or in the running game, with the procedure described.

A successful build does not prove a feature works. Do not claim editor readiness when only the environment was prepared.

## Publishing
- Do not publish (push, tags, releases, PRs, GitHub changes) without the owner's explicit approval in the current task.
- **Standing owner consent (from 2026-12-14, within GOAL.en.md):** the agent may push to the working branch `claude/project-thread-yuynq2` regularly, as an ordinary push without force. No push to `main`, no force push, no tags, releases or PRs without separate consent. Before each push, check the scope of changes for private paths, game files and secrets.
- Before publishing, check changes for private paths, game data, logs and secrets.
- **Owner's approval (2026-12-28) for 1.5:** the agent may regularly push the branch `development/1.5-worldbuilder` with an ordinary push, no force. Still no `main`, tags, releases or PRs. Other decisions: chapter 14 of the [WorldBuilder architecture](docs/worldbuilder/ARCHITECTURE.en.md).

## Consent, questions and avoiding loops (in force from 2026-12-14)
- Ask the owner a question once, in one place, and only when the decision really belongs to the owner. Record the question in `docs/ROADMAP.en.md` (consent and decision section) and continue independent work.
- Do not repeat the same question in later turns until the owner has answered. When a stop hook reports an unmet goal, do not restate the question: do the next independent step from the queue.
- Record agreed decisions at once in `docs/ROADMAP.en.md` and in this file, with the date. Do not reopen them.
- Do not treat the goal's completion condition as met without evidence in the engine. Do not treat the goal as impossible until alternatives have been ruled out.

## Disk space management (in force from 2026-12-13)

1. Before compiling, running large tests, extracting resources or making copies, check free space on the volume (`Get-PSDrive C`) and estimate the operation's maximum requirement.
2. Reuse existing build directories, dependencies and test environments. Do not create a new copy when a working one already exists.
3. Do not duplicate whole Gothic installations without a real need. One source installation (`game/`, read-only) and one test copy (`sandbox/native-regression/game`) are enough; any further copy needs a justification in the documentation.
4. Remove your own unnecessary temporary files and reproducible output of failed experiments. Before removing, check that the output is not unique (evidence in the documentation or another file).
5. Limit redundant backups, keeping unique copies of originals and saves needed as evidence.
6. Below 5 GB free, warn the owner in the report and in the final message.
7. Below 2 GB free, suspend operations that need a lot of space (world saves, builds, extractions, copies) until space is freed.
8. Before starting a large operation, estimate its maximum requirement and compare it with free space.
9. Never let the disk reach 0 MB. If free space drops to that level, first free space only from items verified as unnecessary, and only then continue.
10. Remove items by moving them to `DO_USUNIECIA` on the Desktop, and only after checking their contents permanently delete them. Do not remove system files, the pagefile or hibernation without the owner's consent; do not use `ResetBase` in DISM.
11. **Standing owner consent (from 2026-12-13):** the agent may, without asking each time, regularly remove its own reproducible temporary files, redundant test saves (world saves and work copies) and surplus screenshots, on condition that: (a) they were produced by the agent in this project; (b) they can be reproduced from scripts and parameters stored in the repository; (c) the test result (`result.json`, logs, conclusions in the documentation) has been kept; (d) the removal goes through `DO_USUNIECIA` as in item 10 and is recorded in a manifest in `build/cleanup/`. The consent does not cover: original worlds, the Gothic installations (`game/` and the test copy), source code, unique research results, evidence and other non-reproducible data.
12. **Limiting the creation of copies:** world-saving tests use one working copy with a fixed name in `_work` (overwritten, not multiplied), write test saves to `sandbox/save-test/<test>/` only when they are needed as evidence, and record the path and size of every saved file in `result.json`. Before each run, check that the previous result is kept before overwriting the copy.
13. **Test copy and screenshots (owner's decision of 2026-12-17):** the test copy is minimal — without `launcher\`, `Data\Speech*.vdf` and `_work\Data\video`; a missing asset is brought in with `scripts/native/New-NativeTestGame.ps1 -Restore <Speech|Video|Launcher>`. Screenshots stay on disk as PNG: a test script that analyses TGA calls `scripts/native/Convert-Shots.ps1` at the end (conversion verified pixel by pixel, the TGA is deleted only afterwards). New scripts follow the same rule.
14. **Self-managed disk space (owner's decision of 2026-12-18):** the agent keeps watch on free space within the project environment itself and does not pass this to the owner. At the start of each session and before each large operation it checks free space (items 1 and 6–9), and after each test run it reviews the artifacts it produced itself. Surplus items are: temporary and intermediate files, reproducible world saves and working copies, files with identical SHA-256 duplicates inside `build/` and `sandbox/`, screenshots already converted (item 13), and results of failed experiments whose re-run gives the same outcome. Scope is limited to files inside the project and the test copy; the agent does not touch duplicates outside the project.
15. **Rules for item 14:** the agent verifies each item before moving it (hash, reproducibility from the repository, presence of `result.json` and of conclusions in the docs), moves it to `DO_USUNIECIA` with a manifest `build/cleanup/<date>.json` (original path, size, SHA-256, reason), and only after checking the contents deletes it permanently. It does not delete: source code, original worlds, the Gothic installation and its test copy (except temporary files listed in item 11), unique research results, logs, evidence, or data that cannot be reproduced. If a file cannot be removed safely it stays in place and the agent looks for another way to recover space: clearing the build cache, a smaller test save, re-running a test with a parameter that shrinks the output, or moving only content not needed as evidence. The final report states how much space was recovered, what was removed (the manifest), and what remains.
16. **WorldBuilder Demo Island (owner's decision of 2026-12-28):** never delete any version of this world: `demo-island/` in the 1.5 branch folder and `backups/worldbuilder-demo-island/` in the main folder. Rules: [DEMO_ISLAND.en.md](docs/worldbuilder/DEMO_ISLAND.en.md).

## Reporting
The final report lists: work done, actually verified state (with evidence), remaining problems and limitations, and the proposed next step.
