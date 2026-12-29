# WorldBuilder: architecture (ZenBridge 1.5)

[Polish version](ARCHITECTURE.md) (authoritative) · [Feasibility](FEASIBILITY.en.md) · [Roadmap](ROADMAP.en.md) · [Experiments](EXPERIMENTS.en.md)

**Status: under construction.** The first part works on this branch: twelve commands from chapter 6, one plan type (`island`) and a panel tab. The rest of the document is design. The trials are in [`research/worldbuilder`](../../research/worldbuilder). Items marked [E*n*] have evidence in the [experiments](EXPERIMENTS.en.md).

## 1. Principles

1. **A generator does not touch the world.** It reads the world and a specification and returns a *plan*: a source mesh, a list of operations and a report. One shared place changes the world, using existing ZenBridge commands.
2. **One editor.** WorldBuilder has no ZEN writer, preview or compiler of its own. It uses the geometry workshop, `changeset_apply`, `compile_geometry`, `refresh_preview` and `save_world`.
3. **Determinism.** The same program, specification, seed and asset set give the same plan. Randomness comes only from `hash(seed, coordinates)`, never from a global generator or execution order.
4. **Local, with no mandatory dependencies.** The basic algorithms run on the Python standard library, like the rest of the program. Native libraries are an optional speed-up with the same result.
5. **Evidence over claims.** A plan has its own validation, and the compiler's result is compared with the plan (for example, every planned sector must exist).
6. **No game assets in the repository or in results.** A plan refers to textures and models by name.

## 2. Flow

```text
 specification (JSON from agent or GUI)     knowledge library (local index of rules)
              │                                         │
              ▼                                         ▼
        ┌───────────┐   layout   ┌──────────────┐    plan     ┌────────────┐
        │  layout   ├───────────►│  generators  ├────────────►│    plan    │
        │ (sites,   │            │ terrain,     │             │ validation │
        │  network) │            │ houses, …    │             └─────┬──────┘
        └───────────┘            └──────────────┘       errors ◄────┤
              ▲                                                     ▼
              │                                 ┌──────────────────────────────┐
              │ specification fixes             │ apply: workshop + changeset  │
              │                                 │ + compilation                │
        ┌─────┴──────┐   report and frames      │ = one revision, one undo     │
        │ evaluation │◄─────────────────────────┤                              │
        └────────────┘                          └──────────────────────────────┘
   engine (observe, sectors, walks), optionally DevBridge, and finally a person
```

## 3. Modules

The target is a package `src/app/zenbridge/worldbuilder/`, attached to `Core` like `GeometryCommands` and `EditingTools`.

| Module | Responsibility | Prototype | Uses existing |
|---|---|---|---|
| `spec` | specification schema and version, defaults, errors with a field path | – | `errors`, `catalog` |
| `noise`, `field` | noise, height field, erosion | `noise.py`, `terrain.py` | – |
| `layout` | site selection, road network, parcels, budget | part of `island.py` | `navigation_analysis` |
| `gen.terrain` | terrain mesh, materials, roads, river, coast | `terrain.py`, `mesh.py` | geometry workshop |
| `gen.structure` | buildings, interiors, crypts, piers, ruins on a cell complex | `cells.py`, `building.py` | `P:` portals |
| `gen.cave` | caves from a distance field, hillside entrance | `cave.py` | – |
| `gen.props` | object models, UV, 3DS/MRM | `props.py` | `geometry_export_3ds`, `asset_create_archive` |
| `gen.furnish`, `gen.scatter` | furniture, vegetation, rocks | `furnish.py`, `island.py` | `asset_info`, `changeset_apply` |
| `gen.nav` | WayNet, freepoints, routes in rooms | `nav.py` | `suggest_waypoints`, `waynet_analysis` |
| `rebuild` | openings, extensions, changes to an existing mesh | `rebuild.py` | `geometry_faces`, `bsp_summary` |
| `transplant` | fragments of other worlds with dependencies | `e8_transplant.py` | `copy_from_world`, `dependency_graph` |
| `variants` | decay, overgrowth, season | `building.py` (`decay`) | – |
| `knowledge` | rule extraction and index queries | `knowledge.py` | `export_mesh_obj`, `waynet_export` |
| `plan`, `apply` | plan model, transaction, element ownership, sidecar | `Plan` in `island.py` | `changeset_apply`, revision history |
| `check` | validation of plan and result | part of `island.py`, tests | `geometry_validate`, `diagnose_world` |
| `history` | mesh differences and selective restore | `diff.py` | `compare_with` |
| `playtest` | walks in the engine, DevBridge adapter | `e2_island.py` | `engine_hero_walk` |

