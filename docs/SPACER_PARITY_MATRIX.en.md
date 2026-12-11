# Spacer II functional parity matrix

[Polish version (binding)](SPACER_PARITY_MATRIX.md)

Release criterion for ZenBridge 1.0 (owner decision, 2026-12-11): full functional equivalence with the original Spacer II for Gothic II Night of the Raven, with all relevant editing functions available programmatically to AI agents. The classic GUI is not required.

The function list is derived from the `Extern_*` exports of SpacerNET_Union (`5b83682d`, 183 unique names; static analysis). **Hypothesis:** Spacer.NET covers the functions of Spacer II; gaps must be checked against Spacer II/G2MDK documentation or a local test.

Status: O = done in the offline backend (synthetic tests only), C = partial, N = needs the native engine backend, — = not started.

| # | Area | Status |
|---|---|---|
| 1 | Open/save/merge worlds, VOb subtree save | C |
| 2 | World (BSP) and light compilation | N |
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
| 13 | Lights and presets | C |
| 14 | Particle effects | C |
| 15 | Movers: keyframes | C |
| 16 | Camera and camera splines | N |
| 17 | 3D preview, render modes, screenshots | N |
| 18 | Triggers: sources, sending | C |
| 19 | Spawn lists | — |
| 20 | UV and polygons | C |
| 21 | Sound, music, time, rain | N |
| 22 | Settings, macros | C |
| 23 | World/VOb comparison, reports | O |
| 24 | Prefabs and presets | O |
| 25 | Mods/resources | C |

Summary: O = 8 of 25, C = 12, N = 4, not started = 1. "O" does not mean compatibility with Gothic II.
