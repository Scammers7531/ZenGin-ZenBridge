# Architecture exploration

## Status

No architecture has been selected. Do not treat this document as a design decision.

## Candidates to evaluate

- An offline tool that reads/writes Gothic formats directly.
- A native ZenGin/Union plugin that operates through engine facilities.
- A hybrid with a stable agent-facing interface and one or more back ends.

## Evaluation criteria

- Correctness and coverage of Gothic II: Night of the Raven ZEN variants.
- Safe read/write behavior, validation, backup, rollback, and failure recovery.
- Available APIs and reuse rights in Spacer.NET, ZenKit, Phoenix Studio, AST World Editor, Union, and related projects.
- Portability to user-owned game installations and other Windows environments.
- Installability, testability, maintainability, and suitability for both agents and human modders.
- Freedom from DevBridge and vendor-specific AI dependencies.

## Work needed before deciding

Complete the source and license audit; compare native and offline paths; identify format writers and engine constraints; then record the choice and its evidence in [Decisions](DECISIONS.md). No language or build system is chosen.