Dependencies go one way: `spec → layout → gen.* → plan → check → apply → playtest`. Generators do not know each other. They report shared needs (such as "the cave needs ground above its ceiling") as **requests** to the layout, which adapts the terrain before any mesh exists [E2].

## 4. Data model

Units, axes and face orientation are those of the workshop: centimetres, Y up, left-handed, `facing` is the visible side.

### 4.1 Specification (`zenbridge-worldspec-1`)

The author's intent. An agent or the GUI writes it; it is a small readable JSON that goes into the mod's version control.

```json
{
  "format": "zenbridge-worldspec-1",
  "seed": 11,
  "extent": {"radius": 15500, "sea_level": 0},
  "style": {"palette": "newworld", "library": "local"},
  "nodes": [
    {"id": "land",   "type": "terrain.island", "peak": 5200, "coast": {"cliffs": ["west"], "beaches": ["south"]}},
    {"id": "river",  "type": "terrain.river",  "from": "highest", "to": "sea"},
    {"id": "town",   "type": "settlement",     "houses": 6, "near": ["sea"], "avoid": ["river"]},
    {"id": "port",   "type": "structure.pier", "serves": "town"},
    {"id": "crypt",  "type": "dungeon",        "template": "chapel_crypt", "distance_from": {"town": [5000, 12000]}},
    {"id": "cave",   "type": "cave",           "rooms": 2},
    {"id": "roads",  "type": "road.network",   "connect": ["town", "port", "crypt", "cave"], "max_slope": 18},
    {"id": "forest", "type": "scatter",        "kind": "forest", "density": 0.55}
  ],
  "budget": {"faces": 40000, "objects": 6000}
}
```

### 4.2 Layout

Sites resolved before a single triangle exists: the height field, areas tagged with a node id (`footprint`, level, rotation), the road graph, and terrain requests (`flatten`, `raise_over`, `cut`). A layout is cheap, so an agent can look at several variants without compiling.

### 4.3 Plan (`zenbridge-plan-1`)

| Part | Content |
|---|---|
| `faces` | face: material, vertices, UV, **owner** (specification node `id`) |
| `materials` | texture and properties as in `geometry_set_material` |
| `ops` | `zenbridge-changeset-1` operations: objects, WayNet, edges, each with an owner |
| `sectors`, `portals` | expected sectors and pairs, compared with the compiler's result |
| `routes` | routes that must be walkable and places where objects are used |
| `report` | counts, budget, problems with a code, owner and position |
| `provenance` | specification hash, seed, generator versions, hash of the library used |

**Ownership** is the basis for rebuilding, variants and history: "generate the port again" removes the faces and objects of node `port` and leaves the rest.

### 4.4 Sidecar file `<world>.zbwb`

A compiled ZEN has a mesh cut by the BSP and holds neither the split into nodes nor the parameters. The program therefore stores the specification, the plan (compressed source mesh) and a list of manual changes next to the world. This is the same pattern as the existing `.zbids.json` and `.light.json`. The player does not need the file. Without it the world can still be edited, but only as an ordinary ZEN.

A manual change to a generated element marks it as **detached**: regeneration does not overwrite it and reports a conflict instead.

## 5. Generator contract

```python
class Generator(Protocol):
    type: str                      # "terrain.river"
    version: int                   # a different result for the same seed = a new version
    schema: dict                   # parameters in the format used by describe

    def requests(self, node, context) -> list[Request]: ...   # demands on terrain and layout
    def generate(self, node, context) -> Fragment: ...        # faces, operations, sectors, routes, problems
```

`context` is read-only: layout, height field, knowledge library, model sizes, `rng(key)`. Rules:

- a generator does not call commands that change the world and does not read the clock, files or environment variables;
- its result does not depend on the order of other generators; the layout resolves shared places;
- anything that could not be done goes to `problems` with a code, not into an exception (e.g. `furniture_does_not_fit`);
- every generator has a watertightness test, a determinism test and a negative control.

New generators are registered in a type table. User plug-ins with external Python code are out of scope for 1.5, because they need a separate trust model.

## 6. Commands

The `worldbuilder` group in `describe`. Every command works the same through HTTP, `stdio`, CLI and GUI.

