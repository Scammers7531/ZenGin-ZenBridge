# ZenBridge backend integration contract (draft 1.0)

> **Historical document.** It describes an earlier stage of the project and is not a current guide. Current state: [README](../README.en.md), [PROJECT_STATUS.en.md](PROJECT_STATUS.en.md), [APP.en.md](APP.en.md).

[Polish version (binding)](NATIVE_BACKEND_CONTRACT.md)

Every backend (offline, future native) must expose one interface. This document describes no ZenGin implementation and contains no mocks.

- Request `{"command","params"}`, response `{"ok":true,"result":...}` or `{"ok":false,"error":{"code","message","details"}}`. Optional `protocol` (major must be 1, else `unsupported_protocol`), `id` (echoed), `dry_run`.
- `backend_info` returns the backend name, `contract_version`, implemented `features`, `reserved_native_commands` and `experimental_commands`; `capabilities` returns the full command catalog. Agents discover features instead of guessing.
- Ids: `vob:N`, `wp:<name>`, `mat:<index>`; a native backend must keep these formats.
- Edits only inside edit sessions, with undo/redo and change reports; bulk operations are atomic.
- Experimental commands require `enabled=true` or write only new files.
- Missing functionality returns `unsupported_by_backend` or `unknown_command`, never fake success.
- Reserved native commands (not implemented offline): `camera_get`, `camera_set`, `screenshot`, `pick_object`, `select_in_view`, `live_world_attach`, `render_info`.

Status: static test (unit tests cover `backend_info` and `unsupported_by_backend`). Not checked against a native backend, which does not exist on this branch.
