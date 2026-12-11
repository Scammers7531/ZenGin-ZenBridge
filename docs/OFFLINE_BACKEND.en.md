# ZenBridge offline backend (`src/offline/`)

[Polish version (binding)](OFFLINE_BACKEND.md)

As of 2026-12-11. Summary of what was built, verified and not verified. The Polish document is authoritative.

- Reads `.ZEN` world files with ZenKit (MIT, revision `b2fb9e19` plus `patches/zenkit/`). No game data is required.
- Read-only world sessions with stable VOb identifiers (`vob:N`, depth-first order at open), queries (search, hierarchy, object details, WayNet and freepoints, materials, geometry summary, validation).
- Edit sessions with change reports (`begin_edit`, `commit_edit`, `rollback_edit`). Edits outside a session are rejected.
- Operations: set properties, move, rotate (world axis), add (`zCVob` only), remove (guarded against subtrees), duplicate.
- `compare_worlds` compares two files read-only.
- `save_experimental` is disabled by default, writes only to a new file, and refuses worlds without geometry. Re-reading a geometry-less world made by ZenKit crashes the reader.
- Command interface: JSON requests `{"command", "params"}`, structured responses and error codes, 24 commands, catalog via `capabilities`.

Build: `scripts/fetch-zenkit.sh`, then `cmake -S . -B build -G Ninja` and `cmake --build build`, then `ctest --test-dir build`. Verified on Linux with GCC 13.3 only. The 12 synthetic tests pass. Windows is not verified. Real worlds have not been tested.

Not implemented: native backend, 3D preview, camera, selection, screenshots, editing of geometry, materials, WayNet or AI data, and durable writes.
