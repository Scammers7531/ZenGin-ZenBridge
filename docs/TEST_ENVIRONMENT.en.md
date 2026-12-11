# Local test environment

[Wersja polska](TEST_ENVIRONMENT.md) — the Polish version is authoritative.

## Separation rules

- `game/` — game test copy, **read-only**. Not a production installation; unrelated to DevBridge, GO3 or GO3 DEV.
- `sandbox/` — working world copies; one copy per experiment.
- `backups/` — backups taken before every write.
- `build/` — working builds; `logs/` — reports and results.
- All of these are ignored by Git and must never be published.

## Game copy

The ignored `game/` folder holds a Gothic II: Night of the Raven 2.6 PL test copy, byte-identical to the original (435 files, 3,993,244,597 bytes). Gothic2.exe 2.6 (fix), Spacer2.exe 2.6 (mod). The original was not modified or run.

The copy contains SystemPack and the `Data/Worlds.vdf` (100,822,945 B) and `Data/Worlds_Addon.vdf` (135,671,400 B) archives with compiled worlds. `_work/Data/Presets` has three preset ZEN files, not full worlds. `launcher/` contains a launcher with third-party mods — not needed for ZenBridge tests and must not be published. Union was not detected.

**Full ZEN worlds have not been extracted.** Obtaining them (from VDF via an open tool or from G2MDK) is the first audit task.

## G2MDK

G2MDK 2.6 and 2.6a installers were downloaded to ignored `reference/installers/` from GitHub GothicII/tools, revision `9ced374e729bb0bf276742c39f6b4335993be05f`. They are not Authenticode-signed. Installing 2.6 into `game/` ended with Windows "The operation was canceled by the user" (UAC); a hash comparison showed the copy unchanged. 2.6a was not run. No Windows protection was bypassed.

Installing G2MDK needs administrator rights and owner approval. Recommendation: install into a separate copy (e.g. `sandbox/g2mdk-test/`), not directly into `game/`, and compare against the hash manifest.

## Tests performed

| Test | Kind | Result |
|---|---|---|
| Game copy vs. original (SHA-256, 435 files) | confirmed | identical |
| CMake 4.5.1 + Ninja 1.13.2, language-less project (2026-12-10) | static | passed; tools later moved out |
| `scripts/verify-toolchain.ps1`: C++20, MSVC x86, SDK 10.0.22621, CMake 3.31.9, Ninja 1.12.1 (2026-12-11) | environment | passed; program ran, PE 0x14C |
| Reading ZEN worlds with existing tools | — | not done |
| ZenBridge feature tests | — | no implementation |

Gothic and Spacer were not run.

## Rules for future tests

- Every test works on a world copy in `sandbox/`, never on `game/`.
- Compare write results with input (structural diff and checksums of unchanged parts).
- Label tests as static or confirmed (see [AGENTS.en.md](../AGENTS.en.md)).
- Runtime tests in the game or Spacer need task approval and run on a copy.
- No worlds or game data in the public repository; public tests may only use generated or clearly licensed data.
