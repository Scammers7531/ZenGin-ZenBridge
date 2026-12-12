# Integrating the cloud branch with native development

[Polish version](INTEGRACJA_GALEZI.md) — Polish prevails.

State: 2026-12-12. For the local agent/owner. **The cloud side merged nothing and did not touch `main`.** Run the commands locally after the owner's decision.

## Branches
- `main` (`682f997`): ancestor of `claude/project-thread-eq9gdp` (merging is a fast-forward).
- `claude/project-thread-eq9gdp`: offline backend, tests, scripts, workflows, docs, ZenKit patches.
- `claude/project-thread-05y4en`: native plugin (`src/native/CMakeLists.txt`, `src/native/plugin/zenbridge_plugin.cc`, research); common ancestor `682f997`; changes 4 files, none changed in the cloud branch.
- `claude/project-thread-qyf0co`: acceptance reports on world copies (`docs/research/2026-12-12-acceptance-noc-kruka.md`, PS7 scripts).

**Static test (`git merge-tree`, 2026-12-12):** merging the cloud branch with `05y4en` and `qyf0co` produces no conflicts. This does not prove the merged tree builds — check after merging.

## Recommended order (locally)
```sh
git fetch origin
git checkout -b integration origin/claude/project-thread-eq9gdp
git merge --no-ff origin/claude/project-thread-qyf0co
git merge --no-ff origin/claude/project-thread-05y4en
scripts/fetch-zenkit.sh && cmake -S . -B build && cmake --build build && ctest --test-dir build
```
Merge `integration` into `main` only with the owner's approval. Build the native plugin separately (x86, 32-bit MSVC, Union API + gothic-api from `reference/apis`); the root CMake (x64, offline) must not add `src/native`.

## Items to unify
- **Command format:** offline uses JSON `{"command","params","id"}` → `{"ok",…}`; the plugin polls `System\zenbridge-command.txt` (text commands) and writes `zenbridge-response.json`. Converge on the envelope in [NATIVE_BACKEND_CONTRACT.en.md](NATIVE_BACKEND_CONTRACT.en.md); the Python client has a proposed file transport.
- **Names:** plugin `list_vobs`, `vob_move`, `camera_move`, `render`, `shot` vs contract `camera_get/set`, `screenshot`, `pick_object`, `select_in_view`, `render_info` vs offline `find_vobs`, `move_object`. Map them; `compare_backends` shows differences.
- **Ids:** `vob:N`, `wp:name`, `mat:N` must be preserved by the native layer (pointers translated).
- **`backend_info`/`capabilities`:** missing in the plugin.
- **Conformance:** run `run_conformance` (both modes) on the native backend; never done — hypothesis that the contract suffices.
- **Threads:** the plugin executes on the engine thread at most every 200 ms; clients must tolerate latency.
- **Offline file vs live world:** owner decision needed.
- **Saving:** compare ZenKit saves with native (SpacerNET_Union) saves using `compare_worlds`.
- **Data policy:** same as offline (pre-existing data ≠ new edits; no matrix normalisation).
- **Packaging:** separate builds; one `ZenBridge/` directory with two parts.

## Likely merge friction
`docs/QUEUE_PL.md`, changelogs, `PROJECT_STATUS.md`, parity matrices and `README*` are edited by several branches: merge by hand, keep both sets of entries. Never overwrite `docs/research/*`. CI builds only `src/offline`; the plugin needs local Windows/MSVC x86.

## Acceptance after integration
1. Build offline from `integration`; `ctest` (expected 96/96).
2. Repeat acceptance on world copies with `script_load_dir` and `asset_mount_game`; collect `informational.rotation_drift` and, with `keep_failed=true`, `verification_failed.differences_by_field`.
3. Only then start the native integration.
