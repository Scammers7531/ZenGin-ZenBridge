# Testy API ZenBridge

[English version](API_TESTS.en.md)

Ten dokument opisuje, jak sprawdzamy publiczne polecenia API (`describe`), i co dokładnie wynika z zielonego wyniku. Każde zdanie o wyniku ma oznaczenie, skąd pochodzi dowód: **[pakiet]** — offline, prawdziwy `zenbridge-offline.exe`, bez gry; **[gra]** — potwierdzone w Gothic II (kopia testowa); **[test statyczny]** — testy jednostkowe na danych syntetycznych.

## Zasady

1. **Niezależna wyrocznia.** Wynik polecenia porównujemy z wartością policzoną w teście innym sposobem niż implementacja: Dijkstra i BFS dla WayNetu, przecięcie promienia z trójkątem (Möller) dla `raycast`, pełne przeszukanie dla `find_near` i `find_in_box`, własny czytnik archiwów VDF dla `asset_*`, własny budowniczy plików 3DS dla importu geometrii, ręczne przecięcie bboxów dla `find_overlaps`. Test, który tylko sprawdza, że polecenie „coś zwróciło”, nie jest zaliczeniem.
2. **Odmowy są testowane tak samo jak sukcesy.** Dla poleceń zmieniających świat sprawdzamy, że błędne wejście daje konkretny kod błędu **i** nie zmienia świata (odcisk całego świata przed i po: obiekty, hierarchia, pozycje, WayNet).
3. **Każda zmiana świata: undo i redo.** Polecenie zmieniające świat musi dać jeden krok cofnięcia; po `undo` odcisk świata jest taki jak przed, po `redo` taki jak po zmianie (`roundtrip` w `suite_editing.py`).
4. **Brak „lub True”.** Sprawdzenia nie mają gałęzi, które zawsze przechodzą; wyniki puste (0 porównanych elementów) nie są zaliczeniem; każdy pakiet zapisuje liczbę sprawdzeń i listę faktycznie wywołanych poleceń (`build/api-suite/<znacznik>-<pakiet>/result.json`).
5. **Gra tylko tam, gdzie jest powód.** Polecenia czysto offline (odczyty, edycja, eksporty, zasoby, skrypty) testujemy w pakietach bez gry. Skutki w silniku (`engine_*`, podgląd, kompilacja, symulacja) wymagają Gothic II i mają osobne scenariusze.

## Pakiety offline (bez gry)

Uruchomienie z korzenia repozytorium (`build\tools-python\python.exe -I scripts\app\suite_<nazwa>.py`). Świat testowy: zapis OLDWORLD (7971 VObów, 1408 waypointów, siatka 24 wielokątów). Kod pomocniczy: `scripts/app/apisuite.py`.

| Pakiet | Zakres | Sprawdzenia |
|---|---|---|
| `suite_queries.py` | odczyty obiektów, zapytania przestrzenne, WayNet (analiza, ścieżki, osiągalność), siatka (wielokąty, promienie, UV, BSP), walidacja, diagnoza, zmiany, porównanie światów, `find_overlaps`, `history_log` | 113 |
| `suite_editing.py` | dodawanie, zmiana, przesuwanie, usuwanie, konwersja klas, kontenery, klucze moverów, edycja WayNetu, operacje masowe, grupy, zaznaczenia, zestawy zmian | 243 |
| `suite_assets.py` | montowanie archiwów, listy, metadane, duplikaty, zależności, rozwiązywanie nazw, miniatury, tworzenie archiwów | 84 |
| `suite_world.py` | materiały, UV wielokątów, rozsypywanie, tablice, populacja, naprawa świata, klatki kamery, presety świateł, kamery dialogowe, kopiowanie ze świata | 109 |
| `suite_scripts.py` | wczytywanie `.DAT`, wyszukiwanie symboli, instancje, generator Daedalus, `check_world_scripts`, reguły Spacera, zakładka Spawn, `script_patch_dat` | 78 |
| `suite_geometry.py` | warsztat geometrii offline: import 3DS i OBJ, eksport, portale, walidacja, odrzucanie | 100 |
| `suite_params.py` | opcjonalne parametry, których nie używa żaden inny pakiet ani scenariusz; teren pochyły na oryginalnym OLDWORLD (tylko odczyt) | 81 |
| `suite_effects.py` | 51 poleceń zmieniających świat: skutek w zapisanym pliku czytanym niezależnie od ZenKit, trwałość po otwarciu, cofnięcie i odmowa; działa w CI na syntetycznym świecie | 209 |
| `suite_refusals.py` | każde polecenie z `describe`: nieznany, brakujący i źle wpisany parametr (1086 żądań), nieistniejące obiekty, brak świata i wyłączona gra; świat bez zmian; działa w CI | 249 |