**Working:** `wb_types`, `wb_plan`, `wb_plan_view` (a map from above), `wb_apply`, `wb_check`, `wb_playtest`, `wb_openings`, `wb_cut_opening` (windows and doors), `wb_fragment`, `wb_transplant` (a building from another world), `library_build`, `library_query`. The others in the table are design, as are the `nodes` parameter and the `budget` field. `describe` gives the exact parameters.

| Command | Action | Changes the world |
|---|---|---|
| `wb_types` | node types and parameter schemas | no |
| `wb_layout` | specification → layout, PNG map, problems | no |
| `wb_plan` | specification → plan, budget, problems; `nodes` limits the scope | no |
| `wb_plan_view` | plan preview without compiling (map, section, statistics) | no |
| `wb_apply` | plan → world: mesh, objects, WayNet, compilation | **yes, one revision** |
| `wb_regenerate` | generates selected nodes again | yes, one revision |
| `wb_variant` | state of a location: `decay`, `overgrown`, `season` | yes, one revision |
| `wb_cut_opening`, `wb_add_storey`, `wb_add_cellar` | rebuilds an existing building | yes |
| `wb_brush` | a brush stroke: height, material, vegetation | workshop only, no compilation |
| `wb_transplant` | a fragment of another world with its dependencies | yes |
| `wb_check` | checks the world and its agreement with the plan | no |
| `wb_diff`, `wb_restore` | differences and restore by node or tile | `wb_restore`: yes |
| `wb_playtest` | walks and interactions in the engine or through DevBridge | no |
| `library_build`, `library_query` | rule index and queries | no |

Example `wb_plan` reply:

```json
{"ok": true, "result": {"plan": "plan:7f3a", "faces": 13828, "objects": 2320, "waypoints": 119, "sectors": 24,
  "budget": {"faces": 0.35, "objects": 0.39},
  "problems": [{"code": "cover_too_thin", "node": "cave", "severity": "error", "value": -38, "required": 30,
                "hint": "lower the cave, move it or increase peak"}]}}
```

`wb_apply` refuses a plan with an `error` before compilation starts. Large plans stay on the program's side; the agent works with an identifier and queries.

## 7. Transactions, undo and redo

**Verified [E2]:** `changeset_apply` adds more than 2,500 objects, points and edges as one revision, and `undo` and `redo` remove and restore all of them. `compile_geometry` replaces the mesh as a second revision.

**Done:** `wb_apply` makes one revision out of the mesh, objects and WayNet, and the journal restores it after a program crash. A `.zbwb.json` file next to the saved world gives the specification, the generator version and whether the world was changed after the plan was applied. The order:

1. check that the plan was made from the current revision (`stale_plan`);
2. build the workshop and compile the mesh **with the plan's objects in a copy of the world**, because lighting needs the new lights;
3. only after success, replace the mesh and apply the operations in the session as one revision;
4. store the plan in history next to the revision, so `undo` also restores the sidecar file.

An error or a game crash before step 3 leaves the world unchanged, as `compile_geometry` does today. Recovery after a program crash uses the existing command journal; the plan is then a file the journal points to.

Workshop history has 20 steps and copies the face dictionaries. That is too little and too expensive for brushes, so a stroke stores only the changed faces (forward and backward difference).

## 8. Validation

| Level | When | What it checks | Cost |
|---|---|---|---|
| 1. Plan | before compilation | watertightness, portal pairs, ground above underground rooms, entrance inside the cave section, passages in rooms, budget | seconds |
| 2. Structure | after compilation | sectors and portals match the plan, degenerate faces, Spacer rules, missing assets | seconds |
| 3. Engine | preview | frames, visibility, ground height, character walks | minutes |
| 4. Gameplay | optionally DevBridge | navigation, interactions, combat, performance | minutes to hours |
| 5. Person | at the end | look and mood | – |

In the experiments every level caught something the previous one had missed [E2]: level 1 a cave sticking out of the terrain, level 2 a light field missing from the format, level 3 a hole where roads meet and a path texture laid the wrong way. Skipping levels is therefore a real risk, not a saving.

## 9. Engine rules that generators must know

