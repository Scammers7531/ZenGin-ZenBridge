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

Przez HTTP: `POST <url>api` z nagłówkiem `X-ZenBridge-Token`.

### Odkrywanie poleceń

Poleceń jest około 160, więc `describe` działa na trzech poziomach: bez parametrów zwraca grupy z jednozdaniowymi opisami, `{"group": "perception"}` polecenia grupy z parametrami, a `{"command": "evaluate_placement"}` schemat jednego polecenia.

| Grupa | Zawartość | Przykłady |
|---|---|---|
| `session` | świat, zapis, historia | `open_world`, `save_world`, `undo`, `redo`, `compare_with` |
| `objects` | podstawowa edycja | `add_object`, `move_object`, `rotate_object`, `delete_object`, `copy_from_world` |
| `waynet_basic` | punkty WayNet | `add_waypoint`, `connect_waypoints`, `get_waypoint` |
| `preview` | silnik i kamera | `refresh_preview`, `set_camera`, `move_camera`, `screenshot`, `set_resolution` |
| `perception` | obraz i przestrzeń | `observe`, `pick`, `project_points`, `object_visibility`, `frame_view`, `preview_model`, `evaluate_placement` |
| `queries` | zapytania | `find_near`, `find_in_box`, `raycast`, `surroundings`, `placement_check`, `waypoint_path`, `navigation_analysis` |
| `editing` | operacje złożone | `bulk_move`, `reparent_object`, `import_prefab`, `scatter_objects`, `light_preset_apply`, `set_material` |
| `exports` | pliki pomocnicze | `export_prefab`, `export_mesh_obj`, `asset_thumbnail` (ścieżki względne do `sandbox/zenbridge/exports/`) |
| `assets` | zasoby gry | `asset_mount_game`, `asset_list`, `asset_info`, `check_world_assets` |
| `scripts` | Daedalus | `script_load`, `script_find`, `script_instance`, `check_world_scripts` |
| `helpers` | stan sesji | `select`, `list_selections`, `light_preset_create` |
| `simulation` | zachowanie w grze | `engine_trigger_fire`, `engine_mover_state`, `engine_sound_state`, `engine_cutscene_trigger`, `engine_npc_spawn` |
| `engine_state` | dane a silnik | `engine_object`, `engine_find`, `engine_waypoint` |

Każde polecenie `zenbridge-offline` i każde polecenie wtyczki jest albo udostępnione, albo wyłączone z podanym powodem w `src/app/zenbridge/catalog.py`. Test w CI nie przepuści nowego polecenia backendu bez takiej decyzji. Wyłączone są m.in. zapis świata przez silnik (omija weryfikację) i kompilacja geometrii (osobny etap).

## Typowy przebieg

1. `open_world` z plikiem `.ZEN`. Program pracuje na kopii; plik źródłowy nie jest zmieniany.
2. `refresh_preview`. Program uruchamia silnik i wczytuje do niego bieżącą rewizję.
3. Rozpoznanie miejsca: `frame_view`, `observe`, `find_near`, `raycast`.
4. Dobór modelu: `asset_mount_game` + `asset_list`, potem `preview_model`.
5. Sprawdzenie miejsca: `evaluate_placement`. Zwraca pozycję po postawieniu na podłożu i listę problemów.
6. `add_object` z pozycją z poprzedniego kroku, `refresh_preview`, kontrola przez `object_visibility` albo `observe`.
7. `save_world` z nazwą: nowy plik w `sandbox/zenbridge/saves/`, zweryfikowany ponownym odczytem.
8. `shutdown`.

## Percepcja

- **`observe`** zwraca klatkę PNG, parametry kamery (pozycja, osie, pole widzenia), rozdzielczość, rewizję świata i listę obiektów trafionych siatką promieni: identyfikator, udział w kadrze, prostokąt w pikselach, odległość.
- **`pick`** mówi, co jest pod pikselem: obiekt z identyfikatorem albo geometria świata z punktem, normalną i materiałem. **`project_points`** działa w drugą stronę. Piksel `(0, 0)` to lewy górny róg klatki.
- **`object_visibility`** odpowiada, czy obiekt jest naprawdę widoczny (`visible`, `occluded`, `out_of_view`). Wynik pochodzi z pikseli: program porównuje klatkę z obiektem i bez niego.
- **`frame_view`** ustawia kamerę na obiekty albo obszar, wybierając kierunek, z którego cel jest najmniej zasłonięty.
- **`preview_model`** renderuje model w silniku bez dodawania go do świata i podaje jego rozmiary.
- **`evaluate_placement`** sprawdza model w danym miejscu i przy danym obrocie: wysokość i nachylenie podłoża, podparcie pod narożnikami, przecięcia z obiektami, odstępy od ścian, miejsce nad głową.

Żadne z tych poleceń nie zmienia danych świata ani rewizji.

## Rewizje i aktualność podglądu