Wynik ostatniego przebiegu: 2026-12-25, wszystkie pakiety zielone **[pakiet]**.

## Poziomy dowodów (A-06)

Wywołanie polecenia nie dowodzi, że działa. `scripts/app/command_coverage.py` liczy więc osobno sześć poziomów i bierze pod uwagę tylko zaliczone sprawdzenia z ostatnich przebiegów:

| Poziom | Znaczenie | Potwierdzone / dotyczy |
|---|---|---|
| wywołane | polecenie użyte w teście | 243 / 243 |
| skutek | wynik porównany z niezależnym źródłem | 243 / 243 |
| trwałość | skutek jest w pliku po zapisie i otwarciu | 58 / 58 |
| cofnięcie | `undo` przywraca stan | 52 / 52 |
| silnik | skutek odczytany z działającego Gothica II | 102 / 102 |
| odmowa | błędne dane są odrzucane, a świat się nie zmienia | 237 / 237 |

Komplet poziomów ma wszystkie 61 operacji krytycznych, czyli zmieniających świat, zapisujących albo otwierających. Przypisania są w `tests/command_evidence.json`; wpis wskazujący nieistniejące albo niezaliczone sprawdzenie jest błędem.

Granice tych liczb: dla części poleceń odczytu skutek i odmowa są przypisane automatycznie (w raporcie znak `~`), a odmowa znaczy tam tylko odrzucenie złych parametrów. Obraz i dźwięk ocenia się pomiarem, nie ludzkim okiem ani uchem.

## Co pakiety już wykryły (przykłady)

Testy nie służą do ozdoby; w tym etapie znalazły i doprowadziły do poprawy:

- `add_waypoint` z `connect_nearest` tworzył punkt i krawędzie w kilku krokach (jedno `undo` zostawiało punkt) — teraz jedna rewizja.
- `container_set_items` po cichu ignorował nieznane klucze pozycji (`amount` zamiast `count` dawało 1 sztukę) — teraz błąd `invalid_params`.
- `scatter_objects` w trybie `dry_run` przyjmował nieistniejącą klasę; `waynet_import` przyjmował zły `format`; `check_world_scripts` zgłaszał 69 fałszywych „brakujących” efektów (pusty placeholder `.PFX`).
- `suite_params.py`: `scatter_objects half_extents` na prawdziwej mapie odrzucał każde miejsce, bo bryła obiektu poziomu obejmuje cały świat (z tego samego powodu `placement_check` nigdy nie zwracał `free`); w świecie bez obiektów kandydaci nie byli sprawdzani względem siebie; `suggest_waypoints levels=2` nie dawał punktów na niższym piętrze; `add_object at` z tekstem zamiast liczby kończył się wyjątkiem.
- `scenario_engine_fields.py`: `anim_mode`, `bias` i `ambient` trafiały do gry z inną wartością. Test „zapisz i odczytaj” przechodził, bo zapis i odczyt myliły się tak samo; dlatego każde pole porównujemy z tym, co ma w pamięci silnik.
- `scenario_api_world_edits.py`: `suggest_waypoints` stawiał punkty w koronach drzew. Pakiety offline używały map bez liści, a `scenario_cameras.py` przechodził, bo sam brał liść za stok (poprawione).
- Wcześniejsza diagnostyka G-10 miała fałszywe zaliczenia (ślepe pomiary); zob. `docs/KNOWN_LIMITATIONS.md` i testy `tests/app/test_region_compare.py`.

## Testy statyczne

`tests/app/*.py` (dispatcher, rdzeń, GUI-kontrakt, `datpatch`, `read_obj`, ochrona przed fałszywymi zaliczeniami diagnostyk G-10: `test_region_compare.py`, `test_region_persistence.py`) oraz `tests/offline` (doctest, backend C++). Uruchomienie: `ctest -C Release` w katalogu budowy albo bezpośrednio `python -I tests/app/<plik>.py`.

## Testy w grze

Scenariusze w `scripts/app/scenario_*.py` i `diag_*.py` uruchamiają prawdziwy Gothic II na **kopii testowej** (`sandbox/native-regression/game`); nigdy na oryginalnej instalacji. Każdy przywraca wtyczkę i `Gothic.ini` (kopia bazowa przez `sa.ini_baseline()`) i kończy się sprawdzeniem sum kontrolnych.

