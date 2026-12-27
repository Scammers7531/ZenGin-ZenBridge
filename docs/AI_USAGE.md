# Obsługa ZenBridge przez agentów AI

[English version](AI_USAGE.en.md)

**Aktualna instrukcja pracy agenta: [AGENT_GUIDE.md](AGENT_GUIDE.md)** (PL; [EN](AGENT_GUIDE.en.md)).

ZenBridge ma jeden interfejs JSON (243 polecenia w wersji 1.0.0-rc.1). Nie wymaga określonego modelu, MCP ani klikania GUI. Najpierw wykonaj [instalację](INSTALLATION.md) i zapoznaj się z [bezpieczeństwem](SAFETY.md) oraz [ograniczeniami](KNOWN_LIMITATIONS.md).

## Pierwsze polecenia (tylko odczyt)

Uruchom w katalogu ZenBridge i pozostaw proces otwarty. Wyślij poniższe wiersze JSON na stdin, podstawiając ścieżkę do kopii świata. Każdy wiersz ma jedną odpowiedź JSON. Nie uruchamiaj osobnego procesu dla każdej komendy.

```powershell
.\zenbridge.cmd stdio
```

```json
{"command":"describe"}
{"command":"open_world","params":{"path":"C:/copies/NEWWORLD.ZEN"}}
{"command":"find_objects","params":{"name_contains":"BARREL","limit":5}}
```

Sprawdzaj `ok` i `result` lub `error.code`. Użyj identyfikatora rzeczywiście zwróconego przez wyszukiwanie, nie zgaduj go. `describe` zwraca grupy; `{"command":"describe","params":{"group":"objects"}}` opisuje polecenia grupy. Szczegóły protokołu: [APP.md](APP.md).

## Edycja i kontrola

1. Otwórz kopię, sprawdź stan i wyszukaj obiekty/WayNet. Odczyty nie wymagają gry.
2. Przed edycją uzgodnij zakres z użytkownikiem. Odkryj parametry w `describe`; użyj np. `move_object`, po czym sprawdź efekt. Użyj `undo` w razie potrzeby.
3. Opcjonalnie na osobnej kopii Gothic II z Union: `refresh_preview`, `observe`, `frame_view`, `evaluate_placement` i ponowna kontrola rewizji podglądu. Percepcja i podgląd wymagają natywnej wtyczki. Nie minimalizuj okna gry.
4. Zapis jest eksperymentalny. Zapisuj tylko do nowego pliku przez `save_world` (parametr `name`); zachowaj kopię, sprawdź wynik ponownego odczytu i test w grze przed użyciem w modzie. Historia undo przeżywa zapis. Na koniec `shutdown`.

HTTP: `.\zenbridge.cmd serve` zwraca URL i token. Wysyłaj `POST <url>api` z nagłówkiem `X-ZenBridge-Token`; nie publikuj portu/tokena. Po awarii sprawdź stan; nie powtarzaj automatycznie operacji zmieniających świat.

## Backend offline — zaawansowane użycie

Preferuj jednolite API programu; bezpośredni backend jest niższą warstwą i ma odrębny katalog oraz reguły sesji. Zobacz [QUICKSTART.md](QUICKSTART.md), [COMMANDS_OFFLINE.md](COMMANDS_OFFLINE.md) i [przykłady](../examples/agent/README.md).

## Historia techniczna backendu

Poniższe notatki zachowano z etapów 9–11. Dotyczą bezpośredniego backendu offline, nie stanowią instrukcji jednolitego API; aktualność poleceń sprawdzaj w jego katalogu.

## Zachowanie CLI i reguły wsadów (etap 9)

- **Nadzorca i proces roboczy.** `zenbridge-offline` w trybie stdin uruchamia proces roboczy z parserem. Gdy ten ulegnie awarii lub przekroczy czas (`ZENBRIDGE_WORKER_TIMEOUT_MS`, domyślnie 15 min), odpowiedź to błąd `worker_crashed` albo `worker_timeout` z `details.lost_sessions`; sesje trzeba otworzyć ponownie. Zapis nigdy nie jest wykonywany w pół drogi bez kopii zapasowej.
- **Wsad atomowy** (`atomic`/`dry_run`) odrzuca z góry polecenia, których nie da się cofnąć: zapisy, eksporty, otwieranie/zamykanie, zasoby, historia edycji (`begin_edit`, `commit_edit`, `rollback_edit`, `undo`, `redo`) i polecenia eksperymentalne (`not_allowed_in_atomic_batch`). Zaznaczenia i presety świateł są przywracane po wycofaniu.
- **Typowy przebieg naprawy:** `diagnose_world` → przegląd → `repair_world` (domyślnie tylko bezpieczne naprawy) → `validate_world` → zapis do nowego pliku.
- **Rozmieszczanie:** `scatter_objects` (losowo, na powierzchni, deterministycznie po `seed`; najpierw `dry_run`), `array_objects` (szyk liniowy/promieniowy), cele `box`/`sphere` w `resolve_targets`.
- **Daedalus:** `script_load`, `script_find`, `script_instance` (odczyt pól instancji), `script_instance_to_daedalus` (wygenerowanie kodu `INSTANCE`), `check_world_scripts`.
- **Geometria:** `export_mesh_obj` do podglądu zewnętrznego; edycja wierzchołków i import nie są dostępne (patrz badanie geometrii).

