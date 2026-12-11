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

## Test worlds (`sandbox/worlds/`)

On 2026-12-11 all files from `Worlds.vdf` and `Worlds_Addon.vdf` were extracted with GothicVDFS 2.6 (`/X`) into `sandbox/worlds/extracted-gothicvdfs/` (read-only). Archive SHA-256 identical before and after. Provenance and per-file SHA-256: `sandbox/worlds/MANIFEST.json`. Full worlds: NotR NEWWORLD (75.4 MB), OLDWORLD (15.1 MB), ADDONWORLD (45.2 MB); classic G2 NEWWORLD (68.7 MB), OLDWORLD (14.9 MB), DRAGONISLAND (17.1 MB); plus 4 small ASCII prefabs. Write experiments go to `sandbox/worlds/roundtrip/`. See [research](research/2026-12-11-zenkit-worlds.en.md).

## G2MDK

G2MDK 2.6 and 2.6a installers were downloaded to ignored `reference/installers/` from GitHub GothicII/tools, revision `9ced374e729bb0bf276742c39f6b4335993be05f`. They are not Authenticode-signed. Installing 2.6 into `game/` ended with Windows "The operation was canceled by the user" (UAC); a hash comparison showed the copy unchanged. 2.6a was not run. No Windows protection was bypassed.

Installing G2MDK needs administrator rights and owner approval. Recommendation: install into a separate copy (e.g. `sandbox/g2mdk-test/`), not directly into `game/`, and compare against the hash manifest.

## Tests performed

| Test | Kind | Result |
|---|---|---|
| Game copy vs. original (SHA-256, 435 files) | confirmed | identical |
| CMake 4.5.1 + Ninja 1.13.2, language-less project (2026-12-10) | static | passed; tools later moved out |
| `scripts/verify-toolchain.ps1`: C++20, MSVC x86, SDK 10.0.22621, CMake 3.31.9, Ninja 1.12.1 (2026-12-11) | environment | passed; program ran, PE 0x14C |
| World extraction with GothicVDFS 2.6; VDF SHA-256 before/after | confirmed | 10 files, VDF unchanged |
| Reading 6 full worlds with ZenKit 1.3.0 + independent bsdump | confirmed | no warnings, counts match |
| ZenKit `World::save()` round-trip (BIN_SAFE), 3 NotR worlds | confirmed | data changed, not idempotent |
| Verifying saved worlds in Spacer/game | — | not done (needs approval) |
| ZenBridge feature tests | — | no implementation |

Gothic and Spacer were not run.

## Rules for future tests

- Every test works on a world copy in `sandbox/`, never on `game/`.
- Compare write results with input (structural diff and checksums of unchanged parts).
- Label tests as static or confirmed (see [AGENTS.en.md](../AGENTS.en.md)).
- Runtime tests in the game or Spacer need task approval and run on a copy.
- No worlds or game data in the public repository; public tests may only use generated or clearly licensed data.
