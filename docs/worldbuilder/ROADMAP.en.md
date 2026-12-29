# WorldBuilder: roadmap for 1.5

[Polish version](ROADMAP.md) (authoritative) · [Feasibility](FEASIBILITY.en.md) · [Architecture](ARCHITECTURE.en.md) · [Experiments](EXPERIMENTS.en.md)

The order follows dependencies and risk, not how attractive a feature is. There are no dates: a stage ends when its criteria are met. Feature numbers (F1–F15) match the [1.5 scope](FEASIBILITY.en.md).

## Stages

| Stage | Result | Features | Needs |
|---|---|---|---|
| **0. Research** | feasibility, architecture, experiments | all | – |
| **1. Foundation** | specification → plan → `wb_apply` as one revision, element ownership, `.zbwb` file, plan validation, engine rules with tests | basis of F1–F14 | 0 |
| **2. Terrain and underground** | islands, mountains, rivers with bridges, lakes, roads, material transitions, caves, crypts | F1, part of F3 | 1 |
| **3. Buildings and navigation** | houses of various types, furnishing, settlements, ports, WayNet, freepoints | F3, F5, F6 | 1, 2 |
| **4. Models and nature** | object generator to MRM, placement from library rules | F2, F4 | 1 |
| **5. Work on existing worlds** | openings, extensions, cellars, moving fragments, variants, diagnostics | F7, F8, F9, F10 | 1, 3 |
| **6. Author's tools** | brushes, comparison and selective restore, budget and optimisation | F11, F12, F13 | 1, 5 |
| **7. Design and testing** | gameplay goals, DevBridge adapter, improvement loop | F14, F15 | 3, optionally DevBridge |
| **8. 1.5 acceptance** | an island from scratch by an independent agent, judged by a person | all | 2–7 |

Stages 2, 4 and part of 5 can run in parallel once stage 1 is done. Stage 1 is the bottleneck and should not be shortened: without element ownership, rebuilding, variants and history would have to be built twice.

### Stage 1 — tasks in order

1. A `worldbuilder` package with plan and specification types and determinism tests.
2. Compound revision: mesh, objects and WayNet as one `undo`; recovery after a crash.
3. Move `cells`, `mesh`, `noise`, `terrain` and `nav` out of `research/` after a code review.
4. `wb_types`, `wb_layout`, `wb_plan`, `wb_apply`, `wb_check` in the API, CLI and panel.
5. Writing and reading `.zbwb`, detecting manual changes.
6. An engine rules module (table in the [architecture](ARCHITECTURE.en.md), chapter 9), each rule with a test.
7. A `work_dir` lock against a second process.
8. `library_build` and `library_query`.

**State:** items 1–3 and 8 are done. Item 4 lacks a separate `wb_layout`. For item 5 the file is written, read on opening and carried into later saves, but the program only notes that the world was changed, not what changed. Item 7 is done: a second program with the same data directory ends with the error `work_dir_in_use`. Item 6 is done for the rules visible in a plan (`rules.py`). Element ownership is ahead. From stages 2 and 3, material transitions, the shore profile, roads with bridges, three house types and a ruin are done.

## Priorities and acceptance criteria

Priority: **P1** needed for the acceptance island, **P2** full 1.5 scope, **P3** valuable but last. "In game" means evidence in Gothic II NotR on a test copy. Unless stated otherwise, a criterion applies to 10 consecutive seeds, not one chosen seed.

