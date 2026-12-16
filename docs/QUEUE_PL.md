# Kolejka zadań backendu offline

> **Dokument historyczny.** Opisuje wcześniejszy etap projektu i nie jest aktualną instrukcją. Aktualny stan: [README](../README.md), [PROJECT_STATUS.md](PROJECT_STATUS.md), [APP.md](APP.md).

Stan: 2026-12-11. Status: **W** wykonane, **C** częściowe, **N** niewykonane, **B** zablokowane (wymaga prawdziwych danych/instalacji Gothica). „Wykonane" oznacza przetestowane na danych syntetycznych, nie na prawdziwych światach.

| Pkt | Zadanie | Status | Uwagi |
|---|---|---|---|
| 4 | Nieznane klasy obiektów: wykrywanie i blokada zapisu | W | test syntetyczny; zachowanie na prawdziwych modach — B |
| 4 | Zapis wariantu ASCII | C | łatka ZenKit 0004, test syntetyczny; sprawdzenie na prawdziwych światach — B |
| 4 | Zapis: wielokrotny zapis, plik tymczasowy, weryfikacja | W | `.zbtmp`, test cykli |
| 4 | dataRaw, originalPose, nagłówki chunków | C | analiza statyczna: [badanie](research/2026-12-11-zenkit-raw-fields.md); dowód wymaga prawdziwych światów (B) |
| 4 | Odporność na uszkodzone pliki | W | `open_world` w procesie potomnym; test 40 losowych mutacji (ASan) |
| 5 | Operacje VOb: reparent, referencje, rename, grupy, kopiowanie | W | oCNpc eksperymentalnie |
| 6 | WayNet: analiza, ścieżki, eksport/import | W | |
| 6 | WayNet: zmiana nazw, scalanie, bliskie punkty | W | `rename_waypoints_prefix`, `merge_waypoints`, `find_close_waypoints` |
| 7 | Raycast, kolizje, nachylenie | W | pełne przeszukanie |
| 7 | Indeks przestrzenny (siatka XZ dla raycast) | W | zgodność z pełnym przeszukaniem na 300 losowych promieniach |
| 8 | Modele/tekstury: TEX, MRM, MDL, MDH, MDM, MAN | C | MSH/MMB/3DS tylko jeśli ZenKit je czyta (6.7) |
| 9 | VDF: priorytety, duplikaty, wypakowanie, tworzenie | W | |
| 9 | VDF: testy uszkodzonych archiwów | W | śmieci, pusty, brak, obcięcia |
| 10 | Prefaby, operacje masowe, undo/redo, dry-run | W | |
| 11 | Interfejs: schematy, batch, journal, protokół | W | |
| 12 | Kontrakt backendu natywnego | W | |
| 13 | Kopie zapasowe, limit rozmiaru pliku | W | limit pamięci procesu: C (tylko limit rozmiaru pliku i czasu) |
| 14 | Wydajność 20 tys. VOb | W | |
| 15 | CI Linux/Windows/ASan | W | |
| 15 | Dokumenty `*.en.md` | C | OFFLINE_BACKEND, SPACER_PARITY_MATRIX, NATIVE_BACKEND_CONTRACT, CHANGELOG; brak EN dla QUEUE; HANDOVER_OFFLINE_EN to skrót |
| 16 | Procedura lokalnych testów Gothica | W | w dokumencie przejęcia |
| 18 | Dokument przejęcia | W | do aktualizacji po każdym etapie |

## Etap 7

| Pkt | Zadanie | Status | Uwagi |
|---|---|---|---|
| 1 | Presety świateł: odczyt, tworzenie, edycja, zastosowanie | W | biblioteka po stronie ZenBridge (format `LightPresets` silnika nieznany — B); eksport/import JSON |
| 2 | UV i materiały wielokątów | W | `get_polygon`, `set_polygon_uv`, `transform_uv`, `set_polygon_material`, `uv_analysis` |
| 3 | Mechanizmy spawnu NPC offline | B | `Spawn_*` to logika skryptów Daedalus (GOTHIC.DAT + VM); do zrobienia lokalnie |
| 4 | Kamery fabularne i klatki kluczowe | W | `camera_add_frame/remove_frame`; łatka ZenKit 0005 (transpozycja `originalPose`) |
| 5 | Efekty PFX (wizualizacja VOb) | C | klasa wizualizacji dobierana po rozszerzeniu (PFX/MDS/MMB/TGA/MRM); edycja definicji PFX (z `.DAT`) — B |
| 6 | Formaty MSH/MMB/3DS i inne | C | tylko to, co czyta ZenKit; formatów spoza ZenKit nie dodajemy (brak bibliotek o zgodnej licencji w projekcie) |
| 7 | Zachowanie nieznanych klas VOb przy zapisie | B | ZenKit pomija obiekty nieznanej klasy wraz z poddrzewem już przy odczycie; zachowanie wymagałoby przechwytywania surowych bajtów/linii archiwum (patch dużego zakresu, test tylko na prawdziwych modach). Obecnie: wykrycie i odmowa zapisu (`unknown_classes_would_be_lost`) |
| 8 | Naprawa zapisu ASCII | C | łatka 0004; test syntetyczny; prawdziwe światy — B |
| 9 | Rozszerzone kontrole integralności | W | `validate_world`: indeksy siatki, NaN, bbox, zasięg światła, klatki movera |
| 10 | Limity pamięci procesu potomnego (Windows/Linux) | W | Job Object / `prlimit`; CI zielone |
| 11 | Test akceptacyjny na prawdziwych światach | C | `scripts/acceptance-real-worlds.py` (sprawdzony tylko na danych syntetycznych); uruchomienie na prawdziwych światach — B |
| 12 | Przegląd poleceń | W | test parametrów wrogich i przypadków brzegowych dla wszystkich poleceń katalogu |
| 13 | Rozszerzenie macierzy | C | oparte na eksportach `Extern_*`; dokumentacji Spacera II brak w repozytorium |
| 14 | Pozostałe funkcje wykonalne offline | C | patrz macierz |

