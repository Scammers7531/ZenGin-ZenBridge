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
| `suite_world.py` | materiały, UV wielokątów, rozsypywanie, tablice, populacja, naprawa świata, klatki kamery, presety świateł, kopiowanie ze świata | 94 |
| `suite_scripts.py` | wczytywanie `.DAT`, wyszukiwanie symboli, instancje, generator Daedalus, `check_world_scripts`, reguły Spacera, zakładka Spawn, `script_patch_dat` | 76 |
| `suite_geometry.py` | warsztat geometrii offline: import 3DS i OBJ, eksport, portale, walidacja, odrzucanie | 100 |

Wynik ostatniego przebiegu (2026-12-21, kod z commita po d0e4481): wszystkie pakiety zielone **[pakiet]**. Pokrycie poleceń: `scripts/app/command_coverage.py` (tabela grup; pokazuje, które polecenia mają dowód w grze, które w pakiecie, które tylko w testach statycznych).

## Co pakiety już wykryły (przykłady)

Testy nie służą do ozdoby; w tym etapie znalazły i doprowadziły do poprawy:

- `add_waypoint` z `connect_nearest` tworzył punkt i krawędzie w kilku krokach (jedno `undo` zostawiało punkt) — teraz jedna rewizja.
- `container_set_items` po cichu ignorował nieznane klucze pozycji (`amount` zamiast `count` dawało 1 sztukę) — teraz błąd `invalid_params`.
- `scatter_objects` w trybie `dry_run` przyjmował nieistniejącą klasę; `waynet_import` przyjmował zły `format`; `check_world_scripts` zgłaszał 69 fałszywych „brakujących” efektów (pusty placeholder `.PFX`).
- Wcześniejsza diagnostyka G-10 miała fałszywe zaliczenia (ślepe pomiary); zob. `docs/KNOWN_LIMITATIONS.md` i testy `tests/app/test_region_compare.py`.

## Testy statyczne

`tests/app/*.py` (dispatcher, rdzeń, GUI-kontrakt, `datpatch`, `read_obj`, ochrona przed fałszywymi zaliczeniami diagnostyk G-10: `test_region_compare.py`, `test_region_persistence.py`) oraz `tests/offline` (doctest, backend C++). Uruchomienie: `ctest -C Release` w katalogu budowy albo bezpośrednio `python -I tests/app/<plik>.py`.

## Testy w grze

Scenariusze w `scripts/app/scenario_*.py` i `diag_*.py` uruchamiają prawdziwy Gothic II na **kopii testowej** (`sandbox/native-regression/game`); nigdy na oryginalnej instalacji. Każdy przywraca wtyczkę i `Gothic.ini` (kopia bazowa przez `sa.ini_baseline()`) i kończy się sprawdzeniem sum kontrolnych.

## Co zielony wynik NIE dowodzi

- Pakiety offline nie dowodzą zachowania silnika; polecenia `engine_*` mają osobne scenariusze w grze.
- Wyrocznia niezależna od implementacji nie jest niezależna od specyfikacji: jeśli oba rozumieją format błędnie, test przejdzie. Dlatego dane referencyjne z prawdziwych światów (OLDWORLD, NEWWORLD, ADDONWORLD) są sprawdzane także w grze.
