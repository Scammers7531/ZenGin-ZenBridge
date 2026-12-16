# The ZenBridge program

[Wersja polska](APP.md) — the Polish version is authoritative.

One program for editing Gothic II Night of the Raven worlds, **made first of all for AI agents**. Every function is available through a single command interface; an agent never clicks, recognises GUI elements or simulates a mouse or keyboard. The GUI is for viewing the world, watching the agent work (it refreshes by itself) and manual debugging. The world is edited in the offline backend (`zenbridge-offline`) and the preview is rendered by the original engine with the `ZenBridgeNative.dll` plugin. Neither the user nor the agent starts these components or needs to know their protocols.

## Requirements

- Windows 10/11, Python 3.10+ (no extra packages; the program uses `build/tools/python` if present).
- A built `zenbridge-offline` ([OFFLINE_BACKEND.en.md](OFFLINE_BACKEND.en.md)).
- For the 3D preview: a **test copy** of Gothic II NotR with Union (default `sandbox/native-regression/game`, see `scripts/native/New-NativeTestGame.ps1`) and the built x86 plugin. The program refuses to start the engine from the original installation in `game/`.

Editing, the WayNet and saving also work without the game.

Other paths can be given with `ZENBRIDGE_OFFLINE_EXE`, `ZENBRIDGE_GAME_DIR`, `ZENBRIDGE_PLUGIN_DLL`, `ZENBRIDGE_WORK_DIR`, or in `config/local.zenbridge.json` (keys: `offline_exe`, `game_dir`, `plugin_dll`, `work_dir`).

## Running it

```powershell
.\zenbridge.cmd
```

Opens the GUI in the browser (the server listens on `127.0.0.1` only and requires the token from the address). Modes for agents:

```powershell
.\zenbridge.cmd serve
```

```powershell
.\zenbridge.cmd stdio
```

`serve` prints `{"url": "...", "token": "..."}` on its first line. `stdio` reads one JSON command per line and answers one per line.

## Agent interface

Request:

```json
{"command": "move_object", "params": {"id": "vob:12", "position": [0, 100, 0], "relative": true}}
```

Response: `{"ok": true, "result": {...}}` or `{"ok": false, "error": {"code": "...", "message": "...", "details": {...}}}`. Error messages are in Polish; `code` values are stable.

Over HTTP: `POST <url>api` with the `X-ZenBridge-Token` header. The `describe` command returns the full catalogue with parameters.

| Group | Commands |
|---|---|
| Session | `status`, `open_world`, `close_world`, `save_world`, `shutdown`, `describe` |
| History | `undo`, `redo` |
| Objects | `find_objects`, `list_children`, `get_object`, `list_properties`, `add_object`, `move_object`, `rotate_object`, `delete_object`, `set_property` |
| WayNet | `list_waypoints`, `get_waypoint`, `add_waypoint`, `set_waypoint`, `remove_waypoint`, `connect_waypoints`, `disconnect_waypoints` |
| Preview | `refresh_preview`, `set_camera`, `move_camera`, `focus_object`, `screenshot`, `pick` |
| State in the engine | `engine_object`, `engine_find`, `engine_waypoint` |

## A typical session

1. `open_world` with a `.ZEN` file. The program works on a copy; the source file is not modified.
2. `refresh_preview`. The program starts the engine (the first time) and loads the current revision into it.
3. Edit: `add_object`, `move_object`, … and `undo` / `redo`.
4. `refresh_preview` again. The engine loads the new revision **without a restart**.
5. `save_world` with a name. A new file appears in `sandbox/zenbridge/saves/`, verified by reading it back; a backup of the source goes to `sandbox/zenbridge/backups/`.
6. `shutdown`. The program ends the engine, the backend and itself.

## Revisions and whether the preview is current

Every data change creates a new revision. `undo` returns to the revision before the change. `status` reports `preview.state`:

| State | Meaning |
|---|---|
| `none` | no preview has been loaded yet |
| `current` | the engine shows the current revision |
| `stale` | the world has changed since the last `refresh_preview` |
| `failed` | the engine did not load the preview; the reason is in `preview.error` |
| `engine_down` | the game process is not running; `refresh_preview` starts it again |

`screenshot` also returns `world_revision`, `preview_revision` and `current`, so the agent knows whether the frame shows what it just changed.

## Identifiers and objects in the engine

The engine does not know ZenBridge identifiers. After each `refresh_preview` the program reads the list of VOBs from the engine (plugin command `vob_dump`) and matches them by class, name and position. `engine_object` returns `matched`, `ambiguous` or `unmatched`, and `pick` returns an identifier only for an unambiguous match. On the original Khorinis, 99.7% of objects match unambiguously (23,229 of 23,288).

## Failures

- **Offline backend:** the session is rebuilt from the working copy and the command log, including unsaved changes. Queries are retried automatically. A change that was in flight during the crash is **not** retried: the agent gets `backend_recovered` and decides.
- **Engine:** `status` reports `engine_down`, preview commands return the same code, and `refresh_preview` starts the game again. Editing and saving work without the engine.
- **Program:** the game is attached to a Windows job object and ends with the program, also if the program crashes.

## Limitations

- One open world at a time.
- `save_world` clears the `undo` history.
- The preview refreshes on request, by loading the world again. On Khorinis: about 45 s the first time (game start), then about 25 s. A verified save takes about 80 s.
- The engine runs in an ordinary window. Do not minimise or close it by hand; it may be covered and unfocused.
- The program does not edit level geometry (mesh, BSP, portals).
- Saving remains experimental in the sense described in [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) (Polish).

## Tests

- `python tests/app/test_zenbridge_app.py`: program tests with fake backends (in CI via `ctest`).
- `tests/app/test_real_offline.py`: the program with the real `zenbridge-offline` on a synthetic world (in CI, as a case of the C++ suite).
- `python scripts/app/scenario.py`: the full scenario in Gothic II on a copy of Khorinis, including killing the backend and the game mid-session. Needs the test copy of the game. Result: `build/app-scenario/<stamp>/result.json`.