## Etap 8

| Pkt | Zadanie | Status | Uwagi |
|---|---|---|---|
| 1 | `run_batch`: wskaźnik do sesji, atomowość | W | wsad atomowy/dry_run odrzuca `close_world`, `open_world`, zapisy i polecenia cudzych sesji przed wykonaniem; sesja wyszukiwana ponownie |
| 2 | `open_session`: ponowne parsowanie po weryfikacji | W | brak/niedziałający weryfikator blokuje odczyt (`verifier_unavailable`); CLI wymusza izolację; kontrola zmiany pliku w trakcie otwierania |
| 3 | Fingerprint | W | pełny BSP, geometria, cechy, lightmapy (piksele), indeksy oraz skrót pełnej serializacji każdego VObu; ASan znalazł datę w nagłówku archiwum (naprawione) |
| 4 | Kopia zapasowa przed zapisem | W | obowiązkowa; domyślnie `zenbridge_backups` obok pliku wynikowego |
| 5 | LeakSanitizer w CI | W | włączony (`detect_leaks=1`); lokalnie 0 wycieków |
| 6 | Test limitu pamięci | W | na Linux i Windows wymaga `memory_limit_applied` |
| 7 | Skrypt akceptacyjny | W | limit czasu odpowiedzi CLI, restart, unikalne nazwy wyników; test regresji |
| — | Testy losowe | W | losowe sekwencje edycji (6 ziaren x 150 kroków): ważność, dokładne undo/redo, zapis zweryfikowany |
| — | Daedalus | W | `script_load`, `script_find`, `check_world_scripts`, `script_instance` (VM w procesie potomnym) |
| — | Przenośna wersja Windows | W | workflow `offline-portable-windows` + `scripts/package-portable.py`; przebieg w CI zakończony sukcesem (artefakt ZIP, test dymny, statyczne CRT) |
| — | Przykłady dla agentów AI | W | `examples/agent` (klient + 4 scenariusze), uruchamiane w testach |
| — | Zachowanie nieznanych klas | B | projekt w badaniu `2026-12-12-daedalus-i-nieznane-klasy.md`; wymaga prawdziwych modów |

## Etap 9

| Pkt | Zadanie | Status | Uwagi |
|---|---|---|---|
| 1 | Atomowość wsadów | W | odrzucane z góry: historia edycji, zapisy, otwieranie/zamykanie, zasoby; migawka i przywrócenie stanu pomocniczego (zaznaczenia, presety) |
| 2 | Izolacja procesu | W | CLI = nadzorca + proces roboczy; `worker_crashed`/`worker_timeout`, restart, utracone sesje w `details`; Linux i Windows (obiekt zadania) |
| 3 | `scatter_objects` | W | rozmieszczanie na powierzchni (raycast), nachylenie, odstępy, kolizje bbox, ziarno; obrót to hipoteza |
| 4 | `diagnose_world`, `repair_world` | W | kody błędów, bezpieczne naprawy (duplikaty, odwrócone bbox), niebezpieczne tylko na żądanie |
| 5 | Cele regionalne i `array_objects` | W | `box`/`sphere`/`top_level_only`; szyk liniowy i promieniowy |
| 6 | Interfejs backendu natywnego | W | `IBackend`, `OfflineBackend`, `run_conformance` ([NATIVE_INTEGRATION.md](NATIVE_INTEGRATION.md)) |
| 7 | Daedalus: `script_instance_to_daedalus` | W | generuje `INSTANCE` z nadpisanymi polami |
| 8 | pycache / .gitignore | W | usunięte z indeksu, wzorce dodane |
| 9 | Import/edycja geometrii | B | badanie: [2026-12-12-geometria.md](research/2026-12-12-geometria.md) |

## Etap 10

