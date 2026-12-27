# DevBridge — projekt powiązany

[English version](DEVBRIDGE_REFERENCE.en.md)

[ZenGin DevBridge](https://github.com/Scammers7531/ZenGin-DevBridge) to odrębna natywna wtyczka Union sterująca rozgrywką i automatyzująca testy modów Gothic II. ZenBridge edytuje ZEN; DevBridge może testować wynik w osobnej instalacji gry. Żaden nie wymaga drugiego. Aktualne możliwości i wydania: [README DevBridge](https://github.com/Scammers7531/ZenGin-DevBridge) oraz [Releases](https://github.com/Scammers7531/ZenGin-DevBridge/releases).

## Historyczna notatka badawcza (v0.4.0, grudzień 2026)

Poniższy zapis zachowano dla historii. Liczba 79 poleceń i wzmianki o kopii lokalnej nie opisują aktualnego wydania.

This is a high-level description only; no full DevBridge code audit was performed and DevBridge was not modified.

## Identified project

- Public project: [Scammers7531/ZenGin-DevBridge](https://github.com/Scammers7531/ZenGin-DevBridge).
- A local working copy exists separately from this repository. Its latest local commit at inspection was `b38f931d97a924bce7f2307ff6a9ceeff7d2047d` (2026-12-05, `docs: finalize v0.4.0 release materials`).
- Its documentation identifies release v0.4.0, Windows x86, C++20, CMake, and MSVC. It is a Gothic II: Night of the Raven Union plugin.

## High-level design

The plugin exposes a local JSON file exchange protocol to PowerShell clients and agents. The README documents 79 API commands in protocol version 1. State-changing operations require separate opt-ins and default to disabled. The project reports errors and responses through structured JSON files and documents the API and testbed in paired Polish/English docs.

The local source tree uses Union API and Gothic API submodules hosted at GitLab (`union-framework/union-api` and `union-framework/gothic-api`). This indicates experience with Union plugin builds, local agent communication, validation, conservative permissions, error reporting, and isolated runtime testing.

## Potential lessons for ZenBridge

- A local, provider-neutral file protocol is one proven interaction pattern to evaluate, not a mandated ZenBridge design.
- Capability discovery, schema validation, opt-in writes, deadlines, structured results, and isolated game copies are useful design topics.
- ZenBridge's core must remain installable without DevBridge; no code has been copied.

## Limits

This document records only public documentation and basic repository metadata. It does not evaluate implementation quality, module internals, or reuse suitability. DevBridge must not be modified or exposed through private local artifacts as part of ZenBridge work.