| Rule | What happens without it | Source |
|---|---|---|
| A waypoint, start point or spawn must not lie exactly on a mesh vertex | the character falls below the terrain | [E2] |
| Path textures have verges on both edges: U across the road, V along it | a road of crosswise stripes | [E2] |
| The entrance rectangle must fit inside the cave section | a gap with sky behind it | [E2] |
| A movement order ends 65–99 cm before its point | the character cuts corners and gets stuck on landings and furniture | [E2] |
| Climbing stairs up to 30.5°, ceilings from 180 cm, passages from 60 cm | storeys and underground out of reach | [E5] |
| A cave floor must be continuous at forks, and a road must end in front of the door | the character stops halfway | [E2] |
| `on` is not stored for static lights | `save_world` refuses the world | [E2] |
| A room must share edges with its portal; the program closes T-junctions | the sector is not created, no lightmaps | 1.0, [E2] |
| A world with a single BSP leaf cannot be loaded | the game crashes; the program refuses | 1.0 |
| `EV_TURNTOPOS` for a character already facing the target blocks the order queue | walking tests report false failures | [E5] |
| In larger worlds the engine's compiler loses a few faces; the program adds them to the BSP tree | an invisible face, a hole in the terrain | [E16] |
| The engine does not blend textures: a material border is a strip with a transition texture | a border that looks cut with a knife | [E14] |
| The engine does not draw terrain beyond the fog; its range must exceed the island and stay below the distance to the end of the sea | pieces of mountains floating in the air | [E26] |
| The offline raycast hits invisible portals | a window looks "bricked up" | [E7] |

**Done:** in `wb_plan`, `rules.py` checks the rules that are visible in the plan itself (10, among them a point on a vertex, a point without a floor, portal pairs, an edge that is too steep, a missing bounding box, fog range). A broken rule is a problem of the plan, so `wb_apply` refuses it. Each has a test with deliberate damage, and the test does not let a new rule through without one.

## 10. Knowledge library

- **Source:** worlds from the user's installation and, optionally, their own ZEN files. The program extracts them from VDF into a cache by itself.
- **Result:** distributions and counts (slopes and UV scale of materials, material neighbours, room and opening sizes, density and depth of plants, furniture that occurs together, WayNet edge lengths). About 30–40 KB per world, without geometry or map layout [E1].
- **Distribution:** the repository holds the analysis code and default rules we wrote ourselves. The index computed from game files is made locally and can be rebuilt.
- **Use:** a generator asks for a rule (`library_query {"rule": "uv_scale", "material": "…"}`) and gets a value with its source and sample size. Without an index it uses the default and says so in the report.
- **Users' mod worlds:** local analysis is allowed; taking the index off the computer needs a conscious decision by the user.

## 11. GUI and brushes

The panel has a "WorldBuilder" tab: a form, a map of the plan, a problem list, and buttons for planning, applying, checking and walking. Jumping from a problem to its place does not exist yet.

A brush needs an image within a fraction of a second, while mesh compilation takes tens of seconds. The design therefore separates three things:

1. **pointing:** `pick` gives the world point under the cursor;
2. **stroke preview:** a 2D overlay on the frame, and eventually moving vertices in the running game's mesh (a new plug-in command, **not tested**);
3. **committing:** one compilation and one revision when painting ends.

## 12. DevBridge

The integration is an adapter in `playtest`, not a dependency. Without DevBridge, character walks from the ZenBridge plug-in work. With DevBridge (a separate game installation, a JSON file protocol) come navigation around obstacles, object use, dialogues, combat and frame-time measurement. The adapter takes the same `routes` from the plan and returns results in the same format, so the agent need not know which one did the work.

## 13. Data and concurrency

- Two program processes must not use one `work_dir`: the second would delete the first one's session files [E7]. **Done:** the program locks the directory (`workdir.py`), and a second one exits with code 2 and the error `work_dir_in_use`, naming the process that holds it. The lock also disappears when the program is killed.
- Making a plan does not need the game and can run in a separate process. Compilations run one after another, because there is one game copy.
- Intermediate files have fixed names and disappear after use, following the disk rules in [AGENTS.en.md](../../AGENTS.en.md).

## 14. Owner's decisions

**2026-12-28:**

- **Push:** regular, ordinary pushes of the branch `development/1.5-worldbuilder` are approved. No changes to `main` or the 1.0 releases.
- **Libraries:** optional open source libraries, including Manifold, are allowed when technically justified, licence-compatible and as simple to install as possible.
- **Textures:** the project may make its own textures, including procedural ones, in Gothic's style: textures under CC0, generators under MIT. No protected game assets or derivatives of them.
- **Direction:** the full roadmap. Improve the generators, not a single island, and check them on seeds not used before.

Open:

1. **Name and extension of the sidecar file**, and whether mod backups should include it by default.
