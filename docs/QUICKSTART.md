# Quickstart

Większość użytkowników i agentów powinna zacząć od programu ZenBridge: [README.md](../README.md#jak-zacząć) i [APP.md](APP.md).

## Sam backend offline

`zenbridge-offline` można też wołać bezpośrednio, bez programu:

```sh
zenbridge-offline '{"command":"capabilities"}'
zenbridge-offline '{"command":"open_world","params":{"path":"kopia/NEWWORLD.ZEN"}}'      # zwraca id sesji
zenbridge-offline '{"command":"world_summary","params":{"session":"<id>"}}'
```

Procesy trwałe: JSON Lines na stdin (sesje żyją w procesie). Pełny przebieg (zapytania → `begin_edit` → edycje → `validate_world` → `commit_edit` → `save_experimental` do NOWEGO pliku → `compare_worlds`) i przykłady: [AI_USAGE.md](AI_USAGE.md), `examples/agent/`. Lista poleceń: [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md). Zapis jest eksperymentalny i wymaga `enabled=true`; pracuj tylko na kopiach.