| Pkt | Zadanie | Status | Uwagi |
|---|---|---|---|
| 1 | Raporty agenta lokalnego | W | gałąź agenta: wtyczka natywna i test Spacera.NET; brak wyników testów backendu offline na prawdziwych światach (nic do naprawy) |
| 2 | Id sesji po restarcie procesu roboczego | W | epoka w id (`ses_<epoka>_N`); stare id → `unknown_session` z `stale_session: true` |
| 3 | `dependency_graph` | W | triggery, movery, mastery kodu, filtry; cykle, cele bez obiektu, odwołania do skryptów |
| 4 | `navigation_analysis`, `suggest_waypoints` | W | siatka próbek, nachylenie, stopień, wolna wysokość, przeszkody VOb, spójne obszary; ograniczenia analizy offline w odpowiedzi |
| 5 | `populate_region` | W | warstwy, zestawy zasobów z wagami, odstępy, unikanie warstw, pierścień i `face_center` (obozowiska); jedno cofnięcie |
| 6 | Prefaby | W | `import_prefab`: `name_prefix`, `name_conflict` (keep/rename/error), przepisanie odwołań; `export_region_prefab` |
| 7 | Conformance IBackend | W | realne edycje, błędy, undo/redo; `compare_backends` |
| 8 | Wspólny klient | W | `examples/agent/zenbridge_client.py`: offline + transport plikowy (propozycja, nieweryfikowana na natywnym) |
| 9 | Modele 3D | W | `import_obj_model` (OBJ → MSH); MRM i załadowanie w grze: B ([badanie](research/2026-12-12-modele-3d.md)) |
| 10 | Testy | W | wydajność, ASan z LSan, test hostilnych parametrów obejmuje nowe polecenia |

## Etap 11

| Pkt | Zadanie | Status | Uwagi |
|---|---|---|---|
| 1 | Zapis światów z odchyleniem macierzy obrotu (raport Noc Kruka) | W | dane zastane: odchylenie tylko informacyjne (`rotation_drift`), błąd tylko dla macierzy uszkodzonych; nowe edycje ścisłe. Progi są hipotezą; potwierdzenie na prawdziwych światach — B ([badanie](research/2026-12-12-walidacja-danych-zastanych.md)) |
| 2 | Krawędź WayNetu do samej siebie | W | ostrzeżenie `waynet_self_edge`, nie blokuje zapisu; `diagnose_world` oferuje niebezpieczną naprawę; dane nie są usuwane automatycznie |
| 3 | Wiele plików DAT jednocześnie | W | `script_load` (wiele ścieżek), `script_load_dir`, `script_list`, `script_unload`; wyszukiwanie i sprawdzanie świata po wszystkich plikach |
| 4 | Archiwa VDF/MOD (w tym dodatek) | W | `asset_mount_game`; `check_visuals` osobno liczy PFX, rozpoznaje MSH i podpowiada o niezamontowanych archiwach; kolejność VDF/MOD to hipoteza |
| 5 | Zestaw zmian niezależny od zapisu ZEN | W | `changeset_create` / `changeset_apply` (dry-run, konflikty, filtry); format [CHANGESET.md](CHANGESET.md) |
| 6 | Proste modele proceduralne | C | `generate_model` (skrzynie, ściany z otworem, schody, rampy, walce → OBJ/MSH); załadowanie w grze nieweryfikowane (B) |
| 7 | Wydajność dużych światów | W | test 50 tys. VOb, cache właściwości klas per typ; zestaw zmian 2×50 tys. ≈ 10 s w Debug (koszt serializacji JSON) |
| 8 | Pakiet Windows | W | `REVISION.txt` w paczce; workflow `offline-portable-windows` |
| 9 | Tekstury, materiały, animacje, definicje PFX | N | do kolejnych etapów (PFX z `.DAT`, MDS/MDL — B) |
| 10 | Testy długiej sesji i pamięci | N | do kolejnych etapów |

## Etap końcowy (zamknięcie etapu chmurowego, 2026-12-12)

| Pkt | Zadanie | Status | Uwagi |
|---|---|---|---|
| 1 | Przegląd techniczny, raport agenta lokalnego `f38f0f9` | W | `verification_failed` (ADDON/NEW): diagnostyka (`differences_by_field`, `keep_failed`) — przyczyna nieustalona (B); `check_world_scripts`: hipoteza nadpisywania katalogów DAT (naprawione, niepotwierdzone) |
| 2 | Dokument przekazania | W | [HANDOVER_PL.md](HANDOVER_PL.md), [HANDOVER_EN.md](HANDOVER_EN.md) |
| 3 | Instrukcja integracji gałęzi | W | [INTEGRACJA_GALEZI.md](INTEGRACJA_GALEZI.md); scalenie z `05y4en` i `qyf0co` bez konfliktów (test statyczny); nic nie scalono |
| 4 | README, status, ograniczenia, instalacja, macierz | W | zaktualizowane; dokumenty z 2026-12-11 oznaczone jako historyczne |
| 5 | Pakiet Windows ze źródłami | W | `source/` (repozytorium, ZenKit z łatkami, nlohmann/json), `build-from-source.*`, test kompilacji bez sieci na Linux |
