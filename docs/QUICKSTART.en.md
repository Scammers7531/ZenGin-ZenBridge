# Quick start

[Wersja polska](QUICKSTART.md)

Start with [README.en.md](../README.en.md#getting-started), [APP.en.md](APP.en.md) and [AI usage](AI_USAGE.en.md). Prefer the unified application.

## Direct offline backend

```sh
zenbridge-offline '{"command":"capabilities"}'
zenbridge-offline '{"command":"open_world","params":{"path":"kopia/NEWWORLD.ZEN"}}'
zenbridge-offline '{"command":"world_summary","params":{"session":"<id>"}}'
```

Use a persistent JSON Lines process on stdin for sessions. See [offline examples](../examples/agent/README.md) and [offline commands](COMMANDS_OFFLINE.md). Experimental saving requires `enabled=true`; work on copies and write a new file.
