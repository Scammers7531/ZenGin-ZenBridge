# WorldBuilder: experimental code

[Polish version](README.md) (authoritative)

The stage 1 prototype for ZenBridge 1.5. **It is not part of the program:** it is not in the API, CLI or GUI, and its interfaces may change. Results: [experiments](../../docs/worldbuilder/EXPERIMENTS.en.md).

## Running

You need the configuration `config/local.zenbridge.json` (as in [APP.en.md](../../docs/APP.en.md)) and, for in-game trials, a test copy of Gothic II NotR with the plug-in **built from this branch** (`engine_hero_walk turn_first`).

| Script | Game | What it does |
|---|---|---|
| `tests/test_generators.py` | no | generator tests: watertightness, determinism, negative controls |
| `gen_check.py 11 12` | no | island plans for the given seeds and a list of problems |
| `e1_knowledge.py <ZEN folder>` | no | knowledge library from local worlds |
| `e2_island.py --seed 11` | yes | a whole island: compilation, save, frames, walks |
| `e5_clearance.py` | yes | measuring track: width, height, stairs |
| `e6_model.py` | yes | a procedural model as `.MRM` |
| `e7_rebuild.py` | yes | a window in an existing OLDWORLD wall |
| `e8_transplant.py` | yes | a building moved to a new world |
| `e9_variants.py` | yes | four states of one house |
| `e10_scale.py` | yes | compile time against triangle count |
| `e11_offline.py <world>` | no | automatic WayNet, a brush through the API, mesh differences |
| `e12_brush.py` | no | a brush with a vertex index |

Results go to `build/worldbuilder/` and worlds to `sandbox/zenbridge/saves/`. Both are outside Git. Do not run two in-game trials at once, or two programs with the same data folder.
