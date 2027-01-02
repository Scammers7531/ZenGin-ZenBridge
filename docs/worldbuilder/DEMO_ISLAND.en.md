# WorldBuilder Demo Island

[Wersja polska](DEMO_ISLAND.md) · [Roadmap](ROADMAP.en.md) · [Experiments](EXPERIMENTS.en.md)

The official demo world of ZenBridge 1.5: the island generated from seed 11. Owner's decision of 2026-12-28, confirmed on 2027-01-02. Other seeds are for tests and for checking that the generator is universal.

**Goal:** an optional, standalone modification for Gothic II Night of the Raven, released together with ZenBridge 1.5. The player does not need ZenBridge. The package is not published before the release.

## Rules

1. **Improvements come only from the generator.** A new version is made from the same seed with newer, general algorithms. The island is not edited by hand. The only addition is a chest with torches at the start.
2. **Every fix is also checked on other, unused seeds.** The island is a showcase, not the target of optimisation.
3. **Versions are never deleted**, also when the disk is cleaned. Each has an entry in [demo-island.json](demo-island.json): parameters, generator commit, plan fingerprint and file checksums.
4. **The package contains only the world, the `.ini` file and instructions.** The game takes models, textures, sounds and scripts from the player's installation.

5. **No more intermediate versions for the owner** (decision of 2027-01-02). The next package is the final version, handed over at the 1.5 release. Until then seed 11 is checked only by us.

## The final version

It is made after the whole 1.5 roadmap is done, from the same seed and the finished generator. Conditions:

- **Everything the generator can do:** a castle, a mine, furnished buildings, workshops, secrets, items, interactive mechanisms, a complete WayNet, and whatever the roadmap still adds.
- **Playability:** in the game every route can be walked, every item picked up, every object used and every secret found; `engine_load_check` gives `passed`.
- **Plain Gothic II without ZenBridge:** loading, walking the main route, saving and loading the game.
- **The look of the whole island**, not of chosen places: screenshots compared with original locations, without holes, floating objects or empty areas.
- **Comparison with versions 1–3:** the same views and numbers side by side.

## Versions

| Version | Generator | State |
|---|---|---|
| demo-1 (2026-12-28) | 6, commit `8a4a3cd` | the original, visited by the owner; kept locally in two copies |
| demo-2 (2026-12-29) | 9, commit `f478d06` | intermediate: sea only outside the land, but short fog |
| demo-3 (2026-12-29) | 10, commit `dde958d` | the last intermediate one: sea (E24) and fog (E26) fixed |
| **final** | after the 1.5 roadmap is done | planned for the release |

The demo-1 plan was regenerated from that commit: the SHA-256 fingerprint is the same. The compiled world file need not be identical byte for byte, because the game's engine compiles it.

## Owner's remarks after the walk (demo-1)

Verdict: the map is big and interesting enough to be the base of a small modification. To improve in the generator:

- **Water.** Cause known: the sea surface also lies under the land and cuts through a cellar, so the compiler assigned the whole sea to that cellar. Hence water in the cellar and no water at the shore. **Fixed in generator 9** and checked in the game on this seed ([E24](EXPERIMENTS.en.md)), since demo-2.
- **Holes in the world.** Under investigation. A scan from above and a camera flight found no holes in the ground; the first suspect is the seabed exposed by the missing sea (fixed, to be confirmed by a walk). Second candidate: pieces of mountains floating beyond the short fog, fixed in demo-3 ([E26](EXPERIMENTS.en.md)).
- **Simple architecture and surroundings.** More building types and details, richer surroundings.

## Reproducing

`python scripts/app/build_demo_island.py <number>` builds, checks and packs a new version. To reproduce an older one by hand:

1. Check out the generator commit from the table.
2. `new_world`, then `wb_plan` with the `spec` from the JSON file. Compare the plan's `sha256`.
3. `wb_apply` with the given lighting, then the changes from `manual_changes`, `save_world` and `mod_build`.