| Scenariusz | Co potwierdza w silniku | Wynik (2026-12-26) |
|---|---|---|
| `scenario_api_engine.py` (części `edit`, `persist`, `simulation`) | każde polecenie edycji (add/rename/duplicate/bulk_*/group/rotate/convert/container/waypoint/place_on_ground) odczytane z silnika (`engine_object`, `engine_find`, `measure_object`, `engine_waypoint`), `undo` przywraca stan silnika; zapis i ponowne otwarcie z dysku; symulacja: trigger, mover, dźwięk, cząsteczki, kamera fabularna, mob | części `edit` i `persist` razem 40/40, `simulation` 15/15 (z kontrolami końcowymi: `Gothic.ini`, świat źródłowy), po poprawkach testu (zob. niżej) **[gra]** |
| `scenario_engine_fields.py` | każde edytowalne pole każdej klasy, którą można utworzyć: obiekt z jednym zmienionym polem odczytany archiwizatorem silnika; musi się różnić dokładnie to pole i mieć ustawioną wartość. Kontrola: na programie sprzed łatki 0018 nie przechodzi | 8/8, 383 z 386 pól zgodnych, 3 wyjątki w [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) **[gra]** |
| `scenario_api_world_edits.py` | edycje, które wcześniej miały dowód tylko w pakietach: stan silnika po zmianie, po cofnięciu równy wyjściowemu, po ponowieniu i po zapisie z ponownym otwarciem równy zmienionemu | 83/83 **[gra]** |
| `scenario_material_state.py` | Materiały po kompilacjach i podmianach świata w tej samej grze: 12 pól, odwołania siatek, modeli, dekali i efektów, liczby obiektów wszystkich klas silnika, zapis, otwarcie, restart, nazwy w pliku. Wzorzec: gra uruchomiona od nowa (mały świat, OLDWORLD, NEWWORLD). Kontrola negatywna odtwarza błąd P1 z 2026-12-24 | 49/49 [gra] |
| `scenario_mesh_edits.py` | `set_material`, `set_polygon_material`, `set_polygon_uv`, `transform_uv` na OLDWORLD i NEWWORLD: siatka, materiały, kolizja i obraz odczytane z gry po zmianie, cofnięciu, ponowieniu oraz zapisie i otwarciu; wszystkie pozostałe wielokąty i kolory wierzchołków bez zmian. Kontrola: ponowne wczytanie bez edycji. Lightmapy (od 2026-12-24, wcześniej tylko ich liczba): na każdym etapie piksele i przypisanie do wielokątów z pamięci silnika (`light_dump`) oraz format, wymiary, wszystkie mipmapy i osie map ze świata zapisanego przez grę, czytanego bez ZenKit (`lightmap_reader.py`); równe stanowi A i plikowi źródłowemu. Kontrola negatywna: jeden zmieniony bit w roboczej kopii zapisu wykryty w pamięci silnika i w zapisie gry. Numery map i tekstur nie są porównywane, bo gra i ZenKit nadają je przy zapisie od nowa. Z pamięci czytany jest poziom 0; mapy tych światów mają po jednym poziomie | OLDWORLD (30 tekstur, 800 map) i NEWWORLD (180 tekstur, 10 034 mapy): razem 71/71 **[gra]** |
| `scenario_generated_assets.py` | `.MSH` z `generate_model` (plik luzem) i `import_obj_model` (w archiwum z `asset_create_archive`) jako kształt efektu cząsteczkowego: każda cząsteczka pochodzi z trójkąta właściwego modelu. Kontrola: oryginalne siatki gry i drugi model nie pasują | 11/11 **[gra]** |
| `scenario_npc_zen.py` | I06: dwa `oCNpc` zapisane w ZEN przez ZenBridge wczytuje silnik (lista NPC +2, ciało ze skryptu, pozycja, obiekt po NPC nienaruszony), zapis i ponowne otwarcie, odmowy, kontrola negatywna | 21/21 **[gra]** |
| `scenario_cameras.py` | H11, H13, B07: kamera fabularna staje w miejscu widoku, oś obiektu równa normalnej podłoża, silnik wczytuje wyeksportowany plik kamer dialogowych ze zmianą; B11: obiekt wskazany pikselem ląduje tam, gdzie trafia promień silnika | 27/27 **[gra]** |
| `scenario_acceptance.py` | jedno ciągłe zadanie agenta: obraz i dane, plan, edycja, błąd i poprawka, limity, marsz postaci, cofnięcie, zabicie programu i gry, odzyskanie, zapis, nowy proces, raport różnic | 22/22 **[gra]** |
| `scenario_concurrency.py` | kilku klientów naraz: edycje, odczyty z silnika, zrzuty i pełne wczytania; gra zabita w połowie wczytywania i kompilacji; dwie kompilacje jednocześnie; klient, który się rozłącza; zapis w trakcie edycji masowej; serwer zabity w trakcie zmian i odzyskanie sesji | 46/46 **[gra]** |
| `scenario_editing_tools.py` | kamery, movery, triggery, materiały, scalanie, nakładka na zrzucie, przełącznik światła, wskazywanie, mgła i rośliny, mod; 11 klas silnika nieznanych ZenKit, z działającym teleportem; wyszukiwanie, brakujące modele i raport różnic porównane z pamięcią silnika | 63/63 **[gra]** |
| `scenario_region_seam.py` | światło regionalne: brak szwu na granicy, każda mapa w regionie zgodna z pełnym przeliczeniem, reszta świata bez zmian | 29/29 **[gra]** |
| `scenario_world_reloads.py` | pamięć gry przy 30 i 100 podmianach dużych światów, z kontrolą, która wykrywa wyciek | 10/10, 4/4 **[gra]** |
| `scenario_pfx_dat.py` | `script_patch_dat`: silnik czyta nowe pola efektu FIRE z podmienionego `PARTICLEFX.DAT`, a pozostałe pola FIRE i SNOW są równe oryginałowi | 16/16 **[gra]** |
| `scenario_uncompiled_indoor.py` | A05 (`save_world uncompiled`), A13 (`mode=indoor`: otwarcie w grze, zapis, ponowne otwarcie, równość VObów i WayNetu ze światem skompilowanym), F05 na domu outdoor | 25/25 **[gra]** |
| `diag_light_sectors.py` | F05: reguła `STATIC_LIGHT_NO_PORTAL` kontra `zCVob::GetSectorNameVobIsIn` dla każdego światła statycznego domu outdoor, domu indoor i NEWWORLD | 19/19 **[gra]** |
| `diag_region_polygons.py` | G-10 i P2 (trwałość kompilacji regionalnej po zapisie i otwarciu) | 226/226 (dom), 300/300 (siatka płytek) **[gra]** |
| `scenario_time_rain.py`, `scenario_rain_hold.py`, `scenario_render_view.py`, `scenario_view_range.py`, `scenario_pfx_preview.py` | G-14 (czas, deszcz, tryb renderowania, widoczność klas, zasięg widoku) i G-18 (podgląd PFX) | zob. sekcja „G-14 i G-18” poniżej **[gra]** |