| F | Prio | Depends on | Acceptance criteria |
|---|---|---|---|
| **1. Terrain** | P1 | stage 1 | 0 open edges except the outer border; roads ≤ 18° along 95% of their length; ≥ 90% of land without a grass–rock edge that lacks a transition material; rivers end in the sea or a lake; byte-identical result for the same seed; compiles in game |
| **2. Placement** | P1 | F1, library | 0 objects on roads, in water or in buildings; spacing and slopes within the library's p5–p95; 0 trunks floating above ground; 3,000 objects as one revision |
| **3. Buildings and underground** | P1 | F1 | 100% of planned sectors created by the compiler; the character can reach every room in game; at least: house, tavern, storehouse, tower, wall with gate, port, cave, mine, crypt |
| **4. Models** | P2 | – | 10 object types as MRM, visible in game, with collision and without the source file; UV stretch ≤ 2×; MRM included by `mod_build` |
| **5. Furnishing** | P1 | F3, `ZS_POS` nodes in the API | 100% of interactive objects have a free place of use; use confirmed in game for a bed, chest, bench, stove and door; no furniture cuts a passage |
| **6. WayNet and logic** | P1 | F3, F5 | one connected graph; ≥ 98% of edges walkable in game; an NPC with a routine reaches its bed and workplace; repair removes every error-level finding on a copy damaged on purpose; a trigger and a camera from the plan work in game |
| **7. Rebuilding** | P2 | stage 1 | window, door, storey and cellar added to 5 buildings from each NotR world; other sectors unchanged; `undo` restores the state |
| **8. Moving fragments** | P2 | F7 | a fragment with an NPC, chest, trigger and mover works in the new world; the list of missing dependencies is complete; no gaps at the join |
| **9. Variants** | P2 | stage 1, F2 | 4 states from one seed; returning to the original state gives an identical plan; ruin and winter walkable in game |
| **10. Diagnostics** | P2 | F6 | a set of 30 worlds broken on purpose: ≥ 95% detected, 0 false error-level alarms in the NotR worlds; repairs do not damage other places |
| **11. Optimisation** | P2 | F1, F3 | budget report per region; merging and hiding change ≤ 1% of pixels; frame time measured before and after (needs in-game measurement) |
| **12. Brushes** | P2 | stage 1, plug-in command | stroke preview ≤ 100 ms; one `undo` per stroke; committed with one compilation |
| **13. History** | P2 | element ownership | difference of two world versions by node and tile; restoring one fragment leaves the rest alone; also works for objects and WayNet |
| **14. Design** | P3 | F3, F6 | the layout meets given goals (time to reach, number of ways to a goal, ambush places, viewpoints), measured in the plan and confirmed by walking in game |
| **15. DevBridge** | P2 | F6 | the same routes executed by both runners; a report naming the place and node; at least one automatic fix confirmed by a repeated test |
| **Library** | P1 | – | an index of 6 worlds in ≤ 10 min on a weak computer; no geometry in the result (tested); works without an index on defaults |

## 1.5 acceptance

State on 2026-12-29: the second trial was completed and the technical part is met ([E27](EXPERIMENTS.en.md)). The look does not match the original yet; since 2026-12-29 it is judged by testing (screenshots next to original locations and independent agents), not by the owner.

An independent agent gets the finished package, the documentation and a one-sentence task. Conditions:

1. A new island with a port, settlement, roads, interiors, forest and underground is created, without manual modelling and without code written by the agent beyond API commands.
2. Validation levels 1–3 pass without errors; ≥ 98% of routes are walkable in game.
3. The world works in an **ordinary** Gothic II NotR installation without the ZenBridge plug-in: loading, walking the main route, saving and loading the game.
4. A person judges its look next to original locations. A clean compilation does not replace that judgement.

## Demo world

[WorldBuilder Demo Island](DEMO_ISLAND.en.md) (seed 11) grows with the generator: after each stage a new version is made from the same seed, without manual fixes. Before the 1.5 release it must meet the acceptance conditions above, and the owner judges it by walking through it. It is then released as an optional, standalone mod. The sea only outside the land is done in generator 9 (E24). Next tasks from the review of demo-1: holes in the world, richer architecture and surroundings.

## Risks

| Risk | Likelihood | Effect | Response |
|---|---|---|---|
| The result is correct but dull or "boxy" | high | fails human judgement | show frames to the owner early; shape detail (beams, plinths, irregularity) and transition materials before more building types |
| The character or an NPC gets stuck although the plan is clear | high | unplayable interiors | the E5 track in the regression; generator constants come from measurement, not assumption |
| Brush preview needs changes to the running game's mesh | medium | F12 without a live preview | a technical trial at the start of stage 6; fallback: 2D overlay |
| Large worlds compile too slowly for iteration | high | slow work | build locations in a small world and attach them at the end; `lighting=none` while iterating |
| The author's own elements overwritten by regeneration | medium | lost work | ownership and detaching of elements from stage 1 |
| Rights to assets (index, mods, fragments) | medium | cannot publish | local index only, no geometry, a warning when moving from other people's worlds |
| Scope growth | high | no release | P1 completes the acceptance island; P2 and P3 do not block stage 8 if the owner decides so |
| One game copy and one weak computer | certain | tests queue up | plan tests without the game in CI; in game only what cannot be checked otherwise |

## Out of scope for 1.5

- Training our own language model, and mandatory paid services.
- Generating Daedalus story scripts beyond what objects need to work.
- External generator plug-ins with third-party code.
- Gothic I.