Każda zmiana danych tworzy nową rewizję. `undo` wraca do rewizji sprzed zmiany. Operacje złożone (`bulk_move`, `array_objects`, `import_prefab`, …) są jedną rewizją i jednym krokiem `undo`; wywołanie, które niczego nie zmieniło albo miało `dry_run`, rewizji nie tworzy. `status` podaje `preview.state`:

| Stan | Znaczenie |
|---|---|
| `none` | podgląd nie był jeszcze wczytany |
| `current` | silnik pokazuje bieżącą rewizję |
| `stale` | świat zmienił się od ostatniego `refresh_preview` |
| `failed` | silnik nie wczytał podglądu; przyczyna w `preview.error` |
| `engine_down` | proces gry nie działa; `refresh_preview` uruchomi go ponownie |

`screenshot` i `observe` zwracają dodatkowo `world_revision`, `preview_revision` i `current`.

## Jak odświeża się podgląd

`refresh_preview` ma dwie drogi i mówi w polu `sync`, której użył:

- **na żywo** (`"mode": "live"`, zwykle 0,1–0,4 s): gdy od ostatniego podglądu obiekty były tylko przesuwane, obracane, usuwane albo dodawano proste `zCVob`. Zmiany trafiają do działającego świata, a program sprawdza odczytem z silnika, że stan zgadza się z danymi.
- **pełne wczytanie** (`"mode": "full"`, ok. 22 s na Khorinis, z podanym `reason`): we wszystkich innych przypadkach, np. po zmianie WayNetu, właściwości, po operacjach złożonych, po poleceniach symulacji albo gdy obiektu nie da się jednoznacznie wskazać w silniku. `{"full": true}` wymusza tę drogę.

## Identyfikatory a obiekty w silniku

Silnik nie zna identyfikatorów ZenBridge. Po pełnym wczytaniu program pobiera listę VObów z silnika i dopasowuje je po klasie, nazwie i pozycji, a przy zmianach na żywo aktualizuje powiązanie. Na oryginalnym Khorinis jednoznacznie dopasowuje się 99,7% obiektów. Dla pozostałych `pick` i `observe` zwracają `id: null`, a polecenia wymagające wskazania obiektu błąd `not_addressable`.

## Awarie

- **Backend offline:** sesja jest odtwarzana z kopii roboczej i dziennika poleceń, razem z niezapisanymi zmianami. Zapytania są powtarzane automatycznie. Zmiana, podczas której nastąpiła awaria, **nie** jest powtarzana: agent dostaje błąd `backend_recovered` i sam decyduje.
- **Silnik:** `status` zgłasza `engine_down`, polecenia podglądu zwracają ten sam kod, a `refresh_preview` uruchamia grę ponownie. Edycja i zapis działają bez silnika.
- **Program:** gra jest przypięta do obiektu zadania Windows i kończy się razem z programem, także po jego awarii.

## Ograniczenia

- Jeden otwarty świat naraz.
- `save_world` zeruje historię `undo`.
- Pierwszy podgląd trwa ok. 45 s (uruchomienie gry i wczytanie świata), pełne wczytanie ok. 22 s. Zapis Khorinis z weryfikacją: zob. pomiary w [CHANGELOG.md](../CHANGELOG.md).
- `evaluate_placement` liczy kolizje na bryłach otaczających obiekty, nie na trójkątach modeli: zgłosi też przecięcie z pustym wnętrzem bryły (np. pod blatem stołu).
- `observe` próbkuje kadr siatką promieni (domyślnie 96×54), więc bardzo małe albo ażurowe obiekty mogą w nim nie wystąpić. Rozstrzyga `object_visibility`.
- Silnik działa w zwykłym oknie. Nie należy go minimalizować ani zamykać ręcznie; może być zasłonięty i bez fokusu.
- Geometrii poziomu (siatka, BSP, portale) program nie edytuje.
- Zapis pozostaje eksperymentalny w sensie opisanym w [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## Testy

- `python tests/app/test_zenbridge_app.py`: testy programu na atrapach backendów (w CI przez `ctest`).
- `tests/app/test_real_offline.py`: program z prawdziwym `zenbridge-offline` na syntetycznym świecie (w CI, jako przypadek zestawu C++).
- `python scripts/app/scenario.py`: podstawowy cykl pracy w Gothic II na kopii Khorinis, łącznie z zabiciem backendu i gry w trakcie sesji. Wynik: `build/app-scenario/<znacznik>/result.json`.
- `python scripts/app/scenario_agent.py`: percepcja, synchronizacja na żywo, mapowanie pikseli w trzech rozdzielczościach, zasłonięcia, automatyczne rozmieszczanie, symulacja. Wynik: `build/app-agent-scenario/<znacznik>/result.json`.
- `python scripts/app/benchmark.py <etykieta>`: czasy, fazy i pamięć dla podglądu i zapisu. Scenariusze i benchmark wymagają kopii testowej gry.
