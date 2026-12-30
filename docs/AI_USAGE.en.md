# Using ZenBridge with AI agents

[Wersja polska](AI_USAGE.md) — Polish is authoritative.

**Current agent instructions: [AGENT_GUIDE.en.md](AGENT_GUIDE.en.md).**

ZenBridge has one JSON interface (243 commands in version 1.0.0-rc.2). No specific model, MCP server or GUI clicking is necessary. First follow [installation](INSTALLATION.en.md), [safety](SAFETY.en.md) and [known limitations](KNOWN_LIMITATIONS.en.md).

## First commands (read-only)

Run from the ZenBridge directory and keep the process alive. Send these JSON lines to stdin, substituting the path to a copy of your world. Each line receives a single JSON response. Do not start a separate process for each command.

```powershell
.\zenbridge.cmd stdio
```

```json
{"command":"describe"}
{"command":"open_world","params":{"path":"C:/copies/NEWWORLD.ZEN"}}
{"command":"find_objects","params":{"name_contains":"BARREL","limit":5}}
```

Check `ok`, then `result` or `error.code`. Use the id actually returned by search; never guess. `describe` lists groups; `{"command":"describe","params":{"group":"objects"}}` lists commands and their parameters. See [APP.en.md](APP.en.md).

## Edit and verify

1. Open a copy, inspect status, objects and WayNet. Read-only queries do not require the game.
2. Agree on the edit scope with the user. Discover parameters using `describe`; use e.g. `move_object` and inspect the result. Use `undo` if needed.
3. Optionally, on a separate Gothic II + Union copy: `refresh_preview`, `observe`, `frame_view`, `evaluate_placement` and verify the preview revision. Preview and perception need the native plugin. Do not minimize the game window.
4. Saving is experimental. Use `save_world` (parameter `name`) to create a new file only; keep backups, verify the re-read result and test in-game before using it in a mod. The undo history survives saving. End with `shutdown`.

HTTP: `.\zenbridge.cmd serve` returns the URL and token. Send `POST <url>api` with `X-ZenBridge-Token`; do not expose the port/token. After a crash inspect status; do not blindly retry mutations.

## Offline backend — advanced use

Prefer the unified application API. The lower-level backend has a separate catalog and session rules. See [quickstart](QUICKSTART.en.md), [offline commands](COMMANDS_OFFLINE.md) and [examples](../examples/agent/README.md). Historical technical notes from stages 9–11 are retained in the [Polish version](AI_USAGE.md#historia-techniczna-backendu); consult the actual catalog for current commands.
