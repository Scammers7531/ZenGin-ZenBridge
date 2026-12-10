# Project vision

## Purpose

ZenBridge aims to become an independent toolkit for inspecting, creating, analyzing, and editing Gothic worlds, with an interface that AI agents can use reliably. The initial compatibility priority is Gothic II: Night of the Raven. Modders remain first-class users; AI-oriented operation should make repetitive and structured world work easier without tying the project to a model vendor.

## Relationship to existing tools

The intended analogy is that DevBridge helps an agent test a running Gothic game, while ZenBridge should eventually help an agent author its world. ZenBridge must remain independently installable and usable. A future optional integration with DevBridge is possible, but is not a requirement.

ZenBridge is not a fork of Spacer.NET or another editor. Existing tools and libraries should be studied and, where legally and technically appropriate, reused or adapted with provenance and license obligations preserved. Do not duplicate working functionality without a reason.

## Product direction

The long-term goal is a dependable replacement workflow for world creation and editing that can inspect a ZEN, apply explicit operations, validate the result, and report exactly what changed. The preferred interaction should be documented, deterministic, scriptable, and machine-readable. A graphical interface is not an early priority.

## Open questions

The project has not chosen between an offline application, a native ZenGin plugin, or a hybrid. Format coverage, writing safety, compatibility boundaries, implementation language, build system, and project license require research and explicit decisions. See [Architecture](ARCHITECTURE.md) and [Decisions](DECISIONS.md).

## Current status

Preparation only. No editor functionality is implemented or verified.
