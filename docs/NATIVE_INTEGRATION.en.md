# Native backend integration (stage 9)

[Wersja polska](NATIVE_INTEGRATION.md) — the Polish version is authoritative.

How the future native backend (inside the Gothic process) plugs into the same interface as the offline backend. Complements [NATIVE_BACKEND_CONTRACT.en.md](NATIVE_BACKEND_CONTRACT.en.md). No ZenGin implementation here; `src/native/` is out of scope for this branch.

## `IBackend` (`src/offline/backend.hh`)

`name()` ("offline"/"native"), `execute(request)` (one JSON request, protocol 1, always returns a response object, never throws), `catalog()` (commands with params and `experimental`/`requires_edit_session` flags), `supports(cmd)`. `OfflineBackend` wraps `CommandApi`; the native backend implements `IBackend` itself and may reuse engine-independent code.

## Conformance suite

`run_conformance(backend, world_path, expect_native)` returns `{checks, passed, failed, ok}`: catalog shape, core commands, error codes, `id` echo, and (given a world) open/summary/`find_vobs`/edit session/save refusal without `enabled=true`/close. With `expect_native=false` reserved commands must return `unsupported_by_backend`; with `true` they must be implemented.

## Process isolation

The offline CLI is a supervisor plus worker; `worker_crashed`/`worker_timeout` apply to offline only. Status: unit-tested on offline; **not verified on a native backend** (hypothesis).

## Stage 10 additions

- `run_conformance` now covers real edits (add, read, move, atomic batch with an error, `undo`/`redo`, `rollback_edit`, `unknown_object`/`no_edit_session` errors).
- `compare_backends(a, b, world)` runs one script on two backends and returns the differences (results and error codes; session ids are normalised). The native backend should produce an empty list for reads and edits.
- The Python client `examples/agent/zenbridge_client.py` has a file transport for the native backend: `zenbridge-command.json` (atomic write) and `zenbridge-response.json` (reply with the same `id`). This is a **proposal**: the current native plugin prototype uses an older text format (the client normalises its string errors to `{code,message,details}`).
