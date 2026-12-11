# Research: Gothic II test worlds and ZenKit (2026-12-11)

[Wersja polska](2026-12-11-zenkit-worlds.md) — the Polish version is authoritative.

**Confirmed** = tested on real files; **static** = code/doc analysis; **hypothesis** = unverified.

## 1. Test worlds

Extracted with GothicVDFS 2.6 (mod) by Nico Bendlin (BSD 3-Clause, from the author's site linked by GMC docs; SHA-256 `DB383973…286A20`, unsigned) using its CLI `/X`. Sources `game/Data/Worlds.vdf` and `Worlds_Addon.vdf` have identical SHA-256 before and after (**confirmed** unchanged). Output: `sandbox/worlds/extracted-gothicvdfs/` (read-only), provenance and hashes in `sandbox/worlds/MANIFEST.json`, 236,492,073 B total.

| World | Volume | Variant | Size [B] |
|---|---|---|---|
| NEWWORLD.ZEN | Worlds_Addon | Night of the Raven | 75,387,729 |
| OLDWORLD.ZEN | Worlds_Addon | Night of the Raven | 15,054,355 |
| ADDONWORLD.ZEN | Worlds_Addon | Night of the Raven | 45,228,300 |
| NEWWORLD.ZEN | Worlds | classic G2 | 68,734,339 |
| OLDWORLD.ZEN | Worlds | classic G2 | 14,939,081 |
| DRAGONISLAND.ZEN | Worlds | G2 (no Addon version) | 17,136,793 |
| 4 small prefabs | Worlds | ASCII | 2–4 KB |

All full worlds are `BIN_SAFE` archives. The game loads the `Worlds_Addon.vdf` versions (newer timestamp).

## 2. Reading with ZenKit — confirmed

ZenKit 1.3.0 at `b2fb9e1` (MIT), built x64 with MSVC 14.44 from a copy in `build/research/`. All 6 full worlds load **with no ZenKit warnings or errors** (NotR NEWWORLD: 23,288 VObs, 2,959 waypoints, 260,696 vertices, 473,502 triangles, 11,510 BSP nodes, 1.6 s). Per-class VOb counts match the independent `bsdump` reader. Geometry/BSP, VOb hierarchy, WayNet, movers, triggers, lights, sounds, zones and mobs are read.

## 3. Writing with ZenKit (`World::save`) — confirmed negative

Procedure: read → save unchanged to a **new** file → re-read → model comparison (zkprobe) → full entry comparison with independent `bsdump` → second pass. Input hashes unchanged.

- **Windows blocker:** saving crashed with `0xC0000409` because of GNU-only `strftime` `%-d`; patched in the research copy only (`research/zenkit-probe/zenkit-msvc-strftime.patch`). The writer also stores the Windows user name in the header (privacy).
- After the patch, NotR worlds differ in 15,158 / 20,249 / 43,148 dump lines (OLDWORLD / ADDONWORLD / NEWWORLD). Preserved: VOb count, hierarchy, names, positions, bbox, rotations, visuals, WayNet, vertices, features, materials, BSP.
- **Changed / lost:** wrong key names for `zCVobSound` (9 fields written as `sndVolume`), `zCMover` (3 fields as `autoLinkEnabled`), `zCTriggerList` (`numTargets` instead of `numTarget`); re-encoded packed zCVob `dataRaw` (changes `bias`/`ambient`); light `colorAniList` gains a `1 ` prefix and a fake `(1 1 1)` colour on the second save; visual object versions written as `0`; mesh chunks `B020`/`B026`/`B050` differ, triangle index lists shift and drift; `childsN` renumbered; bools normalised. Second save differs from the first — corruption accumulates.

**Conclusion:** ZenKit reading is reliable on this data; **ZenKit writing is currently not safe** for full Gothic II worlds and changes data silently. Not tested in the engine (needs approval).

## 4. ZenKit analysis (static)

Unknown VOb classes are skipped together with their whole subtree; unknown fields are not preserved; no world compilation (BSP/lighting); reads ASCII/BINARY/BINSAFE; pure C++20, any architecture; MIT with MIT dependencies.

## 5. Comparison

| | ZenKit (offline) | Native ZenGin via Union API | Spacer.NET |
|---|---|---|---|
| Independent of running game | yes | no (inside Gothic2/Spacer2) | no (Spacer plugin) |
| Architecture | any (x64) | x86 | x86 + .NET 4.0 |
| Write fidelity | currently lossy | engine serialisation (hypothesis: faithful) | engine |
| World compile | no | yes | yes |
| Agent automation | easy | possible, needs engine | GUI only |
| Licensing | MIT | BSD-3 APIs, Union runtime, Spacer2 under MDK EULA | MIT, but needs binary-only release files |

## 6. Recommended architecture (for owner decision)

A **standalone offline x64 program with a CLI/JSON interface for agents**, using **ZenKit for reading**, plus **its own lossless archive-level writer** instead of `World::save()`: unchanged parts (including the `MeshAndBsp` block and untouched VObs) are copied byte for byte; only changed objects are re-serialised with original keys and versions; an independent reader (evolved `bsdump`) verifies and diffs. Upstream fixes to ZenKit are welcome but not a dependency. An **optional x86 engine back end** (Union) only for operations that cannot be done faithfully offline (world/light compilation, geometry editing) and as a gold-standard validator. ZenBridge itself does not need to be x86.

## 7. Engine verification scope (needs approval)

Separate game copy in `sandbox/`; open original and round-trip outputs in Spacer2.exe (compare zSpy log, VOb counts, geometry, lights); start Gothic2.exe on a round-trip world (sounds, movers, lights); save via Spacer and compare with `bsdump`.

## 8. Reproduction

`pwsh -File research/zenkit-probe/run-roundtrip.ps1 -World <ZEN in sandbox> -Name NK_OLDWORLD`; build instructions in `research/zenkit-probe/README.md`; local reports in `logs/zenkit-probe/`.
