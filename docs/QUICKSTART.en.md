# Quick start

[Wersja polska](QUICKSTART.md) — the Polish version is authoritative.

## Portable package (recommended)

1. Unpack the package and run `Install-ZenBridge.cmd` ([USER_GUIDE.en.md](USER_GUIDE.en.md): requirements, Union, troubleshooting).
2. A person: `zenbridge.cmd` opens the GUI in a browser. An agent: `zenbridge.cmd stdio` (one JSON per line), client `examples/agent/zenbridge_app_client.py`, instructions [AGENT_GUIDE.en.md](AGENT_GUIDE.en.md).
3. First run: `open_world` (`worlds/NEWWORLD.ZEN`), `refresh_preview`, `observe`, a change, `save_world`.

## Development repository

From a clone the program starts the same way (`zenbridge.cmd`), but you build the offline engine and the plugin yourself and need a test copy of the game: [README.en.md](../README.en.md#getting-started), [APP.en.md](APP.en.md).

## The offline backend alone

`zenbridge-offline` can be called directly, without the program (a different protocol from `zenbridge.cmd stdio`):

```sh
zenbridge-offline '{"command":"capabilities"}'
zenbridge-offline '{"command":"open_world","params":{"path":"copy/NEWWORLD.ZEN"}}'      # returns a session id
zenbridge-offline '{"command":"world_summary","params":{"session":"<id>"}}'
```

Persistent processes: JSON Lines on stdin (sessions live in the process). Commands: [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md), examples: `examples/agent/`. Saving is experimental and needs `enabled=true`; work on copies only.
