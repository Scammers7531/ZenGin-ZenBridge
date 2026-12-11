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
