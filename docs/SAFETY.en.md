# World-editing safety

[Wersja polska](SAFETY.md) — the Polish version is authoritative.

**Status: requirements.** The program works on a copy of the world, saves to a new file that it reads back, and can undo changes (`save_world`, `undo`, `compare_with`). Saving remains experimental; [known limitations](KNOWN_LIMITATIONS.en.md) describe what has and has not been checked. New write mechanisms must meet the same requirements.

## Goal

ZenBridge should let AI agents edit worlds **safely**: no operation may silently destroy user data, and every change must be explicit, checkable and reversible.

## Requirements

1. **Read-only analysis mode** — the default. Reading, queries and validation must not change any file.
2. **Input validation** — paths, file format and variant, version, classes and properties, references, value ranges; invalid input is rejected before any change.
3. **Backup before modification** — automatic and verified by checksum before writing.
4. **Write to a separate file** — a new output file by default; overwriting the original only on explicit request, after backup and validation, via atomic write.
5. **Change report** — structured report of planned, applied, skipped and rejected operations with object identifiers.
6. **Before/after comparison** — structural diff of input and output worlds.
7. **Preserve unchanged data** — objects and properties not targeted, including unsupported classes and unknown fields, stay intact where the format allows; otherwise the operation stops or reports it explicitly.
8. **Verify the written world** — re-read the output and check structural correctness.
9. **Rollback** — restore from backup or undo operations.
10. **Engine-version compatibility** — check the output matches the target version (e.g. Gothic II: Night of the Raven 2.6) and format variant.

## General rules

- Never modify the original installation or a user world in place.
- Operations must name their target unambiguously; never infer destructive actions.
- When a write fails, the original remains intact.
- Distinguish a successful command, a validated world and a world checked in game; report them separately.
- Experiment in isolation (`sandbox/`). Never publish game assets, worlds, saves, logs or local config.
- Log errors and recovery steps without credentials, personal data or private paths.