Błędy testów znalezione przy pierwszym przebiegu `scenario_api_engine.py` (to nie były błędy produktu): klasa obiektu leży w `engine.class` odpowiedzi `engine_object`; pętla cofająca „wszystko” kasowała obiekty potrzebne do części zapisu; wyzwalacz o nieskończonej liczbie aktywacji nie zmienia żadnego pola przy wyzwoleniu, więc test wybiera wyzwalacz o stanie, który wyzwolenie zmienia (inaczej brak dowodu).

## G-14 i G-18: powtarzalna weryfikacja w grze

Przebieg 2026-12-21 na końcowej wtyczce (kopia testowa, każdy scenariusz przywraca wtyczkę i `Gothic.ini`) **[gra]**:

| Scenariusz | Zakres | Wynik |
|---|---|---|
| `scenario_time_rain.py` | `engine_set_time`, `engine_set_rain`, odrzucanie złych wartości | 15/15 |
| `scenario_rain_hold.py` | `engine_rain_hold`: pośrednie wagi deszczu 0; 0,3; 0,7; 1, ruch pikseli rośnie z wagą | 16/16 |
| `scenario_render_view.py` | `engine_render_mode`, `engine_class_visibility` | 13/13 |
| `scenario_view_range.py` | zasięg widoku (`vob_far_plane_z`) | 9/9 |
| `scenario_pfx_preview.py` | G-18: podgląd PFX, nadpisania odczytane z silnika, odrzucanie błędnych nadpisań, przywrócenie presetu, liczba żywych cząsteczek zależna od `ppsValue`, zmiana pikseli kadru | 22/22 |

Każdy da się uruchomić ponownie jednym poleceniem (`build\tools-python\python.exe -I scripts\app\<nazwa>.py`). Zastrzeżenie bez zmian: zrzut ekranu podglądu PFX potwierdza zmianę pikseli, a nie kształt cząsteczek; wizualna ocena efektu pozostaje po stronie człowieka.

## Co zielony wynik NIE dowodzi

- Pakiety offline nie dowodzą zachowania silnika; polecenia `engine_*` mają osobne scenariusze w grze.
- Wyrocznia niezależna od implementacji nie jest niezależna od specyfikacji: jeśli oba rozumieją format błędnie, test przejdzie. Dlatego dane referencyjne z prawdziwych światów (OLDWORLD, NEWWORLD, ADDONWORLD) są sprawdzane także w grze.
