# Szybki start

[English version](QUICKSTART.en.md)

Większość użytkowników i agentów powinna zacząć od programu ZenBridge: [README.md](../README.md#jak-zacząć) i [APP.md](APP.md) i [instrukcji dla AI](AI_USAGE.md).

## Sam backend offline

`zenbridge-offline` można też wołać bezpośrednio, bez programu:

```sh
zenbridge-offline '{"command":"capabilities"}'
zenbridge-offline '{"command":"open_world","params":{"path":"kopia/NEWWORLD.ZEN"}}'      # zwraca id sesji
zenbridge-offline '{"command":"world_summary","params":{"session":"<id>"}}'
```

Procesy trwałe: JSON Lines na stdin (sesje żyją w procesie). Przykłady bezpośredniego backendu: [examples/agent](../examples/agent/README.md) (w tym transakcje i eksperymentalny zapis). Lista poleceń: [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md). Zapis jest eksperymentalny i wymaga `enabled=true`; pracuj tylko na kopiach.
