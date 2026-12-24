# Obsługa ZenBridge przez agentów AI

**Aktualna instrukcja pracy agenta: [AGENT_GUIDE.md](AGENT_GUIDE.md)** (PL; [EN](AGENT_GUIDE.en.md)). Poniżej zasady projektowe i opis backendu offline z etapów 9–11. Kierunek: [PROJECT_VISION.md](PROJECT_VISION.md).

## Zasady

- Każda istotna funkcjonalność edytora jest dostępna **programowo**. Agent nie musi klikać elementów interfejsu — dotyczy to także kamery, podglądu świata, zaznaczania obiektów i zrzutów ekranu.
- Agent korzysta z **jednego interfejsu ZenBridge** i nie wybiera samodzielnie backendów (offline/natywny).
- Interfejs jest lokalny, stabilny, udokumentowany, deterministyczny i opisany schematem; dostępny dla dowolnego agenta zdolnego do uruchamiania poleceń.
- Brak zależności od Codex, Claude Code, Gemini CLI, konkretnego modelu, usługi chmurowej czy API dostawcy.
- Decyzje projektowe i fabularne należą do agenta i użytkownika; mechanika edycji, poprawność techniczna i bezpieczeństwo — do ZenBridge.
- Granice odczytu i zapisu są jawne. Zapis wskazuje świat docelowy, proponowane zmiany, kopię zapasową i wynik walidacji.
- Błędy są konkretne; rozróżniamy operacje nieobsługiwane, niepoprawne, nieudane i udane.

## Informacje zwracane agentowi

**Wizualne** (dla agentów analizujących obraz): zrzuty ekranu na żądanie z ustawionej kamery, z opcjonalnym podświetleniem obiektów, granicami, WayNetem i freepointami.

**Ustrukturyzowane** (dostępne dla każdego agenta):

- współrzędne i właściwości obiektów, hierarchia świata;
- informacje o geometrii, odległości, kolizje, powierzchnia pod obiektem;
- wyniki walidacji, raporty wykonanych zmian, historia operacji, stan edytora i błędy.

Podstawowe operacje muszą być wykonalne **bez analizy obrazu** — wyłącznie na danych ustrukturyzowanych.

## Przykładowy scenariusz

Użytkownik prosi agenta o umieszczenie trzech skrzyń obok magazynu w porcie Khorinis. Agent:

1. Otwiera odpowiedni świat ZEN (na kopii roboczej).
2. Identyfikuje lokację.
3. Wyszukuje istniejące obiekty w pobliżu.
4. Ustawia kamerę.
5. Pobiera zrzut ekranu.
6. Analizuje geometrię i dostępną przestrzeń.
7. Dodaje obiekty.
8. Dopasowuje ich położenie do powierzchni.
9. Sprawdza kolizje.
10. Ogląda rezultat (zrzut ekranu lub dane).
11. Wprowadza ewentualne poprawki.
12. Weryfikuje zmiany (walidacja, raport, diff).
13. Bezpiecznie zapisuje świat (kopia zapasowa, zapis do osobnego pliku, kontrola wyniku).

Cały proces ma być możliwy **bez ręcznej obsługi interfejsu przez człowieka**. Kroki 4, 5 i 10 mają odpowiedniki danych ustrukturyzowanych dla agentów bez analizy obrazu.

## Docelowy przebieg pracy agenta

Agent czyta dokumentację użytkownika i zasady bezpieczeństwa, konfiguruje własną instalację Gothica użytkownika, otwiera świat, analizuje go (dane i podgląd), proponuje zmiany, waliduje je, stosuje zatwierdzone operacje na kopii i raportuje dokładny wynik. Ten przebieg jest docelowy i nie został zaimplementowany.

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
