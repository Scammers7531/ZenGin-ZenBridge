# Spacer II functional parity matrix

[Polish version (binding)](SPACER_PARITY_MATRIX.md)

Release criterion for ZenBridge 1.0 (owner decision, 2026-12-11): full functional equivalence with the original Spacer II for Gothic II Night of the Raven, with all relevant editing functions available programmatically to AI agents. The classic GUI is not required.

The function list is derived from the `Extern_*` exports of SpacerNET_Union (`5b83682d`, 183 unique names; static analysis). **Hypothesis:** Spacer.NET covers the functions of Spacer II; gaps must be checked against Spacer II/G2MDK documentation or a local test.

Status (2026-12-12): O = done in the offline backend (synthetic tests only), C = partial, N = needs the native engine backend, — = not started, B = blocked.

| # | Area | Status |
|---|---|---|
| 1 | Open/save/merge worlds, VOb subtree save | C |
| 2 | World (BSP) and light compilation | C |
| 3 | Create/remove VObs, classes | C |
| 4 | Generic and per-class property editing | C |
| 5 | Selection (single, multiple, filters) | C |
| 6 | Move/rotate, undo | O |
| 7 | Hierarchy, reparenting | O |
| 8 | VOb search, name uniqueness | O |
| 9 | Bounding box | O |
| 10 | WayNet and freepoints | O |
| 11 | Materials, polygon selection | C |
| 12 | Visuals check, VDF | O |
| 13 | Lights and presets | O |
| 14 | Particle effects | C |
| 15 | Movers: keyframes | C |
| 16 | Camera and camera splines | C |
| 17 | 3D preview, render modes, screenshots | C |
| 18 | Triggers: sources, sending | C |
| 19 | Spawn lists | B |
| 20 | UV and polygons | O |
| 21 | Sound, music, time, rain | C |
| 22 | Settings, macros | C |
| 23 | World/VOb comparison, reports | O |
| 24 | Prefabs and presets | O |
| 25 | Mods/resources | C |

Engine checks added on 2026-12-16 (classifications unchanged): row 6, move + undo + redo + save + reopen for `zCVob` and `zCMover` (rotation is checked offline only); row 15, mover keyframes follow move, rotation, duplication and prefabs (the move is confirmed in the engine, rotation by an offline test); row 24, an imported light prefab has the same position and range in the engine after save and reopen.

Summary (2026-12-15, after the engine check of rows 2, 17 and 21): O = 10 of 25, C = 14, N = 0, B (blocked) = 1. "O" means done offline on synthetic data only, not Gothic compatibility. Stage 9–11 additions (change sets, region prefabs, navigation, multi-DAT, game archive mounting) did not change any area's classification. B = blocked until real data/engine tests. Details: Polish version.
