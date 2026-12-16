# Program ZenBridge

[English version](APP.en.md)

Jeden program do edycji światów Gothic II Noc Kruka, **przeznaczony przede wszystkim dla agentów AI**. Każda funkcja jest dostępna przez jeden interfejs poleceń; agent nie klika, nie rozpoznaje elementów GUI i nie symuluje myszy ani klawiatury. GUI służy do podglądu świata, obserwowania pracy agenta (odświeża się samo) i ręcznego debugowania. Świat jest edytowany w backendzie offline (`zenbridge-offline`), a podgląd renderuje oryginalny silnik z wtyczką `ZenBridgeNative.dll`. Użytkownik ani agent nie uruchamiają tych składników samodzielnie i nie znają ich protokołów.

## Wymagania

- Windows 10/11, Python 3.10+ (bez dodatkowych pakietów; program użyje `build/tools/python`, jeśli istnieje).
- Zbudowany `zenbridge-offline` ([OFFLINE_BACKEND.md](OFFLINE_BACKEND.md)).
- Do podglądu 3D: **kopia testowa** Gothic II NK z Union (domyślnie `sandbox/native-regression/game`, zob. `scripts/native/New-NativeTestGame.ps1`) i zbudowana wtyczka x86. Program odmawia uruchomienia silnika z oryginalnej instalacji w `game/`.

Edycja, WayNet i zapis działają także bez gry.

Inne ścieżki można podać zmiennymi `ZENBRIDGE_OFFLINE_EXE`, `ZENBRIDGE_GAME_DIR`, `ZENBRIDGE_PLUGIN_DLL`, `ZENBRIDGE_WORK_DIR` albo w pliku `config/local.zenbridge.json` (klucze: `offline_exe`, `game_dir`, `plugin_dll`, `work_dir`).

## Uruchomienie

```powershell
.\zenbridge.cmd
```

Otwiera GUI w przeglądarce (serwer tylko na `127.0.0.1`, dostęp tokenem z adresu). Tryby dla agentów:

```powershell
.\zenbridge.cmd serve
```

```powershell
.\zenbridge.cmd stdio
```

`serve` wypisuje w pierwszym wierszu `{"url": "...", "token": "..."}`. `stdio` czyta polecenia JSON po jednym w wierszu i odpowiada po jednym w wierszu.

## Interfejs dla agentów

Żądanie:

```json
{"command": "move_object", "params": {"id": "vob:12", "position": [0, 100, 0], "relative": true}}
```

Odpowiedź: `{"ok": true, "result": {...}}` albo `{"ok": false, "error": {"code": "...", "message": "...", "details": {...}}}`.

Przez HTTP: `POST <url>api` z nagłówkiem `X-ZenBridge-Token`. Pełny katalog z parametrami zwraca polecenie `describe`.

| Grupa | Polecenia |
|---|---|
| Sesja | `status`, `open_world`, `close_world`, `save_world`, `shutdown`, `describe` |
| Historia | `undo`, `redo` |
| Obiekty | `find_objects`, `list_children`, `get_object`, `list_properties`, `add_object`, `move_object`, `rotate_object`, `delete_object`, `set_property` |
| WayNet | `list_waypoints`, `get_waypoint`, `add_waypoint`, `set_waypoint`, `remove_waypoint`, `connect_waypoints`, `disconnect_waypoints` |
| Podgląd | `refresh_preview`, `set_camera`, `move_camera`, `focus_object`, `screenshot`, `pick` |
| Stan w silniku | `engine_object`, `engine_find`, `engine_waypoint` |

## Typowy przebieg

1. `open_world` z plikiem `.ZEN`. Program pracuje na kopii; plik źródłowy nie jest zmieniany.
2. `refresh_preview`. Program uruchamia silnik (przy pierwszym razie) i wczytuje do niego bieżącą rewizję.
3. Edycja: `add_object`, `move_object`, … oraz `undo` / `redo`.
4. `refresh_preview` ponownie. Silnik wczytuje nową rewizję **bez restartu**.
5. `save_world` z nazwą. Powstaje nowy plik w `sandbox/zenbridge/saves/`, zweryfikowany ponownym odczytem; kopia zapasowa źródła trafia do `sandbox/zenbridge/backups/`.
6. `shutdown`. Program kończy silnik, backend i siebie.

## Rewizje i aktualność podglądu

Każda zmiana danych tworzy nową rewizję. `undo` wraca do rewizji sprzed zmiany. `status` podaje `preview.state`:

| Stan | Znaczenie |
|---|---|
| `none` | podgląd nie był jeszcze wczytany |
| `current` | silnik pokazuje bieżącą rewizję |
| `stale` | świat zmienił się od ostatniego `refresh_preview` |
| `failed` | silnik nie wczytał podglądu; przyczyna w `preview.error` |
| `engine_down` | proces gry nie działa; `refresh_preview` uruchomi go ponownie |

`screenshot` zwraca dodatkowo `world_revision`, `preview_revision` i `current`, więc agent wie, czy klatka przedstawia to, co właśnie zmienił.

## Identyfikatory a obiekty w silniku

Silnik nie zna identyfikatorów ZenBridge. Po każdym `refresh_preview` program pobiera listę VObów z silnika (polecenie wtyczki `vob_dump`) i dopasowuje je po klasie, nazwie i pozycji. `engine_object` zwraca `matched`, `ambiguous` albo `unmatched`, a `pick` zwraca identyfikator tylko przy dopasowaniu jednoznacznym. Na oryginalnym Khorinis jednoznacznie dopasowuje się 99,7% obiektów (23 229 z 23 288).

## Awarie

- **Backend offline:** sesja jest odtwarzana z kopii roboczej i dziennika poleceń, razem z niezapisanymi zmianami. Zapytania są powtarzane automatycznie. Zmiana, podczas której nastąpiła awaria, **nie** jest powtarzana: agent dostaje błąd `backend_recovered` i sam decyduje.
- **Silnik:** `status` zgłasza `engine_down`, polecenia podglądu zwracają ten sam kod, a `refresh_preview` uruchamia grę ponownie. Edycja i zapis działają bez silnika.
- **Program:** gra jest przypięta do obiektu zadania Windows i kończy się razem z programem, także po jego awarii.

## Ograniczenia

- Jeden otwarty świat naraz.
- `save_world` zeruje historię `undo`.
- Podgląd odświeża się na żądanie, przez ponowne wczytanie świata. Na Khorinis: ok. 45 s za pierwszym razem (uruchomienie gry), potem ok. 25 s. Zapis z weryfikacją: ok. 80 s.
- Silnik działa w zwykłym oknie. Nie należy go minimalizować ani zamykać ręcznie; może być zasłonięty i bez fokusu.
- Geometrii poziomu (siatka, BSP, portale) program nie edytuje.
- Zapis pozostaje eksperymentalny w sensie opisanym w [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## Testy

- `python tests/app/test_zenbridge_app.py`: testy programu na atrapach backendów (w CI przez `ctest`).
- `tests/app/test_real_offline.py`: program z prawdziwym `zenbridge-offline` na syntetycznym świecie (w CI, jako przypadek zestawu C++).
- `python scripts/app/scenario.py`: pełny scenariusz w Gothic II na kopii Khorinis, łącznie z zabiciem backendu i gry w trakcie sesji. Wymaga kopii testowej gry. Wynik: `build/app-scenario/<znacznik>/result.json`.
