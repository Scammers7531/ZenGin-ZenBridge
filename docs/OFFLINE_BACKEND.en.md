# ZenBridge offline backend (`src/offline/`)

> **Historical document.** It describes an earlier stage of the project and is not a current guide. Current state: [README](../README.en.md), [PROJECT_STATUS.en.md](PROJECT_STATUS.en.md), [APP.en.md](APP.en.md).

[Polish version (binding)](OFFLINE_BACKEND.md)

As of 2026-12-11. Summary of what was built, verified and not verified. The Polish document is authoritative. Everything below was verified on **synthetic data only**; nothing was tested on real Gothic worlds or in the game.

- Reads `.ZEN` world files with ZenKit (MIT, revision `b2fb9e19` plus `patches/zenkit/`). No game data is required. `open_world` pre-checks the file in a child process with a timeout (ZenKit can hang on truncated files), and has a file-size limit.
- Stable ids: VOb `vob:N` (never reused), waypoint `wp:<name>`, material `mat:<index>`.
- Queries: search with paging, hierarchy, object details with class properties, WayNet/freepoints, materials, polygons, geometry analysis, validation, spatial queries, raycast (grid index on large meshes), overlap and placement checks.
- Edit sessions with change reports, undo/redo, atomic bulk operations, dry-run and atomic `batch`, journal and replay. 44 creatable VOb classes (`oCNpc` experimental), class-specific properties (including mover keyframes), bbox editing, reparenting, references, safe rename, grouping, copy between worlds, prefabs.
- WayNet: analysis, nearest points, paths, reachability, export/import, prefix rename, merge, close-point detection.
- Materials and polygons: material editing, `find_polygons`, `set_polygon_material`.
- Asset catalog: several VDF/MOD archives with priorities, duplicates, archive comparison, safe extraction (never outside the target, never overwriting), dependencies, thumbnails, archive creation, TEX→TGA and MRM→OBJ export.
- `save_experimental` is disabled by default (`enabled=true` required), writes only to a new file via `<output>.zbtmp`, verifies it by re-reading in a child process against the in-memory fingerprint, then renames it. Optional `backup_dir` copies the source file with a checksum first. Unverified on real worlds, therefore experimental.
- Command interface: JSON `{"command","params"}` with `protocol`, `id`, `dry_run`; 90 commands; catalog via `capabilities` or `zenbridge-offline --catalog`; generated reference: [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md) (Polish).

Build: `scripts/fetch-zenkit.sh`, then `cmake -S . -B build -G Ninja`, `cmake --build build`, `ctest --test-dir build`. CI (free GitHub runners): Linux/GCC, Linux ASan+UBSan, Windows/MSVC.

Not implemented: native ZenGin backend, 3D preview, camera, screenshots, BSP compilation, lighting. See [SPACER_PARITY_MATRIX.en.md](SPACER_PARITY_MATRIX.en.md).