## Etap 10: analiza, proceduralne układanie, wspólny klient

- **Zależności:** `dependency_graph` (opcjonalnie od obiektu, kierunek `down`/`up`) pokazuje łańcuchy wyzwalaczy i moverów, cykle oraz cele bez obiektu. Wyzwalanie przez skrypty i dotyk gracza jest poza zasięgiem analizy offline.
- **Teren i WayNet:** `navigation_analysis` (spójne obszary, nachylenie, przeszkody, pokrycie waypointami) → `suggest_waypoints` (domyślnie tylko propozycja; `apply=true` dodaje punkty i krawędzie jednym krokiem cofania). Wynik to przybliżenie z próbkowania siatki (bez wody, drabin, skoków, drzwi) — wymaga przeglądu w grze.
- **Las, krzaki, obozowisko:** `populate_region` z warstwami (`assets` z wagami, `min_spacing`, `avoid`, `min_radius` + `face_center` dla pierścienia). Zawsze najpierw `dry_run`.
- **Prefaby:** `export_region_prefab` zapisuje fragment świata; `import_prefab` z `name_prefix`/`name_conflict` (`rename` przepisuje też odwołania wewnątrz prefabu).
- **Modele:** `import_obj_model` tworzy MSH z OBJ. Gra czyta MSH w efektach cząsteczkowych; zwykły obiekt świata potrzebuje MRM.
- **Klient:** `examples/agent/zenbridge_client.py` — `connect("offline:<exe>")`; `info()`, `supports()`, `require()` wykrywają możliwości; `ZenBridgeError.stale_session` oznacza utraconą sesję po restarcie procesu roboczego (otwórz świat ponownie). Transport natywny (`native:<katalog>`) jest propozycją, niezweryfikowaną na prawdziwym backendzie.

## Etap 11: zestawy zmian, wiele DAT, dane zastane

- **Zestaw zmian zamiast zapisu ZEN:** `changeset_create(a, b)` porównuje dwie sesje i zwraca operacje (`add`, `remove`, `set`, `reparent`, `wp_*`, `edge_*`); `changeset_apply` z `dry_run=true` pokazuje konflikty bez zmian, `on_conflict` = `skip`/`abort`, filtr `only` (`indices`, `kinds`, `key_prefix`) przenosi wybrane zmiany. Całość to jedno cofnięcie. Tożsamość obiektu = typ + nazwa (bez nazwy: typ + wizualizacja + pozycja). Format: [CHANGESET.md](CHANGESET.md).
- **Wiele DAT:** `script_load_dir` ładuje GOTHIC, PARTICLEFX, VISUALFX, FIGHT, MENU, SFX, MUSIC, CAMERA, SVM, TEXT; bez PARTICLEFX.DAT odwołania do `C_PARTICLEFX` będą wyglądały na brakujące (hipoteza z raportu testów).
- **Archiwa gry i dodatku:** `asset_mount_game` montuje `Data/*.vdf` i `*.mod`; `check_visuals` zwraca `missing_by_extension` i podpowiedź, gdy brakuje wizualizacji z archiwów dodatku.
- **Dane zastane vs edycje:** `validate_world` zwraca `counts` i `informational` (m.in. `rotation_drift` z `max_deviation`). Nie traktuj dryfu jako błędu zapisu; edycja obrotu jest odrzucana, jeśli pogarsza macierz. Nie normalizuj macierzy samodzielnie.
- **Modele proceduralne:** `generate_model` (`enabled=true`) tworzy NOWY plik OBJ i opcjonalnie MSH (działa w grze jako kształt efektu cząsteczkowego, nie jako zwykły obiekt).
