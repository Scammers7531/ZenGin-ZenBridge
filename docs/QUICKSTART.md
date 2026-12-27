# Szybki start

[English version](QUICKSTART.en.md)

## Pakiet przenośny (zalecane)

1. Rozpakuj pakiet, uruchom `Install-ZenBridge.cmd` ([USER_GUIDE.md](USER_GUIDE.md): wymagania, Union, rozwiązywanie problemów).
2. Człowiek: `zenbridge.cmd` otwiera GUI w przeglądarce. Agent: `zenbridge.cmd stdio` (JSON po jednym w wierszu), klient `examples/agent/zenbridge_app_client.py`, instrukcja [AGENT_GUIDE.md](AGENT_GUIDE.md).
3. Pierwszy przebieg: `open_world` (`worlds/NEWWORLD.ZEN`), `refresh_preview`, `observe`, zmiana, `save_world`.

## Repozytorium deweloperskie

Z klonu repozytorium program uruchamia się tak samo (`zenbridge.cmd`), ale wymaga własnej budowy silnika offline i wtyczki oraz kopii testowej gry: [README.md](../README.md#jak-zacząć), [APP.md](APP.md).

## Sam backend offline

`zenbridge-offline` można wołać bezpośrednio, bez programu (inny protokół niż `zenbridge.cmd stdio`):

```sh
zenbridge-offline '{"command":"capabilities"}'
zenbridge-offline '{"command":"open_world","params":{"path":"kopia/NEWWORLD.ZEN"}}'      # zwraca id sesji
zenbridge-offline '{"command":"world_summary","params":{"session":"<id>"}}'
```

Procesy trwałe: JSON Lines na stdin (sesje żyją w procesie). Lista poleceń: [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md), przykłady: `examples/agent/`. Zapis jest eksperymentalny i wymaga `enabled=true`; pracuj tylko na kopiach.
