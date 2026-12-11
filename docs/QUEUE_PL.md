# Kolejka zadań backendu offline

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
